// Photoreal capture: the current view rendered by path tracing (three-gpu-pathtracer) – full bounce light, soft sun shadows, real
// reflections and glass – accumulated over a number of samples, then offered as a PNG. Loaded only when the button is pressed.
import * as THREE from "three";
import { WebGLPathTracer, ProceduralEquirectTexture } from "three-gpu-pathtracer";

// sky for the path tracer: blue zenith, bright horizon, warm ground bounce (the sun itself is the directional light of the viewer)
function skyTexture() {
  const tex = new ProceduralEquirectTexture(512, 256);
  const top = new THREE.Color(0x4f86c6), hor = new THREE.Color(0xdce8f2), bot = new THREE.Color(0x8c8676), d = new THREE.Vector3();
  tex.generationCallback = (polar, uv, coord, color) => {
    d.setFromSpherical(polar);
    const h = d.y;
    if (h > 0) color.lerpColors(hor, top, Math.pow(h, 0.55)); else color.lerpColors(hor, bot, Math.min(1, Math.pow(-h, 0.4)));
    color.multiplyScalar(1.15);
  };
  tex.update();
  return tex;
}

export async function photorealCapture(viewer, { samples = 300, onProgress } = {}) {
  const r = viewer.renderer, scene = viewer.scene, cam = viewer.camera;
  const hidden = [];
  const hide = (o) => { if (o && o.visible) { o.visible = false; hidden.push(o); } };
  // what the path tracer cannot or should not see: the sky domes, the shadow-catcher ground, transparent "not built yet" elements
  hide(viewer.sky); hide(viewer.physSky); hide(viewer.grid);
  for (const m of viewer._activeMeshes()) if (m.visible && m.material.transparent && m.material.opacity < 0.2) hide(m);
  const envBefore = scene.environment, bgBefore = scene.background, intBefore = scene.environmentIntensity;
  const env = skyTexture();
  scene.environment = env; scene.background = env; scene.environmentIntensity = 1.0;
  // the materials of the view with section cuts/clipping removed (the path tracer has no clipping planes)
  const clipSaved = [];
  for (const m of viewer._activeMeshes()) { clipSaved.push([m.material, m.material.clippingPlanes]); m.material.clippingPlanes = null; }
  // flat face normals where the model carries none (the path tracer shades with the geometry normals)
  for (const m of viewer._activeMeshes()) {
    if (m.geometry.attributes.normal) continue;
    const g = m.geometry.index ? m.geometry.toNonIndexed() : m.geometry;
    g.computeVertexNormals(); if (g !== m.geometry) { m.geometry.dispose(); m.geometry = g; }
  }
  viewer.paused = true;
  const pt = new WebGLPathTracer(r);
  pt.tiles.set(2, 2);
  pt.minSamples = 1;
  pt.renderScale = Math.min(1, 1.5 / r.getPixelRatio());
  pt.filterGlossyFactor = 0.5;
  pt.multipleImportanceSampling = true;
  pt.bounces = 6;
  let canceled = false;
  const restore = () => {
    for (const [mat, cp] of clipSaved) mat.clippingPlanes = cp;
    scene.environment = envBefore; scene.background = bgBefore; scene.environmentIntensity = intBefore;
    hidden.forEach((o) => (o.visible = true));
    env.dispose(); try { pt.dispose(); } catch (e) { /* partly built */ }
    viewer.paused = false;
  };
  try {
    pt.setScene(scene, cam);
    await new Promise((res) => requestAnimationFrame(res));
    const t0 = performance.now();
    let url = null;
    await new Promise((resolve) => {
      const step = () => {
        if (canceled) { resolve(); return; }
        pt.renderSample();
        const s = Math.floor(pt.samples);
        if (onProgress && onProgress(s, samples, (performance.now() - t0) / 1000) === false) canceled = true;
        if (s >= samples) { url = r.domElement.toDataURL("image/png"); resolve(); return; }
        requestAnimationFrame(step);
      };
      step();
    });
    return url;
  } finally {
    restore();
  }
}
