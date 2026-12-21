#!/bin/bash
# prep_build_env.sh — B-1（3dtiles CLI）构建角色准备：前置检查 → 路径适配提示 → cargo build 交接 → 产物核验
# 用法：bash prep_build_env.sh [--src <改造件源码目录>] [--deps <deps-stage/usr 目录>] [--no-build]
# 目标环境：项目组常规环境 / 192.168.10.200 工作站（Ubuntu 26.04 实测口径·2026-12-21 网段迁移，docs/41 §十一-G/H）
# 口径：只做「准备 + 构建 + 产物核验」，不产生实测数据；FAIL 项如实回传，勿重试硬跑。
# 注意：AI 沙箱内核层 seccomp 拦 cargo .crate 解包（不可绕过）——本脚本在沙箱内跑必报
#       cargo 构建 FAIL（"failed to set mtime"），属预期行为；构建只能在常规环境人工执行。
set -u
SRC="${_3DTILES_SRC:-}"; DEPS="${_3DTILES_DEPS:-}"; DO_BUILD=1
while [ $# -gt 0 ]; do
  case "$1" in
    --src) SRC="$2"; shift 2 ;;
    --deps) DEPS="$2"; shift 2 ;;
    --no-build) DO_BUILD=0; shift ;;
    *) echo "未知参数: $1"; exit 2 ;;
  esac
done
PASS=0; FAIL=0
ok()  { echo "  [PASS] $*"; PASS=$((PASS+1)); }
bad() { echo "  [FAIL] $*"; FAIL=$((FAIL+1)); }

echo "===== 1. 工具链检查 ====="
for t in git rustc cargo cmake g++ make python3; do
  if command -v "$t" >/dev/null 2>&1; then ok "$t 在位（$($t --version 2>&1 | head -1)）"; else bad "$t 缺失"; fi
done
if command -v cmake >/dev/null 2>&1; then
  V=$(cmake --version 2>/dev/null | head -1 | awk '{print $3}')
  MAJ=${V%%.*}; MIN=$(echo "${V:-0}" | cut -d. -f2)
  if [ "${MAJ:-0}" -ge 3 ] && [ "${MIN:-0}" -ge 20 ] 2>/dev/null; then ok "cmake 版本 $V ≥ 3.20"
  else bad "cmake 版本 ${V:-?} < 3.20 或无法解析"; fi
fi
# rustup 兜底：cargo 缺失时尝试官方脚本安装（需网络；失败如实报，不硬跑）
if ! command -v cargo >/dev/null 2>&1; then
  echo "  [INFO] cargo 缺失 → 尝试 rustup stable 安装"
  if command -v rustup >/dev/null 2>&1; then
    rustup toolchain install stable >/dev/null 2>&1 && rustup default stable >/dev/null 2>&1 \
      && ok "rustup stable 工具链就绪" || bad "rustup toolchain 安装失败——如实记录"
  elif command -v curl >/dev/null 2>&1; then
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain stable >/dev/null 2>&1 \
      && { [ -f "$HOME/.cargo/env" ] && . "$HOME/.cargo/env"; command -v cargo >/dev/null 2>&1 && ok "rustup 已装（新开 shell 生效）" || bad "rustup 安装后 cargo 仍不可见"; } \
      || bad "rustup 引导下载失败——如实记录（检查网络/镜像）"
  else
    bad "cargo 缺失且无 rustup/curl——请先人工安装 Rust 工具链"
  fi
fi

echo "===== 2. 改造件与依赖到位检查 ====="
if [ -z "$SRC" ]; then
  for c in ./3dtiles-src "$HOME/poc-tools/build/3dtiles-src" /home/wingzb/poc-tools/build/3dtiles-src; do
    [ -d "$c" ] && SRC="$c" && break
  done
fi
if [ -n "${SRC:-}" ] && [ -f "$SRC/Cargo.toml" ] && [ -f "$SRC/build.rs" ]; then
  ok "改造件源码目录: $SRC"
else
  bad "改造件源码未找到（Cargo.toml + build.rs）——--src 指定，或按 poc-normal-env README §1.2 取得/重改造"
