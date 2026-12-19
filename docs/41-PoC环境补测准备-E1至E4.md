# 41 · PoC 环境补测准备（E-1~E-4）

> **定位**：工作文档（不占 wbs.json 台账）。为 docs/39 §六「待 PoC 环境项」E-1~E-4 提供**补测执行准备**——环境前提、测试方案、脚本映射、验收口径、留痕规范，使自建 PoC 环境一旦到位即可快速闭环，避免「工具已备、方案未定」空转。
> **编制**：司南（AI 产品经理）｜ 2026-12-18 ｜ **上游**：docs/39 §六（E 项定义）、docs/37（环境需求清单）、docs/36（PoC 任务分解）、docs/33 §八（Ⅲ级设计基线）。
> **治理边界**：环境采购/搭建/账号开通/网络端口为**人工动作**（项目组，docs/37 §八责任划分）；补测须**真实执行**才落账；量化指标不虚构；合成数据须标注且不替代实测；状态落账须提请项目负责人确认（AI 不代签）。
> **修订（2026-12-18）**：原题《甲方环境补测准备》；因项目定位修正（**自主研发时期，无甲方**）改名为本文件，全文口径转为「自建 PoC 环境」——E-1~E-4 由外部依赖转为项目组内部行动项。
> **修订（2026-12-19）**：§5.5/§5.6 E-3 进展（pgpointcloud 源码编译 → LASzip 闭环 → plpython3u 装入）；§七 清单 S-3/S-6/S-7 状态更新；§八 回填记录追加；**§十一 判据 3 闭环缺口清单（项目组行动视角）追加**。详见 docs/39 §六.3/§六.4。

## 一、背景与目标

- **背景**：2.1.2/2.1.3 PoC 本地可测部分已真实执行并通过（docs/39，总体**有条件达标**）；4 类子任务因环境缺失待自建 PoC 环境——**均为环境缺失，非技术不达标**，未触发 CCB。
- **目标**：E-1~E-4 补测全部闭环 → 2.1.2/2.1.3 子任务 done → docs/38 升 v1.0 补测追加 → **G2 判据 3「PoC 验证二三维融合与海量时空数据可行」闭环**。
- **触发条件**：docs/37 §七环境就绪记录表回填（项目组确认就绪/替代方案）→ 项目负责人确认排期 → 本文 §三~§六 方案执行。

## 二、E 项总览

| # | 项 | 对应子任务/PoC | 所需环境（docs/37 编号） | 已就绪工具 | 缺口影响 |
|---|---|---|---|---|---|
| E-1 | 海量渲染压测（1M→10M 分级 + 并发阶梯） | T2.1.2-5（P2） | H-6 测试客户端 / S-13 压测工具 / 真实 GPU / GeoServer 瓦片服务（S-5） | loadtest.py + metrics_collector.js + poc-2d3d-scaffold（指标链路已验证） | G2 判据 3 缺海量渲染证据（当前功能级 + 指标链路级） |
| E-2 | 3D Tiles 存储与流式（100GB 级、层级加载、缓存） | T2.1.2-6 / T2.1.3-3（P7 关联） | H-3 对象存储容量 / H-4 内网带宽 / S-4 对象存储 / S-6/S-7 3D Tiles 工具链 | fanvanzh/3dtiles + 3d-tiles-tools + pg2b3dm + PDAL（组合已定型，未实测） | 两 PoC 联调点无法闭环 |
| E-3 | 点云存储（pgpointcloud 导入/查询） | T2.1.3-4 | S-3 pgpointcloud / H-2 数据库服务器 | storage_bench.py postgis 子命令（框架就绪，缺 pgpointcloud） | 点云形态Ⅲ级验证缺失 |
| E-4 | 对象存储 S3 基准（SeaweedFS vs 目标环境存量） | T2.1.3-1/3（P3） | S-4 对象存储 / N-1~N-3 网络与账号 | storage_bench.py s3-baseline（已就绪，仅缺端点） | s3-baseline 护栏拒绝无端点目标，不虚构 |

> 数据策略：一律用 `tools/gen_synthetic_data.py`（smoke/anchor/class3_high 三预设，SYNTHETIC 标记 + 确定性种子）；**合成数据仅用于机制与基线验证，不代表真实地理实体与生产性能**；脱敏真实样本（如可获得）作分布校验补充（docs/36 §四-4）。

