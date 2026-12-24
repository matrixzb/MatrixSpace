#!/bin/bash
# ecs_setup.sh — 云 ECS（Ubuntu/Debian 优先）一键装 PostgreSQL + PostGIS + pgpointcloud + Python 依赖
# 用法：在 ECS 上以 root/sudo 执行：bash ecs_setup.sh
# 前置（2026-12-24 口令轮换）：export POC_DB_PASSWORD=<poc 角色口令>——口令不在本脚本硬编码；
#   口令值存放于项目工作区私有文件（不入本仓库），由负责人/执行方运行时注入。
# 口径：apt 包优先；pgpointcloud 无 apt 包时源码 PGXS 兜底编译；装完做扩展启用与版本冒烟。
# 包名兼容（2026-12-21 .200 Ubuntu 26.04 实测）：postgis-3 / pointcloud / plpython3-18 命名口径。
set -u
log() { echo "[ecs-setup $(date +%H:%M:%S)] $*"; }

command -v apt-get >/dev/null 2>&1 || { log "⚠️ 非 apt 系发行版：请按发行版包管理器手动安装 postgresql/postgis/pgpointcloud 后重跑本脚本的扩展启用段"; }

# ---------- 1. apt 包 ----------
if command -v apt-get >/dev/null 2>&1; then
  apt-get update -y >/dev/null 2>&1 || log "⚠️ apt update 失败（检查源/网络）"
  PG_VER=$(apt-cache policy postgresql 2>/dev/null | awk '/Candidate:/{print $2}' | cut -d. -f1)
  PG_VER=${PG_VER:-16}
  log "PostgreSQL 候选版本: ${PG_VER}"
  # postgis 包名兼容：postgresql-XX-postgis（旧）/ postgresql-XX-postgis-3（Ubuntu 24.04+/26.04）
  apt-get install -y postgresql postgresql-contrib "postgresql-${PG_VER}-postgis" \
      python3-pip python3-dev build-essential git >/dev/null 2>&1 \
    || apt-get install -y postgresql postgresql-contrib "postgresql-${PG_VER}-postgis-3" \
      python3-pip python3-dev build-essential git >/dev/null 2>&1 \
    || log "⚠️ 主包装配部分失败，继续尝试 pgpointcloud"
  # plpython3u（E-3 依赖）：包名兼容 postgresql-XX-plpython3 / postgresql-plpython3-XX（Ubuntu 26.04）
  apt-get install -y "postgresql-${PG_VER}-plpython3" >/dev/null 2>&1 \
    || apt-get install -y "postgresql-plpython3-${PG_VER}" >/dev/null 2>&1 \
    || log "⚠️ plpython3 包未找到（E-3 需 plpython3u 时请人工加装）"
  # pgpointcloud：apt 包存在则装（包名兼容 -pgpointcloud / -pointcloud），不存在转源码
  if apt-get install -y "postgresql-${PG_VER}-pgpointcloud" >/dev/null 2>&1 \
     || apt-get install -y "postgresql-${PG_VER}-pointcloud" >/dev/null 2>&1; then
    log "pgpointcloud 经 apt 安装成功"
    PC_VIA="apt"
  else
    log "pgpointcloud 无 apt 包 → 源码 PGXS 兜底编译"
    apt-get install -y "postgresql-server-dev-${PG_VER}" >/dev/null 2>&1 || log "⚠️ server-dev 安装失败"
    PC_DIR=/tmp/pointcloud-src
    rm -rf "$PC_DIR"
    git clone --depth 1 https://github.com/pgpointcloud/pointcloud "$PC_DIR" >/dev/null 2>&1 || { log "⚠️ pointcloud 克隆失败"; PC_VIA="fail"; }
    if [ -d "$PC_DIR" ]; then
      ( cd "$PC_DIR" && make PG_CONFIG=/usr/lib/postgresql/${PG_VER}/bin/pg_config LDFLAGS="$(pg_config --ldflags 2>/dev/null)" install >/dev/null 2>&1 \
        && make -C extensions/pointcloud PG_CONFIG=/usr/lib/postgresql/${PG_VER}/bin/pg_config install >/dev/null 2>&1 ) \
        && PC_VIA="src" || { log "⚠️ 源码编译失败，pgpointcloud 待人工处理"; PC_VIA="fail"; }
    fi
  fi
fi

# ---------- 2. Python 依赖 ----------
pip3 install --quiet psycopg2-binary boto3 2>/dev/null && log "psycopg2-binary / boto3 就绪" || log "⚠️ pip 安装失败（检查网络/镜像）"

# ---------- 3. 服务与库 ----------
systemctl enable postgresql >/dev/null 2>&1
systemctl restart postgresql >/dev/null 2>&1 || service postgresql restart >/dev/null 2>&1
sleep 2
: "${POC_DB_PASSWORD:?poc 角色口令未注入：export POC_DB_PASSWORD=<口令> 后再执行（2026-12-24 轮换·禁止硬编码口令）}"
sudo -u postgres psql -tc "SELECT 1 FROM pg_roles WHERE rolname='poc'" | grep -q 1 \
  || sudo -u postgres psql -c "CREATE ROLE poc LOGIN PASSWORD '$POC_DB_PASSWORD'" >/dev/null 2>&1
sudo -u postgres psql -tc "SELECT 1 FROM pg_database WHERE datname='matrixspace_poc'" | grep -q 1 \
  || sudo -u postgres psql -c "CREATE DATABASE matrixspace_poc OWNER poc" >/dev/null 2>&1

# ---------- 4. 扩展启用 + 版本冒烟 ----------
sudo -u postgres psql -d matrixspace_poc -c "CREATE EXTENSION IF NOT EXISTS postgis;" >/dev/null 2>&1 && log "postgis 扩展就绪"
sudo -u postgres psql -d matrixspace_poc -c "CREATE EXTENSION IF NOT EXISTS pointcloud;" >/dev/null 2>&1 && log "pointcloud 扩展就绪" || log "⚠️ pointcloud 扩展未启用（检查 PC_VIA=${PC_VIA:-?}）"
echo "--- 版本冒烟 ---"
sudo -u postgres psql -d matrixspace_poc -tAc "SELECT postgis_lib_version();" 2>&1
sudo -u postgres psql -d matrixspace_poc -tAc "SELECT extversion FROM pg_extension WHERE extname='pointcloud';" 2>&1
log "完成。下一步：source cloud_env.sh && python3 e3_pointcloud_baseline.py --points <C-3 确认值>"