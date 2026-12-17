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

/** 创建 3D Cesium 实例并装载 GeoJSON，返回 Promise<{viewer, dataSource}>。 */
export async function create3D(containerId, Cesium, geojsonUrl) {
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

  // 深色深空背景，突出要素
  viewer.scene.globe.baseColor = Cesium.Color.fromCssColorString("#0b1220");
  viewer.scene.skyAtmosphere.show = false;
  viewer.scene.fog.enabled = false;

  // 同源 GeoJSON 装载
  const dataSource = await Cesium.GeoJsonDataSource.load(geojsonUrl, {
    clampToGround: false,
    stroke: Cesium.Color.CYAN,
    fill: Cesium.Color.DODGERBLUE.withAlpha(0.5),
    // GeoJsonDataSource 的点要素默认渲染为 pin 形 billboard（非 point graphics），
    // 用 markerColor 统一为与 2D 一致的琥珀色。
    markerColor: Cesium.Color.fromCssColorString("#f59e0b"),
  });
  // 统一实体样式（按 layer 区分颜色）
  dataSource.entities.values.forEach((entity) => {
    const layer = entity.properties && entity.properties.layer
      && entity.properties.layer.getValue
      ? entity.properties.layer.getValue() : null;
    if (entity.polygon) {
      entity.polygon.material = Cesium.Color.fromCssColorString(
        layer === "building" ? "#3b82f6" : "#22d3ee").withAlpha(0.55);
      entity.polygon.outline = true;
      entity.polygon.outlineColor = Cesium.Color.CYAN;
    }
    if (entity.point) {
      entity.point.color = Cesium.Color.fromCssColorString("#f59e0b");
      entity.point.pixelSize = 8;
    }
  });
  viewer.dataSources.add(dataSource);

  // 视角初始对准数据范围
  const rect = dataSource.viewportRectangle;
  if (rect) viewer.camera.setView({ destination: rect });

  return { viewer, dataSource };
}