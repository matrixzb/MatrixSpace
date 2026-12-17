#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_synthetic_data.py — MatrixSpace Ⅲ级合成空间数据生成工具（PoC 压测数据准备）

定位
----
为 WBS 2.1.2（二三维融合 PoC）/ 2.1.3（时空存储 PoC）生成**合成**矢量测试数据：
建筑（多边形+属性）、地下管线（折线+属性）、管线附属点、POI 四层。
对应 docs/36 §四（测试数据策略：合成优先）与 §八-1（AI 侧可立即准备项）。

治理声明（重要）
----------------
1. 本工具产出为**纯合成数据**，不代表任何真实地理实体；每条记录带 data_src=SYNTHETIC
   标记，输出目录含 manifest.json（生成参数 + 合成数据免责声明）。
2. 合成数据仅用于 PoC 压测与功能验证，**不替代 PoC 真实执行结论**；
   量化指标以真实环境实测为准（docs/36 §五）。
3. 不使用真实涉密数据；如需真实数据联动，按 docs/10 B3 由安全专家团确认。

预设档位（承接 docs/33 §八 管线域锚点 + Ⅲ级设计基线）
------------------------------------------------------
- smoke        冒烟级：建筑 5 千 / 管线 50 km / POI 500，脚本自检用（秒级）；
- anchor       管线域锚点（当前负载基线）：建成区 500 km² / 管线 30000 km /
               建筑 100 万栋（docs/33 §8.1 已确认）/ 管线线段约 30 万条
               （按平均段长 100 m 估算，对应 docs/33 §8.2「10 万~50 万元件级」）；
- class3_high  Ⅲ级·重载设计上限（全幅预留）：约 1000 km² / 矢量合计约 1000 万条
               （建筑 800 万 + 管线线段约 120 万 + 附属点 30 万 + POI 70 万）。

用法示例
--------
  # 冒烟自检（秒级）
  python3 tools/gen_synthetic_data.py --preset smoke --out /tmp/ms_synth_smoke

  # 管线域锚点（基线负载，约 150 万条）
  python3 tools/gen_synthetic_data.py --preset anchor --out data/poc/anchor

  # Ⅲ级上限（约 1000 万条，耗时较长，建议后台执行）
  python3 tools/gen_synthetic_data.py --preset class3_high --out data/poc/class3_high

  # 自定义规模（如 10% 缩量试跑）/ 仅看参数不落盘
  python3 tools/gen_synthetic_data.py --preset anchor --scale 0.1 --out /tmp/ms_small
  python3 tools/gen_synthetic_data.py --preset class3_high --dry-run

输出格式
--------
- 每层一个 CSV（含 wkt 列；PoC 环境可用 ogr2ogr 转 GeoPackage/Shapefile 后入 PostGIS，
  或 ST_GeomFromText 直接导入，见 docs/37 环境清单）；
- 可选 GeoJSON（--geojson，流式写出合并文件，可供 MapLibre/静态服务器直接预览）；
- manifest.json：生成参数、各层记录数、管线总长、随机种子、合成数据免责声明。
- GeoPackage 不在本工具内生成（本环境无 geopandas，优雅降级；安装后可自行用
  geopandas/ogr2ogr 转换，工具不引入额外依赖）。

坐标系与换算口径
----------------
- 输出为 WGS84 经纬度（与 CGCS2000 差异厘米~分米级，合成数据不做严扣）；
- 面积/长度换算：1° 纬度 ≈ 111.32 km，1° 经度 ≈ 111.32·cos(中心纬度) km，
  属平台侧**估算口径**（docs/33 §8.4 流程改进：业务口径输入、技术口径换算并标注估算）；
- 经度收缩按中心纬度近似（合成数据对局部收缩不敏感）。

