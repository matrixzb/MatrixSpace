#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
storage_bench.py — MatrixSpace PoC 存储压测脚本（docs/36 §八-4）

定位
----
为 WBS 2.1.3（时空数据存储 PoC）提供存储层基准能力：
- fs-baseline     文件系统基线（**零依赖，仅标准库，任何环境可即跑**）：
                  对象存储式定长块写入/读取，采集吞吐（ops/s、MB/s）与延迟分位；
- postgis-import  PostGIS 导入基准：合成 CSV（复用 ../gen_synthetic_data.py）→
                  LIST 分区表批量导入，采集 rows/s、MB/s，可分别度量索引/ANALYZE 耗时；
- postgis-query   PostGIS 查询基准：空间 bbox（GiST）/属性/分区聚合查询，
                  延迟分位 p50~p99，可选 EXPLAIN 计划采集；
- s3-baseline     对象存储基准（MinIO/S3 协议）：put/get/delete 吞吐与延迟分位；
- plan            干跑：检查依赖可用性与执行计划，不落盘。

依赖策略（优雅降级）
--------------------
- fs-baseline / plan：**零依赖**（Python ≥ 3.9 标准库），当前环境可直接运行；
- postgis-*：惰性导入 psycopg2，缺失时提示安装（pip install psycopg2-binary）
  并以退出码 3 降级退出，不虚构结果；
- s3-baseline：惰性导入 boto3，缺失时提示安装（pip install boto3）并降级退出。

安全护栏（重要）
----------------
PostGIS / S3 目标默认**仅允许回环地址**（localhost），防止误压生产/政务真实系统；
非回环目标须显式 `--allow-remote` 并自行确认已获得授权（治理：压测须真实授权，
AI 不代为发起）。文件系统基线只在本工具创建的工作目录内读写。

治理声明
--------
1. 全部测试数据为**合成数据**（data_src=SYNTHETIC；district_code 为合成赋值），
   不代表任何真实地理实体；
2. 基准结果仅用于工具验证与基线参考，**不替代 PoC 真实环境实测结论**
   （docs/36 §五/§八：PoC 结论以真实执行为准，AI 不代签、不虚构达标）；
3. 结果落盘 JSON + CSV，报告内含治理注记。

退出码
------
0 成功 ｜ 1 运行时错误 ｜ 2 安全护栏拒绝（非回环目标未授权）｜ 3 缺少可选依赖

用法示例
--------
  python3 storage_bench.py plan
  python3 storage_bench.py fs-baseline --objects 200 --size-kb 64 --out results
  python3 storage_bench.py postgis-import --csv-dir <合成数据目录> --districts 8
  python3 storage_bench.py postgis-query --iters 5 --explain
  python3 storage_bench.py s3-baseline --endpoint http://127.0.0.1:9000 --bucket poc
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import ipaddress
import json
import math
import os
import random
import socket
import subprocess
import sys
import tempfile
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

TOOL_VERSION = "1.0.0"
_HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SCHEMA = os.path.join(_HERE, "sql", "schema_template.sql")
GEN_SCRIPT = os.path.normpath(os.path.join(_HERE, "..", "gen_synthetic_data.py"))
SCHEMA_MARKER = "-- === INDEXES ==="
_LOOPBACK_NETS = [ipaddress.ip_network("127.0.0.0/8"), ipaddress.ip_network("::1/128")]

GOVERNANCE_NOTE = {
    "synthetic_data": "本工具全部测试数据为合成数据（data_src=SYNTHETIC；district_code 为合成赋值），不代表真实地理实体",
    "not_replace_poc": "基准结果仅用于工具验证与基线参考，不替代 PoC 真实环境实测结论（docs/36 §五/§八）",
    "authorization": "默认护栏仅允许回环目标；远程目标须 --allow-remote 且已获书面授权",
}

# 合成数据层 → 表/列映射（与 ../gen_synthetic_data.py 输出 CSV 对齐）
LAYERS = {
    "buildings": {
        "table": "ms_buildings",
        "id_col": "bld_id",
        "attr_cols": ["bld_id", "name", "use_type", "floors", "height_m",
                      "footprint_m2", "build_year", "data_src"],
        "int_cols": {"floors", "build_year"},
        "float_cols": {"height_m", "footprint_m2"},
    },
    "pipelines": {
        "table": "ms_pipelines",
        "id_col": "seg_id",
        "attr_cols": ["seg_id", "pipe_type", "material", "diameter_mm", "depth_m",
                      "build_year", "status", "length_m", "data_src"],
        "int_cols": {"build_year"},
        "float_cols": {"diameter_mm", "depth_m", "length_m"},
    },
    "points": {
        "table": "ms_points",
        "id_col": "pt_id",
        "attr_cols": ["pt_id", "point_type", "related_seg", "data_src"],
        "int_cols": set(),
        "float_cols": set(),
    },
    "poi": {
        "table": "ms_poi",
        "id_col": "poi_id",
        "attr_cols": ["poi_id", "name", "category", "data_src"],
        "int_cols": set(),
        "float_cols": set(),
    },
}


