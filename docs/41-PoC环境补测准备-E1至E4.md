# 41 · PoC 环境补测准备（E-1~E-4）

> **定位**：工作文档（不占 wbs.json 台账）。为 docs/39 §六「待 PoC 环境项」E-1~E-4 提供**补测执行准备**——环境前提、测试方案、脚本映射、验收口径、留痕规范，使自建 PoC 环境一旦到位即可快速闭环，避免「工具已备、方案未定」空转。
> **编制**：司南（AI 产品经理）｜ 2026-12-18 ｜ **上游**：docs/39 §六（E 项定义）、docs/37（环境需求清单）、docs/36（PoC 任务分解）、docs/33 §八（Ⅲ级设计基线）。
> **治理边界**：环境采购/搭建/账号开通/网络端口为**人工动作**（项目组，docs/37 §八责任划分）；补测须**真实执行**才落账；量化指标不虚构；合成数据须标注且不替代实测；状态落账须提请项目负责人确认（AI 不代签）。
> **修订（2026-12-18）**：原题《甲方环境补测准备》；因项目定位修正（**自主研发时期，无甲方**）改名为本文件，全文口径转为「自建 PoC 环境」——E-1~E-4 由外部依赖转为项目组内部行动项。
> **修订（2026-12-19）**：§5.5/§5.6 E-3 进展（pgpointcloud 源码编译 → LASzip 闭环 → plpython3u 装入）；§七 清单 S-3/S-6/S-7 状态更新；§八 回填记录追加；**§十一 判据 3 闭环缺口清单（项目组行动视角）追加**；**§十一-F 云租赁落地方案追加（项目负责人确认：阿里云单平台 + 按量付费、数据库单节点、A-1 宿主驱动跑法；A-1 驱动认知更正为「宿主已加载」）**。详见 docs/39 §六.3/§六.4。
> **修订（2026-12-20）**：**§3.6 E-1 客户端 FPS 基线实测记录追加（A-1 宿主 GPU 跑法验证有效：fps_avg=141.2 轻载上限基线）**；§七 H-6 行状态更新（真实 GPU 缺口经宿主跑法解除）；§十一-A A-1 行更新为已解锁；§十一-E 步骤 2 进度标注；§八 回填记录追加第 8 条。详见 docs/39 §六.5。
>
> **修订（2026-12-20 二）**：**§3.7 E-1 海量档 M1/M2 服务端压测记录追加**——海量数据接入方案落地为自建 3D Tiles 烘焙管线，M1 anchor 149 万 / M2 class3 1024 万两锚点档服务端压测执行完毕（validator 均 0 错、内容 0 失败、吞吐 713~975MB/s 回环基线）；脚手架增 `?tileset=` 档位切换；§八 回填记录追加第 9 条。详见 docs/39 §六.7/§六.8。
>
> **修订（2026-12-20 三）**：**§3.7 剩余缺口更新 + M2 客户端 FPS 实测闭环**——M2 class3 客户端 FPS 宿主实测 fps_avg=143.3（流式视口内稳态帧率口径，docs/39 §六.9）；M1 anchor 档经项目负责人裁决由更重载档覆盖、不单独实测；glTF Y-up 建筑「躺倒」缺陷经 `asset.gltfUpAxis="Z"` 修复、三档重烘焙、项目负责人目视确认竖立贴地（docs/39 §六.6 初判更正 + §七 缺陷 #8）；§十一-E 步骤 2 进度更新；§八 回填记录追加第 10 条。docs/39 版本升 v1.7。详见 docs/39 §六.9。
>
> **修订（2026-12-20 四）**：**§十一-A A-2 行更新——Mac mini M4（Safari 27.2）经项目负责人确认计入第二客户端，A-2 客户端数=2 满足「2~3 台」下限**；§七 H-6 行测试客户端数更新（宿主 + Mac mini M4 两台已实测，smoke 基线 82.2）；§八 回填记录追加第 11 条。详见 docs/39 §六.10。docs/39 版本升 v1.8。
>
> **修订（2026-12-20 五）**：**§3.9 追加——M4/Safari 阶段二（修复后）复测记录**——anchor/class3 建筑渲染出现（b3dm 0→124/137、depth1SSE 30.12/21.38 > 阈值 16），「只有地球」缺陷修复经项目负责人确认**有效**；相机复核闭环（三档 camReady 全 true，anchor rootSSE=51.3 正值支持阶段一「相机未到位」推断）；项目负责人四项终裁（修复确认 / 143.3 基线定性存疑无效待宿主复测 / class3 ≈40fps 判不可接受列入优化 / gen_3dtiles.py 生成器同步落地）；测试者侧两处脚本修正同步回母本。docs/39 版本升 v1.9（§6.9 定性更正）。
>
> **修订（2026-12-21）**：**§3.10 追加——T-1 宿主侧 class3 客户端 FPS 复测记录**（snap 包装器限定命名空间隔离 geckodriver /tmp profile 根因 + tarball Firefox 161.0 + geckodriver `--binary` wrapper 修复；fps_avg=112.5 落账·T-1 闭环·替代 143.3 存疑基线资格）；**§3.11 追加——T-2 四项裁决记录与 P1 脚手架调优实现验证**（①SSE=16 负责人圈定 + ②③④委托 AI 按常见做法代定、负责人保留复核/否决权；P1 opt-in 实现与沙箱双组机制验证，帧率增益待宿主复测）。docs/39 版本升 v1.10（§6.11）。
>
> **修订（2026-12-21 二）**：**§3.12 追加——T-2 裁决① P1 调优宿主帧率增益复测记录**（P1 组 115.0 / 当日对照组 122.4 / T-1 基线 112.5 三方对照——**P1 增益不可分辨于噪声**·宿主 class3 不在停顿区；P1 设计目标场景为 M4/弱机档，**M4 档 P1 复测已安排** run_p1_m4.sh 测试包待 Mac 侧实测）。docs/39 版本升 v1.11（§6.12）。
> **修订（2026-12-21 三）**：**§3.13 追加——T-2 裁决① P1 调优 M4/弱机档帧率增益复测记录**（base 41.3 / p1 40.7·**P1 增益在 M4 档≈0**·M4 基线可复现·无增益结论稳健；稳态窗口恰避开 skipLevelOfDetail 受益域；M4 档帧率目标线 ≥30 底线已达、<60 目标未达·冲 60 路径留负责人另议）。docs/39 版本升 v1.12（§6.13）。
>
> **修订（2026-12-21 四）**：**§十一-G 追加——局域网替代资源评估（192.168.1.200）**——负责人给出 .200 并问「够用吗」，AI 探测 + 规格回读（负责人贴回）后三态评估：A 常规环境构建机（B-1/B-2）=**达标**；B-A3 Ⅲ级体量点云基线=**有条件达标**（内存前提经负责人确认「停他应用可释放 64G」可解除；C-3 先小体量探针；口径须标「局域网工作站替代、非云目标环境」）；B-A4 100GB 级对象存储=**不达标**（196G 空闲 + WiFi 口径不满足内网 ≥1Gbps，留云租赁）。拆分决策按「A + B 拆分推进」口径（A-3 上 .200、A-4 留云；若实际意图仅 A 则 A-3 部分作废）。配套：`tools/poc-cloud-prep/lan200_env.sh.example` + 其 README「局域网替代口径」节、`tools/poc-normal-env/prep_build_env.sh`。**记录为 AI 代录，口径确认保留予项目负责人。**
>
> **修订（2026-12-21 五）**：**§十一-H 追加——网段迁移与 NAS A-4 对象存储部署实测**——项目组将局域网段由 192.168.1.x 迁至 **192.168.10.0/24**（PoC 独占、避业务干扰；旧段作废；宿主=192.168.10.12、数据库服务器=192.168.10.200、NAS=192.168.10.100·零刻 ME Mini·fnOS）；.200 经 apt 装入 **PostgreSQL 18.7 + PostGIS 3.6.2 + pgpointcloud 1.2.5 + plpython3u**（poc 角色/matrixspace_poc 库建妥、LAN 监听开、沙箱登录实测 OK）；.100 部署 **SeaweedFS 4.58**（二进制与 E-4 本地基线同源、数据根 /vol1 空闲 2.9T、systemd 自启、S3 网关 :8333），**s3-baseline 四档复测全 0 错误**（大对象档 ~100MB/s≈800Mbps）——**A-4 三门槛（H-3 容量 / H-4 有线 / S-4 S3 端点）在 NAS 替代口径下均有实测证据，三态建议=达标（LAN 口径），待项目负责人确认落账**；若确认，云租赁（§十一-F）可整体取消。详见 §十一-H。**记录为 AI 代录，落账决策保留予项目负责人。**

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

