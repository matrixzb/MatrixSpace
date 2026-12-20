// engines.js — 双引擎创建与数据装载
//
// 2D：MapLibre GL JS（空白底图，离线可用；渲染 GeoJSON 管线/建筑/POI）
// 3D：CesiumJS（imageryProvider:false 离线地球；GeoJsonDataSource 装载同源数据）
//
// 两引擎装载**同一份 GeoJSON**（config.data.geojson），体现"同源 2D/3D"。
// 生产环境建议：2D 用矢量瓦片（config.data.vectorTilesStyle），3D 用 3D Tiles
// （config.data.tilesetUrl），由同一后端数据出图（见 README §接入真实服务）。

/** 创建 2D MapLibre 实例，返回 Promise<Map>。 */
export async function create2D(containerId, geojson, view) {
  const map = new maplibregl.Map({
    container: containerId,
    style: {
      version: 8,
      sources: {},
      layers: [
        { id: "bg", type: "background", paint: { "background-color": "#0b1220" } },
      ],
    },
    center: [view.lon, view.lat],
    zoom: view.zoom,
    attributionControl: false,
  });

  await new Promise((res) => map.on("load", res));

  // 同源 GeoJSON 数据
  map.addSource("net", { type: "geojson", data: geojson });

  // 建筑面
  map.addLayer({
    id: "building", type: "fill", source: "net",
    filter: ["==", ["get", "layer"], "building"],
    paint: { "fill-color": "#3b82f6", "fill-opacity": 0.55,
             "fill-outline-color": "#60a5fa" },
  });
  // 管线面（线）
  map.addLayer({
    id: "pipeline", type: "line", source: "net",
    filter: ["==", ["get", "layer"], "pipeline"],
    paint: { "line-color": "#22d3ee", "line-width": 2.5 },
  });
  // POI 点
  map.addLayer({
    id: "poi", type: "circle", source: "net",
    filter: ["==", ["get", "layer"], "poi"],
    paint: { "circle-radius": 5, "circle-color": "#f59e0b",
             "circle-stroke-color": "#fff", "circle-stroke-width": 1 },
  });

  return map;
}

/**
 * 创建 3D Cesium 实例并装载数据，返回 Promise<{viewer, dataSource, tileset}>。
 * 2026-12-20 升级：building 多边形拉伸为 3D 体块（30~150m 确定性伪随机）、
 * 管线轻微抬升、初始相机改为 pitch -35° 透视斜视——使 PoC 场景呈现真实 3D 渲染。
 * 2026-12-20 E-1：tilesetUrl 非空时 3D 改走 Cesium3DTileset（烘焙建筑体块，
 * E-1 海量档真实渲染压测数据源），dataSource 为 null；为空回退 GeoJsonDataSource。
 * （均为合成数据，不替代真实地理数据。）
 */