def log(msg):
    print(f"[storage-bench] {msg}", flush=True)


def _percentile(sorted_vals, p):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * p / 100.0
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)


def lat_stats(lats_sec):
    """延迟分位汇总（毫秒）。"""
    s = sorted(lats_sec)
    if not s:
        return {"min": None, "avg": None, "p50": None, "p90": None,
                "p95": None, "p99": None, "max": None}
    return {
        "min": round(s[0] * 1000, 2),
        "avg": round(sum(s) / len(s) * 1000, 2),
        "p50": round(_percentile(s, 50) * 1000, 2),
        "p90": round(_percentile(s, 90) * 1000, 2),
        "p95": round(_percentile(s, 95) * 1000, 2),
        "p99": round(_percentile(s, 99) * 1000, 2),
        "max": round(s[-1] * 1000, 2),
    }


def flatten(d, prefix=""):
    """嵌套 dict → 单平层 dict（点号连接键），用于 CSV 报告。"""
    out = {}
    for k, v in d.items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(flatten(v, key + "."))
        else:
            out[key] = v
    return out


def host_is_loopback(host):
    """判断主机名/IP 是否回环（PostGIS/S3 安全护栏）。"""
    if not host:
        return False
    try:
        try:
            ip = ipaddress.ip_address(host)
            return any(ip in net for net in _LOOPBACK_NETS)
        except ValueError:
            pass
        infos = socket.getaddrinfo(host, None)
        if not infos:
            return False
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if not any(ip in net for net in _LOOPBACK_NETS):
                return False
        return True
    except Exception:
        return False


def module_available(name):
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError):
        return False


# ---------------------------------------------------------------------------
# fs-baseline：文件系统基线（零依赖，对象存储式定长块读写）
# ---------------------------------------------------------------------------
def cmd_fs_baseline(args):
    n_objects = args.objects
    size_bytes = max(1, args.size_kb) * 1024
    workdir = args.workdir
    os.makedirs(workdir, exist_ok=True)
    rng = random.Random(args.seed)
    template = rng.randbytes(size_bytes)  # 合成载荷（确定性种子，可复现）
    ids = list(range(n_objects))

    def write_one(i):
        path = os.path.join(workdir, f"obj_{i:06d}.bin")
        t0 = time.perf_counter()
        try:
            with open(path, "wb") as f:
                f.write(template)
                if args.fsync:
                    f.flush()
                    os.fsync(f.fileno())
            return path, time.perf_counter() - t0, None
        except OSError as e:
            return path, time.perf_counter() - t0, type(e).__name__

    def read_one(i):
        path = os.path.join(workdir, f"obj_{i:06d}.bin")
        t0 = time.perf_counter()
        try:
            with open(path, "rb") as f:
                data = f.read()
            err = None if len(data) == size_bytes else "size_mismatch"
            return path, time.perf_counter() - t0, err
        except OSError as e:
            return path, time.perf_counter() - t0, type(e).__name__

    def run_phase(fn):
        lats, errs = [], []
        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            for _path, lat, err in pool.map(fn, ids):
                lats.append(lat)
                if err:
                    errs.append(err)
        return lats, errs, time.perf_counter() - t0

    def phase_result(name, lats, errs, wall):
        ok = len(lats) - len(errs)
        return {
            "phase": name,
            "ops": n_objects,
            "ops_ok": ok,
            "ops_err": len(errs),
            "error_kinds": sorted(set(errs)) if errs else [],
            "wall_sec": round(wall, 3),
            "ops_per_sec": round(ok / wall, 1) if wall > 0 else None,
            "throughput_mbps": round(ok * size_bytes / wall / (1024 * 1024), 2) if wall > 0 else None,
            "latency_ms": lat_stats(lats),
        }

    phases = []
    written_paths = []
    if args.mode in ("write", "both"):
        lats, errs, wall = run_phase(write_one)
        written_paths = [os.path.join(workdir, f"obj_{i:06d}.bin") for i in ids]
        phases.append(phase_result("write", lats, errs, wall))
        log(f"write 阶段：{len(lats)} ops / {wall:.2f}s")
    if args.mode in ("read", "both"):
        lats, errs, wall = run_phase(read_one)
        phases.append(phase_result("read", lats, errs, wall))
        log(f"read 阶段：{len(lats)} ops / {wall:.2f}s")

    # 清理：默认删除本工具生成的文件（仅限本工作目录内的 obj_*.bin）
    cleaned = False
    if not args.keep and args.mode in ("write", "both"):
        for p in written_paths:
            try:
                os.remove(p)
            except OSError:
                pass
        try:
            os.rmdir(workdir)
            cleaned = True
        except OSError:
            cleaned = False

    result = {
        "benchmark": "fs-baseline",
        "mode": args.mode,
        "workdir": workdir,
        "objects": n_objects,
        "object_size_kb": args.size_kb,
        "concurrency": args.concurrency,
        "fsync": bool(args.fsync),
        "seed": args.seed,
        "cleaned_up": cleaned,
        "synthetic": True,
        "note": "本地文件系统基线（对象存储式定长块读写），非 S3 协议吞吐，仅作下限参考",
        "phases": phases,
    }
    save_results(result, args.out, {"mode": args.mode, "objects": n_objects,
                                     "size_kb": args.size_kb, "concurrency": args.concurrency})
    print_summary(result)
    return 0


