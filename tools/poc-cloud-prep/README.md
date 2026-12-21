# poc-cloud-prep — 云租赁到位准备包（判据 3 硬阻塞 A-3/A-4 解锁后一键开测）

> MatrixSpace PoC · 判据 3 闭环准备 ｜ 编制：司南（AI 产品经理）｜ 2026-12-21
> **定位**：docs/41 §十一-F 云租赁方案（项目负责人 2026-12-19 拍板：阿里云单平台 + 按量 + 单节点）的资源**到位后**，本包提供下单核对清单、到位首日序列与补测脚本入口。**资源未到位前本包不产生任何实测数据**；脚本产出的合成载荷一律标 SYNTHETIC，仅验证传输链路与机制，**不替代真实数据与生产性能**。
> **2026-12-22 状态更新**：项目负责人拍板「NAS 口径没问题，直接取消云租赁」——**本包转为备选/留档口径**：A-3/A-4 由 LAN 资源承接（.200 数据库 / .100 NAS，docs/41 §十一-H），本包仅在后续需要云目标环境时重新启用。

## 一、下单核对清单（对应 docs/41 §十一-F；**12-22 负责人拍板取消云租赁——本节留档备查、不再执行**）

| 资源 | 规格 | 决策口径 | 核对要点 |
|---|---|---|---|
| A-3 数据库服务器 | ECS 通用型 32C128G（g8i，AMD 版 g8a 再省 5~15%）+ ESSD 云盘 | **单节点**（不做主备；PoC 目标为容量验证非高可用） | ① 与 OSS **同地域**；② 数据盘容量待 C-3 Ⅲ级体量画像确认（暂按 500GB ESSD 占位，到位前可调整）；③ 按量付费 |
| A-4 对象存储 | OSS 标准存储 200GB（与 ECS 同地域） | 同地域 = ECS↔OSS 内网流量免费 | ① 记录 **内网 endpoint**（`-internal` 后缀）供脚本使用；② 创建 RAM 子账号仅授本 bucket 读写 |
| A-1/A-2 渲染客户端 | 宿主 GPU 跑法（成本≈0） | **不上云**——客户端 FPS 一律宿主/M4 实测（A-1 跑法见 docs/41 §十一-F） | 云 ECS 不跑浏览器 FPS（无 GPU 桌面需求） |

**费用口径**（docs/41 §十一-F，2026-12 行情）：ECS 32C128G 约 8 元/时 × 40~80 小时 + OSS 200GB ≈ 18 元/月 ≈ **合计 350~700 元**（5~10 测试日、每日 6~8 小时假设）；实际以官网活动价为准。
**合规提示**：PoC 用合成/非敏感数据，商业公有云做验证环境无问题；若后续有信创/政务云硬性要求，**生产环境**应走信创云，不适合短期 PoC（决策提示留项目负责人）。

## 二、到位首日序列（建议顺序）

```bash
# 0. 环境约定：复制 cloud_env.sh.example 为 cloud_env.sh 填入真实值后 source
source cloud_env.sh

# 1. 连通性与规格核验（ECS 上）
ssh $ECS_HOST 'nproc && free -g && df -h'   # 应见 32C / 128G / 数据盘挂载

# 2. 一键装 PG + PostGIS + pgpointcloud + Python 依赖（ECS 上）
bash ecs_setup.sh

# 3. E-3 Ⅲ级体量点云基线（容量/导入吞吐/查询延迟；体量参数待 C-3 确认）
python3 e3_pointcloud_baseline.py --points <Ⅲ级体量画像确认值> --allow-remote --out results-cloud-e3-<ts>

# 4. E-4 OSS 生产口径复测（s3-baseline 四档·内网 endpoint·--allow-remote 已授权口径）
bash e4_oss_retest.sh

# 5. E-2 100GB 级 3D Tiles 内网流式基准（带宽/并发流式；可用真实 tileset 目录叠加真实语义）
python3 e2_tiles_stream_bench.py --gb 100 --concurrency 8 --allow-remote --out results-cloud-e2-<ts>
#   真实语义叠加（可选）：--tiles-dir <本地 e1-tiles 目录> 上传真实 b3dm 而非合成载荷

# 6. 留痕回写：各 results-cloud-* 目录 → tools/poc-loadtest/ 或 docs/41 指定留痕规范 → 回写 docs/39 → 提请项目负责人确认（AI 不代签）
```

