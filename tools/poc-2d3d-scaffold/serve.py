#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
serve.py — 二三维联动脚手架本地静态服务（ES Module 需 HTTP 服务，file:// 无法加载模块）。

用法：
  python3 serve.py            # 默认 127.0.0.1:8090
  python3 serve.py 9000       # 指定端口

浏览器访问 http://127.0.0.1:8090/ 。仅绑定本机回环，勿暴露公网。
"""

import http.server
import sys
import os

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8090
DIR = os.path.dirname(os.path.abspath(__file__))


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=DIR, **kwargs)

    def translate_path(self, path):
        # PoC 附加路由：/poc-loadtest/<file> → ../poc-loadtest/<file>
        # （压测客户端指标脚本 metrics_collector.js 位于脚手架目录之外）
        prefix = "/poc-loadtest/"
        if path.startswith(prefix):
            base = os.path.normpath(os.path.join(DIR, "..", "poc-loadtest"))
            rel = os.path.normpath(path[len(prefix):])
            dest = os.path.join(base, rel)
            if dest.startswith(base + os.sep) or dest == base:
                return dest
        # PoC 附加路由（2026-12-20 E-1）：/e1-tiles/<file> → ../../../poc-env/e1-tilesets/<file>
        # （3D Tiles 产物位于仓库外 poc-env/，经同源路由免 CORS；含路径穿越防护）
        prefix = "/e1-tiles/"
        if path.startswith(prefix):
            base = os.path.normpath(os.path.join(DIR, "..", "..", "..",
                                               "poc-env", "e1-tilesets"))
            rel = os.path.normpath(path[len(prefix):])
            dest = os.path.join(base, rel)
            if dest.startswith(base + os.sep) or dest == base:
                return dest
        return super().translate_path(path)

    def end_headers(self):
        # 禁用缓存，便于 PoC 迭代
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def guess_type(self, path):
        if path.endswith((".js", ".mjs")):
            return "text/javascript"
        if path.endswith(".geojson"):
            return "application/geo+json"
        if path.endswith(".b3dm"):
            return "application/octet-stream"
        return super().guess_type(path)

    def log_message(self, fmt, *args):
        sys.stderr.write("[serve] " + (fmt % args) + "\n")


if __name__ == "__main__":
    # 2026-12-20 M1：单线程 TCPServer 会将并发压测请求（50~1000 并发）串行化，
    # 改用 ThreadingHTTPServer（每请求一线程，daemon 线程随进程退出回收）。
    with http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler) as httpd:
        print(f"[serve] 二三维联动脚手架 → http://127.0.0.1:{PORT}/  （Ctrl+C 停止）")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[serve] 已停止")