# ---------------------------------------------------------------------------
# PostGIS：合成数据准备 / 连接 / 导入
# ---------------------------------------------------------------------------
def ensure_synth_data(args):
    """确定合成数据 CSV 目录；未指定 --csv-dir 时调用 ../gen_synthetic_data.py 生成。"""
    if args.csv_dir:
        if not os.path.isdir(args.csv_dir):
            log(f"--csv-dir 不存在：{args.csv_dir}")
            return None
        return args.csv_dir
    if not os.path.exists(GEN_SCRIPT):
        log(f"未找到合成数据生成脚本：{GEN_SCRIPT}（请用 --csv-dir 指定已有 CSV 目录）")
        return None
    out = args.data_dir or tempfile.mkdtemp(prefix="ms_synth_")
    cmd = [sys.executable, GEN_SCRIPT, "--preset", args.preset, "--out", out]
    log("生成合成数据：" + " ".join(cmd))
    r = subprocess.run(cmd)
    if r.returncode != 0:
        log("合成数据生成失败")
        return None
    return out


def connect_postgis(args):
    import psycopg2
    kw = dict(host=args.host, port=args.port, dbname=args.dbname,
              user=args.user, connect_timeout=args.connect_timeout)
    password = args.password or os.environ.get("PGPASSWORD")
    if password:
        kw["password"] = password
    conn = psycopg2.connect(**kw)
    conn.autocommit = True
    return conn


def _district_of(rid, districts):
    """合成 district_code 赋值（确定性哈希，仅用于分区演示，非真实行政区划）。"""
    h = hashlib.md5(str(rid).encode("utf-8")).hexdigest()
    return int(h[:8], 16) % districts + 1


def import_layer(cur, csv_path, spec, districts, batch_size):
    """单层 CSV → LIST 分区表批量导入；返回耗时与计数。"""
    table = spec["table"]
    id_col = spec["id_col"]
    attr_cols = spec["attr_cols"]
    int_cols, float_cols = spec["int_cols"], spec["float_cols"]
    cols_sql = ", ".join(attr_cols + ["district_code", "geom"])
    placeholders = ",".join(["%s"] * len(attr_cols))
    row_tmpl = f"({placeholders},%s,ST_GeomFromText(%s,4326))"

    def conv(col, val):
        if val is None or val == "":
            return None
        if col in int_cols:
            try:
                return int(float(val))
            except ValueError:
                return None
        if col in float_cols:
            try:
                return float(val)
            except ValueError:
                return None
        return val

    t0 = time.perf_counter()
    count = errors = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        row_sqls, params = [], []
        for row in reader:
            wkt = (row.get("wkt") or "").strip()
            if not wkt:
                errors += 1
                continue
            vals = [conv(c, row.get(c)) for c in attr_cols]
            vals.append(_district_of(row.get(id_col, ""), districts))
            vals.append(wkt)
            row_sqls.append(row_tmpl)
            params.extend(vals)
            count += 1
            if len(row_sqls) >= batch_size:
                cur.execute(f"INSERT INTO {table} ({cols_sql}) VALUES "
                            + ",".join(row_sqls), params)
                row_sqls, params = [], []
        if row_sqls:
            cur.execute(f"INSERT INTO {table} ({cols_sql}) VALUES "
                        + ",".join(row_sqls), params)
    wall = time.perf_counter() - t0
    file_mb = os.path.getsize(csv_path) / (1024 * 1024)
    return {
        "layer": spec["table"],
        "csv": os.path.basename(csv_path),
        "rows": count,
        "errors": errors,
        "seconds": round(wall, 2),
        "rows_per_sec": round(count / wall, 1) if wall > 0 else None,
        "mb_per_sec": round(file_mb / wall, 2) if wall > 0 else None,
        "csv_mb": round(file_mb, 2),
    }


