# poc-normal-env — 常规环境构建包（B-1 3dtiles CLI 补建 / B-2 pg2b3dm 安装与端到端）

> MatrixSpace PoC · 判据 3 硬阻塞 B 类解锁 ｜ 编制：司南（AI 产品经理）｜ 2026-12-21｜**2026-12-22 实测回写**
> **定位**：docs/41 §十一-B 中 B-1/B-2 原属「项目组常规环境须执行的人工动作」——**AI 沙箱内核层 seccomp 拦截 cargo .crate 解包（不可绕过）**；2026-12-22 负责人破例授权 AI 经 SSH 在 192.168.10.200 常规环境执行构建与端到端实测，下列步骤与核验清单已按实测结果校准。**实测结果回传后由项目负责人确认落账，AI 不代签、不代判达标**。

## 一、B-1 3dtiles CLI 补建（`_3dtile` 可执行）

### 1.1 前置
- 工具链：git、rustup（stable）、cmake ≥ 3.20、gcc/g++、make、python3；
- 依赖库集合 **deps-stage**（预构建产物清单见 docs/39 §六.4）：OSG 3.6.5+OpenThreads、GDAL 3.12、draco 1.5.7、meshoptimizer v1.3、basisu_encoder v2.50、tiny_gltf v2.9.4、**lib_3dtile.a（8.8MB）+ libufbx.a（693KB）**、补造 cmake 配置（Stb / unofficial-sqlite3 / GeographicLib）；
- **改造件存档位置（项目宿主）**：改造后源码 `/home/wingzb/poc-tools/build/3dtiles-src/`（含 build.rs / Cargo.toml / CMakeLists / src / thirdparty）；依赖库 `/home/wingzb/poc-tools/deps-stage/usr/`（lib / include / share / bin）。**若宿主存档丢失**：deps-stage 按 docs/39 §六.4 清单重下载重建；build.rs 改造口径=「去除 vcpkg 依赖、直链 deps-stage 预构建库、移除 cmake/pkg-config build-deps」（改造件头部注释载明）。

### 1.2 步骤（2026-12-22 .200 实测闭环口径）
1. 取得改造件：`rsync -a` 拷贝宿主 `build/3dtiles-src/` 与 `deps-stage/` 至常规环境相同绝对路径 `/home/wingzb/poc-tools/`；
2. **路径适配**：`build.rs` 硬编码 `/home/wingzb/poc-tools/deps-stage/usr/...`——将 deps-stage 放至相同绝对路径即可免改；实测另需补三处链接搜索/参数（已在宿主与 .200 的 build.rs 同步）：
   - `deps-stage/usr/lib`（`libbasisu_encoder.a` / `libmeshoptimizer.a` 在此，不在 `lib/x86_64-linux-gnu`）；
   - `deps-stage/usr/lib/x86_64-linux-gnu/osgPlugins-3.6.5` + `cargo:rustc-link-arg=-l:osgdb_{osg,jpeg,png,rgb,tga,serializers_osg}.so`（`lib_3dtile.a` 静态初始化器引用 `osgdb_*` 注册符号，插件名无 `lib` 前缀，须用 `-l:` 直链）；
   - 系统开发库 16 个：libx11-dev libxi-dev libxrandr-dev libjpeg-dev libpng-dev libtiff-dev libwebp-dev libxml2-dev libcurl4-openssl-dev libssl-dev liblerc-dev libgif-dev libopenjp2-7-dev liblzma-dev（+ cmake / rustup stable）；国内网络 rustup 用 `RUSTUP_DIST_SERVER=https://mirrors.ustc.edu.cn/rust-static`、crates.io 用 rsproxy-sparse 镜像；
3. 构建：`cargo build --release` → 产物 `target/release/_3dtile`（12MB，rustc 1.100.1）；
4. 运行：需 `LD_LIBRARY_PATH=/home/wingzb/poc-tools/deps-stage/usr/lib/x86_64-linux-gnu:/home/wingzb/poc-tools/deps-stage/usr/lib/x86_64-linux-gnu/osgPlugins-3.6.5`；否则报 `libosgUtil.so.161` / `osgdb_osg.so` 缺失。

### 1.3 核验（实测口径：`_3dtile` 为转换器，无 `analyze` 子命令）
```bash
export LD_LIBRARY_PATH=<deps-stage>/usr/lib/x86_64-linux-gnu:<deps-stage>/usr/lib/x86_64-linux-gnu/osgPlugins-3.6.5
./target/release/_3dtile --help                                        # 应输出 "a very fast 3dtile tool"
./target/release/_3dtile -f b3dm -i tile_0000.b3dm -o out.glb          # b3dm→glb 转换冒烟（magic=glTF）
```
实测：输入 smoke `tile_0000.b3dm`（3,601,000 B）→ 输出 `out.glb`（3,600,952 B，glTF 2.0，`magic=glTF`）。`-o` 仅支持 `.glb`/`.gltf`，不支持 `.osgb`/`.b3dm` 输出。

