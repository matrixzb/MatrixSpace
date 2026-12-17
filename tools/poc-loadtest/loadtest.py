#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
loadtest.py — MatrixSpace PoC 压测脚本框架（零依赖，仅标准库）

定位
----
为 WBS 2.1.2 / 2.1.3 PoC 提供**服务端 HTTP 压测**能力（对应 docs/36 §八-3）：
- 并发阶梯模拟（如 50 / 200 / 500 / 1000，对齐Ⅲ级画像并发档）；
- 指标采集：吞吐 QPS、延迟分位（p50/p90/p95/p99）、成功率、错误分解、首字节/总耗时；
- 结果落盘 JSON + CSV，便于汇总成压测报告。

> 浏览器**客户端**指标（帧率/首屏/内存）请用配套 metrics_collector.js（注入被测页面采集）。
> 高并发（>500）生产级压测建议改用 k6 / Locust（docs/37 S-13）；本框架用于结构化验证与
> 基线采集，线程模型在超高并发下非最优，已如实标注。

安全护栏（重要）
----------------
默认**仅允许对 localhost/回环地址**压测，防止误压生产/政务真实系统；
对非回环目标须显式 `--allow-remote` 并自行确认已获得授权（治理：压测须真实授权，AI 不代为发起）。

用法
----
  # 用示例配置对本地 mock_server 压测
  python3 mock_server.py --port 8090 &
  python3 loadtest.py --config config.example.json --out results

  # 覆盖并发档与时长
  python3 loadtest.py --config config.example.json --levels 50,200 --duration 5

  # 仅列目标（干跑）
  python3 loadtest.py --config config.example.json --list

配置文件格式见 config.example.json。
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import ipaddress
import json
import math
import os
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

TOOL_VERSION = "1.0.0"
_LOOPBACK_NETS = [ipaddress.ip_network("127.0.0.0/8"), ipaddress.ip_network("::1/128")]

# 压测应度量**直连**延迟，绕过环境代理（HTTP_PROXY 等），避免代理跳数污染指标。
_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def log(msg):
    print(f"[loadtest] {msg}", flush=True)


# ---------------------------------------------------------------------------
# 安全护栏：仅回环地址（除非 --allow-remote）
# ---------------------------------------------------------------------------
def host_is_loopback(url: str) -> bool:
    try:
        host = urllib.parse.urlsplit(url).hostname
        if not host:
            return False
        # 直接 IP
        try:
            ip = ipaddress.ip_address(host)
            return any(ip in net for net in _LOOPBACK_NETS)
        except ValueError:
            pass
        # 域名 → 解析后判回环
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if not any(ip in net for net in _LOOPBACK_NETS):
                return False
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# 目标与配置
# ---------------------------------------------------------------------------
class Target:
    def __init__(self, spec: dict):
        self.name = spec.get("name", "target")
        self.url = spec["url"]
        self.method = spec.get("method", "GET").upper()
        self.headers = dict(spec.get("headers", {}))
        body = spec.get("body")
        self.body = body.encode("utf-8") if isinstance(body, str) else body

    def __repr__(self):
        return f"<Target {self.name} {self.method} {self.url}>"