def cmd_postgis_import(args):
    # 安全护栏先于依赖检查：即使缺驱动，也拒绝未授权的远程目标
    if not args.allow_remote and not host_is_loopback(args.host):
        log(f"拒绝：{args.host} 非回环地址。默认仅允许压测 localhost PostGIS；"
            f"如确需远程且已获授权，请加 --allow-remote。")
        return 2
    if not module_available("psycopg2"):
        log("缺少依赖 psycopg2（PostGIS 基准所需）。安装：pip install psycopg2-binary")
        log("本环境优雅降级：仍可运行 plan / fs-baseline；不虚构 PostGIS 结果。")
        return 3

    csv_dir = ensure_synth_data(args)
    if not csv_dir:
        return 1
    schema_path = args.schema
    if not os.path.exists(schema_path):
        log(f"未找到 schema 模板：{schema_path}")
        return 1
    with open(schema_path, encoding="utf-8") as f:
        sql = f.read()
    if SCHEMA_MARKER in sql:
        schema_sql, index_sql = sql.split(SCHEMA_MARKER, 1)
    else:
        schema_sql, index_sql = sql, ""

    try:
        conn = connect_postgis(args)
    except Exception as e:
        log(f"PostGIS 连接失败：{e}")
        return 1
    cur = conn.cursor()
    try:
        cur.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    except Exception as e:
        log(f"警告：postgis 扩展创建未成功（{e}）；若库中已装 PostGIS 可忽略")

    t0 = time.perf_counter()
    cur.execute(schema_sql)
    schema_sec = time.perf_counter() - t0
    log(f"schema 应用完成（{schema_sec:.2f}s）")

    layer_results = []
    for layer, spec in LAYERS.items():
        csv_path = os.path.join(csv_dir, layer + ".csv")
        if not os.path.exists(csv_path):
            log(f"跳过 {layer}：{csv_path} 不存在")
            continue
        log(f"导入 {layer} → {spec['table']} …")
        layer_results.append(import_layer(cur, csv_path, spec,
                                          args.districts, args.batch_size))

    index_sec = None
    if not args.no_indexes and index_sql.strip():
        t0 = time.perf_counter()
        cur.execute(index_sql)
        index_sec = round(time.perf_counter() - t0, 2)
        log(f"索引创建完成（{index_sec}s）")
    t0 = time.perf_counter()
    cur.execute("ANALYZE")
    analyze_sec = round(time.perf_counter() - t0, 2)

    counts = {}
    for layer, spec in LAYERS.items():
        cur.execute(f"SELECT to_regclass('public.{spec['table']}')")
        if cur.fetchone()[0]:
            cur.execute(f"SELECT count(*) FROM {spec['table']}")
            counts[spec["table"]] = cur.fetchone()[0]
    conn.close()

    total_rows = sum(r["rows"] for r in layer_results)
    total_sec = sum(r["seconds"] for r in layer_results)
    result = {
        "benchmark": "postgis-import",
        "host": args.host,
        "port": args.port,
        "dbname": args.dbname,
        "csv_dir": csv_dir,
        "preset": args.preset if not args.csv_dir else "external",
        "districts": args.districts,
        "batch_size": args.batch_size,
        "indexes": not args.no_indexes,
        "synthetic": True,
        "schema_sec": round(schema_sec, 2),
        "index_sec": index_sec,
        "analyze_sec": analyze_sec,
        "total_rows": total_rows,
        "import_total_sec": round(total_sec, 2),
        "rows_per_sec_total": round(total_rows / total_sec, 1) if total_sec > 0 else None,
        "table_row_counts": counts,
        "layers": layer_results,
        "note": "district_code 为合成哈希赋值（仅分区演示）；导入不含数据校验，校验见 PoC 实测",
    }
    save_results(result, args.out, {"csv_dir": csv_dir, "districts": args.districts,
                                     "batch_size": args.batch_size, "indexes": not args.no_indexes})
    print_summary(result)
    return 0


