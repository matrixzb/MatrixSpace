/* MatrixSpace 项目进度看板 · 前端逻辑
 * 无外部依赖、纯原生 JS，可离线双击打开。
 * 数据来源: 构建时注入的 WBS_DATA; 本地改动存 localStorage, 可导出回 wbs.json。
 */
(function () {
  "use strict";

  var LS_KEY = "matrixspace_pm_status_v1";
  var STATUS_NAME = { todo: "未开始", doing: "进行中", done: "已完成", blocked: "被卡住" };
  var STATUS_COLOR = { todo: "var(--todo)", doing: "var(--doing)", done: "var(--done)", blocked: "var(--blocked)" };
  var COLS = [
    { key: "todo", title: "未开始" },
    { key: "doing", title: "进行中" },
    { key: "blocked", title: "被卡住" },
    { key: "done", title: "已完成" }
  ];
  var DATA = null;
  var OVERRIDES = {};

  function loadOverrides() {
    try { OVERRIDES = JSON.parse(localStorage.getItem(LS_KEY) || "{}"); }
    catch (e) { OVERRIDES = {}; }
  }
  function saveOverrides() {
    try { localStorage.setItem(LS_KEY, JSON.stringify(OVERRIDES)); } catch (e) {}
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function toast(msg) {
    var t = document.getElementById("toast");
    t.textContent = msg;
    t.className = "show";
    clearTimeout(t._h);
    t._h = setTimeout(function () { t.className = ""; }, 2600);
  }
  function $(id) { return document.getElementById(id); }

  function initData() {
    if (typeof WBS_DATA === "undefined" || !WBS_DATA || !WBS_DATA.tasks || !WBS_DATA.tasks.length) {
      document.querySelector(".wrap").innerHTML =
        '<div class="panel"><h3>看板数据尚未生成</h3>' +
        '<p>请先在仓库目录运行：</p><p><span class="kbd">python3 pm/gen_wbs.py</span> 与 ' +
        '<span class="kbd">python3 pm/build_dashboard.py</span></p></div>';
      return false;
    }
    DATA = JSON.parse(JSON.stringify(WBS_DATA));
    DATA.tasks.forEach(function (t) { if (OVERRIDES[t.id]) t.status = OVERRIDES[t.id]; });
    return true;
  }

  function stats() {
    var s = { total: DATA.tasks.length, todo: 0, doing: 0, done: 0, blocked: 0 };
    DATA.tasks.forEach(function (t) { s[t.status] = (s[t.status] || 0) + 1; });
    s.pct = s.total ? Math.round(s.done / s.total * 100) : 0;
    return s;
  }
  function phaseTasks(pid) { return DATA.tasks.filter(function (t) { return t.phase === pid; }); }
  function phaseDone(pid) {
    var ts = phaseTasks(pid);
    if (!ts.length) return 0;
    return Math.round(ts.filter(function (t) { return t.status === "done"; }).length / ts.length * 100);
  }
  function currentPhase() {
    for (var i = 0; i < DATA.phases.length; i++) {
      var p = DATA.phases[i];
      var ts = phaseTasks(p.id);
      var allDone = ts.length && ts.every(function (t) { return t.status === "done"; });
      if (!allDone) return p;
    }
    return DATA.phases[DATA.phases.length - 1];
  }

  function renderBanner() {
    var s = stats(), cp = currentPhase(), color, msg, hint;
    if (s.blocked > 0) {
      color = "var(--blocked)"; msg = "有 " + s.blocked + " 项任务被卡住，需要优先处理";
      hint = "打开「任务看板」查看红色卡片";
    } else if (s.done === 0 && s.doing === 0) {
      color = "var(--doing)"; msg = "项目刚启动";
      hint = "当前聚焦 " + cp.id + " " + cp.name + "，从「任务看板」开始推进";
    } else {
      color = "var(--done)"; msg = "项目进展正常";
      hint = "整体完成 " + s.pct + "%，当前阶段 " + cp.id + " " + cp.name;
    }
    $("banner").innerHTML =
      '<span class="dot" style="background:' + color + '"></span>' +
      '<span class="msg">' + esc(msg) + "</span>" +
      '<span class="hint">' + esc(hint) + "</span>";
  }

  function renderStats() {
    var s = stats();
    var items = [["整体进度", s.pct + "%"], ["任务总数", s.total], ["已完成", s.done],
      ["进行中", s.doing], ["被卡住", s.blocked], ["还没开始", s.todo]];
    $("statCards").innerHTML = items.map(function (it) {
      return '<div class="stat"><div class="k">' + it[0] + '</div><div class="v">' + it[1] + "</div></div>";
    }).join("");
  }

  function renderCurrentPhase() {
    var cp = currentPhase(), ts = phaseTasks(cp.id);
    var done = ts.filter(function (t) { return t.status === "done"; }).length;
    var doing = ts.filter(function (t) { return t.status === "doing"; });
    var blocked = ts.filter(function (t) { return t.status === "blocked"; });
    var gate = DATA.gates.filter(function (g) { return g.phase === cp.id; })[0];
    var html = "<h3>当前阶段：" + cp.id + " " + esc(cp.name) + "</h3>" +
      "<p>本阶段共 " + ts.length + " 项任务，已完成 " + done + " 项。" + esc(cp.goal || "") + "</p>";
    if (blocked.length) {
      html += '<p style="color:var(--blocked);margin-top:6px">被卡住：' +
        blocked.map(function (t) { return t.id + " " + esc(t.name); }).join("；") + "</p>";
    }
    if (doing.length) {
      html += '<p style="margin-top:6px">正在做：' +
        doing.map(function (t) { return t.id + " " + esc(t.name); }).join("；") + "</p>";
    }
    if (gate) {
      html += '<p style="margin-top:6px;color:var(--sub)">本阶段末的关卡：<b>' + gate.id + " " +
        esc(gate.name) + "</b>（" + gate.criteria.length + " 项检查）</p>";
    }
    $("currentPhasePanel").innerHTML = html;
  }

  function renderPhaseBars() {
    $("phaseBars").innerHTML = DATA.phases.map(function (p) {
      var pct = phaseDone(p.id);
      var color = pct === 100 ? "var(--done)" : pct > 0 ? "var(--doing)" : "var(--todo)";
      var ts = phaseTasks(p.id);
      var dn = ts.filter(function (t) { return t.status === "done"; }).length;
      return '<div class="bar-row"><span class="lab">' + p.id + " " + esc(p.name) + '</span>' +
        '<span class="bar"><i style="width:' + pct + "%;background:" + color + '"></i></span>' +
        '<span class="num">' + pct + "%（" + dn + "/" + ts.length + "）· " + esc(p.gate || "") + "</span></div>";
    }).join("");
  }

  function renderMilestones() {
    var cp = currentPhase();
    $("milestones").innerHTML = DATA.milestones.map(function (m) {
      var gid = "G" + m.id.slice(1);
      var gate = DATA.gates.filter(function (g) { return g.id === gid; })[0];
      var phase = gate ? gate.phase : "";
      var cls = "", label = m.id + " " + m.name;
      if (phase && phaseDone(phase) === 100) { cls = "ok"; label += " ✓"; }
      else if (phase === cp.id) { cls = "now"; label += " · 进行中"; }
      label += "（" + m.time + "）";
      return '<span class="chip ' + cls + '">' + esc(label) + "</span>";
    }).join("");
  }

  function renderGates() {
    $("gates").innerHTML = DATA.gates.map(function (g) {
      var pct = phaseDone(g.phase);
      var ready = pct === 100;
      var tag = ready ? '<span class="chip ok">已就绪，可申请通过</span>'
        : '<span class="chip">未就绪（阶段完成 ' + pct + "%）</span>";
      return '<div class="gate-row"><span class="gate-id">' + g.id + '</span>' +
        '<span class="gate-body"><b>' + esc(g.name) + "</b> " + tag +
        '<div class="gate-crit">通过条件：' + g.criteria.map(esc).join("；") +
        (g.note ? "。 " + esc(g.note) : "") + "</div></span></div>";
    }).join("");
  }

  function renderGantt() {
    var total = DATA.meta.total_weeks || 78;
    var ruler = "";
    for (var w = 0; w <= total; w += 13) {
      var month = Math.round(w / 4.33);
      ruler += '<span style="left:' + (w / total * 100) + '%">第' + month + '月</span>';
    }
    $("ganttRuler").innerHTML = ruler;
    $("ganttRows").innerHTML = DATA.phases.map(function (p) {
      var pct = phaseDone(p.id);
      var left = p.start_week / total * 100;
      var width = (p.end_week - p.start_week) / total * 100;
      var barColor = pct === 100 ? "var(--done)" : pct > 0 ? "var(--doing)" : "var(--todo)";
      var fill = pct > 0 ? '<i style="width:' + pct + "%;background:" + (pct === 100 ? "var(--done)" : "var(--doing)") + '"></i>' : "";
      var gateX = (p.end_week / total * 100);
      var gate = p.gate && p.gate.charAt(0) === "G"
        ? '<span class="g-gate" style="left:calc(' + gateX + '% - 4px)" title="' + esc(p.gate) + '"></span>' : "";
      var crit = p.critical ? "outline:2px solid #f0a020;outline-offset:1px;" : "";
      return '<div class="g-row"><span class="lab">' + p.id + " " + esc(p.name) + '</span>' +
        '<span class="g-track"><span class="g-bar" style="left:' + left + "%;width:" + width + "%;background:" + barColor + ";" + crit + '">' + fill + "</span>" + gate + "</span>" +
        '<span class="g-num">' + pct + "%</span></div>";
    }).join("");
  }

  function matchTask(t, phase, q) {
    if (phase && t.phase !== phase) return false;
    if (q && (t.id + " " + t.name).toLowerCase().indexOf(q) < 0) return false;
    return true;
  }

  function actionsFor(status) {
    if (status === "todo") return [["doing", "开始做"], ["blocked", "标记卡住"]];
    if (status === "doing") return [["done", "完成"], ["blocked", "标记卡住"]];
    if (status === "blocked") return [["doing", "恢复进行"]];
    return [["todo", "重新打开"]];
  }

  function renderKanban() {
    var phase = $("kPhase").value, q = $("kSearch").value.trim().toLowerCase();
    $("kanban").innerHTML = COLS.map(function (c) {
      var list = DATA.tasks.filter(function (t) { return t.status === c.key && matchTask(t, phase, q); });
      var cards = list.map(function (t) {
        var acts = actionsFor(t.status).map(function (a) {
          return '<button data-act="' + a[0] + '" data-id="' + t.id + '">' + a[1] + "</button>";
        }).join("");
        return '<div class="kcard" style="border-left-color:' + STATUS_COLOR[t.status] + '">' +
          '<div class="tid">' + t.id + ' <span class="tag">' + t.phase + "</span></div>" +
          '<div class="tname">' + esc(t.name) + "</div>" +
          '<div class="t-meta">' + esc(t.role) + (t.duration_raw ? " · " + esc(t.duration_raw) : "") + "</div>" +
          '<div class="acts">' + acts + "</div></div>";
      }).join("");
      return '<div class="kcol"><h4><span>' + c.title + '</span><span>' + list.length + "</span></h4>" +
        (cards || '<div class="t-meta">（空）</div>') + "</div>";
    }).join("");
  }

  function renderTaskTree() {
    var phase = $("tPhase").value, q = $("tSearch").value.trim().toLowerCase();
    var html = DATA.phases.map(function (p) {
      var ts = DATA.tasks.filter(function (t) { return t.phase === p.id && matchTask(t, "", q); });
      if (phase && p.id !== phase) return "";
      if (!ts.length && q) return "";
      var pct = phaseDone(p.id);
      var byWp = {};
      ts.forEach(function (t) { (byWp[t.wp] = byWp[t.wp] || []).push(t); });
      var inner = Object.keys(byWp).sort().map(function (wp) {
        var rows = byWp[wp].map(function (t) {
          return '<div class="t-row"><span class="dot" style="background:' + STATUS_COLOR[t.status] + ';margin-top:6px"></span>' +
            '<span class="t-id">' + t.id + '</span>' +
            '<span class="t-main"><div>' + esc(t.name) + " <span class=\"tag\">" + STATUS_NAME[t.status] + "</span></div>" +
            '<div class="t-meta">交付：' + esc(t.deliverable) + " · 负责：" + esc(t.role) +
            (t.duration_raw ? " · 工期：" + esc(t.duration_raw) : "") +
            (t.deps_raw && t.deps_raw !== "—" ? " · 依赖：" + esc(t.deps_raw) : "") + "</div></span></div>";
        }).join("");
        return '<div class="wp-head">' + wp + " " + esc(DATA.wp_names[wp] || "") + "</div>" + rows;
      }).join("");
      return '<details class="phase"' + (p.id === currentPhase().id ? " open" : "") + '><summary>' +
        '<span class="dot" style="background:' + (pct === 100 ? "var(--done)" : pct > 0 ? "var(--doing)" : "var(--todo)") + '"></span>' +
        "<b>" + p.id + " " + esc(p.name) + "</b>" +
        '<span class="tag">' + esc(p.gate || "") + "</span>" +
        '<span style="flex:1"></span><span class="t-meta">' + pct + "% · " + ts.length + " 项</span></summary>" +
        '<div class="inner">' + (inner || '<div class="t-meta">无匹配任务</div>') + "</div></details>";
    }).join("");
    $("taskTree").innerHTML = html || '<div class="panel">无匹配任务</div>';
  }

  function renderAll() {
    renderBanner(); renderStats(); renderCurrentPhase(); renderPhaseBars();
    renderMilestones(); renderGates(); renderGantt(); renderKanban(); renderTaskTree();
    renderFooter();
  }
  function renderFooter() {
    var m = DATA.meta || {};
    $("footer").textContent = "数据来源：" + (m.source || "wbs.json") + " · 共 " + (m.total_tasks || DATA.tasks.length) +
      " 项任务 · 本页面可离线使用，改动请用「导出最新 wbs.json」保存";
  }

  function fillPhaseSelects() {
    var opts = DATA.phases.map(function (p) {
      return '<option value="' + p.id + '">' + p.id + " " + esc(p.name) + "</option>";
    }).join("");
    $("kPhase").innerHTML = '<option value="">全部阶段</option>' + opts;
    $("tPhase").innerHTML = '<option value="">全部阶段</option>' + opts;
  }

  function bindEvents() {
    var tabs = document.querySelectorAll("#tabs button");
    tabs.forEach(function (b) {
      b.addEventListener("click", function () {
        tabs.forEach(function (x) { x.classList.remove("on"); });
        b.classList.add("on");
        ["overview", "gantt", "kanban", "tasks", "help"].forEach(function (p) {
          $("page-" + p).hidden = (p !== b.getAttribute("data-tab"));
        });
      });
    });
    $("kanban").addEventListener("click", function (e) {
      var btn = e.target.closest("button[data-act]");
      if (!btn) return;
      var id = btn.getAttribute("data-id"), act = btn.getAttribute("data-act");
      var t = DATA.tasks.filter(function (x) { return x.id === id; })[0];
      if (!t) return;
      t.status = act; OVERRIDES[id] = act; saveOverrides();
      renderBanner(); renderStats(); renderCurrentPhase(); renderPhaseBars();
      renderMilestones(); renderGates(); renderGantt(); renderKanban(); renderTaskTree();
      toast("已把 " + id + " 标记为「" + STATUS_NAME[act] + "」（记得点导出保存）");
    });
    $("kPhase").addEventListener("change", renderKanban);
    $("kSearch").addEventListener("input", renderKanban);
    $("tPhase").addEventListener("change", renderTaskTree);
    $("tSearch").addEventListener("input", renderTaskTree);
    $("btnExport").addEventListener("click", exportJson);
    $("btnReset").addEventListener("click", function () {
      OVERRIDES = {}; saveOverrides();
      DATA.tasks.forEach(function (t) {
        var orig = (WBS_DATA.tasks.filter(function (x) { return x.id === t.id; })[0] || {});
        t.status = orig.status || "todo";
      });
      renderAll(); toast("已清除本地修改，回到账本原始状态");
    });
  }

  function exportJson() {
    var out = JSON.parse(JSON.stringify(WBS_DATA));
    out.tasks.forEach(function (t) { if (OVERRIDES[t.id]) t.status = OVERRIDES[t.id]; });
    out.meta = out.meta || {};
    out.meta.exported_at = new Date().toISOString();
    out.meta.export_note = "由看板导出，status 字段为最新进度";
    var blob = new Blob([JSON.stringify(out, null, 2)], { type: "application/json" });
    var a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "wbs.json";
    document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 100);
    toast("已导出 wbs.json，请把它交回仓库覆盖 pm/wbs.json");
  }

  function init() {
    loadOverrides();
    if (!initData()) return;
    fillPhaseSelects();
    bindEvents();
    renderAll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else { init(); }
})();