## 三、E-1 海量渲染压测方案（T2.1.2-5 / P2）

### 3.1 环境前提（docs/37）
- **H-6 测试客户端** 2~3 台（Chrome/Firefox/Edge 主流版本），**真实 GPU**（本地 SwiftShader 软件渲染 fps 19.1 为下限，不代表生产）；
- **S-13 压测工具** k6/Locust/JMeter（团队熟悉者优先）+ 真实 GeoServer 瓦片服务（S-5）；
- 服务端：GeoServer 发布合成 anchor/class3 瓦片，提供 WMS/矢量瓦片端点。

### 3.2 测试方案
| 维度 | 设计 | 口径 |
|---|---|---|
| 数据分级 | 1M → 10M 条分级加载（anchor 149 万 / class3 1024 万为两锚点档） | 每档记录首屏/帧率/内存随数据量曲线 |
| 并发阶梯 | 50 / 200 / 500 / 1000（对齐Ⅲ级画像，docs/33 §8.3） | 每阶梯持续窗 ≥60s，取分位 |
| 客户端指标 | FPS / 首屏 FCP / JS 堆内存 / 长任务 | metrics_collector.js（已在本地验证链路） |
| 服务端指标 | QPS / 延迟分位 p50~p99 / 成功率 / 错误分解 | loadtest.py（绕过环境代理测直连） |
| 渲染模式 | 2D 矢量 / 3D 实体 / 二三维联动 三模式分测 | 压测侧重矢量渲染与属性查询（docs/33 §8.3-1） |

### 3.3 验收口径
- **量化阈值须与消费方共同设定**（docs/36 §五执行原则 / docs/39 R-3）——不以本地实测基线冒充当合同阈值；建议以 class3 档 bbox p50 73.88ms（docs/39 §五-2）为服务端下限参考，客户端阈值与消费方议定后写入测试计划；
- 结论用三态分类（达标/不达标/有条件达标）；不达标不隐瞒、走 CCB。

### 3.4 留痕
- 结果文件落 `tools/results/`（.gitignore 已排除，不入库，供审计复现）；每份 JSON 含数据档/并发档/时间戳/环境事实；
- 复现路径写入 docs/39 补测追加节。

### 3.5 E-1 本地部署验证记录（2026-12-19 午后追加）

S-5 GeoServer 由「未就绪（无 Java 运行时，本地无法部署）」转为**本地部署验证通过**：

| 验证项 | 结果 |
|---|---|
| 部署 | GeoServer 2.27.2（GeoTools 33.2 / GWC 1.27.2）+ Zulu JRE 21.0.13.1，Jetty 9.4.57，启动 10.7s，仅回环 127.0.0.1:8080 |
| REST / UI | admin 认证 200；版本三元组与发行包 VERSION.txt 逐字一致 |
| WMS / WMTS | GetMap（topp:states）200 / 800×600 PNG / 0.87s，目视核验为真实渲染；WMS GetCapabilities 200；WMTS（GWC）GetCapabilities 200 |
| DB→瓦片链路 | pocdb（PostGIS 3.7.0）登记为 postgisng datastore，发布 poc:ms_points（30 万合成点），WMS GetMap 200 / 1.85s，目视核验为真实点渲染 |

环境事实与注意事项：
- **postgisng store 随 bin 发行版内置**（gt-jdbc-postgis-33.2.jar，GeoTools 33 已将 PostGIS store 并入 GeoTools）；SourceForge 2.27.2 扩展目录与 Maven Central 均无独立 postgis 插件包——「另装插件」路径不存在，亦无需；
- **本环境 REST 创建 datastore 路径对全部工厂失效**（DataStoreController NPE；对照 shapefile 同败）——改以 catalog XML 直写（`data_dir/workspaces/poc/pocdb_pg/` 之 datastore.xml + featuretype.xml + layer.xml）+ 重启加载；运行时工厂发现正常；
- 启动封装 `poc-env/geoserver/start_geoserver.sh`（仓库外，不入库）；停止用 `bin/shutdown.sh`；
- **剩余缺口不变**：真实 GPU（H-6）+ 测试客户端 2~3 台 + 1M→10M 分级数据与并发阶梯执行——E-1 完整压测执行条件仍不具备，维持「待 PoC 环境」口径。

## 四、E-2 3D Tiles 存储与流式方案（T2.1.2-6 / T2.1.3-3 / P7）

