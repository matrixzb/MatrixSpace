# PostgreSQL 内存参数配置规范（点云空间查询场景）

**状态**：已入册 v1.0 · 2026-12-25 · 负责人裁决「保持当前组合 + 规范记上 effective_cache_size 勿设 40GB」· 柯制图代录（AI 不代签）
**性质**：通用运维资产——适用于一切基于 PostgreSQL + PostGIS/pointcloud 的空间查询部署，**无论方案 C 是否主推**。
**事实依据**：E-3 内存调优实执行与三轮同口径复测（results-e3-clean-env-retest-20261225/memory_tuning_retest_report.md·证据文件存私有工作区不入公开仓库）——`effective_cache_size=40GB` 诱发查询计划翻转，全范围查询 6,394ms→11,837ms（退化 85%）、中框 756ms→2,855ms（退化 3.8×）；会话级只读诊断 [A]/[B]/[C] 坐实因果。

---

## 规则 1（禁止性）：effective_cache_size 不得设为远超实际的过大值

- **`effective_cache_size` 是给规划器的「可用缓存提示」，不是实际内存分配**；设得过大会让规划器误判「数据全在缓存」，从而对大范围/中框空间查询选错访问路径。
- **禁止**：在本项目 PoC 单机口径（122Gi 内存、点云数据 ~9Gi）下将 `effective_cache_size` 设为 `40GB` 这类过大值。
- **实测教训**：设 `40GB` 时规划器对全域框改选 GIST 表达式索引逐点扫描（`Index Scan`，41,658,201 次 shared hit），取代原本的顺序扫描（`Seq Scan`），全范围查询退化 85%；中框由 `Bitmap Heap Scan`（756ms）翻转为 `Index Scan`（2,855ms）。保持 `4GB` 时两档均正常（6,450ms / 749ms）。
- **口径**：该值应反映「PG 共享缓存 + OS 页缓存」中规划器可指望的容量，须与实际部署内存和数据规模相称；调整前须做计划回归验证（见规则 2）。

## 规则 2（验收性）：内存参数变更后必须做计划回归验证

- 调整 `shared_buffers` / `work_mem` / `effective_cache_size` 后，**不得仅以「参数生效」为完成标准**，须对典型空间查询（全范围 / 中框 / 小框）做 `EXPLAIN` 计划核对与同口径延迟复测。
- 若出现访问路径翻转（`Seq Scan` ↔ `Index Scan` ↔ `Bitmap Heap Scan`）且延迟退化，立即回滚触发翻转的参数（优先 `effective_cache_size`）并重测确认。
- `shared_buffers` 属 postmaster 级参数，修改后须重启方生效；`effective_cache_size` 可 `ALTER SYSTEM` + `pg_reload_conf()` 在线生效，回滚无需重启。

## 规则 3（预期管理）：扩容内存不是空间查询提速的通用手段

- 点云大范围查询的瓶颈在 CPU 逐点几何解码（`st_geomfromewkb(pc_asbinary(pa))`）与压缩块解压 + tuplestore 物化，而非内存命中不足。
- 实测：释放 .200 上全部抢占资源的进程 + 将 `shared_buffers` 由 128MB 提至 8GB 后，全范围与压缩路径延迟几乎无改善（纯B full 6,394→6,450ms、纯A full 11,698→11,608ms）。提速须转向「减少解压/解码工作量」或「并行化 / 预计算」（见提速优化路线草案）。

## 当前 PoC 生效配置（.200 · 2026-12-25 负责人裁决保持）

| 参数 | 值 | 说明 |
|---|---|---|
| shared_buffers | 8GB | postmaster 级·重启生效 |
| work_mem | 256MB | 每操作排序/哈希上限·生产须按并发数核算 |
| effective_cache_size | **4GB** | 规划器提示·**勿设 40GB**（规则 1） |

> 生产定值须按目标机器内存、数据规模与并发连接数另行核算；本表仅为 .200 PoC 单机口径。

## 适用范围与不适用

- 适用：基于 PostgreSQL + PostGIS/pointcloud + GIST 空间查询的部署与内存参数调优。
- 不适用：纯 OLTP 非空间场景（计划翻转经验不直接外推）；生产并发配置不可直接套用 PoC 单机值。

## 修订记录

- v1.0（2026-12-25）：入册（docs/54）。负责人 2026-12-25 03:2x 裁决「保持当前组合（8GB/256MB/4GB）+ 规范记上 effective_cache_size 勿设 40GB」；柯制图代录；依据 E-3 内存调优三轮复测与会话级计划诊断；修订记录 append-only。
