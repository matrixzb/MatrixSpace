# 15 · 开源 GIS 平台盘点与能力矩阵

> 版本 v1.0 ｜ 2026-12-17 ｜ 编制：司南（AI 产品经理）｜ 对应任务：WBS 1.2.1
>
> 上游依据：`docs/14-技术调研计划与提纲.md` §三（桌面调研 + 能力矩阵法）、§四（8 评估维度，许可证合规为一票否决项）。
> 数据核验声明：本报告所有 star 数、许可证、发布与活跃数据均于 **2026-12-17** 经 GitHub API 与仓库 LICENSE 原文实查；功能描述以各项目官方仓库/文档为准；未经核实项一律标注"**待验证**"。

## 一、定位与方法

1. **本报告是平台级盘点**，回答"有哪些开源 GIS 平台可参照、可复用、可组合，能力边界与许可证红线在哪里"。与 `docs/01-技术架构与开源选型.md` 的**组件级选型**（CesiumJS/MapLibre/GeoServer/PostGIS/MinIO/GDAL 等）互补，不重复、不推翻组件结论。
2. **评估口径**沿用 docs/14 §四 8 维度：功能完备度 / 性能与扩展性 / 许可证合规（一票否决）/ 能力可复用性 / 信创兼容 / 社区健康度 / 集成成本 / 安全治理。
3. **项目定位约束**（docs/10 v1.0 基线、docs/14 §一）：通用型公共 GIS 平台（"平台中的平台"），以**能力可复用、可组装**为核心判据；5 类参照应用仅作复用验证参照。

## 二、候选盘点总览

### A 类 · 平台级候选（12 项，进入能力矩阵）

| # | 平台 | 仓库 | 定位 | 主语言 | 许可证（实查） | Star | 最新 Release | 最近推送 |
|---|---|---|---|---|---|---|---|---|
| 1 | GeoNode | GeoNode/geonode | 空间数据管理门户：目录/元数据/上传共享/OGC 服务发布 | Python(Django) | **GPL-2.0+**（LICENSE 原文） | 1,744 | 5.1.1（2026-10-22） | 2026-12-16 |
| 2 | MapStore2 | geosolutions-it/MapStore2 | Web GIS 客户端平台：地图/仪表板/Geostory，Cesium 3D 支持 | JavaScript | BSD-2-Clause（LICENSE.txt 两条件原文；GitHub 标 Other 因附额外声明） | 685 | v2026.03.01（2026-12-02） | 2026-12-16 |
| 3 | QGIS / QGIS Server | qgis/QGIS | 桌面 GIS 全家桶 + OGC 服务端（WMS/WFS/WCS 等） | C++ | **GPL-2.0**（COPYING 原文） | 15,014 | 3.44.16（2026-11-20） | 2026-12-16 |
| 4 | GeoServer | geoserver/geoserver | OGC 地图服务事实标准（WMS/WMTS/WFS/WCS/WPS） | Java | **GPL-2.0**（LICENSE.md 原文） | 4,514 | 3.0.3（2026-12-16） | 2026-12-16 |
| 5 | deegree3 | deegree/deegree3 | Java OGC 套件（OGC 服务 + 元数据 + OGC API 扩展） | Java | **LGPL-2.1**（GitHub 识别） | 170 | 3.6.17（2026-12-09） | 2026-12-11 |
| 6 | pygeoapi | geopython/pygeoapi | OGC API 套件（Features/Coverages/Tiles…）参考实现服务端 | Python | **MIT** | 635 | 0.25.0（2026-12-12） | 2026-12-14 |
| 7 | TerriaJS / TerriaMap | TerriaJS/terriajs | 目录驱动的 2D/3D 数据平台（Cesium 内核），政务目录范式 | TypeScript | **Apache-2.0** | 1,419 / 397 | 无正式 Release（以 tag 发版，**待验证**） | 2026-12-16 |
| 8 | GeoNetwork | geonetwork/core-geonetwork | 空间数据元数据目录（ISO 19115/19139、CSW、INSPIRE） | Java | **GPL-2.0** | 523 | 4.4.13（2026-11-16） | 2026-12-16 |
| 9 | Mapbender | mapbender/mapbender | 地理空间 Web 制图框架（geoportal 组装） | PHP | **MIT** | 107 | — | 2026-10-21 |
| 10 | TileServer GL | maptiler/tileserver-gl | 矢量/栅格瓦片服务（MapLibre Native 服务端渲染，WMTS 等） | JavaScript | **BSD-2-Clause**（LICENSE.md 原文） | 2,933 | v5.8.0（2026-12-16） | 2026-12-16 |
| 11 | maptalks.js | maptalks/maptalks.js | 国产轻量 2D/3D 一体化 JS 地图库（插件化） | JavaScript | **MIT**（package.json） | 4,541 | maptalks-gpu@0.126.0（2026-10-20） | 2026-11-02 |
| 12 | Mars3D | marsgis/mars3d | 国产 Cesium 基座二三维一体化可视化平台（火星科技） | JavaScript | **双重授权**：Apache-2.0 + 附加署名条款（免费版强制保留 Logo 与 F12 控制台版权信息，去除须购商业授权——LICENSE 原文） | 1,091 | — | 2026-11-29 |