### 4.1 环境前提（docs/37）
- **H-3 对象存储容量** ≥200GB 可用（Ⅲ级 1~2TB）/ **H-4 内网带宽** ≥1 Gbps；
- **S-4 对象存储**（SeaweedFS 或目标环境存量）/ **S-6 3D Tiles 工具链**（CesiumGS/3d-tiles-tools + fanvanzh/3dtiles）/ **S-7 pg2b3dm**。

### 4.2 测试方案
| 维度 | 设计 |
|---|---|
| 数据制作 | 管线域锚点数据集 → pg2b3dm（PostGIS→b3dm）→ fanvanzh/3dtiles 构建 tileset → 对象存储分发 |
| 体量分级 | 100GB 级模拟（Ⅲ级三维 100GB~1TB，docs/33 §七） |
| 流式验证 | 层级加载（hierarchy）、视口裁剪、LOD 切换、缓存策略命中率 |
| 性能 | 首屏 tileset 加载时延、漫游帧率、内存占用（分级体量下） |
| 校验 | 3d-tiles-tools 校验 tileset 合规（3D Tiles 1.1） |

### 4.3 验收口径
- 联调点闭环判据：tileset 经对象存储流式分发 + 客户端层级加载无错位 + 校验合规；
- **不达标走 CCB 复评（2026-12-17 既定决策，docs/38 AD-06）**。

### 4.4 依赖
- **依赖 E-4 对象存储端点就绪**（S-4）——建议 E-4 先行或并行。

## 五、E-3 点云存储方案（T2.1.3-4）

### 5.1 环境前提（docs/37）
- **S-3 pgpointcloud**（PG 扩展，BSD 风格，docs/17 L-2 已闭环）/ **H-2 数据库服务器**（Ⅲ级主备 32C128G NVMe）。

### 5.2 测试方案
| 维度 | 设计 |
|---|---|
| 数据 | 合成点云（PDAL 生成/转换，S-8）或脱敏点云样本（如可获得） |
| 导入 | pgpointcloud 建表 + 分块导入（timing 分段：schema/导入/索引） |
| 查询 | 空间范围查询 + 属性查询（延迟分位） |
| 体量 | 对齐Ⅲ级点云量级（随目标数据画像） |

### 5.3 验收口径
- 点云形态Ⅲ级导入/查询基线建立；结论三态分类。

### 5.4 工具映射
- storage_bench.py postgis 子命令框架就绪，**缺 pgpointcloud 扩展**——环境到位后安装 S-3 即可复用。

### 5.5 E-3 本地进展记录（2026-12-19 午后追加）

S-3 由「未就绪（扩展不在本发行版、无法源码编译）」转为**本地源码编译闭环**：

- **编译链**：PG 19.0 官方源码 → 头文件环境 pg19dev（bison/flex/m4 经 micromamba 工具链补齐）→ pgpointcloud master 分支（v1.2.5 tag 与 PG19 不兼容；master CI 覆盖 postgres19）→ configure `--with-pgconfig=pg19dev --with-lazperf=no` → pointcloud-1.2.so + 22 个 SQL/control 文件手动装入 pgenv（rpath 烘入 .so，dlopen 无依赖验证）；
- **冒烟全绿（0 错误）**：CREATE EXTENSION pointcloud / pointcloud_postgis 成功；pointcloud_formats schema 注册（PC/1.1，XYZ int32 scale 1e-6，SRID 4326，PC_SchemaIsValid=t）→ PC_MakePoint 真实值构造 → 3 点入库 pc_smoke → pc_astext 读回 → pa::geometry（SRID=4326 POINT）→ pc_envelopegeometry 包络 → 空间过滤 `&&` ST_MakeEnvelope 命中 1/1；61 个 pc_* 函数在录；
- **机制事实**：pointcloud 1.2 须先向 pointcloud_formats 注册 schema XML 方可 PC_MakePoint（回归夹具 pgsql/sql/pointcloud.sql 同款流程）；PC_MakePoint 入参为真实世界值（内部按 1/scale 编码，传原始整数会截断）；pc_compress 压缩标志 0(none) 属如实——本构建 `--with-lazperf=no`，无 LASzip 方法；
- **剩余缺口**：LASzip 压缩须带 lazperf 重构建（可选项）；Ⅲ级体量导入/查询基线（H-2 数据库服务器）待 PoC 环境；storage_bench.py postgis 子命令可即复用。
- **结论口径**：E-3 本地功能验证通过（**有条件达标**）——机制与冒烟闭环；海量/生产项待 PoC 环境，不冒充全达标。

