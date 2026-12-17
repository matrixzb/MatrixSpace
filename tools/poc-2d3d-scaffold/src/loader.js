// loader.js — 引擎库动态加载（CDN / 本地 vendor 双模式）
//
// 依据 config.js 的 libs.mode 注入 <script>/<link>，等待全局对象就绪。
// 离线部署：将 maplibre-gl 与 cesium 的发行文件放入 vendor/ 对应目录，
// 并把 libs.mode 改为 'local'（详见 README §离线部署）。

import { CONFIG } from "./config.js";

function loadCss(href) {
  return new Promise((resolve, reject) => {
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = href;
    link.onload = resolve;
    link.onerror = () => reject(new Error(`CSS 加载失败: ${href}`));
    document.head.appendChild(link);
  });
}

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = src;
    s.onload = resolve;
    s.onerror = () => reject(new Error(`脚本加载失败: ${src}`));
    document.head.appendChild(s);
  });
}

function waitFor(globalName, timeoutMs = 20000) {
  return new Promise((resolve, reject) => {
    const t0 = Date.now();
    (function poll() {
      if (window[globalName]) return resolve(window[globalName]);
      if (Date.now() - t0 > timeoutMs) {
        return reject(new Error(`等待全局对象 ${globalName} 超时`));
      }
      setTimeout(poll, 50);
    })();
  });
}

/** 加载 MapLibre GL JS，返回全局 maplibregl。 */
export async function loadMapLibre() {
  const base = CONFIG.libs[CONFIG.libs.mode].maplibreBase;
  await loadCss(`${base}/dist/maplibre-gl.css`);
  await loadScript(`${base}/dist/maplibre-gl.js`);
  return waitFor("maplibregl");
}

/** 加载 CesiumJS，返回全局 Cesium。 */
export async function loadCesium() {
  const base = CONFIG.libs[CONFIG.libs.mode].cesiumBase;
  await loadCss(`${base}/Build/Cesium/Widgets/widgets.css`);
  await loadScript(`${base}/Build/Cesium/Cesium.js`);
  const Cesium = await waitFor("Cesium");
  // 离线/无 ion：不设置 ion token，禁用依赖 ion 的组件
  try {
    Cesium.Ion.defaultAccessToken = undefined;
  } catch (_) { /* 忽略 */ }
  return Cesium;
}