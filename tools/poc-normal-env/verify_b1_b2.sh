#!/bin/bash
# verify_b1_b2.sh — B-1（3dtiles CLI）/ B-2（pg2b3dm 端到端）一键核验清单
# 用法：bash verify_b1_b2.sh [--tileset <tileset.json>] [--tiles-dir <点云→3D Tiles 产出目录>]
# 输出 PASS/FAIL 摘要；FAIL 项如实记录回传，勿重试硬跑。
set -u
TILESET="" TILES_DIR="" BIN="${_3DTILE_BIN:-}" PGDATABASE="${PGDATABASE:-matrixspace_poc}"
while [ $# -gt 0 ]; do
  case "$1" in
    --tileset) TILESET="$2"; shift 2 ;;
    --tiles-dir) TILES_DIR="$2"; shift 2 ;;
    *) echo "未知参数: $1"; exit 2 ;;
  esac
done
PASS=0; FAIL=0
ok()  { echo "  [PASS] $*"; PASS=$((PASS+1)); }
bad() { echo "  [FAIL] $*"; FAIL=$((FAIL+1)); }

echo "===== B-1 工具链与 CLI 核验 ====="
for t in rustc cargo cmake gcc; do
  if command -v "$t" >/dev/null 2>&1; then ok "$t 在位（$($t --version 2>&1 | head -1)）"; else bad "$t 缺失"; fi
done
if [ -z "$BIN" ]; then
  for c in ./target/release/_3dtile /home/wingzb/poc-tools/build/3dtiles-src/target/release/_3dtile; do
    [ -x "$c" ] && BIN="$c" && break
  done
fi
if [ -n "$BIN" ] && [ -x "$BIN" ]; then
  ok "_3dtile 可执行: $BIN"
  if [ -n "$TILESET" ]; then
    if "$BIN" analyze "$TILESET" >/dev/null 2>&1; then ok "_3dtile analyze 冒烟通过（$TILESET）"
    else bad "_3dtile analyze 失败（$TILESET）——如实记录"; fi
  else
    echo "  [INFO] 未给 --tileset，跳过 analyze 冒烟"
  fi
else
  bad "_3dtile 未找到（设 _3DTILE_BIN 环境变量或先完成 B-1 构建）"
fi

echo "===== B-2 pg2b3dm / plpython3u 核验 ====="
if command -v psql >/dev/null 2>&1; then
  LAN=$(psql -d "$PGDATABASE" -tAc "SELECT count(*) FROM pg_language WHERE lanname='plpython3u'" 2>/dev/null)
  if [ "${LAN:-0}" -ge 1 ] 2>/dev/null; then ok "plpython3u 已在 pg_language（$PGDATABASE）"
  else bad "plpython3u 未在 pg_language——检查 PostgreSQL 语言包（S-7 口径）"; fi
else
  bad "psql 不在位——无法核验 plpython3u"
fi
if command -v pg2b3dm >/dev/null 2>&1; then ok "pg2b3dm 命令在位"
elif command -v docker >/dev/null 2>&1 && docker images 2>/dev/null | grep -qi "pg2b3dm"; then ok "pg2b3dm Docker 镜像在位"
else echo "  [INFO] pg2b3dm 命令与 Docker 镜像均未探测到——若已按官方仓库安装于非常规路径，请手动确认"; fi

if [ -n "$TILES_DIR" ]; then
  echo "===== 点云→3D Tiles 产出核验（$TILES_DIR） ====="
  if [ -f "$TILES_DIR/tileset.json" ]; then
    if python3 -c "import json,sys; json.load(open(sys.argv[1]))" "$TILES_DIR/tileset.json" 2>/dev/null; then ok "tileset.json 可解析"
    else bad "tileset.json 解析失败"; fi
    N=$(find "$TILES_DIR" -name "*.b3dm" | wc -l)
    if [ "$N" -gt 0 ]; then ok "b3dm 对象数 = $N"
    else bad "b3dm 对象数 = 0"; fi
  else bad "$TILES_DIR/tileset.json 不存在——转换未产出"; fi
fi

echo "===== 摘要: PASS=$PASS FAIL=$FAIL ====="
[ "$FAIL" -eq 0 ] && echo "VERIFY-B1B2-ALL-PASS" || echo "VERIFY-B1B2-HAS-FAIL（如实回传 FAIL 项）"