## 三、脚本清单

| 脚本 | 用途 | 关键参数 | 依赖 |
|---|---|---|---|
| `ecs_setup.sh` | ECS 一键装 PostgreSQL + PostGIS + pgpointcloud + psycopg2/boto3 | apt 包优先、源码 PGXS 兜底 | root/sudo |
| `e3_pointcloud_baseline.py` | Ⅲ级体量点云导入吞吐 + 空间查询延迟基线 | `--points`（必填·待 C-3）`--bbox` `--iters` | psycopg2（惰性·缺失提示 pip） |
| `e2_tiles_stream_bench.py` | OSS 内网上传/并发流式下载吞吐基准 | `--gb` `--object-mb` `--concurrency` `--tiles-dir`（可选真实 b3dm） | boto3（惰性） |
| `e4_oss_retest.sh` | s3-baseline 四档（64KB/1MB/16MB/128MB）OSS 生产口径复测 | 复用 `tools/poc-storage-bench/storage_bench.py` | storage_bench.py + boto3 |
| `cloud_env.sh.example` | 环境变量约定模板（云租赁口径） | — | — |
| `lan200_env.sh.example` | 环境变量约定模板（**局域网替代口径 · 192.168.10.200 数据库 + 192.168.10.100 NAS**，2026-12-21 追加） | — | — |

## 四、局域网替代口径（192.168.10.200 数据库服务器 · 2026-12-21 追加）

> 评估全文见 **docs/41 §十一-G**（三态评估 + 拆分决策）；本节为执行速查。

**判定摘要**：

| 角色 | 判定 | 要点 |
|---|---|---|
| A 常规环境构建机（B-1/B-2） | **达标** | 32C/122G 编译余量充足；见 `tools/poc-normal-env/prep_build_env.sh` |
| B-A3 Ⅲ级体量点云基线 | **有条件达标** | 前提①停他应用释放内存（负责人已确认可释放 64G）②C-3 先小体量探针再外推 ③报告标「局域网工作站替代、非云目标环境」；**12-21 晚更新**：.200 已装 PG 18.7 + PostGIS 3.6.2 + pointcloud 1.2.5、沙箱登录实测 OK（docs/41 §十一-H.1） |
| B-A4 100GB 级对象存储 | **不达标**（.200 不承接）→ **12-21 晚更新**：NAS 192.168.10.100 SeaweedFS 已部署、四档基线全 0 错误——三态建议=**达标（LAN 口径）**待负责人确认，见 §五 与 docs/41 §十一-H |

**用法（A-3 上 .200）**：

```bash
# 0. 环境约定：复制 lan200_env.sh.example 为 lan200_env.sh 填入真实值后 source
source lan200_env.sh

# 1. 前置：停 .200 上其他应用释放内存，复核 available（须远大于预估数据量）
ssh $ECS_HOST 'free -g && df -h'

# 2. 装 PG + PostGIS + pgpointcloud（与云口径同脚本；.200 用户为 wingzb 非 root，sudo 段需相应权限）
ssh $ECS_HOST 'bash -s' < ecs_setup.sh

# 3. E-3 Ⅲ级体量点云基线——先小体量探针（--points 100000）实测单点成本，再按 C-3 确认值外推
python3 e3_pointcloud_baseline.py --points 100000 --allow-remote --out results-lan-e3-probe-<ts>
python3 e3_pointcloud_baseline.py --points $E3_POINTS --allow-remote --out results-lan-e3-<ts>
```

**口径标注（必须写入报告）**：「**局域网工作站替代、非云目标环境**」——.200 为办公工作站（WiFi 在服、双有线口未插线、8080 被 Halogen Console 占用、磁盘空闲仅 196G），其结果**不替代云/生产环境性能结论**，仅用于Ⅲ级体量机制与容量验证。

