# 二三维一体化联动脚手架（PoC）

> WBS **2.1.2 二三维一体化技术路线验证** 的工程脚手架（对应 docs/36 子任务 T2.1.2-1 环境与脚手架 / T2.1.2-3 同源 2D/3D 切换 / T2.1.2-4 联动验证）。
> **定位：PoC 验证用脚手架，非生产代码**；默认加载**合成演示数据**，不指向任何真实地理服务。

## 这是什么

一个**零构建、开箱即用**的双引擎前端骨架，验证 MatrixSpace 二三维融合路线的三个核心点：

| 验证点 | 实现 | 对应 docs/36 |
|---|---|---|
| 同源 2D/3D 切换 | 同一 GeoJSON 数据源，MapLibre（2D）↔ Cesium（3D）一键切换 + 相机迁移 | T2.1.2-3 |
| 视口联动 | 2D↔3D 视野同步（extent/zoom），带重入守卫 + 节流，可开关 | T2.1.2-4 |
| 实体选择联动 | 点选管线/建筑/POI，3D↔2D 互定位 + 属性面板 | T2.1.2-4 |

技术栈与 docs/34 选型一致：**MapLibre GL JS（BSD-3）+ CesiumJS（Apache-2.0）**，均为宽松许可证。

## 目录结构

```
poc-2d3d-scaffold/
├── index.html              # 入口页（双引擎叠放 + 控制条 + 属性面板）
├── styles.css              # 深色主题样式
├── serve.py                # 本地静态服务（ES Module 需 HTTP，file:// 不行）
├── make_sample_data.py     # 生成演示级合成 GeoJSON（数百要素）
└── src/
    ├── config.js           # 配置：库加载模式 / 数据源 / 视图 / 联动参数
    ├── loader.js           # 引擎库动态加载（CDN / 本地 vendor 双模式）
    ├── engines.js          # 双引擎创建 + 同源数据装载
    ├── sync.js             # 视口联动 ViewportSync + 选择联动 SelectionLink
    ├── main.js             # 应用编排（加载→装载→联动→UI）
    └── data/sample_network.geojson   # 合成演示数据（管线/建筑/POI）
```

## 快速开始

```bash
cd tools/poc-2d3d-scaffold
python3 serve.py            # 或 python3 serve.py 9000 换端口
# 浏览器打开 http://127.0.0.1:8090/
```

默认 `libs.mode = "cdn"`，需出网加载 MapLibre/Cesium。**政务内网/离线**见下节。

## 离线部署（政务内网）

1. 下载引擎发行文件到本地 `vendor/`：
   - `vendor/maplibre-gl/dist/maplibre-gl.{js,css}`（maplibre-gl npm 包 dist 目录）
   - `vendor/cesium/Build/Cesium/`（Cesium 完整 Build 目录，含 Workers/Assets/ThirdParty）
2. 将 `src/config.js` 中 `libs.mode` 改为 `"local"`。
3. 重新 `python3 serve.py`。

> 版本锁定建议：maplibre-gl@4.7.x、cesium@1.12x（与 docs/15/34 盘点一致）；下载后在 `config.js` 注释记录版本号与下载日期。

## 接入真实服务（PoC 进阶）

演示数据在 `src/data/sample_network.geojson`。接入真实底座时改 `src/config.js`：

- **2D 矢量瓦片**：`data.vectorTilesStyle` 指向 GeoServer GWC 的 style JSON（替换内联 GeoJSON，生产推荐）；
- **3D Tiles**：`data.tilesetUrl` 指向 3D Tiles 端点（`tileset.json`），在 `engines.js` 的 `create3D` 中追加 `Cesium.Cesium3DTileset.fromUrl(...)`；
- 二者应由**同一后端数据**出图，以验证"同源"。

## 联动实现要点（供 PoC 记录）

- **相机迁移**：2D→3D 用 `Cesium.Rectangle.fromDegrees(bounds)` 框架式对准；3D→2D 由相机高度反推 MapLibre 缩放（`zoomForHeight`，Web Mercator + 60° FOV **近似口径**）。
- **重入守卫**：视口实时联动双向都会触发对方相机事件，`ViewportSync._locked` + 节流（默认 120ms）防回环；默认关闭，手动开启。
- **选择对齐**：二三维共用 GeoJSON 的 `properties.id` 做主键，`SelectionLink` 建 id→质心/属性 与 id→Cesium entity 双索引。

## 治理声明

- 本脚手架为 **PoC 工具准备**（docs/36 §八-2），**不替代 PoC 真实执行结论**；切换/联动的流畅度、时延等指标须真实环境实测记录，不虚构。
- 演示数据为**纯合成**（`data_src=SYNTHETIC`），不代表真实地理实体；接入真实数据须遵守数据合规边界（docs/10 B3，P3 前安全专家团确认）。
- 不引入红线组件（docs/17 R-1~R-4）；MapLibre/Cesium 均为宽松许可证。
- 本脚手架不改变 wbs.json 任何任务状态；2.1.2 保持 todo，待 PoC 真实执行并产出结论报告后经确认落账。