# pm/ · 项目进度看板

这是 MatrixSpace 的**全生命周期任务看板**，把 [02-全生命周期任务分解（WBS）](../docs/02-全生命周期任务分解(WBS).md) 变成一页可交互的"进度地图"。

## 直接用（不需要任何技术背景）

**双击打开 `index.html`** 即可，无需联网、无需安装软件、无需启动服务器。

页面包含 5 个标签：

| 标签 | 看什么 |
|---|---|
| 项目总览 | 整体进度、被卡住的任务、当前阶段、里程碑、8 道门禁清单 |
| 时间计划 | 9 个阶段的时间轴（甘特图）、门禁位置、关键路径 |
| 任务看板 | 按状态分列的全部任务，点按钮即可改状态 |
| 任务清单 | 完整账本：每项任务的交付物、负责人、工期、依赖 |
| 使用说明 | 颜色含义、更新进度的方法、名词小词典 |

## 怎么更新进度

- **方式一（推荐）**：在"任务看板"页点任务卡片上的"开始做 / 完成 / 卡住"按钮，然后点右上角"导出最新 wbs.json"，把下载的文件覆盖本目录的 `wbs.json` 并提交（或交给 WorkBuddy 代办）。
- **方式二**：直接编辑 `wbs.json`，把某任务的 `status` 改为 `todo` / `doing` / `done` / `blocked`。
- **方式三**：告诉 WorkBuddy"把 4.2.1 标记为进行中"，由助手更新。

改完 `wbs.json` 后，运行 `python3 build_dashboard.py` 重新生成 `index.html`。

## 文件说明

| 文件 | 作用 |
|---|---|
| `wbs.json` | **任务账本（唯一数据源）**：阶段、门禁、里程碑、109 项任务及状态 |
| `index.html` | 看板成品，双击打开（由下面三个文件构建生成） |
| `index.template.html` | 页面骨架模板 |
| `app.js` | 看板前端逻辑（原生 JS，无外部依赖，兼容信创浏览器） |
| `gen_wbs.py` | 从 WBS markdown 重新解析生成 `wbs.json`（仅当 WBS 文档结构变化时运行） |
| `build_dashboard.py` | 把 `wbs.json` + `app.js` 注入模板，生成 `index.html` |

## 重新构建

```bash
python3 gen_wbs.py          # WBS 文档变化后: 重新解析出 wbs.json
python3 build_dashboard.py # 生成/更新 index.html
```

> 注意：`gen_wbs.py` 会**重置**任务状态为初始种子。日常只改进度时，请直接编辑 `wbs.json` 的 `status` 字段，不要重跑 `gen_wbs.py`。