### B 类 · 渲染引擎（docs/01 已选定，此处仅列实查基线，不重复评估）

| 引擎 | 仓库 | 许可证（实查） | Star | 最新 Release | 备注 |
|---|---|---|---|---|---|
| CesiumJS | CesiumGS/cesium | **Apache-2.0** | 16,063 | 1.148.1（2026-12-02） | 三维地球/3D Tiles 事实标准；docs/01 §2.1 已选 |
| MapLibre GL JS | maplibre/maplibre-gl-js | **BSD-3-Clause**（LICENSE.txt 三条件原文） | 12,335 | v6.22.0（2026-12-10） | 二维矢量瓦片事实标准；docs/01 §2.1 已选 |

### C 类 · 观察清单（能力相关但非平台主体，留待 1.2.2/1.3 系列细化）

| 项目 | 仓库 | 许可证 | Star | 最近推送 | 观察理由 |
|---|---|---|---|---|---|
| TiTiler | developmentseed/titiler | MIT（GitHub 识别 2026-12-17 实查） | 1,218 | 2026-12-16 | COG/STAC 动态栅格切片，云原生栅格服务路线（衔接 1.3.3，详见 docs/20） |
| STAC 规范 | radiantearth/stac-spec | —（规范文档） | 948 | 2026-12-12 | 时空资产目录事实标准（衔接 1.3.3） |
| GeoWebCache | GeoWebCache/geowebcache | LGPL-3.0（2026-12-17 实查，修正原"GPL 待验证"） | 370 | 2026-11-19 | 瓦片缓存层，GeoServer 生态配套 |
| MapProxy | mapproxy/mapproxy | Apache-2.0 | 680 | 2026-12-16 | 瓦片代理/缓存/重投影，宽松协议 |
| MapServer | MapServer/MapServer | MIT style（LICENSE.md 原文 2026-12-17 实查） | 1,237 | 2026-12-14 | 老牌 OGC 服务，docs/01 曾列为 GeoServer 备选 |
| pgRouting | pgRouting/pgrouting | GPL-2.0 | 1,450 | 2026-12-07 | 网络分析能力补位（路径/可达性），PostGIS 生态 |
| CesiumLab | （国产切片工具，商业产品） | 商业"免费+付费"工具，**非开源组件**（官网 2026-12-17 实查；详见 docs/17 红线 R-3、docs/18 §四） | — | — | 数据生产工具，开源替代=3d-tiles-tools+PDAL 管线（PoC 验证） |
| NEGIAO WebGIS | NEGIAO/WebGIS-Dev | 个人项目 | ~56 | 2026-12 | 个人全栈 WebGIS（Vue3+OL+Cesium+FastAPI），成熟度低，仅架构参考，不进入矩阵 |

### D 类 · 非开源商业对照（不进矩阵，仅定位参照）

SuperMap、MapGIS、Esri ArcGIS 均为商业授权产品，与本项目"开源可控、避免厂商锁定"定位（README、docs/01）不符，**不纳入候选**；其能力清单可作为"消费方应用需要什么样的平台能力"的需求参照（供 1.4.3 能力规格核对使用）。

## 三、能力域覆盖矩阵

能力域取自平台分层架构（README）与 docs/14 §二：**数据接入/管理 ｜ 目录/元数据 ｜ OGC 服务 ｜ 二维渲染 ｜ 三维渲染 ｜ 空间分析 ｜ 开放 API/SDK ｜ 权限/多租户**。
图例：● 内建且成熟 ◐ 部分具备/需组合 ○ 不具备或很弱 ? 待验证

