#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
make_sample_data.py — 为二三维联动脚手架生成演示级小样例 GeoJSON（纯合成数据）。

与 tools/gen_synthetic_data.py 的区别：本脚本只产出**演示级**小数据（数百要素），
供 poc-2d3d-scaffold 开箱即用地展示 2D/3D 切换与联动；Ⅲ级压测数据请用
gen_synthetic_data.py（anchor/class3_high 预设）。

治理：纯合成数据，不代表真实地理实体；每条要素带 data_src=SYNTHETIC 与唯一 id，
便于二三维两端按 id 对齐做选择联动。

用法：
  python3 make_sample_data.py                     # 默认中心 (0,0)，输出 src/data/sample_network.geojson
  python3 make_sample_data.py --lat 30 --lon 120 --out /tmp/x.geojson
"""

import argparse
import json
import math
import random

M_PER_DEG = 111_320.0  # 1° 纬度 ≈ 111.32 km（估算口径）

PIPE_TYPES = ["给水", "排水", "燃气", "热力", "电力", "通信"]


def main():
    ap = argparse.ArgumentParser(description="生成二三维联动脚手架演示样例 GeoJSON（纯合成）")
    ap.add_argument("--lat", type=float, default=0.0, help="合成参考点纬度（默认 0，纯合成）")
    ap.add_argument("--lon", type=float, default=0.0, help="合成参考点经度（默认 0，纯合成）")
    ap.add_argument("--size-m", type=float, default=1000.0, help="演示区域边长（米，默认 1000）")
    ap.add_argument("--grid", type=int, default=6, help="管线网格数（默认 6）")
    ap.add_argument("--seed", type=int, default=7, help="随机种子（默认 7）")
    ap.add_argument("--out", default="src/data/sample_network.geojson", help="输出路径")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    m_per_deg_lon = M_PER_DEG * math.cos(math.radians(args.lat))
    half = args.size_m / 2.0
    lat0, lon0 = args.lat, args.lon
    lat_min = lat0 - half / M_PER_DEG
    lat_max = lat0 + half / M_PER_DEG
    lon_min = lon0 - half / m_per_deg_lon
    lon_max = lon0 + half / m_per_deg_lon

    features = []
    n = args.grid

    def dl(dlat_m):
        return dlat_m / M_PER_DEG

    def dg(dlon_m):
        return dlon_m / m_per_deg_lon

    # ---- 管线：网格状折线（横向 + 纵向）----
    sid = 0
    for i in range(n + 1):
        lat = lat_min + i * (lat_max - lat_min) / n
        # 横向线，切成若干段
        segs = 4
        for s in range(segs):
            lon_a = lon_min + s * (lon_max - lon_min) / segs
            lon_b = lon_min + (s + 1) * (lon_max - lon_min) / segs
            sid += 1
            features.append({
                "type": "Feature",
                "geometry": {"type": "LineString",
                             "coordinates": [[lon_a, lat], [lon_b, lat]]},
                "properties": {
                    "id": f"PIPE-H{sid:04d}", "layer": "pipeline",
                    "pipe_type": rng.choice(PIPE_TYPES),
                    "material": rng.choice(["球墨铸铁", "PE", "钢管", "HDPE"]),
                    "diameter_mm": rng.choice([100, 200, 300, 400]),
                    "depth_m": round(rng.uniform(0.8, 3.0), 2),
                    "status": "在役", "data_src": "SYNTHETIC",
                },
            })
        lon = lon_min + i * (lon_max - lon_min) / n
        segs = 4
        for s in range(segs):
            lat_a = lat_min + s * (lat_max - lat_min) / segs
            lat_b = lat_min + (s + 1) * (lat_max - lat_min) / segs
            sid += 1
            features.append({
                "type": "Feature",
                "geometry": {"type": "LineString",
                             "coordinates": [[lon, lat_a], [lon, lat_b]]},
                "properties": {
                    "id": f"PIPE-V{sid:04d}", "layer": "pipeline",
                    "pipe_type": rng.choice(PIPE_TYPES),
                    "material": rng.choice(["球墨铸铁", "PE", "钢管", "HDPE"]),
                    "diameter_mm": rng.choice([100, 200, 300, 400]),
                    "depth_m": round(rng.uniform(0.8, 3.0), 2),
                    "status": "在役", "data_src": "SYNTHETIC",
                },
            })

    # ---- 建筑：网格交点附近的矩形 footprint ----
    bid = 0
    for i in range(n):
        for j in range(n):
            if rng.random() < 0.35:  # 稀疏一些
                continue
            clat = lat_min + (i + 0.5) * (lat_max - lat_min) / n
            clon = lon_min + (j + 0.5) * (lon_max - lon_min) / n
            w = rng.uniform(8, 25)   # 米
            h = rng.uniform(8, 25)
            dlat = dl(h) / 2
            dlon = dg(w) / 2
            bid += 1
            features.append({
                "type": "Feature",
                "geometry": {"type": "Polygon",
                             "coordinates": [[
                                 [clon - dlon, clat - dlat],
                                 [clon + dlon, clat - dlat],
                                 [clon + dlon, clat + dlat],
                                 [clon - dlon, clat + dlat],
                                 [clon - dlon, clat - dlat],
                             ]]},
                "properties": {
                    "id": f"BLD{bid:04d}", "layer": "building",
                    "use_type": rng.choice(["住宅", "办公", "商业", "公共"]),
                    "floors": rng.randint(1, 20),
                    "height_m": round(rng.randint(1, 20) * 3.0, 1),
                    "data_src": "SYNTHETIC",
                },
            })

    # ---- POI：随机点 ----
    pid = 0
    cats = ["学校", "医院", "商业网点", "公园绿地", "机关办公"]
    for _ in range(30):
        clat = rng.uniform(lat_min, lat_max)
        clon = rng.uniform(lon_min, lon_max)
        pid += 1
        features.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [clon, clat]},
            "properties": {
                "id": f"POI{pid:04d}", "layer": "poi",
                "category": rng.choice(cats),
                "data_src": "SYNTHETIC",
            },
        })

    fc = {
        "type": "FeatureCollection",
        "name": "sample_network",
        "metadata": {
            "synthetic_data": True,
            "disclaimer": "纯合成演示数据，不代表真实地理实体，仅用于二三维联动脚手架演示。",
            "center": {"lat": lat0, "lon": lon0},
            "size_m": args.size_m,
            "seed": args.seed,
        },
        "features": features,
    }

    import os
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(fc, f, ensure_ascii=False)
    # 统计
    layers = {}
    for ft in features:
        ly = ft["properties"]["layer"]
        layers[ly] = layers.get(ly, 0) + 1
    print(f"[make_sample_data] 已生成 {args.out}：{len(features)} 要素")
    print("[make_sample_data] 分层统计：" + "，".join(f"{k}={v}" for k, v in layers.items()))


if __name__ == "__main__":
    main()