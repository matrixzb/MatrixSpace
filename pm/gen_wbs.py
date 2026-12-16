#!/usr/bin/env python3
"""gen_wbs.py — 从 WBS markdown 解析出结构化任务账本 wbs.json。

用法: python3 gen_wbs.py [--doc <WBS.md>] [--milestones <MILESTONES.md>] [--out <wbs.json>]
说明: 仅在 WBS 文档结构变化时运行; 日常进度状态请维护 wbs.json 或在看板中编辑后导出。
"""
import argparse
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(BASE)

# 阶段排期基线(周): id -> (start_week, end_week, is_critical)
# 依据 WBS 的并行关系描述推算, 总跨度约 74 周(~17 个月), 与"约 17 个月"基线一致。
SCHEDULE = {
    "P0": (0, 6, False),
    "P1": (5, 12, False),
    "P2": (8, 15, False),
    "P3": (14, 25, False),
    "P4": (24, 47, True),
    "P5": (48, 59, True),
    "P6": (58, 67, True),
    "P7": (67, 74, False),
}

# 工作包名称兜底映射(当 markdown 无显式"工作包 X.Y 名称"标题时使用)
WP_FALLBACK = {
    "0.1": "背景与可研", "0.2": "预算与立项", "0.3": "团队与章程", "0.4": "AI 团队与能力底座",
    "1.1": "业务需求调研", "1.2": "数据现状普查", "1.3": "需求规格", "1.4": "评审与基线",
    "2.1": "技术调研与 PoC", "2.2": "总体架构", "2.3": "产品路线", "2.4": "路线评审",
    "3.1": "软件设计", "3.2": "数据设计", "3.3": "接口设计", "3.4": "UI/UX",
    "3.5": "安全设计", "3.6": "部署方案", "3.7": "设计评审",
    "4.1": "开发准备", "4.2": "数据引擎", "4.3": "服务引擎", "4.4": "渲染引擎",
    "4.5": "通用能力", "4.6": "能力开放", "4.7": "集成与 Beta",
    "5.1": "测试计划", "5.2": "单元与接口测试", "5.3": "系统集成测试", "5.4": "性能与压力",
    "5.5": "安全与等保", "5.6": "信创兼容", "5.7": "验收 UAT", "5.8": "回归收敛",
    "6.1": "数据迁移", "6.2": "部署初始化", "6.3": "培训", "6.4": "试运行",
    "6.5": "验收", "6.6": "上线",
    "7.1": "运维体系", "7.2": "版本迭代", "7.3": "能力运营",
}

# 初始状态种子(项目当前处于立项期): P0 默认进行中, 以下任务已有产出视为完成
# (与 wbs.json 实际进度保持同步; 重新生成前请核对)
SEED_DONE = {
    "0.1.1", "0.1.2", "0.1.3",
    "0.2.1", "0.2.2",
    "0.3.1", "0.3.2", "0.3.3",
    "0.4.1", "0.4.2", "0.4.3", "0.4.4", "0.4.5", "0.4.6",
}


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_duration(cell):
    m = re.search(r"(\d+(?:\.\d+)?)\s*W", cell)
    if m:
        return float(m.group(1))
    return None


def parse_deps(cell):
    raw = cell.strip()
    if raw in ("—", "-", "", "持续"):
        return [], raw
    ids = re.findall(r"\d+\.\d+\.\d+", raw)
    gates = re.findall(r"G\d", raw)
    return sorted(set(ids + gates)), raw


