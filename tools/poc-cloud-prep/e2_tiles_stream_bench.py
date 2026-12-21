#!/usr/bin/env python3
"""e2_tiles_stream_bench.py — E-2 100GB 级 3D Tiles 对象存储内网流式基准（云 ECS↔OSS 同地域）

测什么：① 上传吞吐（MB/s·并发）② 并发流式下载吞吐（MB/s·模拟 tileset 流式拉取）③ 对象延迟 p50/p95。
口径声明：
  - 缺省载荷为 **SYNTHETIC 合成字节**（固定 seed·仅验证传输链路/带宽/并发），报告标 synthetic:true；
    叠加真实语义：--tiles-dir 指向真实 b3dm/tileset 目录 → 上传真实文件、下载按真实对象流式读；
  - 100GB 级 = 带宽/容量验证档，**不替代 tileset 语义校验**（合规校验仍由 3d-tiles-tools analyze 承担）；
  - 只输出实测值；内网 endpoint（-internal）= ECS↔OSS 流量免费口径。
依赖：boto3（惰性导入，缺失提示 pip install boto3）。
用法：python3 e2_tiles_stream_bench.py --gb 100 [--object-mb 64] [--concurrency 8] [--tiles-dir <dir>] [--out results-cloud-e2-<ts>]
"""
from __future__ import annotations
import argparse, json, os, random, sys, time
from concurrent.futures import ThreadPoolExecutor

def die(msg): print(f"[e2] {msg}", file=sys.stderr); sys.exit(1)

