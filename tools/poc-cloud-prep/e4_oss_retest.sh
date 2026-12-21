#!/bin/bash
# e4_oss_retest.sh — E-4 对象存储生产口径复测（OSS·内网 endpoint·s3-baseline 四档）
# 复用 tools/poc-storage-bench/storage_bench.py（回环护栏以 --allow-remote 显式放行·已授权云资源口径）。
# 用法：source cloud_env.sh && bash e4_oss_retest.sh [输出目录]
# 四档：64KB / 1MB / 16MB / 128MB（与本地 SeaweedFS s3-baseline 基线同档·可横比链路差异）
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
BENCH="$(cd "$HERE/../poc-storage-bench" && pwd)/storage_bench.py"
OUT="${1:-results-oss-$(date +%Y%m%d-%H%M%S)}"
: "${OSS_ENDPOINT:?缺 OSS_ENDPOINT（source cloud_env.sh）}"
: "${OSS_BUCKET:?缺 OSS_BUCKET}"
: "${OSS_REGION:?缺 OSS_REGION}"
: "${OSS_ACCESS_KEY_ID:?缺 OSS_ACCESS_KEY_ID}"
: "${OSS_SECRET_ACCESS_KEY:?缺 OSS_SECRET_ACCESS_KEY}"

echo "===== E-4 OSS 生产口径复测（内网 endpoint·四档） ====="
echo "endpoint: $OSS_ENDPOINT  bucket: $OSS_BUCKET  region: $OSS_REGION"
echo "口径: 合成载荷（seed=42）·仅吞吐/延迟分位验证·不替代真实数据"

for tier in "64 1000" "1024 200" "16384 40" "131072 8"; do
  set -- $tier
  SIZE_KB=$1; OBJS=$2
  echo "--- 档: ${SIZE_KB}KB × ${OBJS} 对象 ---"
  python3 "$BENCH" s3-baseline \
    --endpoint "$OSS_ENDPOINT" --bucket "$OSS_BUCKET" --region "$OSS_REGION" \
    --access-key "$OSS_ACCESS_KEY_ID" --secret-key "$OSS_SECRET_ACCESS_KEY" \
    --size-kb "$SIZE_KB" --objects "$OBJS" --concurrency 4 --seed 42 \
    --allow-remote --out "$OUT" || echo "⚠️ 档 ${SIZE_KB}KB 执行失败·如实记录勿重试硬跑"
done

echo "===== 完成。输出目录: $OUT ====="
echo "判读：与本地 SeaweedFS 基线（docs/39 §六.1·四档全 0 错误）横比→内网带宽/延迟差异即云口径增量；留项目负责人判读。"