export async function create3D(containerId, Cesium, geojsonUrl, tilesetUrl, tilesetOpts) {
  const viewer = new Cesium.Viewer(containerId, {
    imageryProvider: false,        // 离线：不加载影像（避免 ion 依赖）
    animation: false,
    timeline: false,
    geocoder: false,               // 禁 ion 地理编码
    baseLayerPicker: false,
    homeButton: false,
    sceneModePicker: false,
    navigationHelpButton: false,
    fullscreenButton: false,
    infoBox: false,
    selectionIndicator: false,
  });

  // 地表/背景配色（2026-12-20 M0 修复）：此前 globe.baseColor=#0b1220 近纯黑，
  // 与太空背景几乎同色 → 建筑底面虽精确贴在椭球面 h=0，视觉上却「悬空无地表」。
  // 现改为可辨识的板岩灰地表（建筑蓝体块在其上对比清晰），太空背景仍保持深色。
  viewer.scene.globe.baseColor = Cesium.Color.fromCssColorString("#57534e");
  viewer.scene.skyAtmosphere.show = false;
  viewer.scene.fog.enabled = false;

  // ── 分支 A：3D Tiles（E-1 海量档，tilesetUrl 非空）──
  // 烘焙建筑体块经 Cesium3DTileset 加载；dataSource=null（2D 联动守卫已兼容）。
  if (tilesetUrl) {
    const tileset = await Cesium.Cesium3DTileset.fromUrl(tilesetUrl);
    // P1 opt-in 参数调优（2026-12-21 T-2 裁决①）：仅写显式列出的属性、逐项存在性守卫
    // （resolutionScale 等属性在个别 Cesium 版本可能不在构造选项内）；tilesetOpts=null
    // （缺省=基线）时不写任何属性 → 基线行为原样不变。
    if (tilesetOpts) {
      for (const k of ["maximumScreenSpaceError", "skipLevelOfDetail", "resolutionScale"]) {
        if (tilesetOpts[k] !== undefined && k in tileset) tileset[k] = tilesetOpts[k];
      }
    }
    viewer.scene.primitives.add(tileset);
    await tileset.readyPromise;                 // 等待 tileset + 首批 tile 就绪
    setObliqueViewSphere(viewer, Cesium, tileset.boundingSphere);
    return { viewer, dataSource: null, tileset };
  }

  // ── 分支 B：同源 GeoJSON（tilesetUrl 为空，旧行为）──
  const dataSource = await Cesium.GeoJsonDataSource.load(geojsonUrl, {
    clampToGround: false,
    stroke: Cesium.Color.CYAN,
    fill: Cesium.Color.DODGERBLUE.withAlpha(0.5),
    // GeoJsonDataSource 的点要素默认渲染为 pin 形 billboard（非 point graphics），
    // 用 markerColor 统一为与 2D 一致的琥珀色。
    markerColor: Cesium.Color.fromCssColorString("#f59e0b"),
  });
  // 统一实体样式（按 layer 区分颜色）+ 3D 拉伸（2026-12-20 脚手架升级：平面 → 真 3D 体块）
  // 建筑拉伸高度按要素 id 做确定性伪随机（30~150m），保证重载/多次测量可复现。
  const hashHeight = (str, min, max) => {
    let h = 0;
    for (let i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) >>> 0;
    return min + (h % (max - min + 1));
  };
  let entIdx = 0;
  dataSource.entities.values.forEach((entity) => {
    const i = entIdx++;
    const props = entity.properties;
    const get = (k) => (props && props[k] && props[k].getValue ? props[k].getValue() : null);
    const layer = get("layer");
    if (entity.polygon) {
      entity.polygon.material = Cesium.Color.fromCssColorString(
        layer === "building" ? "#3b82f6" : "#22d3ee").withAlpha(0.55);
      entity.polygon.outline = true;
      entity.polygon.outlineColor = Cesium.Color.CYAN;
      if (layer === "building") {
        // 拉伸成 3D 体块：底面贴地，顶面 30~150m（确定性伪随机）
        const idStr = get("id") != null ? String(get("id")) : String(i);
        entity.polygon.height = 0;
        entity.polygon.extrudedHeight = hashHeight(idStr, 30, 150);
      }
    }
    if (entity.polyline) {
      // 管线轻微抬升（视觉简化：真实管线位于地下，depth_m 属性保留），
      // 避免与地面 z-fighting，并使 3D 斜视下管网更清晰。
      entity.polyline.height = 5;
    }
    if (entity.point) {
      entity.point.color = Cesium.Color.fromCssColorString("#f59e0b");
      entity.point.pixelSize = 8;
    }
  });
  viewer.dataSources.add(dataSource);

  // 视角初始对准数据范围（斜视透视，凸显 3D 体块感）
  setObliqueView(viewer, Cesium, dataSource.viewportRectangle);

  return { viewer, dataSource, tileset: null };
}

