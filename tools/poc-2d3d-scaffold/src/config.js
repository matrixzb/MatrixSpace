// config.js — 二三维联动脚手架配置（PoC 脚手架，非生产代码）
//
// 治理说明：
// - 本脚手架用于 WBS 2.1.2 PoC（T2.1.2-1 环境与脚手架 / T2.1.2-3 切换 / T2.1.2-4 联动）；
// - 默认加载**合成演示数据**（src/data/sample_network.geojson，make_sample_data.py 生成），
//   不指向任何真实地理服务；接入真实服务前请遵守数据合规边界（docs/10 B3）。

// E-1 海量档档位切换（2026-12-20 M1/M2）：URL 参数 ?tileset=<name> 覆盖 tileset 档位，
// 映射 ./e1-tiles/<name>/tileset.json（serve.py /e1-tiles/ 路由 → poc-env/e1-tilesets/）。
// 白名单限定合法档位（防任意路径注入）；参数缺省/非法时回退默认 smoke（旧行为不变）。
// 用法：M1 客户端 FPS 用 ?tileset=anchor；M2 用 ?tileset=class3。
const TILESET_TIERS = ["smoke", "anchor", "class3"];
function resolveTilesetUrl() {
  try {
    const name = new URLSearchParams(window.location.search).get("tileset");
    if (name && TILESET_TIERS.includes(name)) return `./e1-tiles/${name}/tileset.json`;
  } catch (e) { /* 非浏览器环境（无 window）回退默认 */ }
  return `./e1-tiles/smoke/tileset.json`;
}

// P1 脚手架参数调优（2026-12-21 T-2 裁决①·负责人圈定 SSE=16，其余按常见做法由 AI 先定、
// 负责人保留复核/否决权）。**opt-in 设计**：URL 参数 ?p1=1（或 true）启用 P1 调优集；
// 缺省=不启用（基线配置原样不变）→ T-1/141.2/112.5 等基线口径与 A/B 验证可比性不受影响。
// P1 调优集（常见做法口径）：
// - maximumScreenSpaceError=16：负责人圈定，显式写明（与 Cesium 默认同值，语义=不放宽细化阈值）；
// - skipLevelOfDetail=true：常见做法性能旋钮——粗粒度父 tile 满足屏幕空间误差时跳过精确 LOD
//   加载，抑制 tile 过细化与抖动（即时可回退：去掉 ?p1=1 即恢复基线）；
// - resolutionScale=1.0：常见做法——不降分辨率以保测量基线可比（显式写明，与默认同值）。
function resolveP1Opts() {
  try {
    const on = new URLSearchParams(window.location.search).get("p1");
    if (on === "1" || on === "true") {
      return { maximumScreenSpaceError: 16, skipLevelOfDetail: true, resolutionScale: 1.0 };
    }
  } catch (e) { /* 非浏览器环境回退 null */ }
  return null;
}

export const CONFIG = {
  // ── 引擎库加载模式 ──────────────────────────────────────────────
  // 'cdn'   ：从公共 CDN 加载（需出网，适合本机快速验证）；
  // 'local' ：从 ./vendor/ 加载离线副本（政务内网/离线环境，见 README §离线部署）。
  libs: {
    mode: "local",  // PoC 离线验证切换（2026-12-18，原值 cdn）
    cdn: {
      maplibreBase: "https://unpkg.com/maplibre-gl@4.7.1",
      cesiumBase: "https://unpkg.com/cesium@1.121.0",
    },
    local: {
      maplibreBase: "./vendor/maplibre-gl",
      cesiumBase: "./vendor/cesium",
    },
  },

  // ── 数据源 ──────────────────────────────────────────────────────
  data: {
    // 二三维共享的 GeoJSON（同一数据源 → 两引擎渲染，体现"同源切换"）
    geojson: "./src/data/sample_network.geojson",
    // 3D Tiles 端点（可选）：接入真实服务后配置，如
    //   "http://localhost:8080/cesium/tileset.json"
    // 2026-12-20 E-1 海量档 M0：指向自建 tileset（serve.py /e1-tiles/ 路由 →
    // poc-env/e1-tilesets/，仓库外）。非空时 3D 走 Cesium3DTileset（烘焙建筑体块），
    // 2D 仍渲染同源 GeoJSON；null 时 3D 回退 GeoJsonDataSource 拉伸（旧行为）。
    // 档位由 resolveTilesetUrl() 解析：默认 smoke，?tileset=anchor/class3 可覆盖（M1/M2）。
    tilesetUrl: resolveTilesetUrl(),
    // 矢量瓦片端点（可选，GeoServer GWC）：生产 2D 建议改用矢量瓦片而非内联 GeoJSON
    vectorTilesStyle: null, // 完整 style JSON URL
  },

  // ── P1 脚手架参数调优（opt-in ?p1=1；null=基线配置原样，见 resolveP1Opts 注释）──
  p1: resolveP1Opts(),

  // ── 默认视图 ────────────────────────────────────────────────────
  view: { lat: 0.0, lon: 0.0, zoom: 15.5 },

  // ── 联动行为 ────────────────────────────────────────────────────
  liveSync: false,        // 视口实时联动默认关（防抖/回环风险，手动开启）
  syncThrottleMs: 120,    // 实时联动节流（毫秒）

  // ── 图层可见性 ──────────────────────────────────────────────────
  layers: { pipeline: true, building: true, poi: true },
};