| 平台 | 数据管理 | 目录/元数据 | OGC 服务 | 二维渲染 | 三维渲染 | 空间分析 | 开放 API | 权限/多租户 |
|---|---|---|---|---|---|---|---|---|
| GeoNode | ● 上传/入库/共享 | ● 元数据编辑/搜索 | ● 经 GeoServer 发布 | ◐ 内建查看器 | ○ | ◐ 依赖后端/WS | ● REST | ● 用户/组/权限 |
| MapStore2 | ◐ 图层接入为主 | ○ | ○（消费方） | ● OL/Leaflet | ● Cesium | ○ | ● REST 插件体系 | ●  GeoSolutions 安全扩展（? 细节待验证） |
| QGIS Server | ○（桌面侧 ●） | ○ | ● WMS/WFS/WCS/WMTS | ○ | ○ | ●（桌面算法/processing） | ◐ | ◐ |
| GeoServer | ◐ 数据接入（store 层） | ○ | ● 最全 OGC 传统服务 | ○ | ○ | ◐ WPS/原生函数 | ● REST 管理 API | ● 安全体系（data/rules） |
| deegree3 | ◐ | ● CSW/元数据 | ● 传统 OGC + OGC API 扩展 | ○ | ○ | ◐ WPS | ● | ◐ ? |
| pygeoapi | ◐ provider 接入 | ◐ | ● OGC API 新一代标准 | ○ | ○ | ◐ | ● OpenAPI/GeoJSON | ◐ ? |
| TerriaJS/TerriaMap | ◐ 目录接入 | ● 目录模型（group/workspace） | ◐ 消费 WMS 等 | ● Leaflet | ● Cesium | ◐ | ● 目录 JSON API | ◐ ? |
| GeoNetwork | ◐ | ● 最强（ISO/INSPIRE/CSW） | ◐ OGC API（v4） | ◐ 内建查看器 | ○ | ○ | ● CSW/OGC API | ● |
| Mapbender | ○ | ○ | ○（消费方） | ● OL | ○ | ○ | ◐ | ● 用户/组 |
| TileServer GL | ◐ MBTiles/PMTiles/GeoJSON 样式 | ○ | ◐ WMTS 等 | ●（服务端渲染） | ○ | ○ | ● HTTP 瓦片 | ◐ token 简单鉴权 |
| maptalks.js | ○（库） | ○ | ◐（客户端接入） | ● | ◐ 3D 场景（maptalks.three） | ◐ 前端轻分析 | —（库） | —（库） |
| Mars3D | ◐ 前端接入为主 | ○ | ◐（消费服务） | ● | ● Cesium 封装+高级能力 | ◐ 前端/服务混合 | ◐ SDK 形态 | ○ ? |

**读矩阵结论**：没有任何单一开源平台覆盖全部 8 个能力域——"平台中的平台"必须走**组合路线**（该结论直接输入 1.2.2 技术栈组合方案）。各平台的优势域互补性明显：GeoNode/GeoNetwork 强在数据与目录，GeoServer/deegree/pygeoapi 强在服务发布，Cesium/MapLibre/maptalks/Mars3D 强在渲染，MapStore2/TerriaJS 强在客户端门户组装。

## 四、8 维度评估矩阵

评分口径：3=优 / 2=良 / 1=弱 / 0=缺；许可证维度单独标注红线（一票否决规则见 docs/14 §四）。加权建议按 docs/14 §四（高/中权重），此处给出定性分供 1.2.2 比选。

