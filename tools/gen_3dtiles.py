#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
gen_3dtiles.py — 合成建筑 CSV → 3D Tiles (b3dm) 层级分片生成器（PoC 工具，零依赖）

用途：
  E-1/E-2 海量档压测需要 3D Tiles 数据源。本工具将 gen_synthetic_data.py 产出的
  buildings.csv（WKT 矩形 footprint + height_m）烘焙为层级 3D Tiles tileset，
  供 Cesium 脚手架经同源 HTTP 路由加载，支撑海量建筑渲染压测。

设计要点（2026-12-20 路线 A 拍板）：
  - 纯 Python struct 写 GLB/b3dm，零第三方依赖（无 trimesh/pygltflib）。
  - 每栋建筑 = 烘焙盒体（footprint 外包矩形 × height_m，底面贴地 z=0）。
    footprint 取 WKT 多边形外包矩形（合成数据本就是矩形，此简化已记录）。
  - 四叉树空间分片：按 leaf-target 递归切分，每叶一个 b3dm tile；
    内部节点 content 省略（纯遍历），叶节点 refine=REPLACE。
  - geometricError 策略（2026-12-20 终案，经 M4/Safari 阶段二真机验证）：
    内部节点（无 content）ge 恒 = ge_root，防止 SSE 随深度 ×0.25 急衰、
    细化停在无 content 层导致「只有地球」（anchor/class3 缺陷根因，
    详见 docs/41 §3.8/§3.9）；叶节点（含 b3dm content）维持 ×0.25/层衰减
    （下限 5.0），保留叶级几何误差语义。
  - 坐标：全部 tile 用统一 ENU 局部坐标（米），根 tile transform = ENU→ECEF，
    子 tile transform 省略（单位阵，继承根系）——避免 float32 ECEF 精度损失。
  - 盒体几何：24 顶点（6 面 × 4，pos+normal float32）+ 36 索引（uint32）。
  - 流式逐 tile 写盘，峰值内存 ≈ 单 tile + 全量坐标数组。

治理声明：
  输入为合成数据（gen_synthetic_data.py，manifest 含免责声明），输出仅用于
  PoC 压测，不替代真实地理数据，不构成任何生产交付物。

用法：
  python3 gen_3dtiles.py --csv <buildings.csv> --out <tileset_dir> \
      [--leaf-target 20000] [--max-depth 10] [--ge-root 1000]
