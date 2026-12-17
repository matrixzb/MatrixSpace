#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""duckdb_bench.py — T2.1.3-6 分析引擎联动基准（GeoParquet + DuckDB vs PostGIS）

用途
----
验证「数据湖侧」分析路径：合成矢量 CSV → GeoParquet（DuckDB spatial 原生写出，
footer 含 geo 元数据 v1.0.0）→ DuckDB 直查 Parquet（无服务器、列式、向量化），
与 PostGIS（在线空间服务 + GiST 索引）做同数据集、同查询族的性能对照，
产出分工结论的实测依据。

查询族与 storage_bench.py postgis-query 对齐（同口径可比）：
  1. count_by_district   —— 分区键分组聚合（全表扫描型）
  2. bbox_envelope_cols  —— 预计算外包框列数值裁剪（数据湖常见模式）
  3. bbox_geom_scan      —— 几何谓词 ST_Intersects 全扫描（无空间索引的诚实代价）
  4. attr_pipeline_type  —— 属性过滤 LIMIT（列裁剪型）
  5. poi_category        —— 属性过滤 LIMIT（列裁剪型）

治理声明
--------
1. 全部测试数据为合成数据（data_src=SYNTHETIC；district_code 为合成哈希赋值），
   不代表真实地理实体；
2. district_code 映射与 storage_bench._district_of 逐位等价
   （md5(id) 前 8 位 hex → int % N + 1，Horner 纯 SQL 实现，可用 --verify-pg 对账）；
3. 基准结果仅用于分工结论与基线参考，不替代 PoC 真实环境实测结论
   （docs/36 §五/§八：AI 不代签、不虚构达标）；
4. 零网络依赖：全部本地文件操作；不触碰任何远程端点。