### 5.6 E-3 补测执行记录（2026-12-19 傍晚追加：LASzip 闭环 + plpython3u 装入）

- **LASzip 压缩链路闭环**（§5.5「可选项」缺口解除）：pointcloud 带 `--with-lazperf` 重构建——laz-perf 官方源 **hobuinc/laz-perf 1.5.0**（pointcloud doc/development.rst 指定；纯头文件库）→ 安装头文件至 lazperf-prefix → 重配置 `--with-lazperf` → `make -B` 全量重编 → .so 替换（备份 pointcloud-1.2.so.bak-nolaz-1332）。**验证全绿（verify_laz_plpython.sql）**：`pc_lazperf_enabled()=t`；10 点 patch `PC_Compress(pa,'laz')` → 压缩码 0→2、'laz'、219→178 字节（19%）；**往返无损 roundtrip_exact=t**（逐点解码比对）。
- **plpython3u 编译装入**（S-7 pg2b3dm 语言层解锁）：PG19 树 src/pl/plpython（已从 contrib 移入）→ configure `--with-python` + `PYTHON=` 指向 **uv CPython 3.11.18**（运行时 3.13 重定位构建弃用）→ 编译装入（plpython3.so + control/sql）。**验证全绿**：CREATE EXTENSION plpython3u 成功；`py_math_probe(3.0,4.0)=8.732051`、`py_hash_probe('matrixspace')=541e80721e07b5982e72f00cb1cd23c7`（md5）双探针；与 plpgsql 共存。
- **剩余缺口**：pg2b3dm（Geodan）安装与 pgpointcloud 点云 3D Tiles 转换验证待项目组；Ⅲ级体量导入/查询基线（H-2）待 PoC 环境。
- **结论口径**：E-3 点云扩展链（编译 + 压缩 + 脚本语言）全部本地闭环（**有条件达标**）；pg2b3dm 端到端与海量基线待 PoC 环境。

## 六、E-4 对象存储 S3 基准方案（T2.1.3-1/3 / P3）

### 6.1 环境前提（docs/37）
- **S-4 对象存储**（SeaweedFS 首选候选 Apache-2.0，或目标环境存量）/ **N-1~N-3 网络可达 + 账号配额 + 端口开通**（8333 S3）。

### 6.2 测试方案
| 维度 | 设计 |
|---|---|
| 基准 | storage_bench.py s3-baseline（put/get/delete，Metadata data-src=synthetic，已就绪仅缺端点） |
| 对比 | SeaweedFS vs 目标环境存量对象存储（如有）——吞吐/延迟/成本 |
| 体量 | 定长块 + 3D Tiles/影像大对象分测（对齐 H-3 容量档） |
| 兼容 | S3 API 兼容性验证（为 AD-03「S3 兼容接口不变」提供实证） |

### 6.3 验收口径
- S3 基准基线建立 + AD-03 目标环境存量设施调研确认（G2 判据前置）；
- 护栏：s3-baseline 拒绝无端点目标为设计行为，**不虚构 S3 结果**。

### 6.4 依赖
- **E-2 依赖 E-4**（3D Tiles 存储需对象存储端点）——E-4 为最优先补测项。

## 七、环境就绪清单（承接 docs/37 §七，供项目组回填）