| 平台 | 功能完备 | 性能扩展 | 许可证 | 可复用性 | 信创兼容 | 社区健康 | 集成成本 | 安全治理 | 备注 |
|---|---|---|---|---|---|---|---|---|---|
| GeoNode | 3 | 2 | ⚠ GPL-2.0+（服务端内部使用可行，分发/二开须法务评估） | 2 | 2（Python/Java 栈，国产 OS 可运行，DB 依赖 PG） | 3（OSGeo 旗舰，月度发版） | 2 | 2 | 数据门户范式最接近"一张图"数据底座 |
| MapStore2 | 2 | 2 | 3（BSD-2） | 3（插件化 SDK） | 2（纯 JS 前端） | 3（GeoSolutions 商业背书，发版规律） | 2 | 2 | 客户端门户组装范式标杆 |
| QGIS Server | 2 | 1（桌面基因，服务端扩展一般） | ⚠ GPL-2.0 | 1（桌面工具，非平台 API 形态） | 2 | 3（社区最大） | 1 | 2 | 定位=数据生产/编辑工具链，非平台主体（呼应 docs/01"内部工具不分发"策略） |
| GeoServer | 3 | 2（集群/GeoNode 生态） | ⚠ GPL-2.0（docs/01 已定策略：服务端使用） | 3（REST 管理+OGC 全谱） | 3（Java，鲲鹏/麒麟适配成熟） | 3（OSGeo 旗舰，3.x 活跃） | 3（docs/01 已选） | 2 | 服务层事实标准 |
| deegree3 | 2 | 2 | ⚠ LGPL-2.1（动态链接使用约束小于 GPL，仍属 copyleft，交 1.2.3） | 2 | 3（Java） | 1（社区小，170★） | 1 | 2 | OGC 标准跟随最紧（德国/INSPIRE 背景），作 GeoServer 备选观察 |
| pygeoapi | 2 | 2 | 3（MIT） | 3（OGC API 新一代标准原生） | 2（Python） | 2（geopython 组织，发版规律） | 2 | 2 | OGC API 路线参考实现，与 1.3.3 开放标准调研强相关 |
| TerriaJS/TerriaMap | 2 | 2 | 3（Apache-2.0） | 3（目录 JSON 模型可复用） | 2（纯 JS） | 2（澳洲政府场景驱动，发版节奏待验证） | 2 | 2 | "目录驱动 2D/3D 门户"范式最值得借鉴 |
| GeoNetwork | 2 | 2 | ⚠ GPL-2.0 | 2（CSW/OGC API 目录服务） | 3（Java） | 2（发版稳定，社区中等） | 2 | 2 | 元数据目录唯一成熟开源选择 |
| Mapbender | 1 | 1 | 3（MIT） | 1（PHP 技术栈与项目主流不符） | 1 | 1（107★，推送间隔长） | 1 | 1 | 不建议引入 |
| TileServer GL | 2 | 2 | 3（BSD-2） | 2（瓦片服务单点能力） | 2（Node） | 3（活跃） | 3 | 2 | 矢量瓦片轻量服务补充 |
| maptalks.js | 1（库非平台） | 2 | 3（MIT） | 2（国产、插件化） | 3（国产团队、JS 栈） | 2（4.5k★ 但推送间隔偏长） | 2 | 1 | 作为二维渲染备选/参照，主体仍按 docs/01 走 MapLibre |
| Mars3D | 2 | 2 | ⚠ **双重授权附加条款**：免费版强制保留 Logo/F12 署名，去除须商业授权——对政务交付形象与合规均有影响，**交 1.2.3 重点评估** | 2（SDK 封装形态） | 3（国产、信创友好宣传） | 2（1k★，国内社区） | 2 | 1 | 国产 Cesium 封装中完成度较高者，能力设计可参照，是否引入待许可证结论 |

> 说明：①"集成成本"以 docs/01 既定栈（Cesium/MapLibre/PostGIS/GeoServer）为基准；②信创兼容为可行性定性判断，具体组合 G2 阶段结合目标部署环境确认（docs/01 §4）；③安全治理维度仅评估漏洞历史与安全响应机制的公开证据，等保/国密适配属平台建设内容（docs/05），不在本矩阵打分范围。

## 五、关键发现（输入 1.2.2 / 1.2.3 / 1.4.1）

1. **组合路线是必然**：无单一平台覆盖全部能力域（§三矩阵）。建议 1.2.2 按"服务层（GeoServer 为主）+ 目录层（GeoNetwork/GeoNode 二选一或自研目录）+ 客户端门户（MapStore2/TerriaJS 范式借鉴）+ OGC API 新一代接口（pygeoapi 参照）"的组合骨架展开比选。
2. **许可证分布三档**（1.2.3 直接输入）：
   - 宽松档（可直接引入）：CesiumJS（Apache-2.0）、MapLibre（BSD-3）、pygeoapi（MIT）、TerriaJS（Apache-2.0）、maptalks（MIT）、TileServer GL（BSD-2）、Mapbender（MIT）、MapProxy（Apache-2.0）；
   - Copyleft 档（服务端内部使用可行、分发/嵌入须法务意见，延续 docs/01 §3 策略）：GeoServer（GPL-2.0）、GeoNode（GPL-2.0+）、GeoNetwork（GPL-2.0）、QGIS（GPL-2.0）、pgRouting（GPL-2.0）、deegree3（LGPL-2.1）、GeoWebCache（GPL，待验证）；
   - **特别关注档**：Mars3D 双重授权附加条款（强制署名/Logo），若引入且需去标识必须购买商业授权——与"开源可控、避免锁定"定位存在张力，建议 1.2.3 出正式结论前**默认不引入**，仅作能力设计参照。