### 3.6 E-1 客户端 FPS 基线实测记录（2026-12-20 追加）

A-1 宿主 GPU 跑法（§十一-F）**验证有效**，客户端 FPS 基线完成实测：

| 验证项 | 结果 |
|---|---|
| 运行环境 | 宿主 Firefox 161.0 + RTX 2080 Mobile（NVRM 580.196.07）；脚手架真 3D 升级（25 建筑拉伸 30~150m 体块 + 35° 斜视相机，111 合成要素 SYNTHETIC 标注） |
| **fps_avg** | **141.2**（frames=18136 / visible_sec=128.4 / hidden_sec=0 / vis_changes=0） |
| 硬件加速确认 | 对 SwiftShader 软件渲染下限（~19fps）约 **7.4 倍**，GPU 管线成立；fps≈显示器刷新率上限（~144Hz） |
| Firefox 限制 | long_tasks=0 / js_heap=null（longtask 与 performance.memory 为 Chrome 独有 API，属预期非缺陷）；fcp_ms/navigation 因旧标签页续用失真，不采纳 |
| 留痕 | `tools/poc-loadtest/results-e1-client-fps-baseline-20261220/`（README 元数据 + 原始 CSV） |

注意事项：
- **定位**：轻载上限/合理性基线——百级合成要素不构成 GPU 压力，**不替代海量实测**；E-1 完整压测仍需 1M→10M 分级数据接入（GeoJSON 实体直载千万级不现实，或需 3D Tiles/矢量瓦片，方案待定）+ 并发阶梯执行；
- **采集工具升级**：metrics_collector.js 增可见性诊断（visible_sec/hidden_sec/vis_changes；fps 改按可见时长计）——此前一次 frames=0 系 Firefox 对后台标签页暂停 RAF 所致，诊断值证实本次采集全程前台可见；
- 剩余缺口：A-2 测试客户端 1~2 台（宿主 1 台已用）+ 海量分级压测执行；
- 详见 docs/39 §六.5。

### 3.7 E-1 海量档 M1/M2 服务端压测记录（2026-12-20 追加）

E-1 海量分级数据接入方案经 M0 冒烟验证后**落地为自建 3D Tiles 烘焙管线**（`gen_synthetic_data.py` → `gen_3dtiles.py` 路线 A 层级 b3dm → serve.py `/e1-tiles/` 分发），M1/M2 两锚点档服务端压测执行完毕：

| 档 | 数据量 | tileset 烘焙 | validator | 服务端压测关键结果 |
|---|---|---|---|---|
| **M1 anchor** | 1,489,973 条（149 万） | 124 叶 / 688MB / 64s | 0 错 0 警 0 信息 | 元数据 QPS 峰值 1417@50 并发→高并发平台 ~500；内容（5.27MB）~185 QPS ≈ **975MB/s**，全档 0 错误 |
| **M2 class3** | 10,238,533 条（**1024 万**） | 706 叶 / 5.6GB / 489s | 0 错 0 警 0 信息 | 元数据 QPS 峰值 1252@50 并发→高并发平台 ~430-500；内容（7.94MB）~90 QPS ≈ **713MB/s**，全档 0 错误 |

- **M1/M2 同构判读**：错误模式一致（高并发档连接级错误 14~125、`errors_http=0`，Python 线程模型连接队列饱和）、QPS 量级一致、内容 0 失败——**1024 万档分发管线本地基线稳定可用**；
- **口径限定**：单节点 serve.py + 回环、本地 PoC 硬件档，非生产级分发架构（生产应前置对象存储/CDN），**仅本地基线，不外推生产容量**；
- **留痕**：docs/39 §六.7（M1）/ §六.8（M2）+ `tools/poc-loadtest/results-e1-anchor-3dtiles-20261220/`、`results-e1-class3-3dtiles-20261220/`；
- **剩余缺口（2026-12-20 三更新）**：M2 class3 **客户端 FPS 已实测** fps_avg=143.3（宿主 Firefox 161 + RTX 2080 Mobile，3D Tiles 流式「视口内稳态帧率」口径、非全量同屏，docs/39 §六.9）；M1 anchor 档**经项目负责人裁决由更重载档覆盖、不单独实测**（负载严格低于 M2）；余 A-2 多客户端（1~2 台）；
- **治理边界**：达标阈值须与消费方共设（R-3），AI 不代判达标。

### 3.8 E-1 anchor/class3「只有地球」缺陷 · M4/Safari 阶段一复测记录（2026-12-20 傍晚追加）

**缺陷背景**：M4 上 Safari 打开脚手架 `?tileset=anchor` / `?tileset=class3` 档只有地球、无建筑模型（smoke 档正常）。初步诊断（headless Chrome + CDP 复现，引擎无关）：两档 tileset 内部节点无 content（生成器「纯遍历」设计）且 geometricError 按 ×0.25/层急衰，Cesium 细化停在无 content 的 depth-1 层（SSE < 阈值 16），含 b3dm 的叶子层未触达。操作清单见工作区 `M4-Safari复测清单-anchor-class3.md`（司南编制，数据栏留白待实测）。

**阶段一执行**（2026-12-20 18:10–18:37 CST）：执行授权——项目负责人确认「我当测试者，实测留记录，结论由负责人判」，由 AI 经授权驱动真机 Safari（Apple Events JS + 窗口截图 + performance 资源计数）代执行实测，探针脚本原样执行、输出原样抄录。

| 环境项 | 值 |
|---|---|
| 客户端 | Apple Mac mini（M4，型号 Mac16,10）· macOS 27.2.1 · Safari 27.2 · 屏幕 3440×1440 |
| 接入 | 局域网 → 宿主脚手架 192.168.1.69:8090（`BIND_HOST` 局域网绑定） |
| canvasH | 1175（anchor/class3 相同） |

**阶段一结果**（修复前）：

| 档位 | 目视 | .b3dm 请求数 | rootSSE | depth1SSE | 阈值 | 探针 verdict |
|---|---|---|---|---|---|---|
| smoke（对照） | 正常（蓝色拉伸建筑渲染，「就绪 · 3D Tiles」） | 1 | — | — | — | 对照通过 |
| anchor | 只有地球、无建筑 | 0 | **-23.78**（负值，原样记录） | 3.88 | 16 | 命中初步诊断（depth-1 SSE < 阈值，细化停在无 content 层） |
| class3 | 无建筑（灰色地球面铺满视口） | 0 | 36.48 | 5.35 | 16 | 命中初步诊断（同上） |

