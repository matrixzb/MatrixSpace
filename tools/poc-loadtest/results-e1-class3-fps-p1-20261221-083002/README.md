# E-1 客户端 FPS · class3 档 · T-2 P1 调优增益复测（P1 · 宿主 GPU）

> 状态：**实测数据已产出；增益判读与落账（docs/39/docs/41 回写）待项目负责人确认，AI 不代签。**
> 配套原始数据：`client_metrics_20261221083002.csv` + `metrics_snapshot.json` + `probe.json` + `env.txt`
> 背景：docs/41 §3.11 裁决①——P1 组合 `maximumScreenSpaceError=16`（负责人圈定）+
> `skipLevelOfDetail=true`（受托代定·常见做法）。本轮以 `?tileset=class3&p1=1`
> 跑与 T-1 相同协议（60s 窗口 / camReady 门槛 / depth1GE 守卫 / 可见时长口径），
> 对照基线 **fps_avg=112.5**（T-1·docs/39 §6.11·同环境 Firefox tarball 161 + RTX 2080）。

## 一、测试标识

| 项 | 值 |
|---|---|
| 测试项 | E-1 客户端渲染帧率 · class3 档 · P1 调优 |
| 页面 URL | http://127.0.0.1:8090/?tileset=class3&p1=1 |
| 执行时间 | 2026-12-21 08:31:17（GMT+8） |
| 采集窗口 | 60.01s（visible_sec=60 / hidden_sec=0） |
| 执行方式 | 一键脚本 run_p1_host_class3_fps.py（geckodriver/WebDriver）+ POCMetrics 采集器 |
| P1 开关断言 | 通过（p1Opts.skipLevelOfDetail=true 且 tileset 生效） |

## 二、运行环境（详见 env.txt）

见 env.txt（GPU/驱动/Firefox tarball/geckodriver wrapper 版本）。

## 三、探针核验

见 probe.json：camReady=True，depth1SSE=21.95，
depth1GE=1000（应为 1000=ge_root），threshold=16，
tilesetSkipLOD=True，p1Opts={"maximumScreenSpaceError": 16, "skipLevelOfDetail": true, "resolutionScale": 1}。

## 四、结果

| 指标 | 值 | 说明 |
|---|---|---|
| **fps_avg** | **115** | 本轮主指标（RAF 帧计数 ÷ 可见时长） |
| frames / duration_sec | 6903 / 60.01 | 计数健康度自查 |
| hidden_sec / vis_changes | 0 / 0 | 可见性诊断（0/0 为有效） |
| b3dm（前→后） | 225 → 225 | 流式加载活动度 |
| 对照基线 | 112.5（T-1·默认参数） | 增益 = 本轮 − 112.5（判读留项目负责人） |

## 五、治理声明

- 本轮为**真实执行**（宿主 GPU 实测），非虚构；合成数据（SYNTHETIC）仅作 PoC 验证，不代表生产性能。
- 与 T-1（112.5）/141.2（轻载基线）同环境同口径（Firefox tarball 161/RTX 2080/可见时长分母），可直接对照。
- **增益判读、docs/39 §6.12 / docs/41 §3.12 回写、wbs 落账——均待项目负责人确认，AI 不代签。**
