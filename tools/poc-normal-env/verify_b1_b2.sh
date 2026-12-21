#!/bin/bash
# verify_b1_b2.sh — B-1（3dtiles CLI）/ B-2（pg2b3dm 端到端）一键核验清单
# 用法：bash verify_b1_b2.sh [--tileset <tileset.json>] [--tiles-dir <点云→3D Tiles 产出目录>]
# 输出 PASS/FAIL 摘要；FAIL 项如实记录回传，勿重试硬跑。
set -u
TILESET="" TILES_DIR="" SAMPLE_B3DM="" BIN="${_3DTILE_BIN:-}" PGDATABASE="${PGDATABASE:-matrixspace_poc}"
PG2B3DM_BIN="${PG2B3DM_BIN:-}"
while [ $# -gt 0 ]; do
  case "$1" in
    --tileset) TILESET="$2"; shift 2 ;;
    --tiles-dir) TILES_DIR="$2"; shift 2 ;;
    --sample-b3dm) SAMPLE_B3DM="$2"; shift 2 ;;
    *) echo "未知参数: $1"; exit 2 ;;
  esac
done
# _3dtile 运行期依赖 deps-stage 共享库与 OSG 插件目录
DEPS_LIB="${_3DTILES_DEPS:-/home/wingzb/poc-tools/deps-stage/usr/lib/x86_64-linux-gnu}"
[ -d "$DEPS_LIB" ] && export LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}$DEPS_LIB:$DEPS_LIB/osgPlugins-3.6.5"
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
  # 实测口径：本改造件为转换器（-i/-o/-f），无 analyze 子命令；以 --help + 真实转换冒烟核验
  if "$BIN" --help 2>&1 | grep -q "a very fast 3dtile tool"; then ok "_3dtile --help 冒烟通过"
  else bad "_3dtile --help 输出异常"; fi
  if [ -n "$SAMPLE_B3DM" ] && [ -f "$SAMPLE_B3DM" ]; then
    OUT_GLB="/tmp/verify_b1_b2_$$.glb"
    if "$BIN" -f b3dm -i "$SAMPLE_B3DM" -o "$OUT_GLB" >/dev/null 2>&1 \
       && [ -s "$OUT_GLB" ] \
       && [ "$(head -c4 "$OUT_GLB")" = "glTF" ]; then
      ok "_3dtile b3dm→glb 转换冒烟通过（magic=glTF·$(stat -c%s "$OUT_GLB") B）"
    else bad "_3dtile 转换冒烟失败（$SAMPLE_B3DM）——如实记录"; fi
    rm -f "$OUT_GLB"
  else
    echo "  [INFO] 未给 --sample-b3dm，跳过转换冒烟"
  fi
else
  bad "_3dtile 未找到（设 _3DTILE_BIN 环境变量或先完成 B-1 构建）"
fi

echo "===== B-2 pg2b3dm / plpython3u 核验 ====="
if command -v psql >/dev/null 2>&1; then
  LAN=$(psql -d "$PGDATABASE" -tAc "SELECT count(*) FROM pg_language WHERE lanname='plpython3u'" 2>/dev/null || echo 0)
  if [ "${LAN:-0}" -ge 1 ] 2>/dev/null; then ok "plpython3u 已在 pg_language（$PGDATABASE·S-7 语言层）"
  else bad "plpython3u 未在 pg_language——检查 PostgreSQL 语言包（S-7 口径）"; fi
else
  bad "psql 不在位——无法核验 plpython3u"
fi
# 实测口径：pg2b3dm v2.28.0 官方为 .NET CLI / 预编译二进制（非 plpython3u 库内路径），
# 输入为 PostGIS 3D 几何表（Polygon/TIN with Z），不直接读 pgpointcloud pcpoint 表。
if [ -z "$PG2B3DM_BIN" ]; then
  for c in "$(command -v pg2b3dm 2>/dev/null)" /home/wingzb/poc-tools/pg2b3dm/pg2b3dm; do
    [ -n "$c" ] && [ -x "$c" ] && PG2B3DM_BIN="$c" && break
  done
fi
if [ -n "$PG2B3DM_BIN" ] && [ -x "$PG2B3DM_BIN" ]; then
  PG2V="$($PG2B3DM_BIN --version 2>&1 | grep -m1 'Tool:' || echo 'version?')"
  ok "pg2b3dm CLI 在位: $PG2B3DM_BIN（$PG2V）"
elif command -v docker >/dev/null 2>&1 && docker images 2>/dev/null | grep -qi "pg2b3dm"; then ok "pg2b3dm Docker 镜像在位"
else echo "  [INFO] pg2b3dm 命令与 Docker 镜像均未探测到——设 PG2B3DM_BIN 指向预编译二进制"; fi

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