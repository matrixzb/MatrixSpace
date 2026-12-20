// main.js — 应用编排：加载引擎 → 装载同源数据 → 初始化联动 → 绑定 UI
//
// PoC 脚手架入口。状态机：当前激活引擎 '2d' | '3d'。
// 一键切换 = 显示对应画布 + 相机迁移（ViewportSync.to2D/to3D）。

import { CONFIG } from "./config.js";
import { loadMapLibre, loadCesium } from "./loader.js";
import { create2D, create3D, setObliqueView } from "./engines.js";
import { ViewportSync, SelectionLink } from "./sync.js";

const state = {
  active: "3d",          // 当前激活引擎
  map2d: null,
  viewer3d: null,
  sync: null,
  sel: null,
  p1Opts: CONFIG.p1 || null,  // P1 调优开关态（opt-in ?p1=1；null=基线，探针可读）
};

function $(id) { return document.getElementById(id); }

function setStatus(msg) { $("status").textContent = msg; }

function setMode(mode, opts) {
  state.active = mode;
  const is3D = mode === "3d";
  // opts.skipCameraSync：跳过联动相机飞行（to3D/to2D）。
  // 启动时的 3D 初始视图用它——to3D 的 flyTo 默认 pitch -90° 俯视，
  // 会覆盖 setObliqueView 的斜视透视（2026-12-20）。
  const skipCam = !!(opts && opts.skipCameraSync);
  $("cesium").style.display = is3D ? "block" : "none";
  $("maplibre").style.display = is3D ? "none" : "block";
  $("btn-2d").classList.toggle("active", !is3D);
  $("btn-3d").classList.toggle("active", is3D);
  if (is3D) {
    if (!skipCam) state.sync.to3D();
    setStatus("当前：3D（Cesium）· 同源 GeoJSON · 可点选要素联动 2D");
  } else {
    // MapLibre 在隐藏容器（display:none）中初始化时画布尺寸为默认值，
    // 切换显示后必须 resize() 才能按容器尺寸重建画布（否则 2D 画布空白/错位）。
    state.map2d.resize();
    if (!skipCam) state.sync.to2D();
    setStatus("当前：2D（MapLibre）· 同源 GeoJSON · 可点选要素联动 3D");
  }
}

function renderProps(props) {
  const box = $("props");
  if (!props) { box.innerHTML = "<em>未选择要素</em>"; return; }
  const rows = Object.entries(props)
    .filter(([k]) => k !== "data_src")
    .map(([k, v]) => `<tr><th>${k}</th><td>${v}</td></tr>`)
    .join("");
  box.innerHTML = `<table>${rows}</table>`;
}

function wireLayerToggles() {
  for (const key of ["pipeline", "building", "poi"]) {
    const cb = $(`layer-${key}`);
    if (!cb) continue;
    cb.checked = CONFIG.layers[key] !== false;
    cb.addEventListener("change", () => {
      const vis = cb.checked;
      // 2D
      if (state.map2d.getLayer(key)) state.map2d.setLayoutProperty(key, "visibility", vis ? "visible" : "none");
      // 3D：按 layer 属性遍历实体显隐
      // 注意：Cesium 1.121+ 的 DataSourceCollection 不再暴露 values 数组，
      // 须用公共 API length + get(i) 遍历（旧写法会静默空转）。
      if (state.viewer3d) {
        const col = state.viewer3d.dataSources;
        const list = [];
        for (let i = 0; i < col.length; i++) list.push(col.get(i));
        for (const ds of list) {
          ds.entities.values.forEach((entity) => {
            const p = entity.properties;
            const layer = p && p.layer && p.layer.getValue ? p.layer.getValue() : null;
            if (layer === key) entity.show = vis;
          });
        }
      }
    });
  }
}

