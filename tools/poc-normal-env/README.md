# poc-normal-env — 常规环境构建包（B-1 3dtiles CLI 补建 / B-2 pg2b3dm 安装与端到端）

> MatrixSpace PoC · 判据 3 硬阻塞 B 类解锁 ｜ 编制：司南（AI 产品经理）｜ 2026-12-21
> **定位**：docs/41 §十一-B 中 B-1/B-2 属「项目组常规环境须执行的人工动作」——**AI 沙箱内核层 seccomp 拦截 cargo .crate 解包（不可绕过），本包不代跑**；此处提供步骤、改造件位置与一键核验清单。**执行结果由项目组环境产出后回传留痕落账，AI 不代签**。

## 一、B-1 3dtiles CLI 补建（`_3dtile` 可执行）

### 1.1 前置
- 工具链：git、rustup（stable）、cmake ≥ 3.20、gcc/g++、make、python3；
- 依赖库集合 **deps-stage**（预构建产物清单见 docs/39 §六.4）：OSG 3.6.5+OpenThreads、GDAL 3.12、draco 1.5.7、meshoptimizer v1.3、basisu_encoder v2.50、tiny_gltf v2.9.4、**lib_3dtile.a（8.8MB）+ libufbx.a（693KB）**、补造 cmake 配置（Stb / unofficial-sqlite3 / GeographicLib）；
- **改造件存档位置（项目宿主）**：改造后源码 `/home/wingzb/poc-tools/build/3dtiles-src/`（含 build.rs / Cargo.toml / CMakeLists / src / thirdparty）；依赖库 `/home/wingzb/poc-tools/deps-stage/usr/`（lib / include / share / bin）。**若宿主存档丢失**：deps-stage 按 docs/39 §六.4 清单重下载重建；build.rs 改造口径=「去除 vcpkg 依赖、直链 deps-stage 预构建库、移除 cmake/pkg-config build-deps」（改造件头部注释载明）。

### 1.2 步骤
1. 取得改造件：优先直接拷贝宿主 `build/3dtiles-src/` 与 `deps-stage/`（整目录 tar 传输）；或常规环境重新 clone `fanvanzh/3dtiles`（记录 commit）后按 §1.1 口径重做 build.rs/Cargo.toml 改造；
2. **路径适配（重要）**：改造件 `build.rs` 中 deps-stage 路径为**宿主绝对路径硬编码**（`/home/wingzb/poc-tools/deps-stage/usr/lib/x86_64-linux-gnu`）。常规环境二选一：① 将 deps-stage 放至相同绝对路径；② 编辑 build.rs 将路径改为常规环境实际位置（同步检查 CMakeLists 中 `-DStb_DIR / -Dunofficial-sqlite3_DIR / -DGeographicLib_DIR / -DEARCUT_HPP_INCLUDE_DIRS / -DTINYGLTF_INCLUDE_DIRS` 等显式传参）；
3. 构建：`cargo build --release`（常规环境无 seccomp 限制，cargo 解包正常；C++ 静态库部分如触发 cmake 子构建，按 §1.2-2 的显式传参执行）；
4. 产物：`target/release/_3dtile`（Cargo.toml 包名即 `_3dtile`，二进制同名）。

### 1.3 核验
```bash
./target/release/_3dtile --version || ./target/release/_3dtile        # 可执行性
./target/release/_3dtile analyze <某 tileset.json>                    # 对既有烘焙 tileset 合规校验应通过
```
既有可用 tileset：宿主 `e1-tiles/class3/tileset.json`（ge 修复终案·内部节点=ge_root、叶=衰减）或 smoke/anchor 档。

## 二、B-2 pg2b3dm 安装 + 点云→3D Tiles 端到端

### 2.1 前置
- **plpython3u 语言层已解锁**（S-7·docs/39 §六.4）：常规环境 PostgreSQL 启用 `CREATE EXTENSION plpython3u`（或对应包）；
- pointcloud 表就绪：可复用 `tools/poc-cloud-prep/e3_pointcloud_baseline.py` 产出的 `pc_baseline` 表，或自建点云表；
- **安装命令以 Geodan pg2b3dm 官方仓库 README 为准**（本包不代抄安装命令防版本漂移）；两条路径任选：① Docker 镜像路径；② 库内安装路径（依赖 plpython3u）。

### 2.2 端到端核验（安装后必跑）
1. 点云 → 3D Tiles 转换产出 `tileset.json` + b3dm 集；
2. `3d-tiles-tools analyze`（或 B-1 产出 `_3dtile analyze`）合规校验通过；
3. b3dm 对象数 > 0 且 tileset.json 可被 JSON 解析；
4. 全过程留痕（命令 + 输出 + 产物目录）回传，留痕规范见 docs/41 §十一-E-4。

## 三、一键脚本（构建前准备 + 构建后核验）

### 3.1 构建角色准备（构建前跑）

```bash
bash prep_build_env.sh [--src <改造件源码目录>] [--deps <deps-stage/usr 目录>] [--no-build]
```
检查项：工具链（git/rustc/cargo/cmake ≥3.20/g++/make/python3，cargo 缺失时 rustup 兜底）→ 改造件源码与 deps-stage 到位（lib_3dtile.a / libufbx.a / include/）→ **build.rs 绝对路径硬编码检查**（不存在即提示路径适配，README §1.2-2）→ rsync 传输提示 → 可选 `cargo build --release` 与 `_3dtile` 产物核验。仅做「准备 + 构建」，不产生实测数据；**沙箱内跑必报构建 FAIL（seccomp 拦 cargo 解包），属预期**——构建只能在常规环境（含 192.168.10.200 工作站·原 192.168.1.200，网段 2026-12-21 迁移，docs/41 §十一-G/§十一-H）人工执行。

### 3.2 构建后核验（构建完跑）

```bash
bash verify_b1_b2.sh [--tileset <tileset.json>] [--tiles-dir <点云产出目录>]
```
检查项：rustc/cargo/cmake 在位与版本 → `_3dtile` 可执行与 analyze 冒烟（给了 --tileset 时）→ plpython3u 在 pg_language → pg2b3dm 命令/Docker 镜像探测（两条路径任一在位即报）→ 点云产出目录 tileset.json 可解析 + b3dm 计数（给了 --tiles-dir 时）。输出 PASS/FAIL 摘要；**FAIL 项如实回传，勿重试硬跑**。

## 四、治理声明

本包为**步骤与核验包**，不产生实测数据；B-1/B-2 执行属项目组人工动作，结果回传后由司南代录留痕、提请项目负责人确认落账；AI 不代跑、不代签、不代判达标。