def load_config(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# 压测执行
# ---------------------------------------------------------------------------
def _percentile(sorted_vals, p):
    if not sorted_vals:
        return None
    k = (len(sorted_vals) - 1) * p / 100.0
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_vals[int(k)]
    return sorted_vals[f] * (c - k) + sorted_vals[c] * (k - f)


def _worker(target: Target, deadline: float, timeout: float, records: list):
    """单工作线程：循环发请求直到 deadline，记录 (latency, status, error)。"""
    while time.perf_counter() < deadline:
        t0 = time.perf_counter()
        status = None
        err = None
        try:
            req = urllib.request.Request(target.url, data=target.body,
                                         method=target.method, headers=target.headers)
            with _NO_PROXY_OPENER.open(req, timeout=timeout) as resp:
                resp.read()
                # 状态码：优先 .status，回退 .getcode()
                status = getattr(resp, "status", None)
                if status is None:
                    status = resp.getcode()
        except urllib.error.HTTPError as e:
            status = e.code  # 4xx/5xx 仍视为"有响应"
        except Exception as e:  # 连接拒绝/超时/DNS 等
            err = type(e).__name__
        records.append((time.perf_counter() - t0, status, err))


def run_level(target: Target, concurrency: int, duration: float, timeout: float):
    """对单个目标以指定并发跑 duration 秒，返回汇总 dict。"""
    records_per_worker = [[] for _ in range(concurrency)]
    wall_start = time.perf_counter()
    deadline = wall_start + duration
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as pool:
        futs = [pool.submit(_worker, target, deadline, timeout, records_per_worker[i])
                for i in range(concurrency)]
        for fu in concurrent.futures.as_completed(futs):
            fu.result()
    wall = time.perf_counter() - wall_start

    records = [r for rec in records_per_worker for r in rec]
    latencies = sorted(r[0] for r in records if r[2] is None)
    statuses = [r[1] for r in records if r[1] is not None]
    total = len(records)
    success = sum(1 for s in statuses if 200 <= s < 400)
    err_http = sum(1 for s in statuses if s >= 400)
    err_conn = sum(1 for r in records if r[2] is not None)

    return {
        "target": target.name,
        "url": target.url,
        "concurrency": concurrency,
        "duration_sec": round(wall, 2),
        "total_requests": total,
        "success": success,
        "success_rate": round(success / total, 4) if total else 0.0,
        "errors_http": err_http,
        "errors_conn": err_conn,
        "qps": round(total / wall, 1) if wall else 0.0,
        "success_qps": round(success / wall, 1) if wall else 0.0,
        "latency_ms": {
            "min": round(latencies[0] * 1000, 1) if latencies else None,
            "avg": round(sum(latencies) / len(latencies) * 1000, 1) if latencies else None,
            "p50": round(_percentile(latencies, 50) * 1000, 1) if latencies else None,
            "p90": round(_percentile(latencies, 90) * 1000, 1) if latencies else None,
            "p95": round(_percentile(latencies, 95) * 1000, 1) if latencies else None,
            "p99": round(_percentile(latencies, 99) * 1000, 1) if latencies else None,
            "max": round(latencies[-1] * 1000, 1) if latencies else None,
        },
    }


def print_summary(results):
    log("=" * 78)
    hdr = f"{'target':<22}{'conc':>6}{'total':>8}{'qps':>9}{'succ%':>8}{'p50':>9}{'p95':>9}{'p99':>9}{'err':>6}"
    log(hdr)
    log("-" * 78)
    for r in results:
        lat = r["latency_ms"]
        err = r["errors_http"] + r["errors_conn"]
        log(f"{r['target'][:21]:<22}{r['concurrency']:>6}{r['total_requests']:>8}"
            f"{r['qps']:>9}{r['success_rate']*100:>7.1f}%"
            f"{(str(lat['p50'])+'ms') if lat['p50'] is not None else '-':>9}"
            f"{(str(lat['p95'])+'ms') if lat['p95'] is not None else '-':>9}"
            f"{(str(lat['p99'])+'ms') if lat['p99'] is not None else '-':>9}"
            f"{err:>6}")
    log("=" * 78)


def save_results(results, out_dir, config_meta):
    os.makedirs(out_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = os.path.join(out_dir, f"loadtest_{ts}.json")
    csv_path = os.path.join(out_dir, f"loadtest_{ts}.csv")
    payload = {"tool": "MatrixSpace tools/poc-loadtest/loadtest.py",
               "version": TOOL_VERSION,
               "generated_at_utc": datetime.now(timezone.utc).isoformat(),
               "config": config_meta, "results": results}
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    cols = ["target", "concurrency", "duration_sec", "total_requests", "success",
            "success_rate", "errors_http", "errors_conn", "qps", "success_qps"]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols + ["lat_min", "lat_avg", "lat_p50", "lat_p90", "lat_p95", "lat_p99", "lat_max"])
        for r in results:
            lat = r["latency_ms"]
            w.writerow([r[c] for c in cols] +
                       [lat["min"], lat["avg"], lat["p50"], lat["p90"], lat["p95"], lat["p99"], lat["max"]])
    log(f"结果已落盘：\n  JSON {json_path}\n  CSV  {csv_path}")


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description="MatrixSpace PoC 压测脚本框架（零依赖，默认仅压 localhost）")
    ap.add_argument("--config", required=True, help="配置文件路径（JSON，见 config.example.json）")
    ap.add_argument("--out", default="results", help="结果输出目录（默认 ./results）")
    ap.add_argument("--levels", help="覆盖并发阶梯，逗号分隔（如 50,200,500）")
    ap.add_argument("--duration", type=float, help="覆盖每档时长（秒）")
    ap.add_argument("--target", help="仅压指定 name 的目标")
    ap.add_argument("--allow-remote", action="store_true",
                    help="允许对非回环地址压测（须已获授权；默认拒绝以防误压生产）")
    ap.add_argument("--list", action="store_true", help="仅解析并列出目标（干跑）")
    args = ap.parse_args(argv)

    cfg = load_config(args.config)
    targets = [Target(t) for t in cfg.get("targets", [])]
    if args.target:
        targets = [t for t in targets if t.name == args.target]
    if not targets:
        ap.error("配置中无目标（targets）")

    levels = ([int(x) for x in args.levels.split(",")] if args.levels
              else cfg.get("concurrency_levels", [50, 200, 500, 1000]))
    duration = args.duration if args.duration is not None else cfg.get("duration_sec", 10)
    timeout = cfg.get("timeout_sec", 30)

    log(f"目标 {len(targets)} 个 ｜ 并发阶梯 {levels} ｜ 每档 {duration}s ｜ 超时 {timeout}s")
    for t in targets:
        log(f"  {t}")

    if args.list:
        log("dry-run：仅列目标，不压测。")
        return 0

    # 安全护栏
    if not args.allow_remote:
        for t in targets:
            if not host_is_loopback(t.url):
                log(f"拒绝：目标 {t.url} 非回环地址。默认仅允许压测 localhost；"
                    f"如确需对远程目标压测且已获授权，请加 --allow-remote。")
                return 2

    results = []
    for t in targets:
        for conc in levels:
            log(f"压测 {t.name} @ 并发 {conc} …")
            r = run_level(t, conc, duration, timeout)
            results.append(r)
    print_summary(results)
    save_results(results, args.out, {"config_file": args.config, "levels": levels, "duration": duration})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())