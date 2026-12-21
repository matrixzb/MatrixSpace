#!/usr/bin/env python3
"""e3_pointcloud_baseline.py — E-3 Ⅲ级体量点云基线（云 ECS·PostgreSQL+PostGIS+pgpointcloud）

测什么：Ⅲ级体量（--points 必填·待 C-3 画像确认）点云的
  ① 导入吞吐（rows/s）② 存储占用与压缩比（参考值）③ 空间查询延迟 p50/p95 ④ pc_validate 抽样。
口径声明：
  - 载荷为 **SYNTHETIC 合成点**（固定 seed 可复现），仅验证容量/机制/基线，**不替代真实数据样本（C-3）**；
  - 查询延迟含网络往返（云内网口径），与宿主本地口径不直接横比；
  - 只输出实测值，不虚构；未确认参数（Ⅲ级体量/阈值 C-2）留项目负责人。
依赖：psycopg2（惰性导入，缺失提示 pip install psycopg2-binary）。
用法：python3 e3_pointcloud_baseline.py --points 50000000 [--bbox "113.0,23.0,113.5,23.5"] [--iters 20] [--out results-cloud-e3-<ts>]
"""
from __future__ import annotations
import argparse, json, os, random, sys, time

def die(msg): print(f"[e3] {msg}", file=sys.stderr); sys.exit(1)

def get_conn(a):
    try:
        import psycopg2
    except ImportError:
        die("缺 psycopg2：pip install psycopg2-binary")
    loopback = a.host in ("127.0.0.1", "localhost") or a.host.startswith("127.")
    if not loopback and not a.allow_remote:
        die("PG 主机非回环且未授权：云资源请确认授权口径后加 --allow-remote")
    try:
        return psycopg2.connect(host=a.host, port=a.port, dbname=a.dbname,
                                 user=a.user, password=a.password, connect_timeout=a.connect_timeout)
    except Exception as e:
        die(f"连接失败: {e}")

def probe_pcpoint(cur):
    """运行时探测 pcpoint 构造方式（不臆测函数签名）：pc_makepoint → geometry cast。"""
    for expr in ("pc_makepoint(%s,%s,%s,4326)", "ST_SetSRID(ST_MakePoint(%s,%s,%s),4326)::pcpoint"):
        try:
            cur.execute("SAVEPOINT probe_sp")
            cur.execute(f"SELECT {expr}::pcpoint IS NOT NULL", (1.0, 1.0, 0.0))
            cur.execute("ROLLBACK TO SAVEPOINT probe_sp"); cur.execute("RELEASE SAVEPOINT probe_sp")
            return expr
        except Exception:
            cur.execute("ROLLBACK TO SAVEPOINT probe_sp")
    return None