function wireLiveSync() {
  const cb = $("live-sync");
  cb.checked = !!CONFIG.liveSync;
  cb.addEventListener("change", () => {
    if (cb.checked) { state.sync.enableLive(); setStatus("视口实时联动：开（守卫+节流）"); }
    else { state.sync.disableLive(); setStatus(`视口实时联动：关 · 当前 ${state.active.toUpperCase()}`); }
  });
}

async function boot() {
  setStatus("正在加载引擎库…");
  try {
    // 1) 加载双引擎
    await loadMapLibre();
    const Cesium = await loadCesium();

    // 2) 读取同源 GeoJSON
    setStatus("正在装载同源数据…");
    const resp = await fetch(CONFIG.data.geojson);
    if (!resp.ok) throw new Error(`数据加载失败: ${CONFIG.data.geojson} (${resp.status})`);
    const geojson = await resp.json();

    // 3) 创建双引擎（3D：tilesetUrl 非空走 Cesium3DTileset，否则 GeoJSON 拉伸）
    state.map2d = await create2D("maplibre", geojson, CONFIG.view);
    const { viewer, dataSource, tileset } = await create3D(
      "cesium", Cesium, CONFIG.data.geojson, CONFIG.data.tilesetUrl, CONFIG.p1);
    state.viewer3d = viewer;
    state.tileset = tileset || null;

    // 4) 联动
    state.sync = new ViewportSync(state.map2d, viewer, Cesium, CONFIG);
    state.sel = new SelectionLink(state.map2d, viewer, Cesium, geojson, dataSource, renderProps);

    // 5) UI
    $("btn-2d").addEventListener("click", () => setMode("2d"));
    $("btn-3d").addEventListener("click", () => setMode("3d"));
    $("btn-clear").addEventListener("click", () => state.sel.clear());
    wireLayerToggles();
    wireLiveSync();

    // 6) 初始视图
    // 3D 初始视图：跳过联动俯视飞行（to3D 的 flyTo 默认 pitch -90°，会覆盖斜视角）。
    // GeoJSON 模式：create3D 已 setObliqueView，此处再确保一次（dataSource.viewportRectangle）。
    // tileset 模式：dataSource=null，create3D 已 setObliqueViewSphere 取景，无需重复。
    setMode("3d", { skipCameraSync: true });
    if (dataSource) setObliqueView(state.viewer3d, Cesium, dataSource.viewportRectangle);
    setStatus(dataSource
      ? "就绪 · 合成演示数据 · GeoJSON 拉伸 3D · 2D/3D 一键切换 + 视口/选择联动（PoC 脚手架）"
      : "就绪 · 3D Tiles（E-1 烘焙建筑体块）· 2D GeoJSON 同源 · PoC 脚手架");

    // 7) 调试/验证钩子：暴露应用状态（供浏览器侧 CDP 探针与压测框架读取，不入产品代码）
    window.__POC_STATE__ = state;

    // 8) 渲染循环自检（PoC 诊断）：headless/离线环境下 Cesium 默认渲染循环可能不启动，
    //    此处记录 boot 时刻循环状态并累计 postRender 计数，供探针判定"循环是否存活"。
    state.diag = { loopRunningAtBoot: !!viewer.cesiumWidget._renderLoopRunning, flagAtBoot: viewer.useDefaultRenderLoop, postRenders: 0 };
    viewer.scene.postRender.addEventListener(() => { state.diag.postRenders++; });

    // 浏览器侧指标采集（压测框架 poc-loadtest/metrics_collector.js，经 serve.py /poc-loadtest/ 路由）：
    // 空闲零开销——仅当压测驱动调用 POCMetrics.start() 后才开始采集 FPS/首屏/内存/长任务。
    try {
      await import("../poc-loadtest/metrics_collector.js");
    } catch (e) {
      console.warn("[POC] metrics_collector 未加载（非必须，压测时再补）:", e.message);
    }
  } catch (err) {
    console.error(err);
    setStatus(`初始化失败：${err.message}`);
    $("props").innerHTML = `<span style="color:#f87171">${err.message}</span>`;
  }
}

window.addEventListener("DOMContentLoaded", boot);