方法说明：.b3dm 计数取自页内 `performance.getEntriesByType('resource')` 按 `.b3dm` 子串过滤（等价网络面板）；rootGE=1000 / depth1GE=250 与 `gen_3dtiles.py` ×0.25 衰减公式吻合；截图证据 `reports/2026-12-20-phase1-{smoke,anchor,class3}.png`（测试执行端留存，未入库）。

**异常点源码核查（anchor rootSSE 负值，vendored Cesium.js 1.121 实读）**：
- SSE 公式含雾衰减扣减项：`SSE = [ge×drawingBufferHeight/(distanceToCamera×sseDenominator) − fog(distance,density)×factor] / pixelRatio`；`dynamicScreenSpaceError` **默认开启**（脚手架未覆写，src/ 实查无匹配），factor 默认 24，`fog(d,x)=1−exp(−(d·x)²)` 在本案相机距离下趋近 1；
- 故 **SSE 负值属设计内可能值**（下界 ≈ −24/pixelRatio），−23.78 非探针故障；
- **疑点（如实标记）**：anchor（−23.78）与 class3（+36.48）符号相反——两档若同处斜视位读取，anchor 相机更近、SSE 应更高而非更低，矛盾。最可能解释：anchor 探针读取时相机尚未到位（`setObliqueViewSphere` 在 `tileset.readyPromise` 之后才 `setView`，anchor 686.8MB 加载慢，或以「状态就绪」误判「加载完成」读到全球视角瞬态）。**此疑点不动摇缺陷结论**（class3 真机证据决定性；anchor 结构性病灶已在 headless 定距复现 + CDP 拦截因果验证 b3dm 0→40），但**阶段二探针须增加相机位置 + dpr 回读**以杜绝瞬态误读。

**记录一致性核查（2026-12-20 晚已闭环）**：M4 Mac mini **本就为 16GB 内存，阶段一记录可信**；「128GB」属另一台机器。项目负责人进一步确认：**A-2 smoke 实测（fps=82.2）确在 M4（16GB）执行**——A-2 留痕 README 原文「128GB」系笔误。已更正三处（均附更正留痕，实测数据不受影响）：① `results-e1-client-fps-macmini-smoke-20261220/README.md`（头部 + 环境表）；② docs/39 §6.10；③ 本文 §十一-11。

**项目负责人裁决（2026-12-20）**：
1. 阶段一验收：**有保留通过**——复现事实认可，前置条件为补做 anchor 档相机状态复核（探针带回读）后方可完整验收；
2. 修复方案方向：**ge 重调**（内部节点 geometricError 拉平；CDP 拦截已验证 anchor 默认视角 b3dm 0→40；已知副作用：概览视角即下钻较细叶、LOD 收益减弱，class3 5.6GB 档性能表现待实测评估）；
3. 落档：本记录入 docs/41 §3.8 并推送仓库。

**治理声明**：
- 本节为 AI 代录，**结论判定权在项目负责人**；阶段一数据为真机实测（非虚构），但 anchor 档负值瞬态疑点已如实标记、待复核；
- **连带影响（提请负责人复核，AI 不单方改 docs/39）**：M4 实测 canvasH=1175、depth1SSE 仅 3.88/5.35（远低于阈值 16）→ 宿主默认视角大概率 globe-only → 已落档 M2 class3 客户端基线 fps=143.3（docs/39 §六.9 / 本节 §3.7）之有效性存疑，其定性权在项目负责人；
- 阶段二（修复后复测）前置：**ge 重调已落地** `poc-env/e1-tilesets/`（本地 headless 验证 anchor b3dm 0→39 / class3 →60，留痕 `poc-env/e1-tilesets/backup-pre-gefix-20261220/PATCH-NOTE.md`）；anchor 相机状态复核**经项目负责人裁决（2026-12-20 晚）并入阶段二执行**（增强探针 camReady 门槛，见工作区复测清单 §3.1b）；复测任一步骤失败即停、如实上报；
- 追加式记录（append-only），不改动既有章节结论。

### 3.9 E-1 anchor/class3「只有地球」缺陷 · M4/Safari 阶段二复测记录（2026-12-20 晚追加）

**阶段二执行**（2026-12-20 23:05–23:15 CST，ge 重调落地后）：一键脚本 `run_phase2_m4.sh`（工作区交付，AppleScript 驱动 Safari + 探针载荷），测试者经项目负责人授权在 M4 Mac mini 侧以 AI 代执行；环境同阶段一（M4 16GB · macOS 27.2.1 · Safari 27.2 · 3440×1440 · 宿主脚手架 192.168.1.69:8090）。增强探针三档 `camReady` 全 true（pitch −35° 达标），本轮数值采信。测试者另抓 tileset.json 核验：depth-1 GE=1000、旧 250 急衰已消失，确认服务为新数据（缓存陈旧告警未触发）。

**阶段二结果**（修复后）：

| 档位 | 目视 | .b3dm | rootSSE | depth1SSE | depth1GE | 阈值 | 5s rAF 帧数 | 探针 verdict（原样摘要） |
|---|---|---|---|---|---|---|---|---|
| smoke（对照） | 正常 | 1 | — | null（无 depth-1，正常结构） | — | 16 | 521（≈104fps） | smoke 档属正常结构（根自带 content） |
| anchor | **建筑出现** | **124** | **51.3** | **30.12** | 1000 | 16 | 259（≈52fps） | depth-1 SSE 高于阈值（修复生效方向） |
| class3 | **建筑出现** | **137** | — | **21.38** | 1000 | 16 | 202（≈40fps） | 同上 |

性能侧写（如实记录）：smoke ≈104fps / anchor ≈52fps / class3 ≈40fps（5s rAF 换算，非 metrics_collector 长窗口径，作同口径横比可用）；class3 无崩溃、无浏览器无响应。

**相机复核闭环**（§3.8 疑点处置）：阶段一 anchor rootSSE=−23.78（负值，源码核查属雾衰减扣减设计内可能值）；阶段二 anchor rootSSE=**51.3 正值** + camReady=true → **支持「阶段一那轮 anchor 读取时相机未到位（全球视角瞬态）」推断**。阶段一数值原样保留、不追改。

**与本机预验证交叉核对**：anchor depth1SSE 本机 headless 29.12 vs M4 真机 30.12（画布高度/相机距离差异，均 > 阈值 16）；depth1GE 两侧均 1000；b3dm anchor 本机 14（headless 默认视角短稳定）vs M4 124=**全部 124 叶加载**——与 §3.8 裁决时已声明的副作用「ge 拉平 → LOD 收益减弱、概览视角即下钻较细叶」吻合；class3 本机 60 vs M4 137/706 叶——海量档空间范围大、流式细化仅触达视口内部分叶，符合流式渲染预期。

**执行侧申报（如实）**：① 测试者侧脚本两处小修（不碰测量语义）——`$tier（` 全角括号在 C locale 下被 bash 吃进变量名 → 全部 `$tier` 引用加 `${tier}` 花括号；AppleScript 读 js 补 `as «class utf8»` 防中文 verdict 乱码——**已同步回工作区母本 `run_phase2_m4.sh`**（bash -n 通过）；② 脚本自带 `screencapture` 无屏幕录制权限 → 目视截图改由 orca 补拍存证（测试执行端留存，未入库）；③ smoke .b3dm=1 属对照组正常（预期 >0）。

