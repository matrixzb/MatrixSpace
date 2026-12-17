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
      state.rafId = requestAnimationFrame(countFrame);
      observeLongTasks();
      state.heapTimer = setInterval(sampleHeap, 1000);
      console.log("[POCMetrics] 采集开始");
    },

    stop: function () {
      if (!state.running) return null;
      state.running = false;
      cancelAnimationFrame(state.rafId);
      clearInterval(state.heapTimer);
      var snap = this.snapshot();
      console.log("[POCMetrics] 采集停止", snap);
      return snap;
    },

    snapshot: function () {
      var elapsedSec = (now() - state.startTime) / 1000;
      var fps = elapsedSec > 0 ? state.frames / elapsedSec : 0;
      var heap = state.heapSamples;
      var nav = navigationTiming();
      var paint = paintTiming();
      return {
        timestamp_utc: new Date().toISOString(),
        duration_sec: Math.round(elapsedSec * 100) / 100,
        frames: state.frames,
        fps_avg: Math.round(fps * 10) / 10,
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
      var headers = ["timestamp_utc", "duration_sec", "frames", "fps_avg",
        "long_tasks", "long_task_ms_total", "js_heap_mb_avg", "js_heap_mb_max",
        "fcp_ms", "dns_ms", "ttfb_ms", "domContentLoaded_ms", "load_ms"];
      var row = [snap.timestamp_utc, snap.duration_sec, snap.frames, snap.fps_avg,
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
    },
  };

  // 挂载全局（经典脚本）；ESM 场景下也可显式 import 后取 window.POCMetrics
  window.POCMetrics = POCMetrics;
  if (typeof module !== "undefined" && module.exports) module.exports = { POCMetrics: POCMetrics };
})();