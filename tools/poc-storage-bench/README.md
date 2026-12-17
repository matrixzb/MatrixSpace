# PoC 存储压测脚本

> WBS **2.1.3 时空数据存储 PoC** 的存储层基准工具（对应 docs/36 §八-4，
> 服务 T2.1.3-1/2/3：PostGIS 导入/分区/查询基准 + 对象存储读写基准）。
> **定位：PoC 基准工具，非生产级压测工具**；结果仅作基线参考，
> **不替代 PoC 真实环境实测结论**。

## 组成

| 文件 | 角色 | 维度 |
|---|---|---|
| `storage_bench.py` | 基准主脚本（fs 零依赖可即跑；PostGIS/S3 缺驱动优雅降级） | 吞吐 / 延迟分位 / 错误分解 |
| `sql/schema_template.sql` | Ⅲ级参考 schema：LIST 分区（district_code，8 命名分区 + DEFAULT）+ GiST 空间索引 + 属性索引 | PostgreSQL ≥ 12 / PostGIS ≥ 3 |

## 子命令

| 子命令 | 依赖 | 说明 |
|---|---|---|
| `plan` | 无 | 干跑：检查依赖可用性与执行计划，不落盘 |
| `fs-baseline` | **无（仅标准库）** | 文件系统基线：对象存储式定长块 write/read，吞吐（ops/s、MB/s）+ 延迟分位；**任何环境可即跑** |
| `postgis-import` | psycopg2 | 合成 CSV（复用 `../gen_synthetic_data.py`）→ LIST 分区表批量导入；分别度量 schema/导入/索引/ANALYZE 耗时 |
| `postgis-query` | psycopg2 | 分区聚合 / 空间 bbox（GiST）/ 属性查询基准，延迟分位 p50~p99，可选 `--explain` 采集计划 |
| `s3-baseline` | boto3 | 对象存储（MinIO/S3 协议）put/get/delete 吞吐与延迟分位 |

**优雅降级**：当前沙箱无 psycopg2/boto3 时，PostGIS/S3 子命令提示安装命令并以
退出码 3 降级退出，不虚构结果；`plan`/`fs-baseline` 不受影响。

## 快速开始

```bash
# 1) 依赖与计划检查（干跑）
python3 storage_bench.py plan

# 2) 文件系统基线（零依赖，任何环境可即跑；默认写后读、基准后自动清理）
python3 storage_bench.py fs-baseline --objects 200 --size-kb 64 --concurrency 4

# 3) PostGIS 导入基准（PoC 环境装好 psycopg2-binary 与 PostGIS 后）
#    缺省自动调用 ../gen_synthetic_data.py --preset smoke 生成合成数据
python3 storage_bench.py postgis-import --host 127.0.0.1 --dbname poc --user poc
#    或指向已生成的合成数据目录 / 更大预设
python3 storage_bench.py postgis-import --csv-dir ../../data/derived/anchor --districts 8

# 4) PostGIS 查询基准（先 import；--explain 采集计划用于人工解读分区裁剪/GiST）
python3 storage_bench.py postgis-query --iters 5 --explain

# 5) 对象存储基准（本地 MinIO 示例）
python3 storage_bench.py s3-baseline --endpoint http://127.0.0.1:9000 \
    --bucket matrixspace-poc --objects 100 --size-kb 64 --with-delete
```

## 安全护栏

- PostGIS / S3 目标**默认仅允许回环地址**（localhost/127.0.0.0/8/::1），
  防止误压生产/政务真实系统；非回环须显式 `--allow-remote` 并自行确认
  已获授权（治理：压测须真实授权，AI 不代为发起）。护栏先于依赖检查生效。
- `fs-baseline` 只在本工具创建的工作目录内读写，基准后默认清理
  （`--keep` 保留）。
- 退出码：`0` 成功 ｜ `1` 运行时错误 ｜ `2` 护栏拒绝 ｜ `3` 缺少可选依赖。

## 数据与口径

- 全部测试数据为**合成数据**（`data_src=SYNTHETIC`；导入时 `district_code`
  为对要素 id 的确定性哈希合成赋值，仅用于分区演示，**非真实行政区划**）；
- 结果落盘 JSON + CSV（默认 `./results/`，已 .gitignore），报告内含治理注记；
- `fs-baseline` 为本地文件系统基线（非 S3 协议吞吐），仅作对象存储的
  下限参考；S3 协议口径以 `s3-baseline` 在真实 MinIO/对象存储上的实测为准。

## 治理声明

本工具为 PoC 执行的工具准备（docs/36 §八-4），**不替代 PoC 真实执行结论**；
量化指标以真实环境实测为准，不达标走 CCB，AI 不代签、不虚构达标。
2.1.3 任务状态以 `pm/wbs.json` 为准，本工具落账不改变任何任务状态。