**项目负责人终裁（2026-12-20 晚，四项）**：
1. **「修复有效」正式确认**——阶段二记录落档本节并推送仓库；
2. **M2 class3 客户端基线 fps=143.3（docs/39 §6.9）定性存疑无效**——该基线测于修复前，缺陷已证引擎无关（headless Chrome 复现），其作为海量档客户端基线资格暂停；**ge 修复落地后由宿主侧（Firefox + RTX 2080）复测再行落账**（见下方待办）；原实测数值原样保留、不追改（docs/39 §6.9 定性更正注记同步，版本升 v1.9）；
3. **class3 ≈40fps 判不可接受，列入优化**——记录在案，后续优化方向（候选：LOD 策略回调 / 叶级 ge 分层 / 视口剔除强化等，具体方案另议）；本轮不启动实施；
4. **gen_3dtiles.py 生成器同步落地并推送**——`ge_of(depth, leaf)`：内部节点 ge 恒 = ge_root、叶节点维持 ×0.25/层衰减（下限 5.0），与手改补丁同口径；本地 300 栋合成样本验证通过（12 内部节点全 ge=1000、37 叶全符衰减公式），并与 anchor 补丁数据交叉核对一致——**§3.8 PATCH-NOTE 所载可复现性缺口闭合**（生成器输出 ≡ 补丁口径）。

**待办（新增）**：
- **T-1 宿主侧 class3 客户端 FPS 复测**（承接终裁 2）：前提已满足（ge 修复落地）；口径沿用 metrics_collector.js 长窗口 + 可见性诊断；执行侧=宿主桌面（AI 沙箱无 GPU 设备访问，A-1 跑法）；复测结果落账前须提请项目负责人确认。
- **T-2 class3 性能优化方案**（承接终裁 3）：候选方向已列，具体方案另议。

**治理声明**：本节为 AI 代录；上述四项裁决为项目负责人会话内裁决（2026-12-20 晚），AI 不代签、不代判达标；阶段二数据为真机实测（非虚构）；class3 ≈40fps 为单轮 5s rAF 快照口径，正式性能结论待复测；**wbs 2.1.2/2.1.3 状态不变**（保持 doing）。

### 3.10 T-1 宿主侧 class3 客户端 FPS 复测记录（ge 修复后·2026-12-21）

**执行**（2026-12-21 01:25 CST）：一键脚本 `run_t1_host_class3_fps.py`（工作区交付·geckodriver/WebDriver 直驱·纯 stdlib·缓存陈旧守卫 depth1GE=250 即中止）+ 宿主桌面执行（A-1 跑法·沙箱无 GPU 设备）。**首跑（01:06:40）中止根因**：geckodriver 临时 profile 建予宿主 /tmp（`/tmp/rust_mozprofilen0kngO`·实证存在含 user.js 3125B），而宿主 Firefox 为 snap 包装器（`/usr/bin/firefox`·2377B）·限定命名空间不可见宿主 /tmp → 弹「Profile Missing」；**修复**：官方 tarball 版 Firefox 161.0（archive.mozilla.org·87MB·Python tarfile 按归档 mode 解压）置 `~/poc-tools/firefox/` + wrapper `~/poc-tools/geckodriver-ff161`（geckodriver `-b/--binary` 旗标·沙箱 headless smoke 全绿：session 建立 + execute/sync 通）；复跑（01:25:09）全链路成功（geckodriver.log 实证 tarball 二进制在服）。

**结果**（class3 档·60s 窗口·metrics_collector 正式口径）：

| 项 | 值 |
|---|---|
| **fps_avg** | **112.5**（frames=6755 / 60.02s / visible=60 / hidden=0 / vis_changes=0） |
| 探针 | camReady=true · pitch −35° · depth1GE=**1000**（ge 修复在服·250 守卫未触发）· depth1SSE=21.95>16 |
| b3dm | 220 → 225（窗口内 +5·流式已收敛） |
| 数据有效性 | 可见性诊断通过；导航计时干净（fcp 95ms·load 468ms）；long_tasks=0 / js_heap=null 属 Firefox 预期 |

**判读**：宿主档 class3 ge 修复后**不在停顿区**（=轻载上限 141.2 的 79.7%·docs/39 §6.5）；M4 ≈40fps 系 5s rAF 快照弱机口径（本节 §3.9 原注「正式性能结论待复测」即指本轮）；本值替代 143.3 存疑基线之海量档客户端基线资格（docs/39 §6.11·v1.10）。

**治理声明**：本节为 AI 代录；复测为宿主 GPU 真实执行（非虚构）；落账与推送经项目负责人 2026-12-21 会话内确认；**T-2 优化范围（含帧率目标线设备档位）提请负责人随四项裁决一并复议**；**wbs 2.1.2/2.1.3 状态不变**（保持 doing）。

### 3.11 T-2 四项裁决记录与 P1 脚手架调优实现验证（2026-12-21）

**裁决（项目负责人 · 2026-12-21）**：针对 `class3性能优化方案-建议稿v0.1.md`（工作区交付·不入库）四项裁决，原话 **「P1 先按 SSE 16 定，其余你按常见做法先定」**——**裁决① P1 参数组合：`maximumScreenSpaceError` 固定为 16（负责人圈定·与原建议稿候选 24/32 不同，即维持 Cesium 默认细化阈值、依靠 skipLevelOfDetail 组合取得收益）**；其余项委托 AI 按常见做法先定，**负责人保留复核/否决权**。

**裁决记录（②③④受托代定 · 负责人保留复核/否决权）**：

| # | 事项 | 代定决定 | 依据（常见做法） |
|---|---|---|---|
| ① | P1 组合其余项 | `skipLevelOfDetail=true`；`resolutionScale=1.0`（Cesium 1.121 该属性不存在·`k in tileset` 守卫跳过·实际无效占位） | skipLevelOfDetail 为流式场景减少加载/细化层数的官方推荐项 |
| ② | 是否进 P2（缓衰+地板重烘焙） | **门控推进**：P1 先完成宿主侧验证闭环（帧率增益 + zoom 扫描无 globe-only 回归）→ 再 go/no-go 提请负责人复议 | 阶梯路线「每阶验证后再进下一阶」；重烘焙有结构性回归风险，P1 不足才动 |
| ③ | 帧率目标线 | **双档制**：宿主 class3 ≥60fps 硬线（**已达**：T-1 实测 112.5·§3.10）；M4 级客户端优化目标 ≥60fps、交互底线 ≥30fps；anchor 档由重载档覆盖、不单独设线 | 终裁 3 的 ≈40fps 系 M4 5s rAF 快照弱机口径；宿主 112.5 不在停顿区（=轻载上限 141.2 的 79.7%）→ 目标线按设备档位分层、口径不混用 |
| ④ | requestRenderMode 开关 | **不实现**（保持 FPS 测量口径纯净）；未来如需作为独立「演示模式」开关另议 | 按需渲染 idle 无帧可测，与压测协议冲突（建议稿 §二-C） |

**复议点（报负责人）**：终裁 3「≈40fps 不可接受」前提为 M4 5s 快照口径；宿主侧 T-1 实测 112.5（60s 长窗口）不在停顿区——③ 目标线据此按双档制设定，负责人如不认可可复议。

**P1 实现（脚手架 opt-in·缺省基线不变）**：`tools/poc-2d3d-scaffold/src/` 三文件——`config.js` 增 `resolveP1Opts()`（仅 URL `?p1=1` 启用·返回 `{maximumScreenSpaceError:16, skipLevelOfDetail:true, resolutionScale:1.0}`·CONFIG **顶层** `p1` 字段）；`engines.js` `create3D(..., tilesetOpts)`（`k in tileset` 守卫逐键写入）；`main.js` 传递 `CONFIG.p1` 并记录 `state.p1Opts`。**`?p1` 缺省时全默认参数，T-1/141.2/112.5 基线口径不受影响**。