fi
if [ -z "${DEPS:-}" ]; then
  for c in "$HOME/poc-tools/deps-stage/usr" /home/wingzb/poc-tools/deps-stage/usr ./deps-stage/usr; do
    [ -d "$c" ] && DEPS="$c" && break
  done
fi
if [ -n "${DEPS:-}" ] && [ -d "$DEPS" ]; then
  ok "deps-stage 目录: $DEPS"
  for lib in lib/lib_3dtile.a lib/libufbx.a; do
    if [ -f "$DEPS/$lib" ]; then ok "静态库 $lib 在位（$(du -h "$DEPS/$lib" | cut -f1)）"
    else bad "静态库 $DEPS/$lib 缺失——按 docs/39 §六.4 清单重建（README §1.1）"; fi
  done
  [ -d "$DEPS/include" ] && ok "头文件目录 include/ 在位" || bad "include/ 缺失（GDAL 头文件须补平到顶层，README §1.1）"
else
  bad "deps-stage 未找到——--deps 指定，或按 rsync 传输提示从项目宿主拷贝"
fi
# build.rs 绝对路径硬编码检查（已知坑：deps-stage 路径硬编码为项目宿主绝对路径）
if [ -n "${SRC:-}" ] && [ -f "$SRC/build.rs" ]; then
  HARDCODE=$(grep -oE '/home/[A-Za-z0-9_./-]*deps-stage[A-Za-z0-9_./-]*' "$SRC/build.rs" 2>/dev/null | head -1)
  if [ -n "$HARDCODE" ]; then
    if [ -d "$HARDCODE" ]; then ok "build.rs 硬编码路径在位: $HARDCODE"
    else bad "build.rs 硬编码路径不存在: $HARDCODE——将 deps-stage 放至相同绝对路径，或编辑 build.rs 改路径（README §1.2-2）"; fi
  else
    echo "  [INFO] build.rs 未见 deps-stage 绝对路径（可能已适配或需人工确认 CMakeLists 显式传参）"
  fi
fi

echo "===== 3. 改造件获取提示（尚未到位时）====="
echo "  改造件在项目宿主（192.168.10.12）时，整目录 rsync 传输："
echo "    rsync -a wingzb@192.168.10.12:/home/wingzb/poc-tools/build/3dtiles-src/ <本机目录>/"
echo "    rsync -a wingzb@192.168.10.12:/home/wingzb/poc-tools/deps-stage/ <本机目录>/deps-stage/"
echo "  宿主存档丢失时：deps-stage 按 docs/39 §六.4 清单重下载重建；build.rs 改造口径=去除 vcpkg 依赖、"
echo "  直链 deps-stage 预构建库、移除 cmake/pkg-config build-deps（改造件头部注释载明）。"

echo "===== 4. 构建（cargo build --release）====="
if [ "$DO_BUILD" -eq 0 ]; then
  echo "  [INFO] --no-build 指定，跳过构建（仅做前置检查）"
elif [ ! -d "${SRC:-}" ]; then
  bad "源码目录缺失，无法构建"
else
  ( cd "$SRC" && cargo build --release ) && ok "cargo build --release 成功" \
    || bad "cargo build 失败——输出如实回传，勿重试硬跑（沙箱内必失败属预期，见头部注意）"
  BIN="$SRC/target/release/_3dtile"
  if [ -x "$BIN" ]; then
    ok "产物在位: $BIN"
    "$BIN" --version 2>&1 | head -1 || echo "  [INFO] _3dtile 无 --version 子命令（可执行性已确认）"
  else
    bad "target/release/_3dtile 未找到（Cargo 包名即 _3dtile，二进制同名）"
  fi
fi

echo "===== 摘要: PASS=$PASS FAIL=$FAIL ====="
if [ "$FAIL" -eq 0 ]; then
  echo "PREP-BUILD-ENV-ALL-PASS"
  echo "下一步：bash verify_b1_b2.sh --tileset <tileset.json>（B-1 核验）；B-2 pg2b3dm 按 poc-normal-env README §二"
else
  echo "PREP-BUILD-ENV-HAS-FAIL（FAIL 项如实回传）"
fi