| 事项编号 | 内容 | 关联 E 项 | 就绪状态（就绪/未就绪/替代） | 责任人 | 日期 |
|---|---|---|---|---|---|
| H-6 | 测试客户端 2~3 台 + 真实 GPU | E-1 | 未就绪：本机有 RTX 2080 Mobile 硬件但 NVIDIA 驱动未加载（加载需 root），渲染仍为 SwiftShader 软件渲染；测试客户端待项目组提供 | 项目组（待提供） | 2026-12-19（摸底） |
| S-13 / S-5 | 压测工具 + GeoServer 瓦片服务 | E-1 | 部分就绪：S-13 loadtest.py 已装（tools/poc-loadtest，2026-12-19）；S-5 GeoServer 本地部署验证通过（2026-12-19 午后：2.27.2 + Zulu JRE 21，WMS/WMTS + pocdb postgisng 图层实测，见 §3.5）；**服务端压测首轮已执行**（2026-12-19 傍晚：并发 10/25/50/100 四档，100% 成功，饱和 ≈380 QPS，见 docs/39 §六.4）；剩余缺口为 H-6 真实 GPU + 测试客户端 + 1M→10M 分级 | 司南（AI 代录） | 2026-12-19 |
| H-3 / H-4 | 对象存储容量 + 内网带宽 | E-2 / E-4 | 搭建完成待确认：本地磁盘可用满足 H-3 基线档（≥200GB）；H-4 内网带宽为目标环境项（本地回环不适用） | 司南（AI 代录，项目负责人指示下执行） | 2026-12-19 |
| S-4 / S-6 / S-7 | 对象存储 + 3D Tiles 工具链 + pg2b3dm | E-2 / E-4 | S-4 搭建完成待确认：SeaweedFS 4.58 回环部署（S3 网关 8333）；**S-6 静态库就绪**（2026-12-19 傍晚：fanvanzh/3dtiles lib_3dtile.a 8.8MB + libufbx.a 编译通过，OSG 3.6.5/basisu/meshoptimizer/GDAL 3.12 等依赖链本地重建，见 docs/39 §六.4；**CLI 未产出**——沙箱 seccomp 拦截 cargo 解包，留项目组补建）；3d-tiles-tools 已装并 CLI 验证（analyze/convert 等）；**S-7 语言层解锁**（2026-12-19 傍晚：plpython3u 编译装入 + 双探针验证，见 §5.6；pg2b3dm 安装待项目组） | 司南（AI 代录，项目负责人指示下执行） | 2026-12-19 |
| S-3 / H-2 | pgpointcloud + 数据库服务器 | E-3 | H-2/S-2 本地档恢复并验证：PostgreSQL 19.0 + PostGIS 3.7.0 回环启动正常（pocdb 2026-12-17 原数据目录完好，启动脚本 poc-env/postgres/start_pg.sh）；S-3 突破：pgpointcloud 1.2.5 源码编译 + 安装 + 冒烟全绿（2026-12-19 午后，见 §5.5）；**LASzip 压缩链路闭环**（2026-12-19 傍晚：带 lazperf 重构建 + pc_lazperf_enabled()=t + 往返无损验证，见 §5.6）；Ⅲ级体量基线（H-2）仍待 PoC 环境，生产发行版待项目组提供 | 司南（AI 代录）/ 项目组（S-3 生产档） | 2026-12-19 |
| N-1~N-3 | 网络可达 + 账号配额 + 端口开通 | E-4（及全部） | 本地自建档搭建完成待确认：回环可达 + S3 账号已配置 + 8333 端口开通；目标环境网络项不适用 | 司南（AI 代录，项目负责人指示下执行） | 2026-12-19 |
| S-2 | PostgreSQL + PostGIS（已本地验证，部署环境版本确认） | E-3 | ☐ | | |