**P1 机制验证（沙箱·2026-12-21）**：node CDP 双组对照（headless Chrome + SwiftShader·**机制验证非性能测量**）——**DEFAULT 组**：p1=null / skipLOD=false / mssE=16（Cesium 默认）/ b3dm 27→45（zoom 扫描）/ depth1GE=1000；**P1 组**（`?tileset=class3&p1=1`）：skipLOD=true 写入 / resScale 属性不存在守卫跳过 / b3dm 31→49 / depth1GE=1000 / depth1SSE=20.67>16 / camReady=true / 概览-中距-近距各 zoom 档 b3dm>0（**无 globe-only 回归**）。验证脚本 `verify_p1_scaffold.mjs`（工作区交付·不入库）。**P1 帧率增益待宿主 GPU 复测（可选·负责人回合），复测前不作性能结论**。

**治理声明**：本节为 AI 代录；裁决①SSE=16 为负责人圈定，②③④为受托代定（负责人保留复核/否决权·记录可复议）；P1 验证为沙箱机制验证（非性能测量·不虚构帧率数字）；**P1 帧率增益待宿主复测后再作终判**；**wbs 2.1.2/2.1.3 状态不变**（保持 doing）。

### 3.12 T-2 裁决① P1 调优宿主帧率增益复测记录（2026-12-21）

**执行**（2026-12-21 08:30 / 08:42 CST·宿主桌面）：一键脚本 `run_p1_host_class3_fps.py`（工作区交付·T-1 同协议改造·WebDriver 直驱）+ 宿主桌面执行（A-1 跑法）。P1 组 `?tileset=class3&p1=1`（08:30:02）与当日对照组 `?tileset=class3`（08:42:05·默认参数·反向断言），各 60s 窗口。**脚本新增 P1 开关断言**：p1 组要求 `state.p1Opts.skipLevelOfDetail===true` 且 `tileset.skipLevelOfDetail===true` 方放行（防「名义 P1、实际基线」假增益）；对照组反向断言 p1Opts=null。沙箱 headless 冒烟先行验证链路全绿。

**三方对照结果**（metrics_collector 可见时长口径·门槛全绿）：

| 轮次 | 参数 | fps_avg | frames/60s | 断言 | b3dm |
|---|---|---|---|---|---|
| T-1（§3.10·昨日 01:25） | 默认 | 112.5 | 6755 | — | 220→225 |
| **P1 组（今日 08:30）** | SSE=16+skipLOD | **115.0** | 6903 | P1 断言过 | 225→225 |
| **对照组（今日 08:42）** | 默认 | **122.4** | 7344 | 对照断言过 | 225→225 |

两组 depth1GE=1000、depth1SSE=21.95>16、camReady=true、可见性诊断通过（hidden=0/vis_changes=0）；GPU 显存 927/939 MiB。

**判读**（仅事实归纳·不作达标判定）：
1. **P1 帧率增益在宿主 class3 档不可分辨于噪声**：两次默认参数运行（T-1 112.5 / 对照 122.4）差 **9.9fps（8.8%）**=本机单跑复现**噪声底**；P1 组 115.0 **落于 [112.5, 122.4] 区间内**、与基线参数不可区分（P1 vs 对照 −7.4fps、P1 vs T-1 +2.5fps，均在噪声底以内）。
2. **与「宿主 class3 不在停顿区」一致**（§3.10 判读）：112.5 已达轻载上限 141.2 的 79.7%，无提升空间；skipLevelOfDetail 针对 M4/弱机停顿场景（§3.9 终裁 3 ≈40fps），宿主档无用武之地。
3. **局限**：各档 n=1、无真方差；噪声底为经验差非统计置信区间；P1 先于对照组、不能完全排除次序效应（两组 b3dm 均收敛 225，影响有限）。
4. **P1 真正判别场景在 M4/弱机档**：M4 class3 ≈40fps（5s rAF 快照）为 P1 设计目标场景。**M4 档 P1 复测已安排**——测试包 `run_p1_m4.sh`（工作区交付·AppleScript 驱动 Safari·class3 基线 vs p1=1 同日 A/B·5s rAF 帧数÷5 口径与 ≈40fps 基线可比 + P1 断言 + 缓存守卫），**待 Mac 侧实测**（本 Linux 沙箱无法驱动 M4：SSH 22 关闭·无 Apple Events·§3.9 阶段二亦系 Mac 侧执行后回传），测试者执行回传后再行落账。

**留痕**：`tools/poc-loadtest/results-e1-class3-fps-p1-20261221-083002/`（P1 组）+ `results-e1-class3-fps-base-ctl-20261221-084205/`（对照组）。

**治理声明**：本节为 AI 代录；两组为宿主 GPU 真实执行（非虚构）；项目负责人 2026-12-21 会话内指示「对照组也跑、跟 112.5 比」并请将结论写入；**M4 档复测未执行·结论待回传后补记**；**wbs 2.1.2/2.1.3 状态不变**（保持 doing）。

### 3.13 T-2 裁决① P1 调优 M4/弱机档帧率增益复测记录（2026-12-21）

**执行**（2026-12-21 10:44~10:45 CST·M4 Mac mini 桌面·测试者执行回传）：测试包 `run_p1_m4.sh`（工作区交付·AppleScript 驱动 Safari·class3 基线 vs p1=1 同日 A/B·5s rAF 帧率口径与 §3.9 终裁 3 ≈40fps 基线可比 + P1 开关断言 + depth1GE 缓存守卫 + 截图留证）；本沙箱无法驱动 M4（SSH 22 关闭·无 Apple Events），执行前本机 CDP 对测试包 5 段 JS 载荷 base+p1 双变体预验证全链路绿（`validate_p1_m4_payloads.mjs`·VERIFY-DONE-ALL-PASS）。测试者按《M4-P1复测-测试者执行说明.md》执行回传，包核验完整（log + js 载荷 + 双截图）。

**实测结果**（Mac16,10 · 16GB · macOS 27.2.1 · Safari 27.2·门槛全绿）：

| 轮次 | 参数 | fps（5s rAF） | frames/elapsed | 断言 | b3dm | canvasH |
|---|---|---|---|---|---|---|
| base | 默认 | **41.3** | 215/5.2s | 基线断言过 | 140 | 1137 |
| **p1** | SSE=16+skipLOD | **40.7** | 212/5.21s | P1 断言过 | 143 | 1175 |

两轮 depth1GE=1000（ge 修复 tileset 在服）·camReady=true·threshold=16；双轮截图确认场景真实渲染。

**判读**（仅事实归纳·不作达标判定）：
1. **P1 增益在 M4 档≈0（−0.6fps / −1.5%）**：结合 §3.12 宿主档「不可分辨于噪声」，P1 在两档稳态口径下均无可测增益。
2. **M4 基线可复现**：前序 ≈40fps（202 帧/5s）vs 本轮 base 41.3（跨日漂移 ~±1-2fps），本轮两轮差 0.6fps 远低于噪声带 → 无增益结论稳健。
3. **机制假说**：稳态 b3dm 140≈143 两轮收敛一致 → skipLevelOfDetail 稳态无级可跳；其受益域为加载期收敛/popping 抑制，5s 稳态窗口（ready 后稳定 10s）避开受益域；M4 ~40fps 上限可能不卡在 tile 精化算力。
4. **环境微差**：canvasH 两轮差 ~3%；P1 轮截图有 WebKitNotice 系统对话框悬浮（base 无）；Web Inspector 两轮均开（开销一致·对比有效·绝对值属「带 Inspector」口径）。
5. **帧率目标线对照（T-2 ③ 双档制）**：M4 ~41fps = ≥30 底线已达、<60 目标未达；P1 路径已证不通，冲 60 之优化手段（减要素/降分辨率/服务端预简化等）留负责人另议。