# ---------------------------------------------------------------------------
# PostGIS：查询基准
# ---------------------------------------------------------------------------
def cmd_postgis_query(args):
    # 安全护栏先于依赖检查
    if not args.allow_remote and not host_is_loopback(args.host):
        log(f"拒绝：{args.host} 非回环地址；如需远程且已获授权请加 --allow-remote。")
        return 2
    if not module_available("psycopg2"):
        log("缺少依赖 psycopg2。安装：pip install psycopg2-binary")
        return 3
    try:
        conn = connect_postgis(args)
    except Exception as e:
        log(f"PostGIS 连接失败：{e}")
        return 1
    cur = conn.cursor()

    cur.execute("SELECT to_regclass('public.ms_buildings')")
    if not cur.fetchone()[0]:
        log("表 ms_buildings 不存在：请先运行 postgis-import 导入基准数据。")
        conn.close()
        return 1

    # 数据自适应 bbox：取 buildings 外包框中心的 20% 区域（合成数据覆盖范围未知）
    cur.execute("SELECT ST_XMin(e), ST_YMin(e), ST_XMax(e), ST_YMax(e) "
                "FROM (SELECT ST_Extent(geom) AS e FROM ms_buildings) t")
    # 注意：4 列单行 → fetchone() 整行解包（[0] 会取到首列 float，2026-12-18 修复）
    xmin, ymin, xmax, ymax = cur.fetchone()
    cx, cy = (xmin + xmax) / 2.0, (ymin + ymax) / 2.0
    w, h = (xmax - xmin) * 0.2, (ymax - ymin) * 0.2
    bbox = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)

    queries = [
        ("count_by_district",
         "SELECT district_code, count(*) AS n FROM ms_buildings "
         "GROUP BY district_code ORDER BY district_code", ()),
        ("bbox_spatial_gist",
         "SELECT count(*) FROM ms_buildings "
         "WHERE geom && ST_MakeEnvelope(%s,%s,%s,%s,4326)", bbox),
    ]
    cur.execute("SELECT pipe_type, status FROM ms_pipelines LIMIT 1")
    row = cur.fetchone()
    if row:
        queries.append(("attr_pipeline_type",
                        "SELECT seg_id, length_m FROM ms_pipelines "
                        "WHERE pipe_type = %s AND status = %s LIMIT 1000", row))
    cur.execute("SELECT category FROM ms_poi LIMIT 1")
    row = cur.fetchone()
    if row:
        queries.append(("poi_category",
                        "SELECT poi_id, name FROM ms_poi WHERE category = %s LIMIT 500", row))

    results_q = []
    for name, sql, params in queries:
        lats = []
        sample = None
        plan = None
        for it in range(args.iters):
            t0 = time.perf_counter()
            cur.execute(sql, params)
            rows = cur.fetchall()
            lats.append(time.perf_counter() - t0)
            if it == 0:
                sample = [list(r) for r in rows[:10]]
        if args.explain:
            cur.execute("EXPLAIN " + sql, params)
            plan = "\n".join(r[0] for r in cur.fetchall())
        results_q.append({
            "query": name,
            "iters": args.iters,
            "rows_first_iter": len(rows),
            "sample_first_10_rows": sample,
            "latency_ms": lat_stats(lats),
            "explain_plan": plan,
        })
        log(f"query {name}：p50={results_q[-1]['latency_ms']['p50']}ms "
            f"p95={results_q[-1]['latency_ms']['p95']}ms")
    conn.close()

    result = {
        "benchmark": "postgis-query",
        "host": args.host,
        "port": args.port,
        "dbname": args.dbname,
        "bbox_used": [round(x, 6) for x in bbox],
        "synthetic": True,
        "queries": results_q,
        "note": "查询参数值取自合成数据实际分布；EXPLAIN 计划人工解读分区裁剪/GiST 使用",
    }
    save_results(result, args.out, {"iters": args.iters, "explain": bool(args.explain)})
    print_summary(result)
    return 0