3. **三维能力开源面窄**：成熟开源三维以 Cesium 生态为事实标准（16k★、月更）；国产 Mars3D/maptalks 为 Cesium 封装/替代，各有许可证与生态约束。二三维融合（docs/14 §三 PoC 验证点）建议以 Cesium + MapLibre 联动为主验证路线，登记至 1.4.1。
4. **社区健康度分层明显**：第一梯队 Cesium/QGIS/MapLibre/GeoServer（万星级、周级活跃）；第二梯队 GeoNode/MapStore2/TerriaJS/tileserver-gl（千星级、月级发版）；第三梯队 deegree/Mapbender/GeoNetwork（百星级、节奏偏慢）。平台主体选型应落在第一、二梯队。
5. **目录/元数据是政务场景刚需且开源供给薄弱**：GeoNetwork（GPL）与 GeoNode（GPL）是仅有的成熟选择；若许可证评估不过关，需自研目录或评估宽松协议的 STAC 路线（衔接 1.3.3）——此为本调研发现的**最大能力缺口风险**，建议升级至风险台账讨论（关联 R4）。
6. **OGC 新旧标准并行**：传统 WMS/WFS（GeoServer/deegree）与新一代 OGC API（pygeoapi/deegree-ogcapi/GeoNetwork v4）并存，平台开放接口设计应"老服务保兼容、新接口走 OGC API"（输入 1.4.3 能力规格）。

## 六、待验证清单与后续动作

| 项 | 内容 | 去向 |
|---|---|---|
| V1 | TerriaJS 发版节奏（GitHub 无正式 Release，tag 发布习惯） | 1.2.2 比选时复核 |
| V2 | ~~MapServer / GeoWebCache / TiTiler 许可证原文~~ 已核（2026-12-17）：MapServer=MIT style、GeoWebCache=LGPL-3.0、TiTiler=MIT | 关闭（详见 docs/17） |
| V3 | ~~CesiumLab 开源程度与授权条款~~ 已核（2026-12-17）：商业免费+付费工具，非开源组件 | 关闭（详见 docs/17 R-3、docs/18 §四） |
| V4 | MapStore2 安全扩展（GeoSolutions Security）细节与多租户能力 | 1.4.3 能力规格 |
| V5 | 52°North AWC 仓库未在 GitHub 找到（可能更名/归档），本轮剔除 | 无需跟进 |
| V6 | Mars3D 商业授权价格与去标识条款细节 | 1.2.3 法务评估 |

**后续动作**：① 本报告 §五.2 许可证三档清单移交 1.2.3；② §五.1 组合骨架移交 1.2.2；③ §五.3 二三维融合 PoC 验证点移交 1.4.1；④ §五.5 目录能力缺口风险提请项目负责人决定是否入风险台账（关联 R4）。

## 七、来源与核验记录

- 检索时间：2026-12-17（GitHub API `api.github.com` 仓库/Release 查询；LICENSE 原文经 raw.githubusercontent.com 抓取核对）。
- 许可证以仓库内 LICENSE/COPYING/LICENSE.txt/LICENSE.md 原文为准；GitHub 标 "Other/NOASSERTION" 者已逐一人工核对原文（GeoNode=GPL-2.0+、GeoServer=GPL-2.0、MapStore2=BSD-2、TileServer GL=BSD-2、Mars3D=双重授权）。
- 功能域覆盖判断依据：各仓库官方 README/描述与 topics（如 MapStore2 topics 含 cesium、TerriaJS topics 含 cesiumjs/3d-globe、GeoNetwork topics 含 iso19115/inspire/csw）；标"?"与"待验证"项未作断言。
- star/活跃度为 2026-12-17 快照，随时间变化，引用时注明快照日期。

> 合规声明：本报告为 P1 阶段调研产出，最终选型结论以 1.2.2/1.2.3 交付物与 G1 评审通过版本为准。