#!/usr/bin/env python3
"""build_dashboard.py — 把 wbs.json 数据与 app.js 逻辑注入模板，生成可离线双击打开的 index.html。

用法: python3 build_dashboard.py [--out index.html]
在修改 wbs.json 或 app.js 后运行。
"""
import argparse
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--template", default=os.path.join(BASE, "index.template.html"))
    ap.add_argument("--data", default=os.path.join(BASE, "wbs.json"))
    ap.add_argument("--app", default=os.path.join(BASE, "app.js"))
    ap.add_argument("--out", default=os.path.join(BASE, "index.html"))
    args = ap.parse_args()

    with open(args.template, encoding="utf-8") as f:
        tpl = f.read()
    with open(args.data, encoding="utf-8") as f:
        data_txt = f.read().strip()
    with open(args.app, encoding="utf-8") as f:
        app_txt = f.read()

    # 校验 JSON 合法性
    json.loads(data_txt)

    # 仅对注入内容做 </script> 转义, 防止数据/脚本提前闭合标签(不动模板自身的闭合标签)
    inject = ("var WBS_DATA = " + data_txt + ";\n" + app_txt).replace("</script>", "<\\/script>")
    if "/*__APP_JS__*/" not in tpl:
        raise SystemExit("[x] 模板中找不到 /*__APP_JS__*/ 占位符")
    out = tpl.replace("/*__APP_JS__*/", inject)

    with open(args.out, "w", encoding="utf-8") as f:
        f.write(out)

    n_tasks = len(json.loads(data_txt).get("tasks", []))
    print(f"[+] 已生成 {args.out}")
    print(f"    注入任务 {n_tasks} 项 · 大小 {os.path.getsize(args.out)/1024:.1f} KB · 可离线双击打开")


if __name__ == "__main__":
    main()