依赖：Python ≥ 3.9 标准库；shapely 可选（仅 --validate 抽样几何时用到）。
"""

from __future__ import annotations

import argparse
import csv
import itertools
import json
import math
import os
import random
import time
from datetime import datetime, timezone

TOOL_VERSION = "1.0.0"
SYNTH_FLAG = "SYNTHETIC"
M_PER_DEG_LAT = 111_320.0  # 1° 纬度 ≈ 111.32 km（估算口径）


# ---------------------------------------------------------------------------
# 预设档位
# ---------------------------------------------------------------------------
PRESETS = {
    "smoke": {
        "desc": "冒烟自检级",
        "area_km2": 25.0,
        "buildings": 5_000,
        "pipeline_km": 50.0,
        "pipeline_points": 200,
        "poi": 500,
        "seg_len_m": 100.0,
    },
    "anchor": {
        "desc": "管线域锚点（当前负载基线，docs/33 §8.1：500 km² / 30000 km / 100 万栋）",
        "area_km2": 500.0,
        "buildings": 1_000_000,
        "pipeline_km": 30_000.0,
        "pipeline_points": 80_000,
        "poi": 100_000,
        "seg_len_m": 100.0,
    },
    "class3_high": {
        "desc": "Ⅲ级·重载设计上限（全幅预留，矢量合计约 1000 万条）",
        "area_km2": 1000.0,
        "buildings": 8_000_000,
        "pipeline_km": 120_000.0,
        "pipeline_points": 300_000,
        "poi": 700_000,
        "seg_len_m": 100.0,
    },
}

# 管线类型：(名称, 权重, 可选材质)
PIPE_TYPES = [
    ("给水", 0.25, ["球墨铸铁", "PE", "钢管"]),
    ("排水", 0.25, ["混凝土", "HDPE", "玻璃钢"]),
    ("燃气", 0.15, ["PE", "钢管"]),
    ("热力", 0.10, ["钢管", "预制直埋保温管"]),
    ("电力", 0.15, ["电缆排管", "钢管"]),
    ("通信", 0.10, ["梅花管", "钢管"]),
]
POINT_TYPES = [("阀门", 0.40), ("检修井", 0.40), ("消火栓", 0.12), ("采集点", 0.08)]
BLD_USES = [("住宅", 0.40), ("办公", 0.18), ("商业", 0.16), ("工业", 0.10),
            ("公共", 0.08), ("混合", 0.08)]
POI_CATS = [("学校", 0.18), ("医院", 0.10), ("商业网点", 0.28), ("公园绿地", 0.14),
            ("机关办公", 0.12), ("交通枢纽", 0.10), ("市政设施", 0.08)]


def _cum(table):
    """[(名称, 权重)] → [(名称, 累计权重)]"""
    out, acc = [], 0.0
    for name, w in table:
        acc += w
        out.append((name, acc))
    return out


PIPE_TYPES_CUM = []
_acc = 0.0
for _n, _w, _m in PIPE_TYPES:
    _acc += _w
    PIPE_TYPES_CUM.append((_n, _acc, _m))
BLD_USES_CUM = _cum(BLD_USES)
POI_CATS_CUM = _cum(POI_CATS)
POINT_TYPES_CUM = _cum(POINT_TYPES)


def _pick(cum, r):
    for name, acc in cum:
        if r <= acc:
            return name
    return cum[-1][0]


def _pick_pipe(r):
    for name, acc, mats in PIPE_TYPES_CUM:
        if r <= acc:
            return name, mats
    return PIPE_TYPES_CUM[-1][0], PIPE_TYPES_CUM[-1][2]


def log(msg: str):
    print(f"[gen_synthetic_data] {msg}", flush=True)


# ---------------------------------------------------------------------------
# 地理参考（局部经纬网 + 米→度换算）
# ---------------------------------------------------------------------------
class GeoRef:
    def __init__(self, lat: float, lon: float, area_km2: float):
        self.lat, self.lon = lat, lon
        self.m_per_deg_lon = M_PER_DEG_LAT * math.cos(math.radians(lat))
        side_km = math.sqrt(area_km2)
        self.side_m = side_km * 1000.0
        half_lat = side_km * 1000.0 / (2.0 * M_PER_DEG_LAT)
        half_lon = side_km * 1000.0 / (2.0 * self.m_per_deg_lon)
        self.lat_min, self.lat_max = lat - half_lat, lat + half_lat
        self.lon_min, self.lon_max = lon - half_lon, lon + half_lon

    def dlat(self, meters: float) -> float:
        return meters / M_PER_DEG_LAT

    def dlon(self, meters: float) -> float:
        return meters / self.m_per_deg_lon

    def clamp_lat(self, v):
        return min(max(v, self.lat_min), self.lat_max)

    def clamp_lon(self, v):
        return min(max(v, self.lon_min), self.lon_max)

# ---------------------------------------------------------------------------
# 建筑层：热点聚簇 + 抖动网格（期望接受率预估 → 网格密度自适应）
# ---------------------------------------------------------------------------
def _make_hotspots(geo: GeoRef, rng: random.Random):
    spots = []
    span_lat = geo.lat_max - geo.lat_min
    span_lon = geo.lon_max - geo.lon_min
    for _ in range(3):
        hl = rng.uniform(geo.lat_min + 0.12 * span_lat, geo.lat_max - 0.12 * span_lat)
        ln = rng.uniform(geo.lon_min + 0.12 * span_lon, geo.lon_max - 0.12 * span_lon)
        sigma = geo.side_m / rng.uniform(5.0, 9.0)
        spots.append((hl, ln, sigma))
    return spots


def _weight_fn(geo: GeoRef, spots):
    def weight(lat, lon):
        w = 0.20
        for hl, ln, sigma in spots:
            dx = (lat - hl) * M_PER_DEG_LAT
            dy = (lon - ln) * geo.m_per_deg_lon
            w += 0.9 * math.exp(-(dx * dx + dy * dy) / (2.0 * sigma * sigma))
        return min(w, 1.0)
    return weight


def _cell_hash(i: int, j: int, seed: int) -> int:
    """确定性网格散列（同 seed 同格 → 同值），使"计数遍历"与"产出遍历"完全一致。"""
    h = ((i * 73856093) ^ (j * 19349663) ^ (seed * 83492791)) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 1274126177) & 0xFFFFFFFF
    h ^= h >> 16
    return h


def gen_buildings(geo: GeoRef, target: int, rng: random.Random):
    """生成器：产出建筑记录 dict（含 wkt）。热点聚簇模拟建成区密度梯度。

    实现要点：格子接受判定用**确定性散列**（不耗随机流），先"计数遍历"定网格
    密度、再"产出遍历"单次写出——两遍判定完全一致，杜绝重试导致的重复记录。
    """
    if target <= 0:
        return
    spots = _make_hotspots(geo, rng)
    weight = _weight_fn(geo, spots)
    seed = rng.getrandbits(32)

    def cell_accept(i, j, dlat_c, dlon_c):
        lat_c = geo.lat_min + (j + 0.5) * dlat_c
        lon_c = geo.lon_min + (i + 0.5) * dlon_c
        u = (_cell_hash(i, j, seed) % 100000) / 100000.0
        return u < weight(lat_c, lon_c), lat_c, lon_c

    # 预估平均接受率（采样 2000 点），给出初始网格密度
    rate_sum = 0.0
    for _ in range(2000):
        rate_sum += weight(rng.uniform(geo.lat_min, geo.lat_max),
                           rng.uniform(geo.lon_min, geo.lon_max))
    est_rate = max(rate_sum / 2000, 1e-4)

    # 计数遍历：确定网格密度（只计数不产出）
    n_grid = max(2, int(math.sqrt(target / est_rate)))
    for _attempt in range(10):
        cell_m = geo.side_m / n_grid
        dlat_c = geo.dlat(cell_m)
        dlon_c = geo.dlon(cell_m)
        count = 0
        for i in range(n_grid):
            for j in range(n_grid):
                if cell_accept(i, j, dlat_c, dlon_c)[0]:
                    count += 1
                    if count >= target:
                        break
            if count >= target:
                break
        if count >= target:
            break
        n_grid = int(n_grid * 1.25)
    else:
        log(f"警告：网格密度加密 10 轮仍不足，实际产出可能低于目标（{target:,}）")

    cell_m = geo.side_m / n_grid
    dlat_c = geo.dlat(cell_m)
    dlon_c = geo.dlon(cell_m)
    log(f"建筑层网格确定：{n_grid}×{n_grid}，格宽约 {cell_m:.0f} m")

    # 产出遍历：与计数遍历同规则，数量精确一致
    written = 0
    for i in range(n_grid):
        for j in range(n_grid):
            if written >= target:
                log(f"建筑层完成：{written:,} 条")
                return
            ok, lat_c, lon_c = cell_accept(i, j, dlat_c, dlon_c)
            if not ok:
                continue
            lat = geo.clamp_lat(lat_c + rng.uniform(-0.3, 0.3) * dlat_c)
            lon = geo.clamp_lon(lon_c + rng.uniform(-0.3, 0.3) * dlon_c)
            written += 1
            max_side = min(35.0, cell_m * 0.85)
            w = rng.uniform(max(4.0, max_side * 0.35), max_side)
            h = rng.uniform(max(4.0, max_side * 0.35), max_side)
            dlat_h = geo.dlat(h)
            dlon_w = geo.dlon(w)
            x0, x1 = lon - dlon_w / 2, lon + dlon_w / 2
            y0, y1 = lat - dlat_h / 2, lat + dlat_h / 2
            floors = max(1, min(1 + abs(int(rng.gauss(6, 8))), 60))
            wkt = (f"POLYGON(({x0:.7f} {y0:.7f}, {x1:.7f} {y0:.7f}, "
                   f"{x1:.7f} {y1:.7f}, {x0:.7f} {y1:.7f}, {x0:.7f} {y0:.7f}))")
            yield {
                "bld_id": f"B{written:08d}",
                "name": f"合成建筑-{written:07d}",
                "use_type": _pick(BLD_USES_CUM, rng.random()),
                "floors": floors,
                "height_m": round(floors * 3.0, 1),
                "footprint_m2": round(w * h, 1),
                "build_year": rng.randint(1990, 2025),
                "data_src": SYNTH_FLAG,
                "wkt": wkt,
            }
    log(f"建筑层完成：{written:,} 条（目标 {target:,}）")


# ---------------------------------------------------------------------------
# 管线层：主干网格 + 分支随机游走，长度预算制；同步流式落盘
# ---------------------------------------------------------------------------
PIPE_HEADERS = ["seg_id", "pipe_type", "material", "diameter_mm", "depth_m",
                "build_year", "status", "length_m", "data_src", "wkt"]
POINT_HEADERS = ["pt_id", "point_type", "related_seg", "data_src", "wkt"]


def gen_pipelines(geo: GeoRef, budget_km: float, seg_len_m: float,
                  points_target: int, rng: random.Random, out_dir: str):
    """一次遍历生成管线线段并写 pipelines.csv；附属点从端点候选池采样写 points.csv。
    返回 (线段数, 总长米, 附属点数)。"""
    budget_m = budget_km * 1000.0
    est_seg = max(budget_m / seg_len_m, 1.0)
    # 端点候选池：按目标点数反推采样率，池上限 = 2×目标，控制内存
    cand_cap = 2 * points_target if points_target else 0
    sample_rate = min(0.6, max(0.02, (2 * points_target) / est_seg)) if points_target else 0.0

    acc_m = 0.0
    seg_count = 0
    cand_pool = []
    log_every = max(100_000, int(est_seg / 6))

    seg_path = os.path.join(out_dir, "pipelines.csv")
    f_seg = open(seg_path, "w", newline="", encoding="utf-8")
    w_seg = csv.writer(f_seg)
    w_seg.writerow(PIPE_HEADERS)

    def add_seg(lat1, lon1, lat2, lon2):
        nonlocal acc_m, seg_count
        length = math.hypot((lat2 - lat1) * M_PER_DEG_LAT,
                            (lon2 - lon1) * geo.m_per_deg_lon)
        if length < 1.0:
            return False
        acc_m += length
        seg_count += 1
        ptype, mats = _pick_pipe(rng.random())
        row = (
            f"S{seg_count:08d}",
            ptype,
            rng.choice(mats),
            rng.choice([100, 200, 300, 400, 600, 800, 1000, 1200]),
            round(rng.uniform(0.8, 4.0), 2),
            rng.randint(1995, 2025),
            rng.choices(["在役", "废弃", "维修"], [90, 6, 4])[0],
            round(length, 1),
            SYNTH_FLAG,
            f"LINESTRING({lon1:.7f} {lat1:.7f}, {lon2:.7f} {lat2:.7f})",
        )
        w_seg.writerow(row)
        if cand_cap and len(cand_pool) < cand_cap and rng.random() < sample_rate:
            cand_pool.append((lat2, lon2, row[0]))
        if seg_count % log_every == 0:
            log(f"管线线段 {seg_count:,} / 预计 {int(est_seg):,}（{acc_m/1000:,.0f} km / {budget_km:,.0f} km）")
        return True

    # 1) 主干网格：间距约 side/6，长度预算 ≤ 25%
    trunk_spacing = max(500.0, geo.side_m / 6.0)
    n_trunk = max(1, int(geo.side_m / trunk_spacing))
    for k in range(n_trunk + 1):
        if acc_m >= budget_m * 0.25:
            break
        lat = geo.lat_min + k * geo.dlat(trunk_spacing)
        if lat > geo.lat_max:
            break
        lon = geo.lon_min
        while lon < geo.lon_max and acc_m < budget_m * 0.25:
            lon2 = min(lon + geo.dlon(seg_len_m), geo.lon_max)
            if not add_seg(lat, lon, lat, lon2):
                break
            lon = lon2
        if acc_m >= budget_m * 0.25:
            break
        lon = geo.lon_min + k * geo.dlon(trunk_spacing)
        if lon > geo.lon_max:
            break
        lat = geo.lat_min
        while lat < geo.lat_max and acc_m < budget_m * 0.25:
            lat2 = min(lat + geo.dlat(seg_len_m), geo.lat_max)
            if not add_seg(lat, lon, lat2, lon):
                break
            lat = lat2
    trunk_km = acc_m / 1000
    log(f"管线主干完成：约 {trunk_km:,.1f} km（预算 {budget_km:,.0f} km 的 {acc_m/budget_m*100:.1f}%）")

    # 2) 分支随机游走补足预算（起点吸附到主干网格，方向带惯性）
    guard = int(budget_m / seg_len_m * 2) + 10_000
    while acc_m < budget_m and guard > 0:
        guard -= 1
        lat = geo.clamp_lat(rng.uniform(geo.lat_min, geo.lat_max))
        lon = geo.clamp_lon(rng.uniform(geo.lon_min, geo.lon_max))
        # 吸附到主干网格线（制造"接驳"观感）
        lat = geo.clamp_lat(geo.lat_min
                            + round((lat - geo.lat_min) / geo.dlat(trunk_spacing))
                            * geo.dlat(trunk_spacing))
        bearing = rng.uniform(0.0, 2.0 * math.pi)
        for _ in range(rng.randint(3, 12)):
            if acc_m >= budget_m:
                break
            bearing += rng.gauss(0.0, 0.35)
            step_m = seg_len_m * rng.uniform(0.8, 1.2)
            lat2 = geo.clamp_lat(lat + geo.dlat(math.sin(bearing) * step_m))
            lon2 = geo.clamp_lon(lon + geo.dlon(math.cos(bearing) * step_m))
            if not add_seg(lat, lon, lat2, lon2):
                break
            lat, lon = lat2, lon2
    log(f"管线总长完成：{acc_m/1000:,.1f} km（预算 {budget_km:,.0f} km），线段 {seg_count:,} 条")
    f_seg.close()

    # 3) 附属点：候选池采样
    pts_written = 0
    if points_target and cand_pool:
        rng.shuffle(cand_pool)
        pt_path = os.path.join(out_dir, "points.csv")
        with open(pt_path, "w", newline="", encoding="utf-8") as f_pt:
            w_pt = csv.writer(f_pt)
            w_pt.writerow(POINT_HEADERS)
            for i, (plat, plon, seg_id) in enumerate(cand_pool[:points_target], 1):
                w_pt.writerow((f"T{i:08d}", _pick(POINT_TYPES_CUM, rng.random()),
                               seg_id, SYNTH_FLAG, f"POINT({plon:.7f} {plat:.7f})"))
                pts_written += 1
        log(f"管线附属点：{pts_written:,} 个（候选池 {len(cand_pool):,}）")
    elif points_target:
        log(f"管线附属点：候选池为空，跳过（目标 {points_target:,}）")

    return seg_count, acc_m, pts_written


# ---------------------------------------------------------------------------
# POI 层
# ---------------------------------------------------------------------------
def gen_poi(geo: GeoRef, target: int, rng: random.Random):
    for i in range(1, target + 1):
        lat = rng.uniform(geo.lat_min, geo.lat_max)
        lon = rng.uniform(geo.lon_min, geo.lon_max)
        cat = _pick(POI_CATS_CUM, rng.random())
        yield {
            "poi_id": f"P{i:08d}",
            "name": f"合成{cat}-{i:07d}",
            "category": cat,
            "data_src": SYNTH_FLAG,
            "wkt": f"POINT({lon:.7f} {lat:.7f})",
        }


# ---------------------------------------------------------------------------
# 输出写出（流式）
# ---------------------------------------------------------------------------
BLD_HEADERS = ["bld_id", "name", "use_type", "floors", "height_m", "footprint_m2",
               "build_year", "data_src", "wkt"]
POI_HEADERS = ["poi_id", "name", "category", "data_src", "wkt"]


def write_csv(path: str, headers, records) -> int:
    n = 0
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for rec in records:
            w.writerow([rec[h] for h in headers])
            n += 1
    return n


def replay_csv(path: str):
    """逐行回放 CSV 为 dict（供 GeoJSON 流式输出复用，避免二次生成）。"""
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            yield row


def wkt_to_geojson(wkt: str):
    """极简 WKT→GeoJSON（仅支持本工具产出的 POLYGON/LINESTRING/POINT）。"""
    if wkt.startswith("POINT"):
        x, y = map(float, wkt[6:-1].split())
        return {"type": "Point", "coordinates": [x, y]}
    if wkt.startswith("LINESTRING"):
        coords = [list(map(float, p.split())) for p in wkt[11:-1].split(",")]
        return {"type": "LineString", "coordinates": coords}
    if wkt.startswith("POLYGON"):
        ring = [list(map(float, p.split())) for p in wkt[9:-2].split(",")]
        return {"type": "Polygon", "coordinates": [ring]}
    raise ValueError(f"不支持的 WKT: {wkt[:30]}")


def write_geojson(path: str, layer_specs) -> None:
    """layer_specs: [(层名, csv 路径, 几何列名)]；流式写合并 FeatureCollection。"""
    with open(path, "w", encoding="utf-8") as f:
        f.write('{"type": "FeatureCollection", "features": [\n')
        first = True
        for layer_name, csv_path, geom_col in layer_specs:
            for rec in replay_csv(csv_path):
                geom = wkt_to_geojson(rec.pop(geom_col))
                props = dict(rec)
                props["layer"] = layer_name
                if not first:
                    f.write(",\n")
                json.dump({"type": "Feature", "geometry": geom, "properties": props},
                          f, ensure_ascii=False)
                first = False
        f.write("\n]}\n")


def validate_sample(out_dir: str, n: int = 200):
    """抽样几何校验（shapely 可选）。"""
    try:
        from shapely import wkt as shapely_wkt
    except ImportError:
        log("未安装 shapely，跳过几何校验（pip install shapely 可启用）")
        return
    for fname in ("buildings.csv", "pipelines.csv", "points.csv", "poi.csv"):
        path = os.path.join(out_dir, fname)
        if not os.path.exists(path):
            continue
        with open(path, newline="", encoding="utf-8") as f:
            rows = list(itertools.islice(csv.DictReader(f), n))
        bad = 0
        for r in rows:
            try:
                g = shapely_wkt.loads(r["wkt"])
                if not g.is_valid:
                    bad += 1
            except Exception:
                bad += 1
        log(f"几何校验 {fname}：抽样 {len(rows)} 条，无效 {bad} 条")


# ---------------------------------------------------------------------------
# 主流程
# ---------------------------------------------------------------------------
def resolve_params(args):
    if args.preset == "custom":
        p = {
            "desc": "自定义规模",
            "area_km2": args.area_km2,
            "buildings": args.buildings,
            "pipeline_km": args.pipeline_km,
            "pipeline_points": args.pipeline_points,
            "poi": args.poi,
            "seg_len_m": args.seg_len_m,
        }
    else:
        p = dict(PRESETS[args.preset])
    if args.scale != 1.0:
        for k in ("buildings", "pipeline_points", "poi"):
            p[k] = max(1, int(p[k] * args.scale))
        p["pipeline_km"] = p["pipeline_km"] * args.scale
        p["desc"] += f"（scale={args.scale}）"
    return p


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="MatrixSpace Ⅲ级合成空间数据生成工具（PoC 压测数据准备，纯合成数据）",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--preset", choices=["smoke", "anchor", "class3_high", "custom"],
                    default="anchor", help="规模预设（默认 anchor=管线域锚点）")
    ap.add_argument("--out", default=None, help="输出目录（默认 ./synth_<preset>_<时间戳>）")
    ap.add_argument("--seed", type=int, default=42, help="随机种子（默认 42，确定性可复现）")
    ap.add_argument("--scale", type=float, default=1.0, help="规模缩放系数 0< s <=1（默认 1）")
    ap.add_argument("--center-lat", type=float, default=0.0,
                    help="合成参考点纬度（默认 0，纯合成，不指向任何真实位置）")
    ap.add_argument("--center-lon", type=float, default=0.0,
                    help="合成参考点经度（默认 0，纯合成，不指向任何真实位置）")
    ap.add_argument("--geojson", action="store_true", help="额外输出合并 GeoJSON（流式）")
    ap.add_argument("--validate", action="store_true", help="抽样几何校验（需 shapely，可选）")
    ap.add_argument("--dry-run", action="store_true", help="仅打印参数与预估，不落盘")
    ap.add_argument("--layers", default="buildings,pipelines,points,poi",
                    help="启用层，逗号分隔（默认全部）")
    ap.add_argument("--area-km2", type=float, default=500.0, help="[custom] 覆盖面积 km²")
    ap.add_argument("--buildings", type=int, default=1_000_000, help="[custom] 覆盖建筑数")
    ap.add_argument("--pipeline-km", type=float, default=30_000.0, help="[custom] 覆盖管线总长 km")
    ap.add_argument("--pipeline-points", type=int, default=80_000, help="[custom] 覆盖附属点数")
    ap.add_argument("--poi", type=int, default=100_000, help="[custom] 覆盖 POI 数")
    ap.add_argument("--seg-len-m", type=float, default=100.0,
                    help="管线平均段长（米，默认 100；影响线段件数）")
    args = ap.parse_args(argv)

    if args.scale <= 0 or args.scale > 1:
        ap.error("--scale 须在 (0, 1] 区间")

    p = resolve_params(args)
    layers = [x.strip() for x in args.layers.split(",") if x.strip()]
    est_seg = (p["pipeline_km"] * 1000 / p["seg_len_m"]) if "pipelines" in layers else 0
    total_vec = (p["buildings"] if "buildings" in layers else 0) + int(est_seg) \
        + (p["pipeline_points"] if "points" in layers else 0) \
        + (p["poi"] if "poi" in layers else 0)

    log(f"预设={args.preset}：{p['desc']}")
    log(f"规模：面积 {p['area_km2']:g} km² / 建筑 {p['buildings']:,} / "
        f"管线 {p['pipeline_km']:,.0f} km（段长 {p['seg_len_m']:g} m）/ "
        f"附属点 {p['pipeline_points']:,} / POI {p['poi']:,}")
    log(f"矢量合计约 {total_vec:,} 条（估算）｜中心点 ({args.center_lat}, {args.center_lon})｜seed={args.seed}")

    if args.dry_run:
        log("dry-run：不落盘。")
        return 0

    out_dir = args.out or f"synth_{args.preset}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    os.makedirs(out_dir, exist_ok=True)
    rng = random.Random(args.seed)
    geo = GeoRef(args.center_lat, args.center_lon, p["area_km2"])

    manifest = {
        "tool": "MatrixSpace tools/gen_synthetic_data.py",
        "version": TOOL_VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "synthetic_data": True,
        "disclaimer": ("本数据集为纯合成数据，不代表任何真实地理实体，仅用于 PoC 压测与功能验证；"
                       "不替代真实环境实测结论。涉密边界见 docs/10 B3。"),
        "coordinate_system": "WGS84 经纬度近似（与 CGCS2000 差异厘米~分米级，合成数据不严扣）",
        "scale_note": "面积/长度换算为平台侧估算口径（docs/33 §8.4），经度收缩按中心纬度近似",
        "preset": args.preset,
        "seed": args.seed,
        "scale": args.scale,
        "center": {"lat": args.center_lat, "lon": args.center_lon},
        "params": p,
        "bbox": {"lat_min": geo.lat_min, "lat_max": geo.lat_max,
                 "lon_min": geo.lon_min, "lon_max": geo.lon_max},
        "layers_enabled": layers,
    }

    t0 = time.time()
    stats = {}
    geo_specs = []  # (层名, csv 路径, 几何列)

    if "buildings" in layers:
        path = os.path.join(out_dir, "buildings.csv")
        t = time.time()
        n = write_csv(path, BLD_HEADERS, gen_buildings(geo, p["buildings"], rng))
        stats["buildings"] = n
        geo_specs.append(("buildings", path, "wkt"))
        log(f"buildings.csv 写出 {n:,} 条（{time.time()-t:.1f}s）")

    if "pipelines" in layers or "points" in layers:
        t = time.time()
        seg_n, total_m, pt_n = gen_pipelines(
            geo, p["pipeline_km"], p["seg_len_m"],
            p["pipeline_points"] if "points" in layers else 0, rng, out_dir)
        stats["pipeline_segments"] = seg_n
        stats["pipeline_total_km"] = round(total_m / 1000, 1)
        stats["pipeline_points"] = pt_n
        if "pipelines" in layers:
            geo_specs.append(("pipelines", os.path.join(out_dir, "pipelines.csv"), "wkt"))
        if "points" in layers:
            geo_specs.append(("points", os.path.join(out_dir, "points.csv"), "wkt"))
        log(f"管线层完成：{seg_n:,} 段 / {total_m/1000:,.1f} km / 附属点 {pt_n:,}（{time.time()-t:.1f}s）")

    if "poi" in layers:
        path = os.path.join(out_dir, "poi.csv")
        t = time.time()
        n = write_csv(path, POI_HEADERS, gen_poi(geo, p["poi"], rng))
        stats["poi"] = n
        geo_specs.append(("poi", path, "wkt"))
        log(f"poi.csv 写出 {n:,} 条（{time.time()-t:.1f}s）")

    if args.geojson and geo_specs:
        path = os.path.join(out_dir, "all_layers.geojson")
        t = time.time()
        write_geojson(path, geo_specs)
        log(f"all_layers.geojson 写出完成（{time.time()-t:.1f}s）")

    if args.validate:
        validate_sample(out_dir)

    manifest["stats"] = stats
    manifest["elapsed_sec"] = round(time.time() - t0, 1)
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    log("=" * 60)
    log(f"完成：输出目录 {out_dir}")
    for k, v in stats.items():
        log(f"  {k}: {v:,}" if isinstance(v, int) else f"  {k}: {v}")
    log(f"总耗时 {manifest['elapsed_sec']}s ｜ manifest.json 已写入（含合成数据免责声明）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