"""

import argparse
import array
import csv
import json
import math
import os
import re
import struct
import sys
import time

# ── WGS84 椭球参数 ──────────────────────────────────────────────
WGS84_A = 6378137.0
WGS84_F = 1.0 / 298.257223563
WGS84_E2 = WGS84_F * (2.0 - WGS84_F)

# 盒体面模板：6 面 × 4 角点索引。角点：0-3 底面 (x0,y0,0)(x1,y0,0)(x1,y1,0)(x0,y1,0)；
# 4-7 顶面同序 z=h。每面按 [a,b,c,d] 发 (a,b,c)+(a,c,d) 两个三角形（外侧 CCW）。
_FACES = [
    [4, 5, 6, 7],   # +Z 顶面
    [3, 2, 1, 0],   # -Z 底面
    [1, 2, 6, 5],   # +X
    [0, 4, 7, 3],   # -X
    [2, 3, 7, 6],   # +Y
    [0, 1, 5, 4],   # -Y
]
_FACE_NORMALS = [
    (0.0, 0.0, 1.0), (0.0, 0.0, -1.0),
    (1.0, 0.0, 0.0), (-1.0, 0.0, 0.0),
    (0.0, 1.0, 0.0), (0.0, -1.0, 0.0),
]

_WKT_RE = re.compile(r"\(\(\s*([^()]+?)\s*\)\)")

# ── 坐标变换 ────────────────────────────────────────────────────
def geodetic_to_ecef(lat_deg, lon_deg, h):
    """WGS84 大地坐标 → ECEF（米）。"""
    phi = math.radians(lat_deg)
    lam = math.radians(lon_deg)
    sin_p, cos_p = math.sin(phi), math.cos(phi)
    N = WGS84_A / math.sqrt(1.0 - WGS84_E2 * sin_p * sin_p)
    return ((N + h) * cos_p * math.cos(lam),
            (N + h) * cos_p * math.sin(lam),
            (N * (1.0 - WGS84_E2) + h) * sin_p)


def enu_to_ecef_transform(lat0, lon0, h0=0.0):
    """ENU(lat0,lon0,h0) → ECEF 的 4×4 矩阵，glTF 列主序 16 floats。

    列 0=东(E)，列 1=北(N)，列 2=天(U)，列 3=原点平移。
    """
    phi = math.radians(lat0)
    lam = math.radians(lon0)
    sp, cp = math.sin(phi), math.cos(phi)
    sl, cl = math.sin(lam), math.cos(lam)
    ox, oy, oz = geodetic_to_ecef(lat0, lon0, h0)
    # 行主序数学矩阵 M（行=基向量分量），glTF 需列主序 → 转置展开
    m = [
        [-sl, -sp * cl, cp * cl, ox],   # E N U 列向量第 0 行
        [cl, -sp * sl, cp * sl, oy],    # 第 1 行
        [0.0, cp, sp, oz],              # 第 2 行
        [0.0, 0.0, 0.0, 1.0],
    ]
    # 列主序展开：col j = (m[0][j], m[1][j], m[2][j], m[3][j])
    return [m[r][c] for c in range(4) for r in range(4)]


def to_enu(lon, lat, lon0, lat0):
    """经纬度 → 局部 ENU 米制坐标（等距圆柱近似，PoC 精度足够，已记录简化）。"""
    x = (lon - lon0) * 111320.0 * math.cos(math.radians(lat0))
    y = (lat - lat0) * 110574.0
    return x, y


def parse_wkt_bbox(wkt):
    """POLYGON((lon lat,...)) → (min_lon, min_lat, max_lon, max_lat)。"""
    mt = _WKT_RE.search(wkt)
    if not mt:
        raise ValueError(f"无法解析 WKT: {wkt[:60]}")
    lons, lats = [], []
    for tok in mt.group(1).split(","):
        parts = tok.split()
        if len(parts) >= 2:
            lons.append(float(parts[0]))
            lats.append(float(parts[1]))
    if not lons:
        raise ValueError(f"WKT 无坐标: {wkt[:60]}")
    return min(lons), min(lats), max(lons), max(lats)


# ── 盒体几何 ────────────────────────────────────────────────────
def append_box(pos, nrm, idx, x0, y0, x1, y1, h):
    """向数组追加一个轴对齐盒体（底面 z=0，顶面 z=h）。返回 True；退化盒返回 False。"""
    if x1 <= x0 or y1 <= y0 or h <= 0.0:
        return False
    # 8 角点
    c0 = (x0, y0, 0.0); c1 = (x1, y0, 0.0); c2 = (x1, y1, 0.0); c3 = (x0, y1, 0.0)
    c4 = (x0, y0, h);   c5 = (x1, y0, h);   c6 = (x1, y1, h);   c7 = (x0, y1, h)
    corners = (c0, c1, c2, c3, c4, c5, c6, c7)
    base = len(pos) // 3          # 顶点索引基（pos 每顶点 3 浮点）
    for f, (face, n) in enumerate(zip(_FACES, _FACE_NORMALS)):
        fb = base + f * 4         # 本面 4 顶点起始索引（每面独立顶点，flat shading）
        for ci in face:
            cx, cy, cz = corners[ci]
            pos.extend((cx, cy, cz))
            nrm.extend(n)
        # 本面 4 顶点按 face 顺序位于 fb..fb+3，发两三角形 (0,1,2),(0,2,3)
        idx.extend((fb, fb + 1, fb + 2, fb, fb + 2, fb + 3))
    return True


def _pad4(b, fill=b"\x00"):
    r = len(b) % 4
    return b + fill * ((4 - r) % 4)


def build_tile_glb(pos, nrm, idx):
    """pos/nrm/idx（array）→ GLB bytes（单 mesh 单 primitive，POSITION 带 min/max）。"""
    n_vert = len(pos) // 3
    n_idx = len(idx)
    pos_b = pos.tobytes()
    nrm_b = nrm.tobytes()
    idx_b = idx.tobytes()
    mn = [min(pos[i::3]) for i in range(3)]
    mx = [max(pos[i::3]) for i in range(3)]
    off_p = 0
    off_n = len(pos_b)
    off_i = len(pos_b) + len(nrm_b)
    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": [{
            "attributes": {"POSITION": 0, "NORMAL": 1},
            "indices": 2, "material": 0, "mode": 4,
        }]}],
        "materials": [{"name": "building", "doubleSided": False,
                       "pbrMetallicRoughness": {
                           "baseColorFactor": [0.231, 0.510, 0.965, 1.0],
                           "metallicFactor": 0.0, "roughnessFactor": 0.85}}],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": n_vert,
             "type": "VEC3", "min": mn, "max": mx},
            {"bufferView": 1, "componentType": 5126, "count": n_vert, "type": "VEC3"},
            {"bufferView": 2, "componentType": 5125, "count": n_idx, "type": "SCALAR"},
        ],
        "bufferViews": [
            {"buffer": 0, "byteOffset": off_p, "byteLength": len(pos_b), "target": 34962},
            {"buffer": 0, "byteOffset": off_n, "byteLength": len(nrm_b), "target": 34962},
            {"buffer": 0, "byteOffset": off_i, "byteLength": len(idx_b), "target": 34963},
        ],
        "buffers": [{"byteLength": len(pos_b) + len(nrm_b) + len(idx_b)}],
    }
    json_content = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    bin_data = pos_b + nrm_b + idx_b   # D = 720×栋数 ≡ 0 (mod 8)，BIN 无需填充
    # GLB 总长 = 28 + jsonLen + D，须 ≡ 0 (mod 8)（b3dm 总长 ≡ glbLen mod 8）。
    # D ≡ 0 (mod 8) → 需 jsonLen ≡ 4 (mod 8)（且 ≡0 mod 4 满足 glTF 4 字节填充）。
    # 对齐填充放 JSON chunk（补空格，解析器忽略），避免 BIN chunk 额外填充触发验证器警告。
    json_len = len(json_content)
    padded_len = json_len + ((4 - json_len) % 8)   # 最小 ≥json_len 且 ≡4 (mod 8)
    json_b = json_content + b" " * (padded_len - json_len)
    bin_b = bin_data
    total = 28 + len(json_b) + len(bin_b)          # ≡ 0 (mod 8)
    return (b"glTF" + struct.pack("<II", 2, total)
            + struct.pack("<I", len(json_b)) + b"JSON" + json_b
            + struct.pack("<I", len(bin_b)) + b"BIN\x00" + bin_b)


def pack_b3dm(glb_bytes):
    """GLB → b3dm。布局对齐官方 glbToB3dm 参考件（2026-12-20 验证器规则）：
    - featureTableJSON = {"BATCH_LENGTH":0}，自偏移 28 起以空格填充至段尾 ≡0 (mod 8)
    - featureTableBinary / batchTableJSON / batchTableBinary 均空（0 字节；
      验证器 getJson(空) 返回 {} 不报错，与官方基本头一致）
    - GLB 紧随（build_tile_glb 已保其长 ≡0 mod 8）→ b3dm 总长 ≡0 (mod 8)
    BATCH_LENGTH=0：M0 纯几何渲染、无逐要素 batch 元数据（如需要素级点选再扩展）。
    """
    ft_content = b'{"BATCH_LENGTH":0}'
    rem = (28 + len(ft_content)) % 8
    ft_pad = 0 if rem == 0 else 8 - rem
    ft = ft_content + b" " * ft_pad          # 段尾 (28+len(ft)) ≡ 0 (mod 8)
    total = 28 + len(ft) + len(glb_bytes)
    return (b"b3dm" + struct.pack("<IIIIII", 1, total, len(ft), 0, 0, 0)
            + ft + glb_bytes)


# ── 四叉树分片 ──────────────────────────────────────────────────
def build_tree(idxs, bounds, depth, leaf_target, max_depth, X0, Y0, X1, Y1, H):
    """递归四叉树。bounds=(xmin,ymin,xmax,ymax)。返回节点 dict：
    {"leaf": bool, "idx": [...], "children": [...], "bbox": 建筑实际外包盒}"""
    # 节点包围盒 = 本节点所有建筑的实际外包（含高度 z∈[0, hmax]）
    zmax = 0.0
    bx0 = math.inf; by0 = math.inf; bx1 = -math.inf; by1 = -math.inf
    for i in idxs:
        if X0[i] < bx0: bx0 = X0[i]
        if Y0[i] < by0: by0 = Y0[i]
        if X1[i] > bx1: bx1 = X1[i]
        if Y1[i] > by1: by1 = Y1[i]
        if H[i] > zmax: zmax = H[i]
    bbox = (bx0, by0, 0.0, bx1, by1, zmax)

    if len(idxs) <= leaf_target or depth >= max_depth:
        return {"leaf": True, "idx": idxs, "children": None, "bbox": bbox}

    xmin, ymin, xmax, ymax = bounds
    mx = (xmin + xmax) * 0.5
    my = (ymin + ymax) * 0.5
    quads = [[], [], [], []]
    for i in idxs:
        cx = (X0[i] + X1[i]) * 0.5
        cy = (Y0[i] + Y1[i]) * 0.5
        quads[(1 if cy >= my else 0) * 2 + (1 if cx >= mx else 0)].append(i)
    nonempty = [q for q in quads if q]
    if len(nonempty) <= 1:   # 无切分进展（全部落于同一象限）→ 作叶处理
        return {"leaf": True, "idx": idxs, "children": None, "bbox": bbox}

    qb = [(xmin, ymin, mx, my), (mx, ymin, xmax, my),
          (xmin, my, mx, ymax), (mx, my, xmax, ymax)]
    children = [build_tree(q, b, depth + 1, leaf_target, max_depth, X0, Y0, X1, Y1, H)
                for q, b in zip(quads, qb) if q]
    return {"leaf": False, "idx": idxs, "children": children, "bbox": bbox}


# ── tileset 装配与写盘 ──────────────────────────────────────────
def box_volume(bb):
    """bb=(xmin,ymin,zmin,xmax,ymax,zmax) → 3D Tiles box（轴对齐，中心+半轴）。"""
    x0, y0, z0, x1, y1, z1 = bb
    return {"box": [
        (x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5,
        (x1 - x0) * 0.5, 0.0, 0.0,
        0.0, (y1 - y0) * 0.5, 0.0,
        0.0, 0.0, (z1 - z0) * 0.5,
    ]}


def write_leaf_tile(idxs, X0, Y0, X1, Y1, H):
    """单叶建筑索引 → (b3dm bytes, 有效栋数, 退化跳过栋数)。"""
    pos = array.array("f"); nrm = array.array("f"); idx = array.array("I")
    n_ok = 0; n_bad = 0
    for i in idxs:
        if append_box(pos, nrm, idx, X0[i], Y0[i], X1[i], Y1[i], H[i]):
            n_ok += 1
        else:
            n_bad += 1
    glb = build_tile_glb(pos, nrm, idx)
    return pack_b3dm(glb), n_ok, n_bad


def main():
    ap = argparse.ArgumentParser(description="合成建筑 CSV → 3D Tiles tileset（PoC）")
    ap.add_argument("--csv", required=True, help="buildings.csv 路径")
    ap.add_argument("--out", required=True, help="tileset 输出目录")
    ap.add_argument("--leaf-target", type=int, default=20000,
                    help="每叶目标建筑数（默认 20000）")
    ap.add_argument("--max-depth", type=int, default=10, help="四叉树最大深度")
    ap.add_argument("--ge-root", type=float, default=1000.0,
                    help="根 geometricError（米，默认 1000）")
    ap.add_argument("--origin-lat", type=float, default=None, help="ENU 原点纬度（默认数据质心）")
    ap.add_argument("--origin-lon", type=float, default=None, help="ENU 原点经度（默认数据质心）")
    args = ap.parse_args()

    t0 = time.time()
    # ── Pass 1：读取 + WKT → ENU 坐标数组 ──
    # 两遍法：先扫一遍定范围/质心，再扫一遍填数组（避免大文件全量驻留字符串）
    lon_min = lat_min = math.inf
    lon_max = lat_max = -math.inf
    n_rows = 0
    with open(args.csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            n_rows += 1
            lo, la, hi, ha = parse_wkt_bbox(row["wkt"])
            if lo < lon_min: lon_min = lo
            if lat_min > la: lat_min = la
            if hi > lon_max: lon_max = hi
            if ha > lat_max: lat_max = ha
    if n_rows == 0:
        sys.exit("[gen_3dtiles] CSV 无建筑行，中止")
    lon0 = args.origin_lon if args.origin_lon is not None else (lon_min + lon_max) * 0.5
    lat0 = args.origin_lat if args.origin_lat is not None else (lat_min + lat_max) * 0.5

    X0 = array.array("f"); Y0 = array.array("f")
    X1 = array.array("f"); Y1 = array.array("f"); H = array.array("f")
    with open(args.csv, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            lo, la, hi, ha = parse_wkt_bbox(row["wkt"])
            x0, y0 = to_enu(lo, la, lon0, lat0)
            x1, y1 = to_enu(hi, ha, lon0, lat0)
            X0.append(min(x0, x1)); Y0.append(min(y0, y1))
            X1.append(max(x0, x1)); Y1.append(max(y0, y1))
            H.append(float(row["height_m"]))

    # ── 建树 ──
    bounds = (min(X0), min(Y0), max(X1), max(Y1))
    root = build_tree(list(range(n_rows)), bounds, 0,
                      args.leaf_target, args.max_depth, X0, Y0, X1, Y1, H)

    # ── 逐叶写盘（DFS 前序编号）+ 装配 tileset.json ──
    os.makedirs(os.path.join(args.out, "tiles"), exist_ok=True)
    counter = [0]
    total_bytes = 0
    n_tiles_done = 0
    n_bad_total = 0

    def ge_of(depth, leaf):
        # 2026-12-20 ge 重调终案（与 poc-env/e1-tilesets 手改补丁同口径，
        # 见 backup-pre-gefix-20261220/PATCH-NOTE.md）：
        #   内部节点（无 content）→ ge 恒 = ge_root，保证 SSE 不因深度急衰，
        #   细化穿透至含 b3dm 的叶层；
        #   叶节点（有 content）→ 维持 ×0.25/层衰减（下限 5.0）。
        return args.ge_root if not leaf else max(args.ge_root * (0.25 ** depth), 5.0)

    def emit(node, depth):
        nonlocal total_bytes, n_tiles_done, n_bad_total
        t = {
            "boundingVolume": box_volume(node["bbox"]),
            "geometricError": round(ge_of(depth, node["leaf"]), 3),
            "refine": "REPLACE",
        }
        if node["leaf"]:
            uri = "tiles/tile_%04d.b3dm" % counter[0]
            counter[0] += 1
            b3, n_ok, n_bad = write_leaf_tile(node["idx"], X0, Y0, X1, Y1, H)
            with open(os.path.join(args.out, uri), "wb") as fh:
                fh.write(b3)
            total_bytes += len(b3)
            n_bad_total += n_bad
            n_tiles_done += 1
            if n_tiles_done % 50 == 0:
                print(f"  … 已写 {n_tiles_done} 叶 tile（{total_bytes/1e6:.1f} MB）", flush=True)
            t["content"] = {"uri": uri}
        else:
            t["children"] = [emit(c, depth + 1) for c in node["children"]]
        return t

    root_node = emit(root, 0)

    # ── 根节点：ENU→ECEF transform + 球包围体 ──
    bb = root["bbox"]
    cx = (bb[0] + bb[3]) * 0.5
    cy = (bb[1] + bb[4]) * 0.5
    cz = (bb[2] + bb[5]) * 0.5
    radius = 0.5 * math.sqrt((bb[3] - bb[0]) ** 2 + (bb[4] - bb[1]) ** 2
                              + (bb[5] - bb[2]) ** 2) + 10.0
    root_tile = {
        "transform": enu_to_ecef_transform(lat0, lon0, 0.0),
        "boundingVolume": {"sphere": [cx, cy, cz, radius]},
        "geometricError": round(args.ge_root, 3),
        "refine": "REPLACE",
    }
    if root["leaf"]:
        root_tile["content"] = root_node["content"]
    else:
        root_tile["children"] = root_node["children"]

    # 2026-12-20 缺陷修复（建筑"躺倒"根因）：本生成器 GLB 几何为 ENU Z-up（高度沿 Z 轴），
    # 但 3D Tiles 规范下内嵌 glTF **默认按 Y-up 解读**——Cesium 会在套用 tile transform 之前，
    # 先对顶点施加一个"隐藏"的 Y-up→Z-up 旋转（即便 tileset 未显式声明 gltfUpAxis 也生效）。
    # 未声明 up 轴 → Cesium 把 Z-up 几何误当 Y-up 旋转 → 建筑高度被转到水平方向 → 整片"躺倒"
    # （M0/M1 宿主目视"建筑底面与地表垂直"即此因；生成器侧经大地高数值验证底面 h=0/顶面 h=+height，
    # 几何本身竖立正确，错在 up 轴声明缺失）。**声明 asset.gltfUpAxis="Z"** 后 Cesium 按 Z-up 解析，
    # Z→Z 转换=恒等，不再套旋转，建筑恢复竖立贴地（Cesium.js 源码：gltfUpAxis?Axis.fromName(...):Axis.Y，
    # Axis 表 {X:0,Y:1,Z:2}，取值大写 "Z"）。
    tileset = {
        "asset": {"version": "1.0", "gltfUpAxis": "Z"},
        "geometricError": round(args.ge_root, 3),
        "root": root_tile,
    }
    with open(os.path.join(args.out, "tileset.json"), "w", encoding="utf-8") as fh:
        json.dump(tileset, fh, separators=(",", ":"))

    # ── 生成器留痕 manifest（治理：合成数据声明 + 参数 + 统计）──
    manifest = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "generator": "tools/gen_3dtiles.py（路线 A：自建 Python 层级 b3dm 生成器）",
        "source_csv": os.path.abspath(args.csv),
        "data_nature": "合成数据（gen_synthetic_data.py 产出）——仅 PoC 压测用，不替代真实地理数据",
        "simplifications": [
            "footprint 取 WKT 多边形外包矩形",
            "经纬度→ENU 用等距圆柱近似（1°lon=111320·cos(lat0) m，1°lat=110574 m）",
            "盒体底面贴地 z=0（无地形/高度基准）",
        ],
        "params": {
            "leaf_target": args.leaf_target, "max_depth": args.max_depth,
            "ge_root": args.ge_root, "enu_origin": [lat0, lon0],
            "ge_policy": "internal=ge_root（恒定）; leaf=ge_root*0.25^depth（下限5.0）"
                         "（2026-12-20 ge 重调终案，docs/41 §3.9）",
        },
        "stats": {
            "buildings_in": n_rows, "buildings_degenerate_skipped": n_bad_total,
            "leaf_tiles": counter[0], "total_bytes": total_bytes,
            "extent_m": [round(bounds[2] - bounds[0], 1), round(bounds[3] - bounds[1], 1)],
            "elapsed_sec": round(time.time() - t0, 1),
        },
    }
    with open(os.path.join(args.out, "generator_manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)

    print(f"[gen_3dtiles] 完成：{n_rows} 栋建筑 → {counter[0]} 叶 tile，"
          f"共 {total_bytes/1e6:.1f} MB，耗时 {time.time()-t0:.1f}s")
    print(f"[gen_3dtiles] ENU 原点=({lat0:.6f}, {lon0:.6f})，范围 "
          f"{bounds[2]-bounds[0]:.0f}m × {bounds[3]-bounds[1]:.0f}m")
    print(f"[gen_3dtiles] 输出：{os.path.abspath(args.out)}")


if __name__ == "__main__":
    main()