> **回填记录（2026-12-19，司南 AI 代录；就绪确认保留予项目负责人，AI 不代确认）**：
> 1. **E-4 环境搭建完成（本地自建档）**：S-4 SeaweedFS 4.58 部署于工作区 `poc-env/seaweedfs/`（仓库外，永不入库），四服务仅回环监听——master 9333 / volume 8080 / filer 8888 / S3 网关 8333（N-3 约定端口）；凭证 `conf/s3-identity.json`（chmod 600，不入库不回显）；启停脚本 `start_all.sh` / `stop_all.sh`。
> 2. **s3-baseline 全链路验证通过**：`tools/results/s3-baseline_20261219_114147.json/.csv`——put/get/delete 各 100 ops × 64KB、0 错误（put 97.5 ops/s · p50 5.07ms；get 500.7 ops/s · 31.29 MB/s；delete 728.5 ops/s）。首跑（113755）因 volume `-max=5` 容量耗尽全部 put 失败，上调 `-max=30` 后重跑通过（两次结果文件均留 `tools/results/` 备审计）。
> 3. **E-4 剩余项（待项目负责人排期）**：大对象分测（3D Tiles/影像档）、目标环境存量对比（AD-03 调研——自主研发时期无目标环境，标暂不适用）、docs/39 补测追加节回写、2.1.3 相关子任务状态落账。
> 4. 本表就绪状态为**搭建事实记录**，正式「就绪」确认与 wbs 落账保留予项目负责人。
> 5. **（2026-12-19 追加）E-1/E-3 准备现状**：E-1——locust 2.48.0 已装（S-13），真实 GPU（驱动未加载）/ GeoServer（无 Java）/ 测试客户端 2~3 台为缺口；E-3——PostgreSQL 19.0 + PostGIS 3.7.0 本地档恢复并验证（pocdb 2026-12-17 原数据目录完好），pgpointcloud 扩展缺失（S-3 需项目组提供含扩展的 PG 发行版）。详见 docs/39 §六.2。
> 6. **（2026-12-19 午后追加）E-1/E-3 进展突破**：E-1——S-5 GeoServer 2.27.2 本地部署验证通过，含 pocdb postgisng 图层 WMS 实测（§3.5）；H-6 真实 GPU/测试客户端缺口不变，完整压测维持待 PoC 环境。E-3——S-3 pgpointcloud 1.2.5 源码编译 + 安装 + 冒烟全绿（§5.5），LASzip 压缩与Ⅲ级体量待 PoC 环境。详见 docs/39 §六.3。
> 7. **（2026-12-19 傍晚追加）E-1/E-2/E-3 补测执行**：E-1——loadtest.py 服务端并发压测首轮执行（GeoServer WMS 四档阶梯，100% 成功，饱和 ≈380 QPS；客户端 FPS 仍缺）。E-2——fanvanzh/3dtiles 静态库构建闭环（lib_3dtile.a + 依赖链；CLI 受沙箱 seccomp 拦截未产出）。E-3——LASzip 压缩链路闭环（pc_lazperf_enabled()=t + 往返无损）+ plpython3u 装入（S-7 语言层解锁）。详见 docs/39 §六.4 与 §5.6。

## 八、补测执行顺序与依赖

```
E-4 对象存储 S3 基准（最优先，E-2 的前置）
   │
   ├─→ E-2 3D Tiles 存储与流式（依赖 E-4 端点）
   │
E-1 海量渲染压测（独立，需真实 GPU + 客户端）
E-3 点云存储（独立，需 pgpointcloud）
```

- **建议顺序**：E-4 →（并行）E-1 / E-3 → E-2；E-4 为联调点闭环的最优先项；
- 每项补测完成后：结果留痕 `tools/results/` → 回写 docs/39 补测追加节 → docs/38 相应【待实测】转实测 → 提请项目负责人确认子任务状态。

## 九、数据与结果留痕规范

1. **合成数据**：`tools/gen_synthetic_data.py` 三预设，每条带 `data_src=SYNTHETIC` 标记 + 合成数据免责声明；生成数据放 `data/derived/`（.gitignore 排除，不入库）；
2. **结果文件**：落 `tools/results/*.json`（.gitignore 排除，供审计复现），含时间戳/环境事实/数据档/参数；
3. **三态分类**：结论用达标/不达标/有条件达标；不达标不隐瞒、走 CCB；
4. **不虚构**：未执行项如实标注，不以合成数据或推算替代实测；
5. **口径限定**：软件渲染/合成数据代表性受限处须注明（如 E-1 须真实 GPU，本地 SwiftShader 读数仅作下限参考）。

## 十、治理声明

1. 本文为工作文档，**不改变 wbs.json 任何任务状态**；2.1.2/2.1.3 保持 doing，待 E-1~E-4 补测闭环并经项目负责人确认后子任务 done；
2. 补测须**真实执行**才落账；量化指标不虚构；状态落账须提请项目负责人确认（**AI 不代签**）；
3. 环境采购/搭建/账号开通/网络端口为项目组人工动作（docs/37 §八责任划分）；本文方案不替代环境就绪确认；
4. 红线约束遵循 docs/17（R-1 MinIO / R-2 Mars3D / R-3 CesiumLab / R-4 CKAN 不引入）——补测全部组件为宽松许可证。

## 十一、判据 3 闭环缺口清单（项目组行动视角，2026-12-19 追加）

> 从「判据 3 还差什么才能闭环」角度汇总 §二/§七 缺口。**AI 已把本地可闭环项全部闭环（§十一-D）；以下为需项目组/项目负责人动作的事项**。阻塞=缺它则该项无法闭环。

### A. 项目组须提供的硬件/资源（硬阻塞）