def probe_predicate(cur):
    """运行时探测空间谓词（POINT 索引配套）：pc && geom → pc @ geom。"""
    for op in ("&&", "@"):
        try:
            cur.execute("SAVEPOINT probe_sp")
            cur.execute("SELECT count(*) FROM pc_baseline WHERE pc " + op + " ST_MakeEnvelope(%s,%s,%s,%s,4326)",
                        (113.0, 23.0, 113.1, 23.1))
            cur.execute("ROLLBACK TO SAVEPOINT probe_sp"); cur.execute("RELEASE SAVEPOINT probe_sp")
            return op
        except Exception:
            cur.execute("ROLLBACK TO SAVEPOINT probe_sp")
    return None

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--points", type=int, required=True, help="点数量（Ⅲ级体量画像 C-3 确认后填入·无默认值防臆测）")
    ap.add_argument("--bbox", default="113.0,23.0,113.5,23.5", help="合成包围盒 minx,miny,maxx,maxy（SYNTHETIC·默认占位）")
    ap.add_argument("--batch", type=int, default=50000, help="批量插入行数（默认 50000）")
    ap.add_argument("--iters", type=int, default=20, help="查询迭代次数（默认 20）")
    ap.add_argument("--validate-sample", type=int, default=10000, help="pc_validate 抽样行数（默认 10000）")
    ap.add_argument("--host", default=os.environ.get("PGHOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("PGPORT", "5432")))
    ap.add_argument("--dbname", default=os.environ.get("PGDATABASE", "matrixspace_poc"))
    ap.add_argument("--user", default=os.environ.get("PGUSER", "postgres"))
    ap.add_argument("--password", default=os.environ.get("PGPASSWORD"))
    ap.add_argument("--connect-timeout", type=int, default=10)
    ap.add_argument("--allow-remote", action="store_true",
                    help="云资源已授权口径·显式放行非回环 PG 主机（缺省拦截·与 storage_bench.py 护栏语义一致）")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="results-cloud-e3", help="结果输出目录")
    a = ap.parse_args()
    if a.points <= 0: die("--points 必须为正整数")

    conn = get_conn(a); cur = conn.cursor()
    cur.execute("CREATE EXTENSION IF NOT EXISTS pointcloud")
    cur.execute("DROP TABLE IF EXISTS pc_baseline")
    cur.execute("CREATE TABLE pc_baseline (id bigserial PRIMARY KEY, pc pcpoint)")
    conn.commit()

    expr = probe_pcpoint(cur)
    if not expr: die("无法构造 pcpoint（pc_makepoint 与 geometry cast 均不可用）——请检查 pgpointcloud 版本")
    print(f"[e3] pcpoint 构造方式: {expr}")

    minx, miny, maxx, maxy = [float(x) for x in a.bbox.split(",")]
    rnd = random.Random(a.seed)
    rows, t0 = [], time.time()
    sql = f"INSERT INTO pc_baseline(pc) VALUES ({expr})"
    inserted = 0
    while inserted < a.points:
        for _ in range(min(a.batch, a.points - inserted)):
            rows.append((minx + rnd.random() * (maxx - minx), miny + rnd.random() * (maxy - miny), 0.0))
        cur.executemany(sql, rows); rows = []
        conn.commit()  # 批边界=commit（commit 会释放 savepoint，故批内不用 savepoint）
        inserted += a.batch
    import_sec = time.time() - t0
    print(f"[e3] 导入 {a.points} 点耗时 {import_sec:.1f}s → {a.points / import_sec:,.0f} rows/s")

    cur.execute("CREATE INDEX pc_baseline_idx ON pc_baseline USING POINT(pc)")
    conn.commit()
    cur.execute("SELECT pg_size_pretty(pg_total_relation_size('pc_baseline')), pg_total_relation_size('pc_baseline')")
    size_pretty, size_bytes = cur.fetchone()
    raw_est = a.points * 24  # 3×float8 未压缩参考上界
    opred = probe_predicate(cur)
    print(f"[e3] 空间谓词: {opred or '（未探测到·查询基线跳过）'}  表占用: {size_pretty}")

    query_lat = []
    if opred:
        for _ in range(a.iters):
            t = time.time()
            cur.execute(f"SELECT count(*) FROM pc_baseline WHERE pc {opred} ST_MakeEnvelope(%s,%s,%s,%s,4326)",
                        (minx, miny, minx + (maxx - minx) / 10, miny + (maxy - miny) / 10))
            cur.fetchone()
            query_lat.append((time.time() - t) * 1000)
        query_lat.sort()
        p50 = query_lat[len(query_lat) // 2]
        p95 = query_lat[min(len(query_lat) - 1, int(len(query_lat) * 0.95))]
        print(f"[e3] 查询延迟 p50={p50:.1f}ms p95={p95:.1f}ms (n={a.iters}·含网络往返)")
    else:
        p50 = p95 = None

    cur.execute("SELECT count(*) FROM (SELECT pc FROM pc_baseline LIMIT %s) s", (a.validate_sample,))
    vs_rows = cur.fetchone()[0]
    cur.execute("SELECT count(*) FROM (SELECT pc FROM pc_baseline LIMIT %s) s WHERE NOT pc_validate(pc)", (vs_rows,))
    invalid = cur.fetchone()[0]
    print(f"[e3] pc_validate 抽样 {vs_rows} 行·无效 {invalid}")

    os.makedirs(a.out, exist_ok=True)
    result = {
        "benchmark": "e3-pointcloud-baseline", "synthetic": True,
        "points_requested": a.points, "import_sec": round(import_sec, 2),
        "import_rows_per_sec": round(a.points / import_sec, 1),
        "table_size_pretty": size_pretty, "table_size_bytes": size_bytes,
        "raw_estimate_bytes": raw_est, "compression_ratio_ref": round(raw_est / size_bytes, 2) if size_bytes else None,
        "pcpoint_expr": expr, "spatial_predicate": opred,
        "query_lat_p50_ms": round(p50, 2) if p50 is not None else None,
        "query_lat_p95_ms": round(p95, 2) if p95 is not None else None,
        "query_iters": a.iters if opred else 0,
        "validate_sample_rows": vs_rows, "validate_invalid": invalid,
        "bbox": a.bbox, "seed": a.seed,
        "note": "SYNTHETIC 合成点·仅容量/机制/基线验证·不替代真实数据(C-3)与生产性能；延迟含网络往返",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    path = os.path.join(a.out, "e3_pointcloud_baseline.json")
    with open(path, "w", encoding="utf-8") as f: json.dump(result, f, ensure_ascii=False, indent=1)
    print(f"[e3] 结果: {path}")
    conn.close()

if __name__ == "__main__":
    main()