# ---------------------------------------------------------------------------
# s3-baseline：对象存储基准（MinIO / S3 协议）
# ---------------------------------------------------------------------------
def cmd_s3_baseline(args):
    # 安全护栏先于依赖检查
    endpoint_host = urllib.parse.urlsplit(args.endpoint).hostname if args.endpoint else None
    if not args.allow_remote and not host_is_loopback(endpoint_host or ""):
        log(f"拒绝：endpoint {args.endpoint} 非回环地址。默认仅允许压测 localhost 对象存储；"
            f"如确需远程且已获授权，请加 --allow-remote。")
        return 2
    if not module_available("boto3"):
        log("缺少依赖 boto3（对象存储基准所需）。安装：pip install boto3")
        log("本环境优雅降级：仍可运行 plan / fs-baseline；不虚构 S3 结果。")
        return 3

    import boto3
    ak = args.access_key or os.environ.get("AWS_ACCESS_KEY_ID")
    sk = args.secret_key or os.environ.get("AWS_SECRET_ACCESS_KEY")
    client_kw = dict(region_name=args.region)
    if args.endpoint:
        client_kw["endpoint_url"] = args.endpoint
    if ak and sk:
        client_kw["aws_access_key_id"] = ak
        client_kw["aws_secret_access_key"] = sk
    client = boto3.client("s3", **client_kw)

    # 尽力确保 bucket 存在（失败则继续，可能是权限/已存在）
    try:
        client.head_bucket(Bucket=args.bucket)
    except Exception:
        try:
            client.create_bucket(Bucket=args.bucket)
            log(f"已创建 bucket：{args.bucket}")
        except Exception as e:
            log(f"警告：bucket 检查/创建未成功（{e}），继续尝试读写")

    size_bytes = max(1, args.size_kb) * 1024
    rng = random.Random(args.seed)
    payload = rng.randbytes(size_bytes)  # 合成载荷
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    prefix = f"poc-storage-bench/{ts}"
    ids = list(range(args.objects))

    def put_one(i):
        key = f"{prefix}/obj_{i:06d}.bin"
        t0 = time.perf_counter()
        try:
            client.put_object(Bucket=args.bucket, Key=key, Body=payload,
                              Metadata={"data-src": "synthetic"})
            return time.perf_counter() - t0, None
        except Exception as e:
            return time.perf_counter() - t0, type(e).__name__

    def get_one(i):
        key = f"{prefix}/obj_{i:06d}.bin"
        t0 = time.perf_counter()
        try:
            body = client.get_object(Bucket=args.bucket, Key=key)["Body"].read()
            err = None if len(body) == size_bytes else "size_mismatch"
            return time.perf_counter() - t0, err
        except Exception as e:
            return time.perf_counter() - t0, type(e).__name__

    def del_one(i):
        key = f"{prefix}/obj_{i:06d}.bin"
        t0 = time.perf_counter()
        try:
            client.delete_object(Bucket=args.bucket, Key=key)
            return time.perf_counter() - t0, None
        except Exception as e:
            return time.perf_counter() - t0, type(e).__name__

    def run_phase(fn):
        lats, errs = [], []
        t0 = time.perf_counter()
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            for lat, err in pool.map(fn, ids):
                lats.append(lat)
                if err:
                    errs.append(err)
        return lats, errs, time.perf_counter() - t0

    def phase_result(name, lats, errs, wall):
        ok = len(lats) - len(errs)
        return {
            "phase": name,
            "ops": args.objects,
            "ops_ok": ok,
            "ops_err": len(errs),
            "error_kinds": sorted(set(errs)) if errs else [],
            "wall_sec": round(wall, 3),
            "ops_per_sec": round(ok / wall, 1) if wall > 0 else None,
            "throughput_mbps": round(ok * size_bytes / wall / (1024 * 1024), 2) if wall > 0 else None,
            "latency_ms": lat_stats(lats),
        }

    phases = []
    lats, errs, wall = run_phase(put_one)
    phases.append(phase_result("put", lats, errs, wall))
    log(f"put 阶段：{len(lats)} ops / {wall:.2f}s")
    lats, errs, wall = run_phase(get_one)
    phases.append(phase_result("get", lats, errs, wall))
    log(f"get 阶段：{len(lats)} ops / {wall:.2f}s")
    if args.with_delete:
        lats, errs, wall = run_phase(del_one)
        phases.append(phase_result("delete", lats, errs, wall))
        log(f"delete 阶段：{len(lats)} ops / {wall:.2f}s")

    result = {
        "benchmark": "s3-baseline",
        "endpoint": args.endpoint,
        "bucket": args.bucket,
        "region": args.region,
        "objects": args.objects,
        "object_size_kb": args.size_kb,
        "concurrency": args.concurrency,
        "key_prefix": prefix,
        "objects_retained": not args.with_delete,
        "synthetic": True,
        "phases": phases,
        "note": "载荷为合成字节（Metadata data-src=synthetic）；未 --with-delete 时对象保留，需自行清理",
    }
    save_results(result, args.out, {"endpoint": args.endpoint, "bucket": args.bucket,
                                     "objects": args.objects, "size_kb": args.size_kb,
                                     "concurrency": args.concurrency,
                                     "with_delete": bool(args.with_delete)})
    print_summary(result)
    return 0