| # | 缺口 | 关联 E 项 | 责任 | 阻塞? |
|---|---|---|---|---|
| A-1 | **真实 GPU 渲染环境**——本机 RTX 2080 Mobile 驱动未加载（加载需 root），现 SwiftShader 软件渲染 fps 19.1 仅下限 | E-1 | 项目组（加载驱动/供 GPU 机） | 是（客户端 FPS 缺） |
| A-2 | **测试客户端 2~3 台**（Chrome/Firefox/Edge 主流版本） | E-1 | 项目组 | 是 |
| A-3 | **Ⅲ级数据库服务器**（H-2，主备 32C128G NVMe）——Ⅲ级体量点云导入/查询基线 | E-3 | 项目组 | 是（Ⅲ级体量验证缺） |
| A-4 | **对象存储容量 ≥200GB + 内网带宽 ≥1Gbps**（H-3/H-4，目标环境档）——100GB 级 3D Tiles | E-2 | 项目组（目标环境） | 是（100GB 级） |

### B. 项目组常规环境须执行的人工动作（沙箱受限，AI 本地无法完成）

| # | 缺口 | 关联 E 项 | 责任 | 阻塞? |
|---|---|---|---|---|
| B-1 | **3dtiles CLI 补建**（`_3dtile` 可执行，cargo）——沙箱 seccomp 拦 cargo .crate 解包（内核层不可绕过）；build.rs/Cargo.toml 已改造直链 deps-stage | E-2 | 项目组（常规环境） | 是（CLI 无法产 tileset） |
| B-2 | **pg2b3dm（Geodan）安装 + 点云→3D Tiles 转换端到端验证**——S-7 语言层已解锁（plpython3u） | E-2/E-3 | 项目组 | 是（联调点） |
| B-3 | **生产级 PG 发行版**（含 pgpointcloud）——本地为源码编译档 | E-3 | 项目组 | 否（本地可代机制验证） |
| B-4 | **3d-tiles-validator 补装**（嵌套旧版 sharp 原生依赖受沙箱限制） | E-2 | 项目组 | 否（3d-tiles-tools analyze 已承接合规校验） |

### C. 项目负责人须决策/调研

| # | 缺口 | 关联 E 项 | 责任 | 阻塞? |
|---|---|---|---|---|
| C-1 | **AD-03 目标环境存量对比**（政务云存量对象存储/K8s）——自主研发时期无目标环境，标「暂不适用」 | E-4/G2 前置 | 项目负责人（目标环境确认后调研） | 否（现暂不适用） |
| C-2 | **量化阈值设定**（与消费方共同，docs/39 R-3）——判据 3「达标」阈值非合同阈值 | 横切 | 项目负责人 + 消费方 | 否（可先以实测基线） |
| C-3 | **Ⅲ级体量画像确认 + 真实数据样本提供**（脱敏）——合成数据仅验证机制/基线 | 横切 | 项目负责人 | 否 |

### D. AI 已本地闭环（无需项目组动作，供对照）

- **E-4**：SeaweedFS 4.58 自建 + s3-baseline 四档实测（64KB/1MB/16MB/128MB，0 错误）——本地完整；
- **E-1**：GeoServer 2.27.2 部署 + 服务端并发压测首轮（四档，100% 成功，饱和 ≈380 QPS）——完整（客户端 FPS 缺，待 A-1/A-2）；
- **E-3**：pgpointcloud 1.2.5 + LASzip 压缩链 + plpython3u——闭环（Ⅲ级体量基线缺，待 A-3）；
- **E-2**：fanvanzh/3dtiles 静态库（lib_3dtile.a/libufbx.a）+ 3d-tiles-tools——就绪（CLI 缺，待 B-1）。

### E. 建议闭环顺序（依赖见 §八）

1. **B-1 CLI 补建 + B-2 pg2b3dm 安装**（项目组常规环境）→ 解锁 E-2 联调点；
2. **A-1 GPU 驱动加载 + A-2 测试客户端** → 解锁 E-1 客户端 FPS + 1M→10M 分级压测；
3. **A-3 Ⅲ级数据库服务器 + A-4 对象存储容量/带宽** → 解锁 E-3 Ⅲ级体量基线 + E-2 100GB 级；
4. 每项补测完成：留痕 `tools/results/` → 回写 docs/39 → 提请项目负责人确认子任务状态（AI 不代签）。

> 关联文档：docs/39 §六（E 项定义）/ docs/37（环境需求清单）/ docs/36（PoC 任务分解）/ docs/38（架构定稿，补测回写对象）/ docs/33 §八（Ⅲ级设计基线）。