**留痕**：`tools/poc-loadtest/results-p1-m4-20261221/`（log + js + 双截图）；测试包与说明：工作区 `run_p1_m4.sh` + 《M4-P1复测-测试者执行说明.md》；本机预验证 `validate_p1_m4_payloads.mjs`。

**治理声明**：本节为 AI 代录；M4/Safari 为真实执行（测试者回传·非虚构）；项目负责人 2026-12-21 会话内确认落档报告并推送；**wbs 2.1.2/2.1.3 状态不变**（保持 doing）。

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
| H-6 | 测试客户端 2~3 台 + 真实 GPU | E-1 | **部分就绪**：真实 GPU 渲染环境经宿主跑法解除——**2026-12-20 客户端 FPS 基线实测通过**（宿主 Firefox 161 + RTX 2080 Mobile，fps_avg=141.2 轻载上限基线，对 SwiftShader 下限 ~7.4 倍，见 §3.6/docs/39 §六.5）；测试客户端：**两台已实测**（宿主 Firefox 161 + Mac mini M4/Safari 27.2 smoke 基线 82.2，负责人确认 Safari 计入第二客户端，见 §十一-A/docs/39 §六.10），满足「2~3 台」下限、是否补第 3 台由负责人酌情 | 项目组（余量是否补第 3 台由负责人酌情） | 2026-12-20 |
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
> 8. **（2026-12-20 追加）E-1 客户端 FPS 基线实测（A-1 解锁）**：宿主 Firefox 161 + RTX 2080 Mobile 实测 fps_avg=141.2（frames=18136 / visible_sec=128.4 / hidden_sec=0；轻载上限基线，111 合成要素 SYNTHETIC 标注，对 SwiftShader 软件渲染下限 ~19fps 约 7.4 倍）；留痕 `tools/poc-loadtest/results-e1-client-fps-baseline-20261220/`；metrics_collector.js 增可见性诊断（visible_sec/hidden_sec/vis_changes，fps 按可见时长计）。H-6 真实 GPU 缺口经宿主跑法解除；剩余缺口：A-2 多客户端（余 1~2 台）+ 1M→10M 分级压测（海量数据接入方案待定）。**2026-12-20 项目负责人确认回写**；wbs 状态不变，E-1 完整压测维持「待 PoC 环境」口径。详见 §3.6 / docs/39 §六.5。
> 9. **（2026-12-20 追加）E-1 海量档 M1/M2 服务端压测执行**：海量数据接入方案落地为自建 3D Tiles 烘焙管线（gen_synthetic_data.py → gen_3dtiles.py 路线 A → serve.py /e1-tiles/ 分发）；**M1 anchor 149 万**（124 叶/688MB，validator 0 错，元数据 QPS 峰值 1417、内容 ~185 QPS ≈ 975MB/s、全档 0 错误）与 **M2 class3 1024 万**（706 叶/5.6GB，validator 0 错，元数据 QPS 峰值 1252、内容 ~90 QPS ≈ 713MB/s、全档 0 错误）两锚点档服务端压测执行完毕，M1/M2 同构、1024 万档分发管线本地基线稳定可用；脚手架增 `?tileset=anchor/class3` 档位切换（config.js resolveTilesetUrl，白名单防注入）。口径限定：单节点+回环、非生产架构、仅本地基线不外推；剩余缺口 M1/M2 档客户端 FPS + A-2 多客户端。**AI 代录，达标判定留与消费方共设（R-3），wbs 状态不变**。详见 §3.7 / docs/39 §六.7/§六.8。
> 10. **（2026-12-20 追加）E-1 海量档 M2 客户端 FPS 实测 + glTF 朝向缺陷修复**：M2 class3 客户端 FPS 宿主 Firefox 161 + RTX 2080 Mobile 实测 **fps_avg=143.3**（frames=7876 / visible_sec=55 / hidden_sec=0；3D Tiles 流式「视口内稳态帧率」口径 ≈ 刷新率上限、非全量同屏，留痕 `tools/poc-loadtest/results-e1-class3-client-fps-20261220/`）；M1 anchor 档经项目负责人裁决由更重载档覆盖、不单独实测；**glTF Y-up 建筑「躺倒」缺陷**经 tileset `asset.gltfUpAxis="Z"` 修复（根因：3D Tiles 规范内嵌 glTF 默认按 Y-up 解读、Cesium 套用 transform 前施加隐藏旋转；生成侧 ECEF 大地高复核本已竖立），三档（smoke/anchor/class3）重烘焙、validator 0 错、项目负责人目视确认竖立贴地（docs/39 §六.6 初判更正 + §六.9 + §七 缺陷 #8）。**AI 代录，达标判定留与消费方共设（R-3），wbs 状态不变**。详见 docs/39 §六.9。
> 11. **（2026-12-20 追加）E-1 A-2 第二客户端（Mac mini M4 · Safari）smoke 轻载档客户端 FPS 实测**：Mac mini M4（16GB 统一内存〔2026-12-20 晚更正，原误记 128GB，项目负责人确认〕）· Safari 27.2（Metal/ANGLE 硬件加速）经局域网（192.168.1.69:8090，rtt ≈3.3ms）实测 **fps_avg=82.2**（frames=3004 / visible_sec=36.5 / hidden_sec=0；smoke 为最轻档→M4「轻载/链路验证」基线、非 GPU 压力测试，与宿主 141.2/143.3 不直接可比，留痕 `tools/poc-loadtest/results-e1-client-fps-macmini-smoke-20261220/`）；项目负责人确认 **Safari 计入 A-2 第二客户端**，A-2 客户端数=2（宿主 + Mac mini）满足「2~3 台」下限；js_heap/long_tasks null/0 系 Safari 无该 API（预期）。**AI 代录，是否补第 3 台与达标判定留项目负责人，wbs 状态不变**。详见 §十一-A / docs/39 §六.10。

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
| A-1 | **真实 GPU 渲染环境**——**2026-12-19 诊断更正**：本机 RTX 2080 Mobile **宿主驱动已加载可用**（NVRM 580.196.07，GPU 已注册 `/proc/driver/nvidia/gpus/0000:01:00.0`），**无需重装驱动**；真正卡点为 **AI 沙箱无 GPU 设备访问**（无 `/dev/nvidia*` 节点、零权限 CapEff=0 + Seccomp=2）。解法=**宿主桌面环境跑 FPS 测试**（或宿主侧为沙箱开 GPU 透传），详见 §十一-F。现 SwiftShader 软件渲染 fps 19.1 仅下限。**2026-12-20 宿主跑法验证有效（已解锁）**：客户端 FPS 基线实测 fps_avg=141.2（轻载上限基线，对软件渲染下限 ~7.4 倍，见 §3.6/docs/39 §六.5）；海量档压测仍须宿主/云环境执行 | E-1 | 项目组（宿主跑测试跑法已验证） | 否（客户端 FPS 基线已实测；多客户端 A-2 仍缺） |
| A-2 | **测试客户端 2~3 台**（Chrome/Firefox/Edge 主流版本）——**2026-12-20 进展**：宿主笔记本（Firefox 161）第 1 台（基线 141.2 / class3 143.3，§3.6/docs/39 §六.5/§六.9）；**Mac mini M4（Safari 27.2，smoke 基线 82.2）第 2 台、项目负责人确认 Safari 计入**（Safari 亦主流 WebGL2 硬件加速客户端，docs/39 §六.10）→ **客户端数=2，满足「2~3 台」下限**；是否补第 3 台或要求 Chrome/Firefox/Edge 补测由负责人酌情 | E-1 | 项目组 | 否（两台已实测、满足下限；余量是否补第 3 台由负责人酌情） |
| A-3 | **Ⅲ级数据库服务器**（H-2，32C128G）——Ⅲ级体量点云导入/查询基线。**2026-12-19 项目负责人确认单节点**（PoC 目标为Ⅲ级体量容量验证、非高可用切换，不做主备）；云租赁 ECS 单节点见 §十一-F。**2026-12-21 晚进展**：.200（192.168.10.200）经 apt 装入 PG 18.7 + PostGIS 3.6.2 + pgpointcloud 1.2.5 + plpython3u，poc 角色/matrixspace_poc 库建妥、LAN 监听开、沙箱连接实测 OK（§十一-H）——硬件/环境侧缺口已解；余 C-3 体量画像确认 + 小体量探针执行 | E-3 | 项目组 | 否（环境已就绪；Ⅲ级体量基线执行待 C-3） |
| A-4 | **对象存储容量 ≥200GB + 内网带宽 ≥1Gbps**（H-3/H-4，目标环境档）——100GB 级 3D Tiles。**2026-12-21 晚进展**：NAS（192.168.10.100·零刻 ME Mini·有线链路实测 1Gbps·/vol1 空闲 2.9T）部署 SeaweedFS 4.58，s3-baseline 四档复测全 0 错误（大对象档 ~100MB/s）——H-3/H-4/S-4 三门槛实测证据齐备，三态建议=达标（LAN 口径·非云目标环境），待负责人确认（§十一-H）；若确认云租赁可整体取消 | E-2 | 项目组（目标环境） | 否（NAS 替代证据齐备·待负责人判定） |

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
2. **A-1 宿主 GPU 环境跑 FPS + A-2 测试客户端** → 解锁 E-1 客户端 FPS + 1M→10M 分级压测（A-1 宿主驱动已加载无需重装，宿主跑法见 §十一-F）。**（2026-12-20 进度：客户端 FPS 基线已实测 141.2、A-1 解锁，见 §3.6；海量数据接入方案落地为自建 3D Tiles 烘焙管线，M1/M2 服务端压测完毕，M2 class3 客户端 FPS 实测 143.3（M1 经裁决由重载档覆盖），见 §3.7 / docs/39 §六.7~6.9；余 A-2 多客户端 1~2 台）**；
3. **A-3 Ⅲ级数据库服务器 + A-4 对象存储容量/带宽** → 解锁 E-3 Ⅲ级体量基线 + E-2 100GB 级；
4. 每项补测完成：留痕 `tools/results/` → 回写 docs/39 → 提请项目负责人确认子任务状态（AI 不代签）。