## 二、B-2 pg2b3dm 安装 + 点云派生几何→3D Tiles 端到端

### 2.1 前置与口径澄清（2026-12-22 实测）
- **pg2b3dm v2.28.0 官方为 .NET 预编译 CLI / Docker 工具，非 plpython3u 库内安装路径**；输入须为 PostGIS 3D 几何表（Polygon/PolyhedralSurface/TIN with Z），**不直接读 pgpointcloud `pcpoint` 表**。plpython3u 仅作 S-7 语言层独立核验，不构成 pg2b3dm 前提。
- 安装：`Geodan/pg2b3dm` release `pg2b3dm-linux-x64.zip`（30,763,286 B，GitHub release 单流停滞时走 ≤512KB curl 分段并行 + `unzip -tq` 校验）→ 预编译 `pg2b3dm`（70,640,855 B，`Tool: pg2b3dm 2.28.0.0`）。
- pointcloud 表就绪：复用 `tools/poc-cloud-prep/e3_pointcloud_baseline.py` 产出的 `pc_baseline` 表；合成数据仅验证机制/链路，不替代真实数据（C-3）。

### 2.2 端到端核验（安装后必跑）
1. 从 `pc_baseline` 取 3000 合成点派生 1000 个 `PolygonZ(4326)` 三角面表 `pc_b2_surface`（`(pc::geometry)` 转换需 `pointcloud_postgis` 扩展）；
2. `pg2b3dm --connection "Host=127.0.0.1;Username=poc;Password=poc;Database=matrixspace_poc;CommandTimeOut=0" -t public.pc_b2_surface -c geom -o <out> --use_implicit_tiling=false --create_gltf=false -g 1000` → 产出 `tileset.json`（3D Tiles 1.1）+ `content/0_0_0.b3dm`（91,280 B，`magic=b3dm` v1）；
3. tileset.json 可被 JSON 解析、child.content.uri 指向实际 b3dm、b3dm 对象数 > 0；
4. 全过程留痕（命令 + 输出 + 产物目录）回传，留痕规范见 docs/41 §十一-E-4。**口径声明：本链路为「点云派生 3D 几何 → b3dm 瓦片」，非逐点 pnts 点云瓦片；合成数据标注见上。**

## 三、一键脚本（构建前准备 + 构建后核验）

### 3.1 构建角色准备（构建前跑）

```bash
bash prep_build_env.sh [--src <改造件源码目录>] [--deps <deps-stage/usr 目录>] [--no-build]
```
检查项：工具链（git/rustc/cargo/cmake ≥3.20/g++/make/python3，cargo 缺失时 rustup 兜底）→ 改造件源码与 deps-stage 到位（lib_3dtile.a / libufbx.a / include/）→ **build.rs 绝对路径硬编码检查**（不存在即提示路径适配，README §1.2-2）→ rsync 传输提示 → 可选 `cargo build --release` 与 `_3dtile` 产物核验。仅做「准备 + 构建」，不产生实测数据；**沙箱内跑必报构建 FAIL（seccomp 拦 cargo 解包），属预期**——构建只能在常规环境（含 192.168.10.200 工作站·原 192.168.1.200，网段 2026-12-21 迁移，docs/41 §十一-G/§十一-H）人工执行。

### 3.2 构建后核验（构建完跑）

```bash
bash verify_b1_b2.sh [--sample-b3dm <样例.b3dm>] [--tiles-dir <点云产出目录>] [--tileset <保留兼容>]
```
检查项：rustc/cargo/cmake 在位与版本 → `_3dtile` 可执行与 `--help` 冒烟 + 指定 `--sample-b3dm` 时的 b3dm→glb 转换冒烟（magic=glTF）→ plpython3u 在 pg_language（S-7 语言层）→ pg2b3dm CLI/Docker 探测（支持 `PG2B3DM_BIN` 指向非常规路径）→ 产出目录 tileset.json 可解析 + b3dm 计数（给了 --tiles-dir 时）。输出 PASS/FAIL 摘要；**FAIL 项如实回传，勿重试硬跑**。2026-12-22 .200 实测 **PASS=11 / FAIL=0（VERIFY-B1B2-ALL-PASS）**。

## 四、治理声明

本包为步骤与核验包，实测数值须真实执行后回写；2026-12-22 负责人破例授权 AI 经 SSH 在 .200 常规环境执行 B-1/B-2 与 C-3 探针，实测留痕回传后**提请项目负责人确认落账**；AI 不代签、不代判达标。口径约束：**192.168.10.200 为局域网工作站替代、非云目标环境**；合成数据仅验证机制/链路/容量，不替代真实数据样本（C-3）与生产性能。