# PoC 压测脚本框架

> WBS **2.1.2 / 2.1.3 PoC** 的压测工具（对应 docs/36 §八-3）。
> **定位：PoC 压测框架，非生产级压测工具**；用于结构化验证与基线采集，高并发生产压测建议改用 k6 / Locust（docs/37 S-13）。

## 组成

| 文件 | 角色 | 维度 |
|---|---|---|
| `loadtest.py` | 服务端 HTTP 压测（零依赖，仅标准库） | QPS / 延迟分位 p50~p99 / 成功率 / 错误分解 |
| `metrics_collector.js` | 浏览器侧客户端指标采集（注入被测页面） | 帧率 FPS / 首屏 FCP / JS 堆内存 / 长任务 |
| `mock_server.py` | 自测用模拟服务（无真实后端时验证框架本身） | 可控延迟的瓦片/查询端点 |
| `config.example.json` | 压测配置模板 | 目标 / 并发阶梯 / 时长 |

## 快速自测

```bash
cd tools/poc-loadtest
python3 mock_server.py --port 8090 &          # 启动模拟服务
python3 loadtest.py --config config.example.json --out results
# 查看 results/loadtest_<时间戳>.json / .csv
```

## 安全护栏（重要）

**默认仅允许对 localhost / 回环地址压测**，防止误压生产或政务真实系统。对非回环目标：

- 须显式加 `--allow-remote`；
- 且**必须已获真实授权**（治理：压测须真实授权，AI 不代为发起对生产系统的压测）。

```bash
# 默认拒绝（退出码 2）
python3 loadtest.py --config cfg.json            # 目标非回环 → 拒绝
# 显式授权后
python3 loadtest.py --config cfg.json --allow-remote
```

压测器**绕过环境代理直连**目标，以度量真实直连延迟（代理跳数会污染指标）。

## 配置格式

```json
{
  "targets": [
    {"name": "geo-tile", "url": "http://127.0.0.1:8080/geoserver/gwc/...pbf", "method": "GET"},
    {"name": "api-query", "url": "http://127.0.0.1:8080/api/query", "method": "POST",
     "headers": {"Content-Type": "application/json"}, "body": "{\"bbox\":[...]}"}
  ],
  "concurrency_levels": [50, 200, 500, 1000],
  "duration_sec": 10,
  "timeout_sec": 30
}
```

`concurrency_levels` 默认对齐Ⅲ级画像并发档（docs/33：200~1000）。

## 客户端指标采集（配合联动脚手架）

`metrics_collector.js` 注入被测页面（如 poc-2d3d-scaffold）采集客户端维度：

```html
<script src="../poc-loadtest/metrics_collector.js"></script>
<script>
  POCMetrics.start();          // 开始采集（rAF 计帧 + 每秒采样 JS 堆）
  // … 进行压测操作（平移/缩放/加载海量要素）…
  POCMetrics.download('run1.csv');   // 停止并导出 CSV
</script>
```

也可在浏览器控制台调用 `POCMetrics.snapshot()` 查看实时快照，或 `POCMetrics.post(url)` 上报采集端。

## 指标说明

- **服务端**（loadtest.py）：`qps`（总吞吐）、`success_qps`、`success_rate`、`errors_http`（4xx/5xx）、`errors_conn`（连接/超时）、`latency_ms.{min,avg,p50,p90,p95,p99,max}`；
- **客户端**（metrics_collector.js）：`fps_avg`、`frames`、`long_tasks`、`js_heap_mb_avg/max`、`fcp_ms`、`navigation.{ttfb,domContentLoaded,load}`。

## 治理声明

- 本框架为 **PoC 工具准备**（docs/36 §八-3），**不替代 PoC 真实执行结论**；压测指标须真实环境实测并与消费方/甲方共同设定基线（docs/36 §五），不虚构达标；
- 线程模型在超高并发（>500）下非最优，已如实标注；生产级高并发请用 k6/Locust；
- 客户端指标受浏览器与机器影响，压测结论须记录运行环境；
- 不改变 wbs.json 任何任务状态；2.1.2/2.1.3 保持 todo，待 PoC 真实执行并产出结论报告后经确认落账。