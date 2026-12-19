/*!
 * metrics_collector.js — 浏览器侧客户端指标采集（配合 poc-loadtest 压测）
 *
 * 定位：docs/36 §八-3 压测脚本框架的**客户端**部分。服务端 QPS/延迟由 loadtest.py 采集；
 *       本脚本在被测页面（如 poc-2d3d-scaffold）采集**帧率 FPS / 首屏加载 / JS 堆内存 / 长任务**，
 *       对应 T2.1.2-5 海量渲染压测的客户端维度。
 *
 * 用法（三选一）：
 *   1) 页面引入：<script src="../poc-loadtest/metrics_collector.js"></script>，然后
 *      POCMetrics.start() … 操作 … POCMetrics.download('run1.csv')
 *   2) 浏览器控制台粘贴本文件内容，再调用 POCMetrics.start()/snapshot()
 *   3) 作为 ES Module 由脚手架动态注入（见 poc-2d3d-scaffold/src/main.js 注释）
 *
 * 治理：客户端指标为**实测采集**，不虚构；帧率/内存受浏览器与机器影响，压测结论须记录环境。
 * 纯合成/演示环境下采集的数值不代表生产性能。
 */
(function () {
  "use strict";

  var state = {
    running: false,
    startTime: 0,
    frames: 0,
    rafId: 0,
    longTasks: 0,
    longTaskMs: 0,
    heapSamples: [],
    heapTimer: 0,
  };

  function now() { return performance.now(); }

  // 可见性诊断（2026-12-20 增）：Firefox/Chrome 对后台标签页暂停 requestAnimationFrame，
  // 导致 frames 不增长但计时器照走。记录标签页可见/隐藏时长，用于判读 FPS 数据有效性。
  var vis = { visibleMs: 0, hiddenMs: 0, lastChange: 0, changes: 0 };

  function visFlush() {
    var t = now();
    if (document.hidden) vis.hiddenMs += t - vis.lastChange;
    else vis.visibleMs += t - vis.lastChange;
    vis.lastChange = t;
  }

  function onVisChange() {
    visFlush();
    vis.changes++;
  }

  function countFrame() {
    state.frames++;
    state.rafId = requestAnimationFrame(countFrame);
  }

  function sampleHeap() {
    if (performance.memory && performance.memory.usedJSHeapSize) {
      state.heapSamples.push(performance.memory.usedJSHeapSize / 1048576); // MB
    }
  }

  function observeLongTasks() {
    if (typeof PerformanceObserver === "undefined") return;
    try {
      var po = new PerformanceObserver(function (list) {
        list.getEntries().forEach(function (e) {
          state.longTasks++;
          state.longTaskMs += e.duration;
        });
      });
      po.observe({ entryTypes: ["longtask"] });
    } catch (_) { /* 浏览器不支持 longtask 则忽略 */ }
  }

  function navigationTiming() {
    try {
      var nav = performance.getEntriesByType("navigation")[0];
      if (!nav) return {};
      return {
        dns_ms: Math.round(nav.domainLookupEnd - nav.domainLookupStart),
        ttfb_ms: Math.round(nav.responseStart - nav.requestStart),
        domContentLoaded_ms: Math.round(nav.domContentLoadedEventEnd - nav.startTime),
        load_ms: Math.round(nav.loadEventEnd - nav.startTime),
      };
    } catch (_) { return {}; }
  }

  function paintTiming() {
    var out = {};
    try {
      performance.getEntriesByType("paint").forEach(function (p) {
        if (p.name === "first-contentful-paint") out.fcp_ms = Math.round(p.startTime);
      });
    } catch (_) {}
    return out;
  }

  var POCMetrics = {
    start: function () {
      if (state.running) return;
      state.running = true;
      state.startTime = now();
      state.frames = 0;
      state.longTasks = 0;
      state.longTaskMs = 0;
      state.heapSamples = [];
      // 可见性诊断初始化
      vis.visibleMs = 0; vis.hiddenMs = 0; vis.changes = 0;
      vis.lastChange = now();
      document.addEventListener("visibilitychange", onVisChange);
      state.rafId = requestAnimationFrame(countFrame);
      observeLongTasks();
      state.heapTimer = setInterval(sampleHeap, 1000);
      console.log("[POCMetrics] 采集开始（请保持本标签页可见在前台，勿切换窗口）");
    },

    stop: function () {
      if (!state.running) return null;
      visFlush();
      document.removeEventListener("visibilitychange", onVisChange);
      state.running = false;
      cancelAnimationFrame(state.rafId);
      clearInterval(state.heapTimer);
      var snap = this.snapshot();
      console.log("[POCMetrics] 采集停止", snap);
      return snap;
    },

    snapshot: function () {
      var t = now();
      var elapsedSec = (t - state.startTime) / 1000;
      // 可见时长「截至当前」口径：在已累计值上补上最近一段（不改变累计状态，供运行中 snapshot 用）
      var visNow = { visibleMs: vis.visibleMs, hiddenMs: vis.hiddenMs };
      if (state.running && vis.lastChange) {
        var seg = t - vis.lastChange;
        if (document.hidden) visNow.hiddenMs += seg; else visNow.visibleMs += seg;
      }
      var visSec = visNow.visibleMs / 1000;
      // FPS 以「可见时长」为分母更真实：后台时段 RAF 停摆，不应摊薄帧率
      var fps = visSec > 0 ? state.frames / visSec : 0;
      var heap = state.heapSamples;
      var nav = navigationTiming();
      var paint = paintTiming();
      return {
        timestamp_utc: new Date().toISOString(),
        duration_sec: Math.round(elapsedSec * 100) / 100,
        visible_sec: Math.round(visSec * 10) / 10,
        hidden_sec: Math.round((visNow.hiddenMs / 1000) * 10) / 10,
        vis_changes: vis.changes,
        frames: state.frames,
        fps_avg: Math.round(fps * 10) / 10,
        fps_vs_wallclock: Math.round((elapsedSec > 0 ? state.frames / elapsedSec : 0) * 10) / 10,
        long_tasks: state.longTasks,
        long_task_ms_total: Math.round(state.longTaskMs),
        js_heap_mb_avg: heap.length ? Math.round((heap.reduce(function (a, b) { return a + b; }, 0) / heap.length) * 10) / 10 : null,
        js_heap_mb_max: heap.length ? Math.round(Math.max.apply(null, heap) * 10) / 10 : null,
        fcp_ms: paint.fcp_ms || null,
        navigation: nav,
        ua: navigator.userAgent,
      };
    },

    toCSV: function (snap) {
      snap = snap || this.snapshot();
      var nav = snap.navigation || {};
      var headers = ["timestamp_utc", "duration_sec", "visible_sec", "hidden_sec", "vis_changes",
        "frames", "fps_avg", "fps_vs_wallclock",
        "long_tasks", "long_task_ms_total", "js_heap_mb_avg", "js_heap_mb_max",
        "fcp_ms", "dns_ms", "ttfb_ms", "domContentLoaded_ms", "load_ms"];
      var row = [snap.timestamp_utc, snap.duration_sec, snap.visible_sec, snap.hidden_sec, snap.vis_changes,
        snap.frames, snap.fps_avg, snap.fps_vs_wallclock,
        snap.long_tasks, snap.long_task_ms_total, snap.js_heap_mb_avg, snap.js_heap_mb_max,
        snap.fcp_ms, nav.dns_ms, nav.ttfb_ms, nav.domContentLoaded_ms, nav.load_ms];
      return headers.join(",") + "\n" + row.join(",") + "\n";
    },

    /** 下载为 CSV（多 run 累积在内存，每次 download 追加一行需先 start/stop 多次）。 */
    download: function (filename) {
      var csvText = this.toCSV(this.stop() || this.snapshot());
      var blob = new Blob([csvText], { type: "text/csv" });
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = filename || "poc-metrics.csv";
      document.body.appendChild(a);
      a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 100);
    },

    /** 可选：POST 到采集端（如压测汇总服务）。 */
    post: function (url) {
      var snap = this.snapshot();
      fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(snap),
      }).catch(function (e) { console.warn("[POCMetrics] 上报失败", e); });
      return snap;
    },

    reset: function () {
      if (state.running) this.stop();
      state.startTime = 0; state.frames = 0;
      state.longTasks = 0; state.longTaskMs = 0; state.heapSamples = [];
      vis.visibleMs = 0; vis.hiddenMs = 0; vis.changes = 0; vis.lastChange = 0;
    },
  };

  // 挂载全局（经典脚本）；ESM 场景下也可显式 import 后取 window.POCMetrics
  window.POCMetrics = POCMetrics;
  if (typeof module !== "undefined" && module.exports) module.exports = { POCMetrics: POCMetrics };
})();