def human(n): return f"{n / 1024 / 1024:.1f}MB" if n < 1024 ** 3 else f"{n / 1024 ** 3:.2f}GB"

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--gb", type=float, default=100.0, help="目标总量 GB（默认 100·100GB 级档）")
    ap.add_argument("--object-mb", type=int, default=64, help="单对象 MB（默认 64）")
    ap.add_argument("--concurrency", type=int, default=8, help="并发线程数（默认 8）")
    ap.add_argument("--tiles-dir", default=None, help="真实 tileset 目录（可选·叠加真实 b3dm 语义；缺省合成载荷）")
    ap.add_argument("--endpoint", default=os.environ.get("OSS_ENDPOINT"))
    ap.add_argument("--bucket", default=os.environ.get("OSS_BUCKET", "matrixspace-poc"))
    ap.add_argument("--region", default=os.environ.get("OSS_REGION", "cn-hangzhou"))
    ap.add_argument("--access-key", default=os.environ.get("OSS_ACCESS_KEY_ID"))
    ap.add_argument("--secret-key", default=os.environ.get("OSS_SECRET_ACCESS_KEY"))
    ap.add_argument("--allow-remote", action="store_true",
                    help="云资源已授权口径·显式放行非回环 endpoint（缺省拦截·与 storage_bench.py 护栏语义一致）")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="results-cloud-e2", help="结果输出目录")
    a = ap.parse_args()
    if not a.endpoint: die("缺 --endpoint（或 OSS_ENDPOINT 环境变量·内网 -internal endpoint）")
    if not a.access_key or not a.secret_key: die("缺访问键（--access-key/--secret-key 或 OSS_ACCESS_KEY_ID/OSS_SECRET_ACCESS_KEY）")
    try:
        import boto3
        from botocore.exceptions import ClientError
    except ImportError:
        die("缺 boto3：pip install boto3")
    import urllib.parse
    host = urllib.parse.urlsplit(a.endpoint).hostname or ""
    loopback = host in ("127.0.0.1", "localhost") or host.startswith("127.")
    if not loopback and not a.allow_remote:
        die("endpoint 非回环且未授权：云资源请确认授权口径后放行")

    client = boto3.client("s3", endpoint_url=a.endpoint, region_name=a.region,
                          aws_access_key_id=a.access_key, aws_secret_access_key=a.secret_key)
    try:
        client.head_bucket(Bucket=a.bucket)
    except Exception:
        try: client.create_bucket(Bucket=a.bucket)
        except Exception as e: print(f"[e2] ⚠️ bucket 检查/创建: {e}（继续）")

    # ---- 载荷清单 ----
    objs = []  # (key, local_path_or_None, size_bytes)
    if a.tiles_dir:
        for root, _dirs, files in os.walk(a.tiles_dir):
            for fn in sorted(files):
                p = os.path.join(root, fn)
                objs.append((os.path.relpath(p, a.tiles_dir), p, os.path.getsize(p)))
        synthetic = False
        print(f"[e2] 真实 tileset 目录: {len(objs)} 文件·共 {human(sum(o[2] for o in objs))}")
    else:
        n_obj = max(1, int(a.gb * 1024 / a.object_mb))
        payload_size = a.object_mb * 1024 * 1024
        # 预生成一个缓冲复用（合成载荷·CPU 友好）：首对象真随机，其余复用同缓冲
        base = os.urandom(min(payload_size, 4 * 1024 * 1024))
        for i in range(n_obj):
            key = f"e2-bench/{a.seed:04d}/tile-{i:05d}.b3dm"
            objs.append((key, None, payload_size))
        synthetic = True
        print(f"[e2] 合成载荷: {n_obj} 对象 × {a.object_mb}MB = {a.gb:.1f}GB（SYNTHETIC·缓冲复用 {human(len(base))}）")

    # ---- 上传 ----
    t0 = time.time()
    up_lat = []
    def put(item):
        key, local, size = item
        t = time.time()
        try:
            if local:
                with open(local, "rb") as f: client.upload_fileobj(f, a.bucket, key)
            else:
                client.put_object(Bucket=a.bucket, Key=key, Body=(base * (size // len(base) + 1))[:size])
            up_lat.append((time.time() - t) * 1000)
        except ClientError as e:
            print(f"[e2] ⚠️ put {key}: {e}")
    with ThreadPoolExecutor(max_workers=a.concurrency) as ex:
        list(ex.map(put, objs))
    up_sec = time.time() - t0
    up_bytes = sum(o[2] for o in objs)
    up_mbs = up_bytes / up_sec / 1024 / 1024
    up_lat.sort()
    print(f"[e2] 上传 {human(up_bytes)} 耗时 {up_sec:.1f}s → {up_mbs:.1f}MB/s（并发 {a.concurrency}）")

    # ---- 并发流式下载 ----
    t0 = time.time()
    dl_bytes = [0]
    dl_lat = []
    def get(item):
        key, _local, size = item
        t = time.time()
        try:
            body = client.get_object(Bucket=a.bucket, Key=key)["Body"]
            n = 0
            while True:  # 流式分块读（模拟 tileset 流式拉取）
                b = body.read(256 * 1024)
                if not b: break
                n += len(b)
            dl_bytes[0] += n
            dl_lat.append((time.time() - t) * 1000)
        except ClientError as e:
            print(f"[e2] ⚠️ get {key}: {e}")
    with ThreadPoolExecutor(max_workers=a.concurrency) as ex:
        list(ex.map(get, objs))
    dl_sec = time.time() - t0
    dl_mbs = dl_bytes[0] / dl_sec / 1024 / 1024
    dl_lat.sort()
    p50 = dl_lat[len(dl_lat) // 2] if dl_lat else None
    p95 = dl_lat[min(len(dl_lat) - 1, int(len(dl_lat) * 0.95))] if dl_lat else None
    print(f"[e2] 流式下载 {human(dl_bytes[0])} 耗时 {dl_sec:.1f}s → {dl_mbs:.1f}MB/s·对象延迟 p50={p50:.1f}ms p95={p95:.1f}ms")

    # 对象保留供复核；清理由负责人决定（缺省不删）

    os.makedirs(a.out, exist_ok=True)
    result = {
        "benchmark": "e2-tiles-stream-bench", "synthetic": synthetic,
        "endpoint": a.endpoint, "bucket": a.bucket, "region": a.region,
        "objects": len(objs), "total_bytes": up_bytes,
        "upload_sec": round(up_sec, 2), "upload_mbps": round(up_mbs, 2),
        "download_sec": round(dl_sec, 2), "download_mbps": round(dl_mbs, 2),
        "object_lat_p50_ms": round(p50, 2) if p50 else None,
        "object_lat_p95_ms": round(p95, 2) if p95 else None,
        "concurrency": a.concurrency, "tiles_dir": a.tiles_dir,
        "note": ("SYNTHETIC 合成载荷·仅传输链路/带宽验证" if synthetic else "真实 tileset 目录载荷"),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    path = os.path.join(a.out, "e2_tiles_stream_bench.json")
    with open(path, "w", encoding="utf-8") as f: json.dump(result, f, ensure_ascii=False, indent=1)
    print(f"[e2] 结果: {path}（对象保留供复核·清理由负责人决定）")

if __name__ == "__main__":
    main()