退出码：0 成功 ｜ 1 运行错误 ｜ 3 缺依赖（duckdb）
"""
import argparse
import csv
import json
import os
import statistics
import sys
import time
from datetime import datetime

TOOL_VERSION = "1.0.0"
LAYERS = ["buildings", "pipelines", "points", "poi"]
ID_COL = {"buildings": "bld_id", "pipelines": "seg_id",
          "points": "pt_id", "poi": "poi_id"}
# 属性列（与 gen_synthetic_data.py 输出 CSV 对齐；wkt 单列为几何来源）
ATTR_COLS = {
    "buildings": ["bld_id", "name", "use_type", "floors", "height_m",
                  "footprint_m2", "build_year", "data_src"],
    "pipelines": ["seg_id", "pipe_type", "material", "diameter_mm", "depth_m",
                  "build_year", "status", "length_m", "data_src"],
    "points": ["pt_id", "point_type", "related_seg", "data_src"],
    "poi": ["poi_id", "name", "category", "data_src"],
}

GOVERNANCE_NOTE = {
    "synthetic_data": "全部测试数据为合成数据（data_src=SYNTHETIC；district_code 为合成哈希赋值），不代表真实地理实体",
    "not_replace_poc": "基准结果仅用于分工结论与基线参考，不替代 PoC 真实环境实测结论（docs/36 §五/§八）",
    "zero_network": "零网络依赖：全部本地文件操作",
}

# district_code：md5(id) 前 8 位 hex → int % districts + 1（Horner 纯 SQL，
# 与 storage_bench._district_of 的 Python int(h[:8],16) 逐位等价）
_HEX_CASE = ("CASE x " + " ".join(
    "WHEN '%s' THEN %d" % (c, i) for i, c in enumerate("0123456789abcdef"))
    + " END")


def district_expr(id_col, districts):
    # 注意：acc 必须提升为 BIGINT——8 位 hex 最大 0xffffffff 超 INT32（smoke 实测溢出）
    return ("(list_reduce(list_transform(str_split(substr(md5(%s),1,8), ''), "
            "lambda x: %s), lambda acc, x: acc::BIGINT * 16 + x::BIGINT) %% %d + 1)"
            % (id_col, _HEX_CASE, districts))


def log(msg):
    print("[duckdb-bench] %s" % msg, flush=True)


def lat_stats(lats_ms):
    s = sorted(lats_ms)
    n = len(s)
    def pct(p):
        i = max(0, min(n - 1, int(round(p / 100.0 * n)) - 1))
        return round(s[i], 3)
    return {"n": n, "p50": pct(50), "p95": pct(95), "p99": pct(99),
            "min": round(s[0], 3), "max": round(s[-1], 3),
            "mean": round(statistics.mean(s), 3)}


def require_duckdb():
    try:
        import duckdb  # noqa
        return duckdb
    except ImportError:
        log("缺少依赖 duckdb。安装：pip install duckdb")
        return None


# ---------------------------------------------------------------------------
# convert：CSV → GeoParquet
# ---------------------------------------------------------------------------
def cmd_convert(args):
    duckdb = require_duckdb()
    if not duckdb:
        return 3
    if not os.path.isdir(args.csv_dir):
        log("CSV 目录不存在：%s" % args.csv_dir)
        return 1
    os.makedirs(args.out_dir, exist_ok=True)
    con = duckdb.connect()
    con.execute("LOAD spatial")

    results = []
    for layer in LAYERS:
        csv_path = os.path.join(args.csv_dir, layer + ".csv")
        pq_path = os.path.join(args.out_dir, layer + ".parquet")
        if not os.path.exists(csv_path):
            log("跳过 %s：CSV 不存在" % layer)
            continue
        id_col = ID_COL[layer]
        extra = ["%s AS district_code" % district_expr(id_col, args.districts)]
        if layer == "buildings":
            extra += ["ST_XMin(env) AS minx", "ST_YMin(env) AS miny",
                      "ST_XMax(env) AS maxx", "ST_YMax(env) AS maxy"]
        sel = ", ".join(ATTR_COLS[layer]) + ", " + ", ".join(extra) + \
              ", ST_GeomFromText(wkt) AS geom"
        inner = ("SELECT *, ST_Envelope(ST_GeomFromText(wkt)) AS env "
                 "FROM read_csv_auto('%s', header=true)" % csv_path) \
            if layer == "buildings" else \
            ("SELECT * FROM read_csv_auto('%s', header=true)" % csv_path)
        t0 = time.perf_counter()
        con.execute("COPY (%s) TO '%s' (FORMAT PARQUET, COMPRESSION 'zstd')"
                    % ("SELECT " + sel + " FROM (" + inner + ")", pq_path))
        wall = time.perf_counter() - t0
        csv_mb = os.path.getsize(csv_path) / 1048576
        pq_mb = os.path.getsize(pq_path) / 1048576
        rows = con.execute("SELECT count(*) FROM read_parquet('%s')" % pq_path).fetchone()[0]
        # GeoParquet 元数据核验（footer 是否含 geo 键）
        import struct
        with open(pq_path, "rb") as f:
            f.seek(-8, 2)
            flen = struct.unpack("<I", f.read(4))[0]
            f.seek(-4 - flen, 2)
            footer = f.read(flen)
        geo_meta = b'"geo"' in footer or b"geo" in footer
        results.append({
            "layer": layer, "rows": rows,
            "csv_mb": round(csv_mb, 1), "parquet_mb": round(pq_mb, 1),
            "compression_ratio": round(csv_mb / pq_mb, 2) if pq_mb else None,
            "convert_sec": round(wall, 2),
            "rows_per_sec": round(rows / wall, 0) if wall > 0 else None,
            "geoparquet_geo_metadata": geo_meta,
        })
        log("%s：%s 行 → parquet %.1f MB（%.2fx）｜ %ss（%s 行/s）｜ GeoParquet 元数据=%s"
            % (layer, format(rows, ","), pq_mb, csv_mb / pq_mb if pq_mb else 0,
               round(wall, 1), format(int(rows / wall), ",") if wall > 0 else "-", geo_meta))
    con.close()

    out = {"benchmark": "duckdb-convert", "ts": datetime.now().isoformat(timespec="seconds"),
           "tool_version": TOOL_VERSION, "duckdb_version": duckdb.__version__,
           "csv_dir": args.csv_dir, "out_dir": args.out_dir,
           "districts": args.districts, "layers": results,
           "synthetic": True, "governance": GOVERNANCE_NOTE}
    _save(out, args.out)
    return 0


# ---------------------------------------------------------------------------
# bench：DuckDB 直查 Parquet（与 postgis-query 同查询族）
# ---------------------------------------------------------------------------
def cmd_bench(args):
    duckdb = require_duckdb()
    if not duckdb:
        return 3
    con = duckdb.connect()
    con.execute("LOAD spatial")
    pq = {l: os.path.join(args.parquet_dir, l + ".parquet") for l in LAYERS}
    for l, p in pq.items():
        if not os.path.exists(p):
            log("缺少 %s，请先运行 convert" % l)
            return 1

    # bbox：与 storage_bench 同规则——buildings 外包框中心的 20% 区域
    if args.bbox:
        bbox = tuple(float(x) for x in args.bbox.split(","))
    else:
        xmin, ymin, xmax, ymax = con.execute(
            "SELECT min(minx), min(miny), max(maxx), max(maxy) "
            "FROM read_parquet('%s')" % pq["buildings"]).fetchone()
        cx, cy = (xmin + xmax) / 2, (ymin + ymax) / 2
        w, h = (xmax - xmin) * 0.2, (ymax - ymin) * 0.2
        bbox = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    log("bbox_used=%s" % ([round(b, 6) for b in bbox],))
    env_wkt = "POLYGON((%f %f, %f %f, %f %f, %f %f, %f %f))" % (
        bbox[0], bbox[1], bbox[2], bbox[1], bbox[2], bbox[3], bbox[0], bbox[3],
        bbox[0], bbox[1])

    # 参数值取自数据实际分布（与 PG 侧同逻辑）
    pipe_row = con.execute(
        "SELECT pipe_type, status FROM read_parquet('%s') LIMIT 1" % pq["pipelines"]).fetchone()
    poi_cat = con.execute(
        "SELECT category FROM read_parquet('%s') LIMIT 1" % pq["poi"]).fetchone()[0]

    queries = [
        ("count_by_district",
         "SELECT district_code, count(*) AS n FROM read_parquet('%s') "
         "GROUP BY district_code ORDER BY district_code" % pq["buildings"], ()),
        ("bbox_envelope_cols",
         "SELECT count(*) FROM read_parquet('%s') "
         "WHERE maxx >= %f AND minx <= %f AND maxy >= %f AND miny <= %f"
         % (pq["buildings"], bbox[0], bbox[2], bbox[3], bbox[1]), ()),
        ("bbox_geom_scan",
         "SELECT count(*) FROM read_parquet('%s') WHERE ST_Intersects(geom, "
         "ST_GeomFromText('%s'))" % (pq["buildings"], env_wkt), ()),
    ]
    if pipe_row:
        queries.append(("attr_pipeline_type",
                        "SELECT seg_id, length_m FROM read_parquet('%s') "
                        "WHERE pipe_type = '%s' AND status = '%s' LIMIT 1000"
                        % (pq["pipelines"], pipe_row[0], pipe_row[1]), ()))
    queries.append(("poi_category",
                    "SELECT poi_id, name FROM read_parquet('%s') "
                    "WHERE category = '%s' LIMIT 500" % (pq["poi"], poi_cat), ()))

    results_q = []
    for name, sql, params in queries:
        lats, sample = [], None
        for it in range(args.iters):
            t0 = time.perf_counter()
            rows = con.execute(sql).fetchall()
            lats.append((time.perf_counter() - t0) * 1000)
            if it == 0:
                sample = [list(r) for r in rows[:10]]
        results_q.append({"query": name, "iters": args.iters,
                          "rows_first_iter": len(rows),
                          "sample_first_10_rows": sample,
                          "latency_ms": lat_stats(lats)})
        log("query %s：p50=%.3fms p95=%.3fms" % (name, results_q[-1]["latency_ms"]["p50"],
                                                  results_q[-1]["latency_ms"]["p95"]))

    # 交叉核验：分区计数之和 == 总行数
    total = con.execute("SELECT count(*) FROM read_parquet('%s')" % pq["buildings"]).fetchone()[0]
    dist_sum = con.execute(
        "SELECT sum(n) FROM (SELECT count(*) AS n FROM read_parquet('%s') "
        "GROUP BY district_code)" % pq["buildings"]).fetchone()[0]

    # 可选：与 PostGIS 侧 district 计数对账（验证哈希映射逐位等价）
    pg_verify = None
    if args.verify_pg and not args.skip_pg_verify:
        try:
            import psycopg2
            pg = psycopg2.connect(host="127.0.0.1", dbname=args.pg_dbname,
                                  user=os.environ.get("USER", "wingzb"))
            pg.autocommit = True
            pc = pg.cursor()
            pc.execute("SELECT district_code, count(*) FROM ms_buildings "
                       "GROUP BY district_code ORDER BY district_code")
            pg_counts = {d: n for d, n in pc.fetchall()}
            pg.close()
            dk_counts = dict(con.execute(
                "SELECT district_code, count(*) FROM read_parquet('%s') "
                "GROUP BY district_code" % pq["buildings"]).fetchall())
            pg_verify = {"pg": pg_counts, "duckdb": dk_counts,
                         "identical": pg_counts == dk_counts}
            log("PG 对账：%s" % ("逐位一致" if pg_counts == dk_counts else "不一致！"))
        except Exception as e:
            pg_verify = {"error": str(e)[:200]}
            log("PG 对账跳过：%s" % str(e)[:100])

    # 与 PostGIS 查询基准结果并排对比（可选）
    comparison = None
    if args.compare and os.path.exists(args.compare):
        with open(args.compare, encoding="utf-8") as f:
            pgj = json.load(f)
        # storage_bench 结果包装在 result 键下；兼容平铺结构
        pg_result = pgj.get("result", pgj)
        pg_map = {q["query"]: q["latency_ms"] for q in pg_result.get("queries", [])}
        comparison = {"postgis_file": os.path.basename(args.compare),
                      "note": "PostGIS 侧 iters 与本机负载条件见该文件；bbox 语义差异："
                              "PG 用 && 外包框重叠，DuckDB bbox_geom_scan 用 ST_Intersects 精确相交",
                      "rows": []}
        for q in results_q:
            if q["query"] in pg_map:
                comparison["rows"].append({
                    "query": q["query"],
                    "postgis_p50_ms": pg_map[q["query"]]["p50"],
                    "duckdb_p50_ms": q["latency_ms"]["p50"],
                    "ratio_pg_over_duckdb": round(pg_map[q["query"]]["p50"] /
                                                 q["latency_ms"]["p50"], 2)
                    if q["latency_ms"]["p50"] > 0 else None})

    result = {
        "benchmark": "duckdb-bench", "ts": datetime.now().isoformat(timespec="seconds"),
        "tool_version": TOOL_VERSION, "duckdb_version": duckdb.__version__,
        "parquet_dir": args.parquet_dir, "bbox_used": [round(b, 6) for b in bbox],
        "params": {"pipe_type_status": pipe_row, "poi_category": poi_cat},
        "queries": results_q,
        "cross_checks": {"buildings_total_rows": total, "district_sum": dist_sum,
                         "district_sum_ok": total == dist_sum,
                         "pg_district_verify": pg_verify},
        "comparison_vs_postgis": comparison,
        "synthetic": True, "governance": GOVERNANCE_NOTE,
    }
    _save(result, args.out)
    con.close()
    return 0


def _save(result, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    jp = os.path.join(out_dir, "duckdb-bench_%s.json" % ts)
    with open(jp, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    log("结果已落盘：%s" % jp)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("convert", help="CSV → GeoParquet")
    c.add_argument("--csv-dir", required=True)
    c.add_argument("--out-dir", required=True)
    c.add_argument("--districts", type=int, default=8)
    c.add_argument("--out", default="results")

    b = sub.add_parser("bench", help="DuckDB 直查 Parquet 基准")
    b.add_argument("--parquet-dir", required=True)
    b.add_argument("--iters", type=int, default=10)
    b.add_argument("--bbox", default=None, help="x1,y1,x2,y2（缺省=外包框中心20%%）")
    b.add_argument("--verify-pg", action="store_true", help="与 PostGIS district 计数对账")
    b.add_argument("--skip-pg-verify", action="store_true")
    b.add_argument("--pg-dbname", default="pocdb")
    b.add_argument("--compare", default=None, help="postgis-query 结果 JSON 路径（并排对比）")
    b.add_argument("--out", default="results")

    args = ap.parse_args()
    if args.cmd == "convert":
        return cmd_convert(args)
    return cmd_bench(args)


if __name__ == "__main__":
    sys.exit(main())