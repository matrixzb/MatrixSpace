#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
serve.py — 二三维联动脚手架本地静态服务（ES Module 需 HTTP 服务，file:// 无法加载模块）。

用法：
  python3 serve.py            # 默认 127.0.0.1:8090
  python3 serve.py 9000       # 指定端口

绑定地址经环境变量 BIND_HOST 配置（默认 127.0.0.1，仅回环）。
局域网接入（供同网段测试客户端访问）须显式设置，例如：
  BIND_HOST=192.168.10.12 python3 serve.py  # 绑定宿主局域网 IP（推荐，保守；2026-12-21 网段迁移，原 192.168.1.69）
  BIND_HOST=0.0.0.0      python3 serve.py   # 绑定全部接口（更谨慎评估）

浏览器访问 http://127.0.0.1:8090/ 。默认仅绑定本机回环，勿暴露公网；
绑定局域网/全部接口意味着把 PoC 脚手架暴露到对应网络，仅限受控 PoC 环境使用
（本脚手架仅承载合成 PoC 数据，不含敏感信息）。
"""

import http.server
import sys
import os

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8090
BIND_HOST = os.environ.get("BIND_HOST", "127.0.0.1")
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
    # 2026-12-20（A-2 Mac mini 接入）：绑定地址改由 BIND_HOST 环境变量控制，
    # 默认 127.0.0.1 保持回环保守；显式设置方可暴露局域网。
    with http.server.ThreadingHTTPServer((BIND_HOST, PORT), Handler) as httpd:
        print(f"[serve] 二三维联动脚手架 → http://{BIND_HOST}:{PORT}/  （BIND_HOST={BIND_HOST}，Ctrl+C 停止）")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n[serve] 已停止")