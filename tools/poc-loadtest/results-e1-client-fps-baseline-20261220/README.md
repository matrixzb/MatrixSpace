# E-1 客户端 FPS 基线（宿主 GPU 实测）· 留痕记录

> 状态：**实测数据已落档；治理结论（达标判定 / A-1 解锁 / 回写 docs）待项目负责人确认，AI 不代填。**
> 配套原始数据：`client_metrics_20261220_0306.csv`

## 一、测试标识

| 项 | 值 |
|---|---|
| 测试项 | E-1 二三维融合 · 客户端渲染帧率基线（docs/41 §三「3D 实体」渲染模式 · 客户端维度） |
| 执行时间 | 2026-12-20 03:04~03:06（GMT+8）/ 2026-12-19T19:06:47Z（UTC 快照戳） |
| 采集时长 | 128.42 秒（`visible_sec=128.4`，`hidden_sec=0`） |
| 执行方式 | 宿主真实 Firefox 浏览器人工交互 + `POCMetrics` 采集器 |
| 脚手架 | `tools/poc-2d3d-scaffold`（2D MapLibre + 3D Cesium 双引擎，已升级真 3D：建筑拉伸体块 + 35° 斜视相机） |

## 二、运行环境

| 项 | 值 |
|---|---|
| 主机 | wingzb@wingzb-OMEN-by-HP-Laptop-15-dh0xxx（Ubuntu 26.04.1 LTS） |
| GPU | NVIDIA GeForce RTX 2080 Mobile（8GB VRAM），驱动 NVRM 580.196.07，CUDA 13.0 |
| GPU 可用性佐证 | 宿主 `nvidia-smi` 进程表含 firefox（证明 Firefox 跑在 NVIDIA 卡上） |
| 浏览器 | Firefox 161.0（X11; Ubuntu; Linux x86_64） |
| WebGL 渲染器串 | `NVIDIA GeForce GTX 980, or similar`（Firefox 弃用 `WEBGL_debug_renderer_info` 后返回的掩码/近似串；实际硬件以 nvidia-smi 为准 = RTX 2080 Mobile） |
| 显示器刷新率 | 约 144Hz（由 fps 上限 141.2 反推，游戏本典型配置；未单独核验） |

## 三、被测场景与数据

- **数据**：`src/data/sample_network.geojson`，111 个**合成要素**（`data_src=SYNTHETIC` 已标注）——25 建筑 Polygon（拉伸为 30~150m 体块）、56 管线条、30 POI 点。
- **渲染模式**：3D（Cesium），斜视 35° 透视。
- **数据规模定性**：轻载（约 1km×1km 范围、百级要素）。

## 四、采集方法与口径

- 采集器：`tools/poc-loadtest/metrics_collector.js`（本次运行前新增**可见性诊断**：`visible_sec`/`hidden_sec`/`vis_changes`）。
- 帧率口径：`requestAnimationFrame` 回调计数 ÷ **可见时长**（`fps_avg`）。后台标签页 RAF 停摆时段不计入分母，避免摊薄。
- 有效性前提：标签页全程前台可见（本次 `hidden_sec=0`、`vis_changes=0` 证实）。

## 五、结果

| 指标 | 数值 | 说明 |
|---|---|---|
| **fps_avg** | **141.2** | **基线主指标**；≈ 显示器刷新率上限（144Hz） |
| frames | 18136 | 128.42s × ~141fps，计数健康 |
| duration_sec / visible_sec | 128.42 / 128.4 | 标签页全程可见，数据有效 |
| hidden_sec / vis_changes | 0 / 0 | 无后台切换 |
| long_tasks | 0 | Firefox 不支持 longtask API（Chrome 独有），属预期，非性能问题 |
| js_heap_mb_avg/max | null | `performance.memory` 为 Chrome 独有，Firefox 无，属预期 |
| fcp_ms | （不采纳） | 实测 1771347ms，**判定失真**：页面为旧标签页续用、导航计时被污染，未采纳为基线 |
| navigation.* | （不采纳） | 同上，domContentLoaded/load 计时失真 |

## 六、判读

1. **硬件加速管线确认成立**：fps_avg=141.2 远高于软件渲染下限（SwiftShader ~19fps），约 **7.4 倍**，证明走的是真实 GPU 渲染而非 CPU 软渲染。
2. **轻载跑满刷新率**：111 个合成要素对 RTX 2080 极轻，场景渲染无丢帧、贴满 ~144Hz 刷新率上限。
3. **定位 = 上限/合理性基线**：本基线证明「环境有效 + 轻载流畅」，**不是 GPU 压力测试**。真正区分性能的是后续 1M/10M 海量档（3D Tiles / 矢量瓦片接入后），届时 GPU 才会成为瓶颈。

## 七、局限与注意

- 合成轻载数据，**不代表生产性能**，不替代海量实测（治理要求：合成数据须标注且不替代实测）。
- FPS 为 RAF 回调口径；本轻载场景 Cesium 每帧都渲染，故等于真实渲染帧率。海量场景若 GPU 吃紧，RAF 口径可能高估实际渲染帧率，届时需结合 Cesium `postRenders` 与掉帧分析。
- 显示器刷新率 144Hz 为反推值，未单独核验；如需严谨可查显示设置或 `window.screen` 佐证。

## 八、治理声明

- 本次为**真实执行**（宿主 GPU 实测），非虚构；量化指标如实记录。
- 数据为**合成**（SYNTHETIC 标注），仅作基线/合理性验证，不替代生产实测。
- **达标/不达标/有条件达标三态结论、A-1 解锁、回写 docs/39/docs/41 —— 均待项目负责人确认后落账，AI 不代签、不代填结论。**
