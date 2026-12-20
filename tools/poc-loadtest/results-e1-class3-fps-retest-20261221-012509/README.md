# E-1 客户端 FPS 复测 · class3 档（ge 修复后 · 宿主 GPU）· 留痕记录

> 状态：**实测数据已产出；治理结论（143.3 存疑基线之替代定性 / docs 回写）待项目负责人确认，AI 不代填。**
> 配套原始数据：`client_metrics_20261221012509.csv` + `metrics_snapshot.json` + `probe.json` + `env.txt`
> 背景：docs/39 §6.9 基线 fps=143.3 测于「只有地球」缺陷修复前，经负责人终裁定性「存疑无效」
> （docs/41 §3.9 终裁 2）；本轮为 **ge 修复落地后**（内部节点 ge=ge_root，探针 depth1GE 核验）
> 同环境（Firefox + RTX 2080）复测。

## 一、测试标识

| 项 | 值 |
|---|---|
| 测试项 | E-1 客户端渲染帧率 · class3 档 · ge 修复后复测 |
| 执行时间 | 2026-12-21 01:26:26（GMT+8） |
| 采集窗口 | 60.02s（visible_sec=60 / hidden_sec=0） |
| 执行方式 | 一键脚本 run_t1_host_class3_fps.py（geckodriver/WebDriver 驱动 Firefox）+ POCMetrics 采集器 |
| 脚手架 | tools/poc-2d3d-scaffold（?tileset=class3，Cesium3DTileset 流式加载） |

## 二、运行环境（详见 env.txt）

见 env.txt（GPU/驱动/Firefox/geckodriver 版本）。

## 三、探针核验（ge 修复在服确认）

见 probe.json：camReady=True，depth1SSE=21.95，
depth1GE=1000（应为 1000=ge_root；若 250 则为缓存旧数据，本轮已被脚本守卫中止）。

## 四、结果

| 指标 | 值 | 说明 |
|---|---|---|
| **fps_avg** | **112.5** | 本轮主指标（RAF 帧计数 ÷ 可见时长） |
| frames / duration_sec | 6755 / 60.02 | 计数健康度自查 |
| hidden_sec / vis_changes | 0 / 0 | 可见性诊断（0/0 为有效） |
| b3dm（前→后） | 220 → 225 | 流式加载活动度 |

## 五、治理声明

- 本轮为**真实执行**（宿主 GPU 实测），非虚构；合成数据（SYNTHETIC）仅作 PoC 验证，不代表生产性能。
- 与 143.3（存疑基线）/141.2（轻载基线）同环境同口径（Firefox/RTX 2080/可见时长分母），可直接对照。
- **143.3 替代定性、docs/39 §6.9 回写、wbs 落账——均待项目负责人确认，AI 不代签。**