/**
 * 将 Cesium 相机设为以包围球（BoundingSphere）为中心的斜视透视视角。
 * 用于 3D Tiles 模式（无 GeoJsonDataSource.viewportRectangle，改用 tileset.boundingSphere）。
 * 与 setObliqueView 同款 pitch -35° 斜视 + cancelFlight，取景距离按球半径估算。
 * @param {Object} viewer Cesium Viewer
 * @param {Object} Cesium Cesium 命名空间
 * @param {Object} sphere Cesium.BoundingSphere（center: Cartesian3, radius: 米），可为 null
 */
export function setObliqueViewSphere(viewer, Cesium, sphere) {
  if (!sphere) return;
  viewer.camera.cancelFlight();
  const center = sphere.center;                 // Cartesian3（ECEF）
  const radiusM = sphere.radius;                // 米
  const carto = Cesium.Cartographic.fromCartesian(center);
  const centerLon = carto.longitude, centerLat = carto.latitude;  // 弧度
  const camDist = radiusM * 2.4 + 300;          // 相机到中心斜距（同 setObliqueView 口径）
  const pitch = Cesium.Math.toRadians(-35);
  // ENU 局部系：相机置于数据区正南高空，朝正北俯视 35°，视线落回中心。
  const enu = Cesium.Transforms.eastNorthUpToFixedFrame(center);
  const camPos = Cesium.Matrix4.multiplyByPoint(
    enu,
    new Cesium.Cartesian3(0, -camDist * Math.cos(pitch), camDist * Math.sin(-pitch)),
    new Cesium.Cartesian3());
  viewer.camera.setView({
    destination: camPos,
    orientation: { heading: 0, pitch: pitch, roll: 0 },
  });
}

/**
 * 将 Cesium 相机设为数据范围的斜视透视视角（2026-12-20 脚手架升级）。
 *
 * 垂直俯视 → pitch -35° 斜视，使拉伸的 3D 建筑体块首屏即清晰可辨。
 * 会先 cancelFlight()，取消进行中的相机飞行（如联动 to3D 的 flyTo），
 * 避免斜视角被顶掉。
 *
 * 注意：Cesium Rectangle 的 west/east/south/north 为弧度制，勿再 toRadians。
 * @param {Object} viewer Cesium Viewer
 * @param {Object} Cesium Cesium 命名空间
 * @param {Object} rect   Cesium.Rectangle 数据范围（弧度），可为 null
 */
export function setObliqueView(viewer, Cesium, rect) {
  if (!rect) return;
  viewer.camera.cancelFlight();
  const centerLon = (rect.west + rect.east) / 2;
  const centerLat = (rect.south + rect.north) / 2;
  const center = Cesium.Cartesian3.fromRadians(centerLon, centerLat, 0);
  // 以地球半径估算数据范围米制尺度，用于相机距离（粗略即可）
  const R = 6378137;
  const widthM = (rect.east - rect.west) * R * Math.cos(centerLat);
  const heightM = (rect.north - rect.south) * R;
  const radiusM = 0.5 * Math.hypot(widthM, heightM); // 半对角线
  const camDist = radiusM * 2.4 + 300;               // 相机到中心的斜距
  const pitch = Cesium.Math.toRadians(-35);          // 俯视角
  // ENU 局部系：X=东 Y=北 Z=天。相机置于数据区正南（Y 负）高空（Z 正），
  // 朝向正北（heading 0）并俯视 35°，视线恰落回数据区中心。
  const enu = Cesium.Transforms.eastNorthUpToFixedFrame(center);
  const camPos = Cesium.Matrix4.multiplyByPoint(
    enu,
    new Cesium.Cartesian3(0, -camDist * Math.cos(pitch), camDist * Math.sin(-pitch)),
    new Cesium.Cartesian3());
  viewer.camera.setView({
    destination: camPos,
    orientation: { heading: 0, pitch: pitch, roll: 0 },
  });
}