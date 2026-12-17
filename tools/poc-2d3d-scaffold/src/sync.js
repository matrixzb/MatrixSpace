// sync.js — 二三维联动核心：视口联动（ViewportSync）+ 实体选择联动（SelectionLink）
//
// 对应 docs/36 PoC 子任务：
//   T2.1.2-3 同源 2D/3D 切换（一键切换 + 相机迁移）
//   T2.1.2-4 联动验证（视口联动 extent/zoom 同步 + 实体选择联动 3D↔2D 属性定位）
//
// 设计要点：
// - 视口实时联动带**重入守卫 + 节流**，避免 2D↔3D 相互触发形成回环；
// - 高度↔缩放换算为**近似口径**（Web Mercator + Cesium 默认 60° FOV），仅用于联动观感，
//   精确对位以同源数据 + 生产级相机标定为准（PoC 实测记录，不虚构指标）。

const EARTH_CIRC = 40075016.686;      // 赤道周长（米）
const MPP_BASE = 156543.03392;        // zoom=0 时赤道每像素米数（Web Mercator）
const CESIUM_FOV_TAN = Math.tan((60 * Math.PI) / 180 / 2); // Cesium 默认 60° FOV 半角正切

/** 由地图范围（bounds）估算 Cesium 相机高度（米）。近似口径。 */
export function heightForZoom(zoom, lat, containerWidthPx) {
  const mpp = (MPP_BASE * Math.cos((lat * Math.PI) / 180)) / Math.pow(2, zoom);
  const groundWidth = mpp * containerWidthPx;      // 视野地面宽（米）
  return groundWidth / (2 * CESIUM_FOV_TAN);       // height ≈ W / (2·tan(fov/2))
}

/** 由 Cesium 相机高度（米）反推 MapLibre 缩放。近似口径。 */
export function zoomForHeight(height, lat, containerWidthPx) {
  const groundWidth = height * 2 * CESIUM_FOV_TAN;
  const mpp = groundWidth / containerWidthPx;
  const z = Math.log2((MPP_BASE * Math.cos((lat * Math.PI) / 180)) / mpp);
  return Math.max(0, Math.min(24, z));
}

// ---------------------------------------------------------------------------
// 视口联动
// ---------------------------------------------------------------------------
export class ViewportSync {
  constructor(map2d, viewer3d, Cesium, config) {
    this.map = map2d;
    this.viewer = viewer3d;
    this.Cesium = Cesium;
    this.config = config;
    this.throttleMs = config.syncThrottleMs || 120;
    this._live = false;
    this._locked = false;   // 重入守卫
    this._last = 0;
    this._onMapMove = null;
    this._onCamChanged = null;
  }

  /** 一键 2D→3D：把当前 2D 视野迁到 3D 相机（框架式对准数据范围）。 */
  to3D() {
    const b = this.map.getBounds();
    if (!b) return;
    const rect = this.Cesium.Rectangle.fromDegrees(
      b.getWest(), b.getSouth(), b.getEast(), b.getNorth());
    this.viewer.camera.flyTo({
      destination: rect,
      duration: 0.8,
    });
  }

  /** 一键 3D→2D：把当前 3D 相机迁到 2D 地图中心/缩放。 */
  to2D() {
    const carto = this.viewer.camera.positionCartographic;
    const lon = this.Cesium.Math.toDegrees(carto.longitude);
    const lat = this.Cesium.Math.toDegrees(carto.latitude);
    const w = this.map.getContainer().clientWidth || 800;
    const zoom = zoomForHeight(carto.height, lat, w);
    this.map.easeTo({ center: [lon, lat], zoom, duration: 600 });
  }