### F. 云租赁落地方案（2026-12-19 项目负责人确认：走云租赁路线）

> A 类硬阻塞资源（A-1~A-4）经项目负责人 2026-12-19 拍板**走云租赁**（不买硬件）。确认口径：**阿里云单平台 + 全程按量付费**；数据库服务器**单节点**（不做主备）；A-1 用**宿主驱动跑法**（见下）。价格为 2026-12 行情，实际下单以官网活动价为准。

**平台选型结论**：**阿里云单平台**性价比最高——① OSS 单价三大云最低（0.09 < 华为 0.099 < 腾讯 0.118 元/GB/月）；② ECS↔OSS 同地域内网流量**免费**（100GB 级 3D Tiles 来回传仅此一项省数百元）；③ 单账号/单账单/单控制台，短周期 PoC 最省心。

| 资源 | 推荐产品/规格 | 单价（按量，2026-12） | 配置决策 |
|---|---|---|---|
| A-3 数据库服务器 | ECS 通用型 g8i 32核128G + ESSD 云盘 | 约 8 元/时/台 | **单节点**（不做主备，PoC 目标为容量验证非高可用）；AMD 版（g8a）再省 5~15% |
| A-4 对象存储 | OSS 标准存储 200GB（与 ECS 同地域） | 0.09 元/GB/月 ≈ 18 元/月 | 同地域=内网流量免费；内网带宽 ≥1Gbps 达标 |
| A-1/A-2 渲染客户端 | **宿主 GPU（首选）** 或 无影云电脑·图形型 8核16G/4G显存 | 宿主=0 元；无影约 2 元/时/台 | 见「A-1 宿主跑法」 |

**A-1 宿主跑法（重要更正，2026-12-19 诊断）**：
- 本机 RTX 2080 Mobile **宿主 NVIDIA 驱动已加载可用**（NVRM 580.196.07，`/proc/driver/nvidia/gpus/0000:01:00.0` 已注册），**无需重装驱动**；
- 卡点为 **AI 沙箱无 GPU 设备访问**（无 `/dev/nvidia*` 节点、零权限 CapEff=0 + Seccomp=2），故沙箱内 `nvidia-smi` 报「无法与驱动通信」——非驱动未装，是沙箱看不见显卡；
- 正确姿势：**在宿主桌面环境跑 FPS 测试**（宿主开普通终端先 `nvidia-smi` 验证 → 启动浏览器 + 3D 场景 poc-2d3d-scaffold/metrics_collector.js 测真实 GPU FPS）；若要 AI 直接跑，需宿主侧为 WorkBuddy 沙箱开 GPU 设备访问（挂 `/dev/nvidia*` + 权限），属宿主配置动作；
- **成本 ≈ 0**（GPU 与驱动俱在），为 A-1 最省路径。

**费用估算（假设 5~10 测试日、每日实际用 6~8 小时，非 7×24 挂租）**：

| 项 | 用量假设 | 估算 |
|---|---|---|
| ECS 32C128G ×1（单节点） | 40~80 小时 × 8 元 | 320~640 元 |
| OSS 200GB | 约 1 个月 | ≈18 元 |
| A-1 渲染客户端 | 宿主跑法 | ≈0 元（无影备选 20~40 时 × 2 元 ≈ 40~80 元） |
| **合计** | | **约 350~700 元** |

> 对比：若做主备，ECS 成本 ×2（约 640~1280 元）；项目负责人已确认**单节点**，省一半。

**合规提示（政务项目）**：PoC 用合成/非敏感数据，**商业公有云做验证环境无问题、且最省**；若本项目后续有**信创/政务云硬性要求**（数据不出省、国产化芯片），生产环境应走天翼云/移动云/华为云信创版——该类云偏长期生产、价格更高，**不适合短期 PoC**。建议口径：**PoC 验证用商业云，生产环境按信创要求落政务云**（记为决策提示，供项目负责人参考）。

**获取方式提示**：云租赁为**项目组人工动作**（账号开通/实名/付费，docs/37 §八责任划分）；本方案不替代资源就绪确认；资源到位后回填 docs/37 §七，再按 §三~§六 方案执行。

### G. 局域网替代资源评估（192.168.1.200 · 2026-12-21 追加）

> 缘起：项目负责人给出 192.168.1.200 并问「够用吗」；AI 探测 + 规格回读（负责人贴回）后三态评估如下。**记录为 AI 代录，口径确认保留予项目负责人。**

**探测与规格**（2026-12-21 12:1x）：ping 可达 RTT ~3.4ms；SSH OpenSSH 10.2p1 / Ubuntu 26.04.1 LTS；8080 被 Python BaseHTTP「Halogen Console」占用（后续布服务须避开）；规格 32 核 / 122G 内存（评估时点 used 64G · available 58G）/ 系统盘 984G **空闲仅 196G（80% 已用）** / 网络 **WiFi 在服、双有线口 NO-CARRIER（网线未插）**。

