# E-1 客户端 FPS · M2 class3 重载档实测（宿主 GPU）· 留痕记录

> 状态：**实测数据已落档；治理结论（达标判定 / #53/#54 落账 / 回写 docs）待项目负责人确认，AI 不代填。**
> 配套原始数据：`client_metrics_20261220_1317.csv`
> 本轮为 **M2 重载档（class3，800 万栋建筑 / 5.6GB / 3D Tiles 流式）** 客户端帧率实测。
> **M1 锚点档未单独实测**——经项目负责人裁决（12-20），锚点档负载（100 万栋/720MB）严格低于 class3，由更重载档覆盖，不单独采集（详见 docs/39 口径）。

## 一、测试标识

| 项 | 值 |
|---|---|
| 测试项 | E-1 二三维融合 · 客户端渲染帧率 · M2 重载档（3D Tiles 流式） |
| 执行时间 | 2026-12-20 13:16~13:17（GMT+8）/ 2026-12-20T05:17:02Z（UTC 快照戳） |
| 采集时长 | 54.96 秒（`visible_sec=55`，`hidden_sec=0`） |
| 执行方式 | 宿主真实 Firefox 浏览器人工交互 + `POCMetrics` 采集器 |
| 脚手架 | `tools/poc-2d3d-scaffold`（`?tileset=class3`，Cesium3DTileset 流式加载） |

## 二、运行环境

| 项 | 值 |
|---|---|
| 主机 | wingzb@wingzb-OMEN-by-HP-Laptop-15-dh0xxx（Ubuntu 26.04.1 LTS） |
| GPU | NVIDIA GeForce RTX 2080 Mobile（8GB VRAM），驱动 NVRM 580.196.07 |
| 浏览器 | Firefox 161.0（X11; Ubuntu; Linux x86_64） |
| 显示器刷新率 | 约 144Hz（由 fps 上限反推，游戏本典型配置；未单独核验） |

## 三、被测场景与数据

- **数据**：`poc-env/e1-tilesets/class3/`——**800 万栋合成建筑**（`gen_synthetic_data.py` preset=class3_high，seed=42，SYNTHETIC 已标注），烘焙为 706 叶 3D Tiles（5.6GB），ENU 范围 31.4×31.4km。
- **渲染模式**：3D（Cesium `Cesium3DTileset` 流式），斜视 35° 透视。
- **数据规模定性**：**重载档**（Ⅲ级·重载设计上限，矢量合计约 1024 万条口径）。
- **几何修复确认**：本轮 tileset 已含 `asset.gltfUpAxis="Z"`，建筑竖立贴地（项目负责人 12-20 目视确认）。

## 四、采集方法与口径

- 采集器：`tools/poc-loadtest/metrics_collector.js`（含可见性诊断）。
- 帧率口径：`requestAnimationFrame` 回调计数 ÷ **可见时长**（`fps_avg`）。
- 有效性前提：标签页全程前台可见（本次 `hidden_sec=0`、`vis_changes=0` 证实）。

## 五、结果

| 指标 | 数值 | 说明 |
|---|---|---|
| **fps_avg** | **143.3** | **本轮主指标**；≈ 显示器刷新率上限（~144Hz） |
| frames | 7876 | 54.96s × ~143fps，计数健康 |
| duration_sec / visible_sec | 54.96 / 55 | 标签页全程可见，数据有效 |
| hidden_sec / vis_changes | 0 / 0 | 无后台切换 |
| long_tasks | 0 | Firefox 不支持 longtask API（Chrome 独有），属预期 |
| js_heap / fcp | null | `performance.memory`、longtask 均 Chrome 独有，Firefox 无，属预期 |

## 六、判读（含关键口径限定）

1. **重载档客户端仍跑满刷新率**：fps_avg=143.3，与轻载基线（141.2）基本持平，贴满 ~144Hz 上限，无丢帧。
2. **这是 3D Tiles 流式渲染的预期行为，而非 GPU 未受压**：Cesium 仅渲染**视锥内 / 屏幕空间误差达标**的 tile，**屏上要素数受视口与缩放约束，不随数据集总量（800 万）线性增长**。因此「重载档客户端 FPS」度量的是**流式加载并重载 tileset 过程中、被测视口内的稳态帧率**，**不等于「同屏渲染 800 万栋」**（Cesium 本就不会全量同屏渲染）。
3. **真正的「重」体现在服务端分发管线**：class3 的压力在 tile 流式分发（服务端已实测：内容 ~90 QPS / ~713MB/s，0 错误，见 docs/39 §6.8），客户端侧屏上负载由视口决定。
4. **局限**：单一客户端、单一视口/缩放、约 55s 窗口。若要对客户端 GPU 形成真实压力，需视口内呈现远高于当前的要素密度（如大幅拉近至同屏百万级栋数）——**本轮未做此场景**。

## 七、局限与注意

- 合成数据（SYNTHETIC 标注），仅作 PoC 验证，**不代表生产性能**，不替代真实环境实测。
- FPS 为 RAF 回调口径；本轮视口内 Cesium 每帧渲染，等于真实渲染帧率。
- 显示器刷新率 144Hz 为反推值，未单独核验。

## 八、治理声明

- 本次为**真实执行**（宿主 GPU 实测），非虚构；量化指标如实记录。
- **M1 锚点档未单独实测**系项目负责人裁决（重载档覆盖），非数据缺失遗漏；如需锚点档独立数字，可补测。
- **达标/不达标/有条件达标三态结论、#53/#54 落账、回写 docs/39 —— 均待项目负责人确认后落账，AI 不代签、不代填结论。**