  /** 启用视口实时联动（带守卫 + 节流）。 */
  enableLive() {
    if (this._live) return;
    this._live = true;
    const Cesium = this.Cesium;

    this._onMapMove = () => {
      if (this._locked) return;
      const now = Date.now();
      if (now - this._last < this.throttleMs) return;
      this._last = now;
      this._locked = true;
      try {
        const b = this.map.getBounds();
        if (b) {
          const rect = Cesium.Rectangle.fromDegrees(
            b.getWest(), b.getSouth(), b.getEast(), b.getNorth());
          this.viewer.camera.setView({ destination: rect });
        }
      } finally {
        setTimeout(() => { this._locked = false; }, 0);
      }
    };

    this._onCamChanged = () => {
      if (this._locked) return;
      const now = Date.now();
      if (now - this._last < this.throttleMs) return;
      this._last = now;
      this._locked = true;
      try {
        const carto = this.viewer.camera.positionCartographic;
        const lon = Cesium.Math.toDegrees(carto.longitude);
        const lat = Cesium.Math.toDegrees(carto.latitude);
        const w = this.map.getContainer().clientWidth || 800;
        this.map.jumpTo({ center: [lon, lat], zoom: zoomForHeight(carto.height, lat, w) });
      } finally {
        setTimeout(() => { this._locked = false; }, 0);
      }
    };

    this.map.on("move", this._onMapMove);
    this.viewer.camera.changed.addEventListener(this._onCamChanged);
  }

  /** 停用视口实时联动。 */
  disableLive() {
    if (!this._live) return;
    this._live = false;
    if (this._onMapMove) this.map.off("move", this._onMapMove);
    if (this._onCamChanged) this.viewer.camera.changed.removeEventListener(this._onCamChanged);
    this._onMapMove = null;
    this._onCamChanged = null;
  }

  get isLive() { return this._live; }
}

// ---------------------------------------------------------------------------
// 实体选择联动
// ---------------------------------------------------------------------------
function centroidOf(geometry) {
  const c = geometry.coordinates;
  const t = geometry.type;
  if (t === "Point") return { lon: c[0], lat: c[1] };
  if (t === "LineString") {
    const m = Math.floor(c.length / 2);
    return { lon: c[m][0], lat: c[m][1] };
  }
  if (t === "Polygon") {
    let sx = 0, sy = 0;
    const ring = c[0];
    for (let i = 0; i < ring.length - 1; i++) { sx += ring[i][0]; sy += ring[i][1]; }
    const n = ring.length - 1;
    return { lon: sx / n, lat: sy / n };
  }
  return { lon: c[0][0], lat: c[0][1] };
}

export class SelectionLink {
  /**
   * @param map2d MapLibre 实例
   * @param viewer3d Cesium Viewer
   * @param Cesium 全局 Cesium
   * @param geojson 共享 GeoJSON（用于建 id→质心/属性 索引）
   * @param dataSource Cesium GeoJsonDataSource（用于 id→entity 索引）
   * @param onSelect 回调 (properties|null)=>void，供侧栏属性面板
   */
  constructor(map2d, viewer3d, Cesium, geojson, dataSource, onSelect) {
    this.map = map2d;
    this.viewer = viewer3d;
    this.Cesium = Cesium;
    this.onSelect = onSelect || (() => {});

    // id → {lon, lat, layer, properties}
    this.index = new Map();
    for (const ft of geojson.features) {
      const p = ft.properties || {};
      if (!p.id) continue;
      const { lon, lat } = centroidOf(ft.geometry);
      this.index.set(p.id, { lon, lat, layer: p.layer, properties: p });
    }

    // id → Cesium entity
    this.entityIndex = new Map();
    if (dataSource) {
      dataSource.entities.values.forEach((entity) => {
        const props = entity.properties;
        const fid = props && props.id && props.id.getValue ? props.id.getValue() : null;
        if (fid) this.entityIndex.set(fid, entity);
      });
    }

    // 2D 高亮：专用 GeoJSON 源 + 圆环图层
    this._initHighlight2D();
    // 3D 高亮实体
    this._highlight3DEntity = null;

    this._bind2DClick();
    this._bind3DClick();
  }

  _initHighlight2D() {
    this.map.addSource("sel", { type: "geojson", data: emptyFC() });
    this.map.addLayer({
      id: "sel-ring", type: "circle", source: "sel",
      paint: { "circle-radius": 12, "circle-color": "#ef4444",
               "circle-opacity": 0.35, "circle-stroke-color": "#ef4444",
               "circle-stroke-width": 2 },
    });
  }

