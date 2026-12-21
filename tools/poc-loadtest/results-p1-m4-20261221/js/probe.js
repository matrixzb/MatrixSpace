(() => {
  const st = window.__POC_STATE__;
  const ts = st && st.tileset;
  if (!ts) return "PROBE-ERR: window.__POC_STATE__.tileset 不存在";
  const r = ts.root, c0 = r.children && r.children[0];
  const threshold = (ts.maximumScreenSpaceError !== undefined) ? ts.maximumScreenSpaceError : 16;
  const canvas = document.querySelector("#cesium canvas");
  const v = st.viewer3d;
  const cam = v && v.camera ? v.camera : null;
  const pitchDeg = cam ? +(cam.pitch * 180 / Math.PI).toFixed(1) : null;
  const camReady = !!(cam && pitchDeg !== null && Math.abs(pitchDeg + 35) < 3);
  const d1sse = c0 && c0._screenSpaceError !== undefined ? +c0._screenSpaceError.toFixed(2) : null;
  return JSON.stringify({
    camReady, camPitchDeg: pitchDeg,
    rootSSE: r._screenSpaceError !== undefined ? +r._screenSpaceError.toFixed(2) : null,
    rootGE: r.geometricError,
    depth1SSE: d1sse, depth1GE: c0 ? c0.geometricError : null,
    threshold,
    tilesetSkipLOD: ts.skipLevelOfDetail,
    p1Opts: st.p1Opts || null,
    href: location.href,
    canvasH: canvas ? canvas.clientHeight : null,
    dpr: window.devicePixelRatio
  }, null, 1);
})()
