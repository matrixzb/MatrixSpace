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
import socketserver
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
        return super().guess_type(path)

    def log_message(self, fmt, *args):
        sys.stderr.write("[serve] " + (fmt % args) + "\n")


if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.TCPServer(("127.0.0.1", PORT), Handler) as httpd:
        print(f"[serve] 二三维联动脚手架 → http://127.0.0.1:{PORT}/  （Ctrl+C 停止）")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[serve] 已停止")