  _bind2DClick() {
    this.map.on("click", (e) => {
      const feats = this.map.queryRenderedFeatures(e.point, {
        layers: ["pipeline", "building", "poi"],
      });
      if (feats.length) this.selectIn3D(feats[0].properties.id);
    });
    // 悬停指针
    this.map.on("mouseenter", "pipeline", () => (this.map.getCanvas().style.cursor = "pointer"));
    this.map.on("mouseleave", "pipeline", () => (this.map.getCanvas().style.cursor = ""));
    this.map.on("mouseenter", "building", () => (this.map.getCanvas().style.cursor = "pointer"));
    this.map.on("mouseleave", "building", () => (this.map.getCanvas().style.cursor = ""));
    this.map.on("mouseenter", "poi", () => (this.map.getCanvas().style.cursor = "pointer"));
    this.map.on("mouseleave", "poi", () => (this.map.getCanvas().style.cursor = ""));
  }

  _bind3DClick() {
    const Cesium = this.Cesium;
    const handler = new Cesium.ScreenSpaceEventHandler(this.viewer.scene.canvas);
    handler.setInputAction((movement) => {
      const picked = this.viewer.scene.pick(movement.position);
      if (Cesium.defined(picked) && picked.id) {
        const props = picked.id.properties;
        const fid = props && props.id && props.id.getValue ? props.id.getValue() : null;
        if (fid) this.selectIn2D(fid);
      }
    }, Cesium.ScreenSpaceEventType.LEFT_CLICK);
    this._handler3D = handler;
  }

  /** 在 3D 中高亮并飞行到指定要素。 */
  selectIn3D(id) {
    const rec = this.index.get(id);
    if (!rec) return;
    const Cesium = this.Cesium;
    // 高亮实体（复用）
    if (this._highlight3DEntity) this.viewer.entities.remove(this._highlight3DEntity);
    this._highlight3DEntity = this.viewer.entities.add({
      position: Cesium.Cartesian3.fromDegrees(rec.lon, rec.lat),
      point: { pixelSize: 14, color: Cesium.Color.RED,
               outlineColor: Cesium.Color.WHITE, outlineWidth: 2 },
      label: { text: id, font: "13px sans-serif",
               fillColor: Cesium.Color.WHITE,
               style: Cesium.LabelStyle.FILL_AND_OUTLINE,
               outlineWidth: 2, outlineColor: Cesium.Color.BLACK,
               verticalOrigin: Cesium.VerticalOrigin.BOTTOM,
               pixelOffset: new Cesium.Cartesian2(0, -14),
               disableDepthTestDistance: Number.POSITIVE_INFINITY },
    });
    this.viewer.camera.flyTo({
      destination: Cesium.Rectangle.fromDegrees(
        rec.lon - 0.004, rec.lat - 0.004, rec.lon + 0.004, rec.lat + 0.004),
      duration: 0.8,
    });
    this.onSelect(rec.properties);
  }

  /** 在 2D 中高亮并飞行到指定要素。 */
  selectIn2D(id) {
    const rec = this.index.get(id);
    if (!rec) return;
    this.map.getSource("sel").setData(pointFC(rec.lon, rec.lat));
    this.map.easeTo({ center: [rec.lon, rec.lat], zoom: Math.max(this.map.getZoom(), 16), duration: 600 });
    this.onSelect(rec.properties);
  }

  clear() {
    this.map.getSource("sel").setData(emptyFC());
    if (this._highlight3DEntity) {
      this.viewer.entities.remove(this._highlight3DEntity);
      this._highlight3DEntity = null;
    }
    this.onSelect(null);
  }
}

function emptyFC() {
  return { type: "FeatureCollection", features: [] };
}
function pointFC(lon, lat) {
  return { type: "FeatureCollection", features: [
    { type: "Feature", geometry: { type: "Point", coordinates: [lon, lat] }, properties: {} },
  ] };
}