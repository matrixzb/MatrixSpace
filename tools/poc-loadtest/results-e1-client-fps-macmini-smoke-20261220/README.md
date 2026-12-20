# E-1 客户端 FPS · A-2 第二客户端（Mac mini M4 · Safari）· smoke 轻载档实测 · 留痕记录

> 状态：**实测数据已落档；治理结论（A-2 口径确认 / 回写 docs / 推送）待项目负责人确认，AI 不代填。**
> 配套原始数据：`client_metrics_20261220_1638.csv`
> 本轮为 **A-2 多客户端 · 第二客户端** 实测：**Apple Mac mini（M4，16GB 统一内存）· Safari 27.2 · smoke 轻载档**。
> **更正（2026-12-20 晚）**：原文客户机内存误记「128GB」；经项目负责人确认，实测机为 M4 Mac mini（**16GB** 统一内存，Mac mini 产品线亦无 128GB 配置），已更正；**实测数据（fps=82.2 等）与该表述无关，维持有效**。
> 项目负责人确认（2026-12-20）：**Safari 计入 A-2 第二客户端**（Safari 亦为主流 WebGL2 硬件加速客户端）。

## 一、测试标识

| 项 | 值 |
|---|---|
| 测试项 | E-1 二三维融合 · 客户端渲染帧率 · A-2 第二客户端 · smoke 轻载档 |
| 执行时间 | 2026-12-20 16:38（GMT+8）/ 2026-12-20T08:38:59Z（UTC 快照戳） |
| 采集时长 | 36.53 秒（`visible_sec=36.5`，`hidden_sec=0`） |
| 执行方式 | Mac mini 真实 Safari 浏览器人工交互 + `POCMetrics` 采集器 |
| 脚手架 | `tools/poc-2d3d-scaffold`（`?tileset=smoke`，Cesium3DTileset 流式加载） |
| 接入方式 | **局域网**：Mac mini（192.168.1.86）→ 宿主脚手架（192.168.1.69:8090）；ping rtt avg ≈3.3ms / 0% 丢包 |

## 二、运行环境

| 项 | 值 |
|---|---|
| 客户端 | Apple Mac mini（M4 芯片，16GB 统一内存）〔2026-12-20 晚更正，原误记 128GB〕 |
| GPU | Apple M4 集成 GPU（Metal / ANGLE 硬件加速） |
| 浏览器 | Safari 27.2（`Macintosh; Intel Mac OS X 10_15_7`；`Version/27.2 Safari/605.1.15`） |
| 服务端 | 宿主 Ubuntu 脚手架 `serve.py`（`BIND_HOST=192.168.1.69` 局域网绑定，ThreadingHTTPServer） |
| 显示器刷新率 | 未记录（82.2 是否贴刷新率上限未核验） |

## 三、被测场景与数据

- **数据**：`poc-env/e1-tilesets/smoke/`——**5000 栋合成建筑**（SYNTHETIC 已标注），烘焙为 10 叶 3D Tiles（约 3.6MB）。
- **渲染模式**：3D（Cesium `Cesium3DTileset` 流式），斜视 35° 透视。
- **数据规模定性**：**轻载档 / 冒烟档**（三档中最轻，用于链路验证 + 帧率基线）。
- **几何修复确认**：tileset 含 `asset.gltfUpAxis="Z"`，建筑竖立贴地。

## 四、采集方法与口径

- 采集器：`tools/poc-loadtest/metrics_collector.js`（含可见性诊断），脚手架自动挂载 `window.POCMetrics`。
- 帧率口径：`requestAnimationFrame` 回调计数 ÷ **可见时长**（`fps_avg`）。
- 有效性前提：标签页全程前台可见（本次 `hidden_sec=0`、`vis_changes=0` 证实）。

## 五、结果

| 指标 | 数值 | 说明 |
|---|---|---|
| **fps_avg** | **82.2** | **本轮主指标**；smoke 轻载档 M4 实测帧率 |
| frames | 3004 | 36.53s × ~82fps，计数健康 |
| duration_sec / visible_sec | 36.53 / 36.5 | 标签页全程可见，数据有效 |
| hidden_sec / vis_changes | 0 / 0 | 无后台切换 |
| long_tasks | 0 | Safari 不支持 longtask API（Chrome 独有），属预期 |
| js_heap | null | `performance.memory` 为 Chrome 独有，Safari 无，属预期 |
| fcp_ms | 75 | 页面壳首屏绘制 |
| navigation | dns 0 / ttfb 0 / DCL 108 / load 126 ms | 局域网加载页面壳很快 |

## 六、判读（含关键口径限定）

1. **smoke 为最轻档，本轮属 M4「轻载 / 链路验证」基线，而非 GPU 压力测试**。5000 栋场景对 M4 GPU 负载极小；82.2 反映该客户端 + 该场景的实测帧率，**是否贴显示器刷新率上限未核验**（M4 显示器/刷新率未记录）。
2. **与宿主 141.2 / 143.3 不直接可比**：浏览器内核不同（WebKit/Safari vs Gecko/Firefox）、GPU 不同（M4 集成 vs RTX 2080 独显）、显示器刷新率不同。**跨异构客户端的绝对帧率不可比；A-2 的价值在「平台在第二客户端能流畅渲染」，而非跨机帧率排名。**
3. **A-2 口径**：项目负责人确认 Safari 计入 A-2 第二客户端（Safari 亦为主流 WebGL2 硬件加速客户端）。本轮留痕 = M4 客户端基线。
4. **Safari 指标局限**：`js_heap` / `long_tasks` 为 null/0，系 Safari 不提供 `performance.memory` / `longtask`（Chrome 独有 API），**不是「零长任务=性能好」**，勿误读。
5. **局限**：单一客户端、单一视口/缩放、约 36s 窗口、smoke 轻载档。若要对 M4 GPU 形成压力，需更重载档（anchor/class3）或更高同屏密度——**本轮未做**。

## 七、局限与注意

- 合成数据（SYNTHETIC 标注），仅作 PoC 验证，**不代表生产性能**，不替代真实环境实测。
- FPS 为 RAF 回调口径；本轮视口内 Cesium 每帧渲染，等于真实渲染帧率。
- M4 显示器刷新率未记录，82.2 是否刷新率上限未核验。
- 局域网接入引入网络变量（本轮 rtt avg ≈3.3ms、链路健康）；如需纯本地 GPU 基线，可改 M4 本地部署再测。

## 八、治理声明

- 本次为**真实执行**（Mac mini M4 真实浏览器实测），非虚构；量化指标如实记录。
- **Safari 计入 A-2 第二客户端**系项目负责人确认（2026-12-20）；A-2 是否还需补测 Chrome/Firefox/Edge 由项目负责人酌情。
- **A-2 口径确认、回写 docs/39 / docs/41、推送 —— 均待项目负责人确认后落账，AI 不代签、不代填结论。**