**部署约束速记**：避开 8080；涉内网带宽口径的测试（E-2/E-4 类）不得以 .200 WiFi 充数；数据盘用量先 `df -h` 预估、超限即停；盘清理只出扫描报告、不动手。

## 五、NAS 对象存储口径（192.168.10.100 · 2026-12-21 晚追加）

> 部署与实测记录见 **docs/41 §十一-H**（H.1 .200 PG 记录 / H.2 .100 部署+四档表 / H.3 三态建议 / H.4 文档影响）；本节为执行速查。

**口径概要**：零刻 ME Mini NAS（fnOS）`192.168.10.100`，有线链路 1Gbps（enp2s0），`/vol1` 空闲约 2.9T；**SeaweedFS 4.58** 四进程部署（master 9333 / volume 8080 / filer 8888 / S3 网关 8333，systemd `seaweedfs.service` 自启，二进制与 E-4 本地基线同源），bucket `matrixspace-poc`。**s3-baseline 四档复测全 0 错误**：64KB put 373.1 ops/s·23.3MB/s ／ 1MB put 90.9 ops/s·91.0MB/s ／ 16MB put 6.3 ops/s·101.5MB/s ／ 128MB put 0.8 ops/s·97.7MB/s（大对象 ≈100MB/s ≈ 800Mbps；get 同量级略高）；留痕 `results-nas-e4-20261221-233944/`（工作区）。

**三态建议 → 负责人确认（2026-12-22）**：H-3 容量 ≥200GB ✅（/vol1 空 2.9T）／H-4 内网 ≥1Gbps 有线 ✅／S-4 S3 兼容端点 ✅ → **A-4 = 达标（LAN 口径）**；**负责人 2026-12-22 拍板「NAS 口径没问题，直接取消云租赁」——A-4 闭环、云租赁（§十一-F）整体取消**（docs/41 §十一-H.3 / docs/39 §六.14）。

**服务管理（.100 上执行）**：

```bash
systemctl status seaweedfs          # 服务状态（Type=oneshot · RemainAfterExit=yes）
sudo systemctl restart seaweedfs    # 重启四进程
tail -n 50 /vol1/seaweedfs/logs/master.log   # 四进程日志（master/volume/filer/s3）
# S3 凭据：/vol1/seaweedfs/conf/s3-identity.json（权限 600 · 仅落 NAS 本机，勿写入仓库/记忆）
```

**用法（A-4 复测 / E-2 走 NAS）**：`lan200_env.sh.example` 已内置 NAS 节（`OSS_ENDPOINT="http://192.168.10.100:8333"` ／ `OSS_BUCKET="matrixspace-poc"` ／ `OSS_REGION="us-east-1"` 占位）；四档复测 `bash e4_oss_retest.sh`，E-2 流式基准 `python3 e2_tiles_stream_bench.py --gb 100 --allow-remote`。

**fnOS 权限坑（已踩平·必读）**：`/vol1` 下新建目录默认权限 000（ssh umask 0022 下 mkdir 仍产 000），weed 按 stat 权限位不足拒启「-mdir Not writable」——修复 = `chmod 755` 全部目录/文件 + 启动脚本头部插入 `umask 022`。

## 六、口径与治理声明

1. **回环护栏**：storage_bench.py 默认拒绝非回环 endpoint；本包脚本面向**已授权云资源**，显式传 `--allow-remote`（与既有护栏语义一致：授权后放行）。
2. **合成数据**：e2/e3 的载荷生成均为 SYNTHETIC（固定 seed 可复现），报告 JSON 内含 `synthetic: true` 标注；**合成数据仅验证机制/链路/容量，不替代真实数据样本（C-3）与生产性能**。
3. **不虚构**：脚本只输出实测值；未执行项保持空白；量化阈值设定（C-2）与 Ⅲ级体量画像（C-3）留项目负责人。
4. **落账**：补测完成后留痕 → 回写 docs/39 → 提请项目负责人确认子任务状态；AI 不代签、不代判达标。