**三态评估**：

| 角色 | 判定 | 依据与约束 |
|---|---|---|
| A 常规环境构建机（B-1/B-2） | **达标** | 32C/122G/真实 Ubuntu 编译余量充足（deps-stage + 产物 <50G）；避开 8080 |
| B-A3 Ⅲ级体量点云基线 | **有条件达标** | 核数/内存名义达标（32C/122G）；约束①评估时点内存被占——**负责人确认停其他应用可释放 64G → 前提可解除**；②C-3 Ⅲ级体量画像未确认，须先小体量 `--points` 探针再外推；③口径须标「局域网工作站替代、非云目标环境」 |
| B-A4 100GB 级对象存储 | **不达标** | 196G 空闲装不下 200GB bucket + 100GB 级 tiles + 索引余量；WiFi 口径不满足内网 ≥1Gbps（有线口未插线） |

**拆分决策**（口径假设：按 A + B 拆分推进——A-3 上 .200、A-4 留云；若实际意图仅 A，本节 A-3 部分作废、构建机结论不受影响）：
1. B-1/B-2 → .200 执行（`tools/poc-normal-env/prep_build_env.sh` 构建角色准备）；
2. A-3 → .200 可执行（前提：停他应用释放内存 / C-3 体量先探针 / 口径标注），见 `tools/poc-cloud-prep/lan200_env.sh.example` + 其 README「局域网替代口径」节；
3. A-4 → 留云 OSS 租赁；若迁 .200 条件为插回有线 + 外置大盘（盘清理仅出扫描报告、不动手）。

> 关联文档：docs/39 §六（E 项定义）/ docs/37（环境需求清单）/ docs/36（PoC 任务分解）/ docs/38（架构定稿，补测回写对象）/ docs/33 §八（Ⅲ级设计基线）。

### H. 网段迁移与 NAS A-4 对象存储部署（192.168.10.x · 2026-12-21 晚追加）

> 缘起：项目负责人将局域网段由 192.168.1.x 迁至 **192.168.10.0/24**（PoC 独占、保证无其他业务干扰；旧段 .69/.200 全部作废），并宣布数据库服务器（192.168.10.200）与 NAS（192.168.10.100·零刻 ME Mini·fnOS）全部就绪，授权 AI 直接上手部署 A-3/A-4 环境（路 B）。SSH 密钥通道已建立（ed25519·沙箱侧 id_ms_poc；密码仅一次性用于装公钥，未落文件/记忆/文档）。

**H.1 .200 数据库服务器（A-3 角色）——PG 栈安装完成（实测）**：
- Ubuntu 26.04.1 LTS / 32 核 / 122Gi 内存（available ~70Gi）/ 系统盘 984G 空闲 195G；
- apt 安装：PostgreSQL **18.7** + PostGIS **3.6.2** + pgpointcloud **1.2.5** + plpython3u——Ubuntu 26.04 包名口径：`postgresql-18-postgis-3` / `postgresql-18-pointcloud` / `postgresql-plpython3-18`（`ecs_setup.sh` 已同步适配兼容名）；
- `poc` 角色 + `matrixspace_poc` 库建妥；`listen_addresses` 开至 192.168.10.200，pg_hba 放行 192.168.10.0/24（scram-sha-256）；
- **沙箱侧实测**：psycopg2 登录 + 写探针 OK，四扩展齐备（plpgsql / plpython3u / pointcloud / postgis）；
- 余项：**Ⅲ级体量基线未执行**——C-3 体量画像未确认，先小体量 `--points` 探针实测单点成本再外推（约束不变）；盘空闲 195G，执行前 `df` 预估、超限即停。

**H.2 .100 NAS（A-4 角色）——SeaweedFS 4.58 部署完成（实测）**：
- 门槛实测：**有线** enp2s0 UP 承载活动默认路由、链路协商 **1Gbps**（满足 ≥1Gbps 门槛；网卡硬件规格 2.5G、对端端口协商 1G）；**/vol1 空闲 2.9T**（H-3 基线档 ≥200GB 有 15 倍余量、全幅档 1~2TB 亦容得下）；
- 部署形态：**SeaweedFS 4.58 二进制直装**（md5 与 E-4 本地基线一致 `fd1b37b2…`，保证横比），数据根 `/vol1/seaweedfs/data`，四进程（master 9333 / volume 8080 / filer 8888 / **s3 8333**），systemd `seaweedfs.service` 开机自启；S3 凭据仅落 NAS 本机 `conf/s3-identity.json`（600·不入库·不入记忆）；
- **fnOS 坑记录**：/vol1 新建目录默认权限 000，weed master/volume 因 `-mdir 不可写` 拒启——chmod 755 修正 + 启动脚本头部显式 `umask 022` 后全正常（已写入 tools README 坑记录）；
- **s3-baseline 四档复测**（沙箱 → .100:8333·合成载荷 seed=42·并发 4·2026-12-21 晚）：

| 档 | put ops/s | put MB/s | put p50 | get ops/s | get MB/s | get p50 | 错误 |
|---|---|---|---|---|---|---|---|
| 64KB×1000 | 373.1 | 23.32 | 10.42ms | 736.7 | 46.05 | 4.98ms | 0 |
| 1MB×200 | 90.9 | 90.95 | 44.09ms | 108.4 | 108.38 | 38.06ms | 0 |
| 16MB×40 | 6.3 | 101.47 | 648.16ms | 6.9 | 110.63 | 479.72ms | 0 |
| 128MB×8 | 0.8 | 97.74 | 5125.57ms | 0.8 | 103.46 | 4859.72ms | 0 |

  留痕：工作区 `results-nas-e4-20261221-233944/`（4 JSON + 4 CSV）。大对象吞吐稳态 ~100MB/s（≈800Mbps，符合 1Gbps 有线单流预期）；**合成数据仅验证机制/链路/容量，不替代真实数据样本（C-3）与生产性能**。

**H.3 A-4 三态建议（AI 代录·待项目负责人确认）**：

| 门槛 | 要求 | NAS 实测 | 建议 |
|---|---|---|---|
| H-3 容量 | ≥200GB 可用（基线档）/ 1~2TB（全幅档） | /vol1 空闲 2.9T | 达标 |
| H-4 内网 | ≥1Gbps 有线 | 链路协商 1Gbps + 四档实测 ~100MB/s | 达标 |
| S-4 S3 端点 | S3 兼容（SeaweedFS 首选） | SeaweedFS 4.58 · :8333 · 四档全 0 错误 | 达标 |

> **建议 = A-4（NAS 替代口径）达标**；口径约束同 §十一-G：报告须标「局域网替代、非云目标环境」。若建议获确认：**云租赁（§十一-F）可整体取消**（A-3=.200 已装、A-4=.100 已部署，均不依赖云），100GB 级 3D Tiles 实载（E-2）可在 NAS 执行；若负责人判定 NAS 口径不足以替代目标环境，云租赁路径不变。

**H.4 对其他文档/工具的影响**：
- 本文所有「192.168.1.200」均为历史评估记录（§十一-G），现地址 **192.168.10.200**；宿主（旧 192.168.1.69）现 **192.168.10.12**——serve.py 脚手架尚未在新段重启（后续 FPS 复测前置，重启须用户确认）；
- `tools/poc-cloud-prep/lan200_env.sh.example`、其 README、`tools/poc-normal-env/prep_build_env.sh` IP 已同步至 192.168.10.x；`ecs_setup.sh` 已适配 Ubuntu 26.04 包名（postgis-3 / pointcloud / plpython3 兼容名）；
- docs/39 暂不动（E-4 NAS 复测结果待负责人确认后回写）。