# ---------------------------------------------------------------------------
# 结果落盘与摘要
# ---------------------------------------------------------------------------
def save_results(result, out_dir, meta):
    os.makedirs(out_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    bench = result.get("benchmark", "bench")
    json_path = os.path.join(out_dir, f"{bench}_{ts}.json")
    csv_path = os.path.join(out_dir, f"{bench}_{ts}.csv")
    payload = {
        "tool": "MatrixSpace tools/poc-storage-bench/storage_bench.py",
        "version": TOOL_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "meta": meta,
        "governance": GOVERNANCE_NOTE,
        "result": result,
    }
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    flat = flatten(result)
    cols = sorted(flat.keys())
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerow([flat.get(c, "") for c in cols])
    log(f"结果已落盘：\n  JSON {json_path}\n  CSV  {csv_path}")


def print_summary(result):
    bench = result.get("benchmark")
    log("=" * 78)
    if bench in ("fs-baseline", "s3-baseline"):
        log(f"{'phase':<10}{'ops_ok':>8}{'ops_err':>8}{'ops/s':>10}{'MB/s':>10}"
            f"{'p50(ms)':>10}{'p95(ms)':>10}{'p99(ms)':>10}")
        log("-" * 78)
        for ph in result.get("phases", []):
            lat = ph["latency_ms"]
            log(f"{ph['phase']:<10}{ph['ops_ok']:>8}{ph['ops_err']:>8}"
                f"{str(ph['ops_per_sec']):>10}{str(ph['throughput_mbps']):>10}"
                f"{str(lat['p50']):>10}{str(lat['p95']):>10}{str(lat['p99']):>10}")
    elif bench == "postgis-import":
        log(f"总行数 {result['total_rows']:,} ｜ 导入 {result['import_total_sec']}s"
            f" ｜ schema {result['schema_sec']}s"
            f" ｜ 索引 {result['index_sec']}s ｜ ANALYZE {result['analyze_sec']}s")
        log("-" * 78)
        for lr in result.get("layers", []):
            log(f"  {lr['layer']:<16} rows={lr['rows']:>9,}  "
                f"{lr['rows_per_sec']:>9,} rows/s  {lr['mb_per_sec']:>7} MB/s  "
                f"({lr['seconds']}s)")
    elif bench == "postgis-query":
        log(f"{'query':<24}{'iters':>6}{'p50(ms)':>10}{'p95(ms)':>10}{'p99(ms)':>10}")
        log("-" * 78)
        for q in result.get("queries", []):
            lat = q["latency_ms"]
            log(f"{q['query']:<24}{q['iters']:>6}"
                f"{str(lat['p50']):>10}{str(lat['p95']):>10}{str(lat['p99']):>10}")
    log("=" * 78)
    log("注：合成数据基线，不替代 PoC 真实环境实测结论（docs/36 §五/§八）。")


# ---------------------------------------------------------------------------
# plan：干跑（依赖与计划检查）
# ---------------------------------------------------------------------------
def cmd_plan(args):
    log("MatrixSpace 存储压测脚本 — 执行计划（干跑，不落盘）")
    checks = [
        ("psycopg2（PostGIS 基准）", module_available("psycopg2"), "pip install psycopg2-binary"),
        ("boto3（对象存储基准）", module_available("boto3"), "pip install boto3"),
    ]
    for name, ok, hint in checks:
        mark = "可用" if ok else f"缺失 → {hint}"
        log(f"  [{'x' if ok else ' '}] {name}: {mark}")
    log(f"  [{'x' if os.path.exists(GEN_SCRIPT) else ' '}] 合成数据脚本: {GEN_SCRIPT}")
    log(f"  [{'x' if os.path.exists(DEFAULT_SCHEMA) else ' '}] schema 模板: {DEFAULT_SCHEMA}")
    log("子命令：plan ｜ fs-baseline（零依赖可即跑）｜ postgis-import ｜ postgis-query ｜ s3-baseline")
    log("安全护栏：PostGIS/S3 目标默认仅回环；非回环须 --allow-remote 且已获授权。")
    log("治理：合成数据标 SYNTHETIC；基准结果不替代 PoC 真实执行结论；缺驱动优雅降级不虚构。")
    return 0


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def _add_pg_common(p):
    p.add_argument("--host", default="127.0.0.1", help="PostGIS 主机（默认 127.0.0.1）")
    p.add_argument("--port", type=int, default=5432, help="端口（默认 5432）")
    p.add_argument("--dbname", default="postgres", help="数据库名（默认 postgres）")
    p.add_argument("--user", default="postgres", help="用户名（默认 postgres）")
    p.add_argument("--password", default=None,
                   help="密码（缺省读环境变量 PGPASSWORD；不建议命令行明文）")
    p.add_argument("--connect-timeout", type=int, default=10, help="连接超时秒（默认 10）")
    p.add_argument("--allow-remote", action="store_true",
                   help="允许非回环目标（须已获授权；默认拒绝以防误压生产）")
    p.add_argument("--out", default="results", help="结果输出目录（默认 ./results）")


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="storage_bench.py",
        description="MatrixSpace PoC 存储压测脚本（docs/36 §八-4；fs 零依赖可即跑，"
                    "PostGIS/S3 缺驱动优雅降级）")
    ap.add_argument("--version", action="version", version=TOOL_VERSION)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("plan", help="干跑：依赖可用性与执行计划检查")
    p.set_defaults(func=cmd_plan)

    p = sub.add_parser("fs-baseline", help="文件系统基线（零依赖，对象存储式定长块读写）")
    p.add_argument("--workdir", default="./storage_bench_fs_work",
                   help="工作目录（默认 ./storage_bench_fs_work）")
    p.add_argument("--objects", type=int, default=200, help="对象数（默认 200）")
    p.add_argument("--size-kb", type=int, default=64, help="单对象大小 KB（默认 64）")
    p.add_argument("--concurrency", type=int, default=4, help="并发线程数（默认 4）")
    p.add_argument("--mode", choices=["write", "read", "both"], default="both",
                   help="write=只写 / read=只读 / both=写后读（默认 both）")
    p.add_argument("--seed", type=int, default=42, help="合成载荷随机种子（默认 42）")
    p.add_argument("--fsync", action="store_true", help="每次写入后 fsync（更真实但更慢）")
    p.add_argument("--keep", action="store_true", help="保留生成文件（默认基准后清理）")
    p.add_argument("--out", default="results", help="结果输出目录（默认 ./results）")
    p.set_defaults(func=cmd_fs_baseline)

    p = sub.add_parser("postgis-import", help="PostGIS 导入基准（合成 CSV → LIST 分区表）")
    _add_pg_common(p)
    p.add_argument("--csv-dir", default=None,
                   help="合成数据 CSV 目录（缺省则调用 ../gen_synthetic_data.py 生成）")
    p.add_argument("--preset", default="smoke",
                   choices=["smoke", "anchor", "class3_high"],
                   help="无 --csv-dir 时生成数据的预设（默认 smoke）")
    p.add_argument("--data-dir", default=None, help="生成数据的输出目录（缺省用临时目录）")
    p.add_argument("--schema", default=DEFAULT_SCHEMA, help="schema 模板路径")
    p.add_argument("--districts", type=int, default=8,
                   help="LIST 分区数（模板含 8 命名分区+DEFAULT；超出落 DEFAULT）")
    p.add_argument("--batch-size", type=int, default=2000, help="批量插入行数（默认 2000）")
    p.add_argument("--no-indexes", action="store_true", help="跳过索引创建")
    p.set_defaults(func=cmd_postgis_import)

    p = sub.add_parser("postgis-query", help="PostGIS 查询基准（空间/属性/分区聚合）")
    _add_pg_common(p)
    p.add_argument("--iters", type=int, default=5, help="每查询迭代次数（默认 5）")
    p.add_argument("--explain", action="store_true", help="采集 EXPLAIN 计划入报告")
    p.set_defaults(func=cmd_postgis_query)

    p = sub.add_parser("s3-baseline", help="对象存储基准（MinIO/S3 协议 put/get/delete）")
    p.add_argument("--endpoint", default=None,
                   help="S3 兼容 endpoint（如 http://127.0.0.1:9000；缺省走 AWS）")
    p.add_argument("--bucket", default="matrixspace-poc", help="bucket 名")
    p.add_argument("--region", default="us-east-1", help="区域（默认 us-east-1）")
    p.add_argument("--access-key", default=None, help="访问键（缺省读 AWS_ACCESS_KEY_ID）")
    p.add_argument("--secret-key", default=None, help="秘密键（缺省读 AWS_SECRET_ACCESS_KEY）")
    p.add_argument("--objects", type=int, default=100, help="对象数（默认 100）")
    p.add_argument("--size-kb", type=int, default=64, help="单对象大小 KB（默认 64）")
    p.add_argument("--concurrency", type=int, default=4, help="并发线程数（默认 4）")
    p.add_argument("--seed", type=int, default=42, help="合成载荷随机种子（默认 42）")
    p.add_argument("--with-delete", action="store_true",
                   help="基准后删除对象（默认保留，报告含 key 前缀供清理）")
    p.add_argument("--allow-remote", action="store_true",
                   help="允许非回环 endpoint（须已获授权；默认拒绝）")
    p.add_argument("--out", default="results", help="结果输出目录（默认 ./results）")
    p.set_defaults(func=cmd_s3_baseline)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())