def parse_wbs(doc_path):
    with open(doc_path, encoding="utf-8") as f:
        lines = f.read().splitlines()

    phases = {}
    wp_names = {}
    tasks = []
    gates = []
    seen_task = set()

    phase_re = re.compile(r"^\|\s*Phase\s*(\d)\s*\|")
    wp_re = re.compile(r"工作包\s*(\d+\.\d+)\s*(.+?)（")
    gate_re = re.compile(r"\*\*(G\d)\s*(\S+?)门禁\*\*[：:](.+)")

    for line in lines:
        s = line.strip()

        m = phase_re.match(s)
        if m:
            cells = split_row(s)
            pid = "P" + m.group(1)
            phases[pid] = {
                "id": pid,
                "name": cells[1] if len(cells) > 1 else "",
                "goal": cells[2] if len(cells) > 2 else "",
                "baseline": cells[3] if len(cells) > 3 else "",
                "gate": cells[4].split()[0] if len(cells) > 4 and cells[4] else "",
            }
            continue

        wm = wp_re.search(s)
        if wm:
            wp_names[wm.group(1)] = wm.group(2).strip()
            continue

        gm = gate_re.search(s)
        if gm:
            gid, gname, crit = gm.group(1), gm.group(2), gm.group(3)
            note = ""
            if "**关键" in crit:
                crit, note = crit.split("**关键", 1)
                note = note.strip("：: 是*).")
            criteria = [c.strip("。 ") for c in re.split(r"[；;]", crit) if c.strip("。 ")]
            gates.append({
                "id": gid,
                "name": gname + "门禁",
                "criteria": criteria,
                "note": note,
                "status": "pending",
            })
            continue

        cells = split_row(s)
        if len(cells) >= 6 and re.fullmatch(r"\d+\.\d+\.\d+", cells[0]):
            tid = cells[0]
            if tid in seen_task:
                continue
            seen_task.add(tid)
            phase_id = "P" + tid.split(".")[0]
            wp = ".".join(tid.split(".")[:2])
            dep_ids, dep_raw = parse_deps(cells[5])
            status = "todo"
            if phase_id == "P0":
                status = "doing"
            if tid in SEED_DONE:
                status = "done"
            tasks.append({
                "id": tid,
                "phase": phase_id,
                "wp": wp,
                "wp_name": wp_names.get(wp, WP_FALLBACK.get(wp, "")),
                "name": cells[1],
                "deliverable": cells[2],
                "role": cells[3],
                "duration_w": parse_duration(cells[4]),
                "duration_raw": cells[4],
                "deps": dep_ids,
                "deps_raw": dep_raw,
                "status": status,
            })

    # 组装阶段(带排期)
    phase_list = []
    for pid in sorted(phases):
        st, en, crit = SCHEDULE.get(pid, (0, 0, False))
        p = phases[pid]
        p["start_week"] = st
        p["end_week"] = en
        p["critical"] = crit
        phase_list.append(p)

    # 门禁关联阶段
    gate_phase = {"G0": "P0", "G1": "P1", "G2": "P2", "G3": "P3",
                  "G4": "P4", "G5": "P5", "G6": "P6"}
    for g in gates:
        g["phase"] = gate_phase.get(g["id"], "")

    tasks.sort(key=lambda t: [int(x) for x in t["id"].split(".")])
    return phase_list, wp_names, tasks, gates


def parse_milestones(path):
    if not os.path.exists(path):
        return []
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            cells = split_row(line)
            if len(cells) >= 4 and re.fullmatch(r"M\d", cells[0]):
                out.append({"id": cells[0], "name": cells[1],
                            "criteria": cells[2], "time": cells[3]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", default=os.path.join(REPO, "docs", "02-全生命周期任务分解(WBS).md"))
    ap.add_argument("--milestones", default=os.path.join(REPO, "roadmap", "MILESTONES.md"))
    ap.add_argument("--out", default=os.path.join(BASE, "wbs.json"))
    args = ap.parse_args()

    if not os.path.exists(args.doc):
        sys.exit(f"[x] 找不到 WBS 文档: {args.doc}")

    phases, wp_names, tasks, gates = parse_wbs(args.doc)
    milestones = parse_milestones(args.milestones)

    data = {
        "meta": {
            "project": "MatrixSpace",
            "title": "地上地下二三维一体化地理信息基础支撑平台",
            "source": os.path.relpath(args.doc, REPO),
            "generated_by": "gen_wbs.py",
            "total_tasks": len(tasks),
            "total_weeks": 74,
        },
        "phases": phases,
        "wp_names": wp_names,
        "gates": gates,
        "milestones": milestones,
        "tasks": tasks,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    by_status = {}
    for t in tasks:
        by_status[t["status"]] = by_status.get(t["status"], 0) + 1
    print(f"[+] 解析完成 -> {args.out}")
    print(f"    阶段 {len(phases)} · 门禁 {len(gates)} · 里程碑 {len(milestones)} · 任务 {len(tasks)}")
    print(f"    任务状态分布: {by_status}")


if __name__ == "__main__":
    main()
