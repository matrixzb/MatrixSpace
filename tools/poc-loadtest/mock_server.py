#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
mock_server.py — PoC 压测自测用模拟服务（零依赖，仅标准库）。

用途：在没有真实 GeoServer/3D Tiles 服务时，为 loadtest.py 提供一个**本地可控**的
被测端点，用于验证压测框架本身（延迟分位/QPS/错误率采集是否正确）。
**不是**真实服务，压测结论不可据此外推到生产。

模拟端点：
  GET  /health                 → 200 {"status":"ok"}
  GET  /tiles/<z>/<x>/<y>.pbf → 定长字节（模拟矢量瓦片）
  POST /api/query              → JSON（模拟空间查询）
  GET  /slow                   → 人为高延迟（模拟慢查询/拥塞）

可配置：端口、基准延迟（毫秒）、延迟抖动、瓦片字节数。延迟为均值±抖动的正态采样。

用法：
  python3 mock_server.py                     # 127.0.0.1:8090，延迟 20ms±8ms
  python3 mock_server.py --port 9000 --latency-ms 50 --jitter-ms 20
"""

from __future__ import annotations

import argparse
import json
import random
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class MockHandler(BaseHTTPRequestHandler):
    # 由 main 注入到类
    latency_ms = 20.0
    jitter_ms = 8.0
    tile_bytes = 4096

    def _simulate_latency(self):
        base = self.latency_ms
        jitter = self.jitter_ms
        delay = max(0.0, random.gauss(base, jitter)) if jitter > 0 else base
        time.sleep(delay / 1000.0)

    def _send(self, code, body: bytes, ctype="application/octet-stream"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self._simulate_latency()
        path = self.path.split("?")[0]
        if path == "/health":
            self._send(200, json.dumps({"status": "ok"}).encode(), "application/json")
        elif path.startswith("/tiles/") and path.endswith(".pbf"):
            self._send(200, bytes(self.tile_bytes))
        elif path == "/slow":
            time.sleep(0.5)  # 额外 500ms 慢响应
            self._send(200, json.dumps({"status": "slow-ok"}).encode(), "application/json")
        elif path == "/boom":
            self._send(500, b'{"error":"internal"}', "application/json")
        else:
            self._send(404, b'{"error":"not found"}', "application/json")

    def do_POST(self):
        self._simulate_latency()
        length = int(self.headers.get("Content-Length", 0))
        if length:
            self.rfile.read(length)
        path = self.path.split("?")[0]
        if path == "/api/query":
            body = json.dumps({
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [116.4, 39.9]},
                        "properties": {"id": f"MOCK{i}", "layer": "pipeline"},
                    }
                    for i in range(3)
                ],
            }).encode()
            self._send(200, body, "application/json")
        else:
            self._send(404, b'{"error":"not found"}', "application/json")

    def log_message(self, fmt, *args):
        pass  # 压测时关闭访问日志降噪


def main():
    ap = argparse.ArgumentParser(description="PoC 压测自测模拟服务（非真实服务）")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--latency-ms", type=float, default=20.0, help="基准延迟（毫秒）")
    ap.add_argument("--jitter-ms", type=float, default=8.0, help="延迟抖动（毫秒，正态标准差）")
    ap.add_argument("--tile-bytes", type=int, default=4096, help="模拟瓦片字节数")
    args = ap.parse_args()

    MockHandler.latency_ms = args.latency_ms
    MockHandler.jitter_ms = args.jitter_ms
    MockHandler.tile_bytes = args.tile_bytes

    httpd = ThreadingHTTPServer((args.host, args.port), MockHandler)
    print(f"[mock_server] 模拟服务 → http://{args.host}:{args.port}  "
          f"（延迟 {args.latency_ms}ms±{args.jitter_ms}ms，瓦片 {args.tile_bytes}B）  Ctrl+C 停止")
    print("[mock_server] 端点：/health  /tiles/<z>/<x>/<y>.pbf  /api/query(POST)  /slow  /boom")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[mock_server] 已停止")


if __name__ == "__main__":
    main()