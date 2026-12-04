import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { GTAOPass } from "three/addons/postprocessing/GTAOPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";
import { RectAreaLightUniformsLib } from "three/addons/lights/RectAreaLightUniformsLib.js";
import { mergeVertices } from "three/addons/utils/BufferGeometryUtils.js";
import { Sky } from "three/addons/objects/Sky.js";

// site of the building (Kifisia) for the position of the sun
const SITE_LAT = 38.101, SITE_LON = 23.812;
// true north: the model's +y axis (from the street front to the back of the plot) points to bearing 30° (NNE), from the plot of the
// cadastre (ΚΑΕΚ 050693510008) and the topographic plan; the front faces SSW (210°)
export const SITE_ROT = 30.1;
// sun direction for a local time (Athens, EET/EEST) of a day of the year: NOAA solar position; returns elevation/azimuth (rad, azimuth
// clockwise from north)
export function sunPosition(day, hour) {
  const dst = day > 87 && day < 301 ? 3 : 2;                          // summer time from the end of March to the end of October
  const g = 2 * Math.PI / 365 * (day - 1 + (hour - dst - 12) / 24);
  const eqt = 229.18 * (0.000075 + 0.001868 * Math.cos(g) - 0.032077 * Math.sin(g) - 0.014615 * Math.cos(2 * g) - 0.040849 * Math.sin(2 * g));
  const dec = 0.006918 - 0.399912 * Math.cos(g) + 0.070257 * Math.sin(g) - 0.006758 * Math.cos(2 * g) + 0.000907 * Math.sin(2 * g) - 0.002697 * Math.cos(3 * g) + 0.00148 * Math.sin(3 * g);
  const tst = (hour - dst) * 60 + eqt + 4 * SITE_LON, ha = (tst / 4 - 180) * Math.PI / 180, lat = SITE_LAT * Math.PI / 180;
  const cz = Math.sin(lat) * Math.sin(dec) + Math.cos(lat) * Math.cos(dec) * Math.cos(ha), zen = Math.acos(Math.min(1, Math.max(-1, cz)));
  let az = Math.acos(Math.min(1, Math.max(-1, (Math.sin(lat) * Math.cos(zen) - Math.sin(dec)) / (Math.cos(lat) * Math.sin(zen)))));
  az = ha > 0 ? (az + Math.PI) % (2 * Math.PI) : (3 * Math.PI - az) % (2 * Math.PI);
  return { el: Math.PI / 2 - zen, az };
}
// surface of each kind of element when it carries no texture of its own: fine render on the masonry and the frame, exposed concrete,
// powder-coated aluminium and steel
const PLASTER_KINDS = ["wall", "beam", "column", "slab", "roof", "stair", "pergola"];
const isPlasterColor = (c) => { const k = new THREE.Color(c || "#ffffff"); return k.r + k.g + k.b > 2.3; };
const isConcreteGrey = (c) => { const k = new THREE.Color(c || "#000000"), m = (k.r + k.g + k.b) / 3; return m > 0.45 && m < 0.75 && Math.abs(k.r - k.b) < 0.06; };

export const KIND_COLORS = { footing: "#8d8d8d", slab: "#b9b9b9", column: "#9a9a9a", beam: "#a8a8a8", wall: "#e6dccb", window: "#7fb5d6", door: "#8a5a3c", roof: "#c8c0b4", stair: "#d4a24c",
  railing: "#9fd0e6", pergola: "#8b5e3c", fence: "#3b3b3b", vegetation: "#4f8f3a", furniture: "#a47c55", site: "#c9d6b0", other: "#c0c0c0" };
// lower value = drawn in front where faces coincide (polygon offset)
const DEPTH_PRI = { window: 0, door: 0, railing: 0.5, furniture: 0.5, pergola: 0.8, fence: 0.8, roof: 1, wall: 1.4, stair: 1.6, beam: 2.4, column: 2.6, slab: 2.8, footing: 3.2, site: 3.6, vegetation: 0.5, other: 2 };
const GLASS_OPACITY = 0.3;
export const isGlass = (e) => !!e && (e.kind === "window" || (e.kind === "railing" && /glass|γυάλ/i.test(e.name || "")));
// surroundings (ground, planting, fences, the Rhino site): always drawn as in the materials view, whatever the mode
export const isLandscape = (e) => !e || ["site", "vegetation", "fence", "excavation", "other"].includes(e.kind) || /^land_/.test(e.layer || "");
// the load-bearing frame: reinforced concrete footings, columns, beams, slabs, roofs, stairs and RC walls; no masonry, no lintels
const SKEL_KINDS = ["footing", "column", "beam", "slab", "roof", "stair", "wall"];
export const isStructural = (e) => !!e && !isLandscape(e) && SKEL_KINDS.includes(e.kind) && (e.material === "concrete" || /^RC wall/.test(e.name || ""))
  && !/^(Lintel|Frame band)/.test(e.name || "");
export const SKEL_COLORS = { footing: "#8f8c86", column: "#a3a19b", beam: "#b0aea8", wall: "#a9a6a0", slab: "#c2c0ba", roof: "#c2c0ba", stair: "#bab7b0" };
const STOREY_PAL = ["#6250d6", "#2a78d6", "#1baf7a", "#eda100", "#eb6834", "#e87ba4", "#008300", "#e34948"];
const RAMP = ["#2e9e44", "#f2c200", "#e8742a", "#c8281e", "#5b0e0e"].map((c) => new THREE.Color(c));

export function rampColor(v, vmax = 0.6) {
  const t = Math.min(Math.max(v / vmax, 0), 1) * (RAMP.length - 1);
  const i = Math.min(Math.floor(t), RAMP.length - 2);
  return RAMP[i].clone().lerp(RAMP[i + 1], t - i);
}

export class Viewer {
  constructor() {
    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(40, 1, 0.1, 2000);
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
    this.renderer.localClippingEnabled = true;
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    // photographic look: filmic tone mapping, soft image-based light from a studio environment (reflections in the glass)
    // filmic tone mapping (contrast of a photograph); image-based light from the real sky
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping; this.renderer.toneMappingExposure = 0.42;
    this.pmrem = new THREE.PMREMGenerator(this.renderer);
    this.roomEnv = this.pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environment = this.roomEnv; this.scene.environmentIntensity = 0.25;
    let q = null; try { q = localStorage.getItem("bim7d.quality"); } catch (e) { /* storage blocked */ }
    this.quality = q || (/Mobi|Android/i.test(navigator.userAgent) ? "low" : "high");
    this.sunTime = { day: 288, hour: 12.5 };                           // mid October, midday: low warm sun on the front (SSW) and the side (ESE)
    // calm navigation: soft inertia, slower rotation, zoom towards the cursor, no camera below the ground
    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    Object.assign(this.controls, { enableDamping: true, dampingFactor: 0.09, rotateSpeed: 0.55, zoomSpeed: 0.7, panSpeed: 0.7, zoomToCursor: true, screenSpacePanning: true,
      minPolarAngle: 0.02, maxPolarAngle: Math.PI - 0.02 });          // also from below (user)
    this.controls.addEventListener("start", () => (this._fly = null));
    this._moved = 0;                                                                // last camera move: AO pauses while the view moves
    this.controls.addEventListener("change", () => (this._moved = performance.now()));            // the user takes over from a camera transition
    this.clip = new THREE.Plane(new THREE.Vector3(0, -1, 0), 1e4);
    this.U = { uG: { value: new THREE.Vector2() }, uAmp: { value: new THREE.Vector2() }, uProfY: { value: new Float32Array(16) }, uProfV: { value: new Float32Array(16) }, uProfN: { value: 0 } };   // earthquake shaking (damage animation)
    this.beforeRender = null; this.afterRender = null; this.anim = null; this._fly = null;
    this.meshes = []; this.byId = new Map(); this.elMap = {}; this.storeys = []; this.mode = "type"; this.data = null; this.sel = null;
    this.hemi = new THREE.HemisphereLight(0xfff4e6, 0x8a8577, 0.24); this.scene.add(this.hemi);
    const d = new THREE.DirectionalLight(0xfff0dc, 2.3); d.position.set(60, 90, 40); d.castShadow = true;
    d.shadow.mapSize.set(4096, 4096); d.shadow.bias = -0.0004; d.shadow.normalBias = 0.04; d.shadow.radius = 3;
    this.sun = d; this.scene.add(d); this.scene.add(d.target);
    const d2 = new THREE.DirectionalLight(0xdfe8ff, 0.2); d2.position.set(-50, 30, -60); this.scene.add(d2); this.fill = d2;
    // sky dome (gradient) that follows the camera, with stars for the night view
    this.skyU = { top: { value: new THREE.Color(0x6f9fd8) }, hor: { value: new THREE.Color(0xd3e0ee) }, bot: { value: new THREE.Color(0xd9dccf) } };
    this.sky = new THREE.Mesh(new THREE.SphereGeometry(1, 32, 16), new THREE.ShaderMaterial({ uniforms: this.skyU, side: THREE.BackSide, depthWrite: false, fog: false,
      vertexShader: "varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
      fragmentShader: "uniform vec3 top; uniform vec3 hor; uniform vec3 bot; varying vec3 vP; void main(){ float h = normalize(vP).y; vec3 c = h > 0.0 ? mix(hor, top, pow(h, 0.6)) : mix(hor, bot, pow(-h, 0.5)); gl_FragColor = vec4(c, 1.0); }" }));
    this.sky.renderOrder = -10; this.sky.frustumCulled = false; this.scene.add(this.sky);
    // physical daylight sky (scattering model): the visible sky by day and, through a PMREM, the light and reflections of the scene
    this.physSky = new Sky(); this.physSky.frustumCulled = false; this.physSky.renderOrder = -11;
    Object.assign(this.physSky.material.uniforms, {});
    const su = this.physSky.material.uniforms; su.turbidity.value = 2.4; su.rayleigh.value = 2.2; su.mieCoefficient.value = 0.004; su.mieDirectionalG.value = 0.82;
    this.physSky.material.depthWrite = false; this.scene.add(this.physSky);
    this._envSky = new Sky(); Object.assign(this._envSky.material.uniforms.turbidity, { value: 2.4 });
    this._envSky.material.uniforms.rayleigh.value = 2.2; this._envSky.material.uniforms.mieCoefficient.value = 0.004; this._envSky.material.uniforms.mieDirectionalG.value = 0.82;
    this._envSky.scale.setScalar(1000); this._envScene = new THREE.Scene(); this._envScene.add(this._envSky);
    this._skyEnv = null; this.sky.visible = false;
    const sp = new Float32Array(1800 * 3);
    for (let i = 0; i < 1800; i++) { const u = Math.random() * 2 * Math.PI, v = Math.acos(1 - Math.random() * 0.95); sp.set([Math.sin(v) * Math.cos(u) * 0.98, Math.cos(v) * 0.98, Math.sin(v) * Math.sin(u) * 0.98], i * 3); }
    const sg = new THREE.BufferGeometry(); sg.setAttribute("position", new THREE.BufferAttribute(sp, 3));
    this.stars = new THREE.Points(sg, new THREE.PointsMaterial({ color: 0xffffff, size: 1.6, sizeAttenuation: false, transparent: true, opacity: 0.8, depthWrite: false, toneMapped: false }));
    this.stars.visible = false; this.stars.frustumCulled = false; this.sky.add(this.stars);
    // post-processing: ambient occlusion (contact shadows in the corners), bloom of the lamps at night, tone mapping
    this.composer = new EffectComposer(this.renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 }));
    this.composer.addPass(new RenderPass(this.scene, this.camera));
    this.gtao = new GTAOPass(this.scene, this.camera, 4, 4);
    this.gtao.blendIntensity = 0.9;
    this.gtao.normalMaterial.flatShading = true; this.gtao.normalMaterial.side = THREE.DoubleSide;   // the model carries no vertex normals
    const ov = this.gtao.overrideVisibility.bind(this.gtao);          // the sky dome is no surface: keep it out of the AO depth/normals
    this.gtao.overrideVisibility = () => { ov(); this.sky.visible = false; this.physSky.visible = false; };
    this.gtao.updateGtaoMaterial({ radius: 0.8, distanceExponent: 1.5, thickness: 1.0, scale: 1.0, samples: 12 });
    this.gtao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 5, rings: 2, samples: 12 });
    this.composer.addPass(this.gtao);
    this.bloom = new UnrealBloomPass(new THREE.Vector2(4, 4), 0.75, 0.45, 0.92); this.bloom.enabled = false; this.composer.addPass(this.bloom);
    this.composer.addPass(new OutputPass());
    this.ao = true; this.night = false; this.nightLights = null;
    // no line grid (a dense grid shimmers when the camera moves): an invisible ground that only receives the shadows
    this.grid = new THREE.Mesh(new THREE.CircleGeometry(1, 72), new THREE.ShadowMaterial({ opacity: 0.16 }));
    this.grid.rotation.x = -Math.PI / 2; this.grid.receiveShadow = true; this.scene.add(this.grid);
    this.root = null; this.onPick = null; this.bounds = null;
    this._down = null;
    const el = this.renderer.domElement;
    el.addEventListener("pointerdown", (e) => (this._down = [e.clientX, e.clientY]));
    el.addEventListener("pointerup", (e) => { if (this._down && Math.hypot(e.clientX - this._down[0], e.clientY - this._down[1]) < 4) this._pick(e); this._down = null; });
    el.addEventListener("dblclick", () => { if (this.sel) this.focus(this.sel); });
    let last = performance.now();
    const loop = (now) => {
      requestAnimationFrame(loop);
      const dt = Math.min((now - last) / 1000, 0.1); last = now;
      if (!this.host || !this.host.isConnected) return;
      if (this.beforeRender) this.beforeRender(now);
      this._stepFly(dt);
      this.controls.update();
      this._fitDepth();
      this.sky.position.copy(this.camera.position); this.sky.scale.setScalar(this.camera.far * 0.85);
      this.physSky.position.copy(this.camera.position); this.physSky.scale.setScalar(this.camera.far * 0.8);
      if (this.paused) return;                                                     // the photoreal capture owns the canvas
      // AO needs the unclipped, still geometry, and it is the heaviest pass: off with a section cut, during an animation,
      // and while the camera moves (orbit, zoom, transitions), so the navigation stays fluid also on modest graphics cards
      const still = !this._fly && performance.now() - this._moved > 220;
      this.gtao.enabled = this.ao && this.quality === "high" && still && this.clip.constant > 1e3 && !this.beforeRender;
      this.composer.render(dt);
      if (this.afterRender) this.afterRender();
    };
    requestAnimationFrame(loop);
    new ResizeObserver(() => this.resize()).observe(document.body);
    this.setSun(this.sunTime.day, this.sunTime.hour);
    this.setQuality(this.quality);
  }
  // the sun of Kifisia at a day/time: direction of the light and its shadows, the physical sky and the light it gives the scene
  setSun(day, hour) {
    this.sunTime = { day, hour };
    const { el, az } = sunPosition(day, hour);
    // world east/north → model axes (rotated by SITE_ROT), model (x, y) → view (x, -z)
    const E = Math.sin(az) * Math.cos(el), N = Math.cos(az) * Math.cos(el), r = SITE_ROT * Math.PI / 180;
    const mx = E * Math.cos(r) - N * Math.sin(r), my = E * Math.sin(r) + N * Math.cos(r);
    const dir = new THREE.Vector3(mx, Math.sin(el), -my);
    this.sunDir = dir;
    const elc = Math.max(el, 0.02);
    for (const sk of [this.physSky, this._envSky]) sk.material.uniforms.sunPosition.value.copy(dir.clone().setY(Math.sin(elc)).normalize());
    // warmer and weaker light low on the horizon
    const t = Math.min(1, Math.max(0, el / 0.6));
    if (!this.night) {
      this.sun.color.setRGB(1.0, 0.82 + 0.16 * t, 0.66 + 0.28 * t);
      this.sun.intensity = 0.8 + 3.2 * t;
      this.renderer.toneMappingExposure = 0.5 + 0.12 * (1 - t);
    }
    this._placeSun();
    if (this._skyEnv) this._skyEnv.dispose();
    this._skyEnv = this.pmrem.fromScene(this._envScene, 0.0).texture;
    if (!this.night) { this.scene.environment = this._skyEnv; this.scene.environmentIntensity = 0.1; }
  }
  _placeSun() {
    const c = (this.bounds ? this.bounds.getCenter(new THREE.Vector3()) : new THREE.Vector3()), r = this.radius || 60;
    const d = (this.sunDir || new THREE.Vector3(0.5, 0.8, 0.3)).clone(); if (d.y < 0.05) d.y = 0.05;
    this.sun.position.copy(c).add(d.normalize().multiplyScalar(r * 1.8)); this.sun.target.position.copy(c);
    const sc = this.sun.shadow.camera, half = r * 0.75; Object.assign(sc, { left: -half, right: half, top: half, bottom: -half, near: 0.5, far: r * 4 }); sc.updateProjectionMatrix();
  }
  // "high": full resolution, ambient occlusion, 4K sun shadows, relief (normal maps) on the materials; "low": for weak graphics
  setQuality(q) {
    this.quality = q === "low" ? "low" : "high";
    try { localStorage.setItem("bim7d.quality", this.quality); } catch (e) { /* storage blocked */ }
    const hi = this.quality === "high";
    this.renderer.setPixelRatio(hi ? Math.min(window.devicePixelRatio, 2) : 1);
    const ms = hi ? 4096 : 2048;
    if (this.sun.shadow.mapSize.x !== ms) { this.sun.shadow.mapSize.set(ms, ms); if (this.sun.shadow.map) { this.sun.shadow.map.dispose(); this.sun.shadow.map = null; } }
    for (const m of this.meshes) { const mat = m.material; const nm = hi ? m.userData.nmap || null : null; if (mat.normalMap !== nm) { mat.normalMap = nm; mat.needsUpdate = true; } }
    this.resize();
  }
  // near/far follow the distance to the target: more depth precision, so touching faces do not flicker
  _fitDepth() {
    const dist = this.camera.position.distanceTo(this.controls.target), r = this.radius || 50;
    const near = Math.max(0.01, dist / 200), far = dist + r * 6;
    if (Math.abs(near - this.camera.near) / this.camera.near > 0.05 || Math.abs(far - this.camera.far) / this.camera.far > 0.05) {
      this.camera.near = near; this.camera.far = far; this.camera.updateProjectionMatrix();
    }
  }
  // smooth camera transitions (ease in-out) to a position/target
  flyTo(pos, target, ms = 900) {
    this._fly = { p0: this.camera.position.clone(), t0: this.controls.target.clone(), p1: pos.clone(), t1: target.clone(), u: 0, dur: ms / 1000 };
  }
  _stepFly(dt) {
    const f = this._fly; if (!f) return;
    f.u = Math.min(1, f.u + dt / f.dur);
    const e = f.u < 0.5 ? 4 * f.u ** 3 : 1 - (-2 * f.u + 2) ** 3 / 2;
    this.camera.position.lerpVectors(f.p0, f.p1, e); this.controls.target.lerpVectors(f.t0, f.t1, e);
    if (f.u >= 1) this._fly = null;
  }
  // preset views around the building: home (3/4 view), front, side, top
  view(name) {
    const b = this.buildingBox || this.bounds; if (!b) return;
    const c = b.getCenter(new THREE.Vector3()), s = b.getSize(new THREE.Vector3()), r = Math.max(s.x, s.y, s.z);
    const t = c.clone();
    const P = { home: [0.95, 0.65, 1.15], front: [0, 0.18, 1.9], side: [1.9, 0.18, 0], back: [0, 0.25, -1.9], top: [0.001, 2.3, 0.001] }[name] || [0.95, 0.65, 1.15];
    this.flyTo(new THREE.Vector3(c.x + r * P[0], c.y + r * P[1], c.z + r * P[2]), t);
  }
  focus(id) {
    const ms = this.byId.get(id); if (!ms || !ms.length) return;
    const b = new THREE.Box3(); ms.forEach((m) => b.expandByObject(m));
    const c = b.getCenter(new THREE.Vector3()), r = Math.max(b.getSize(new THREE.Vector3()).length(), 2);
    const dir = this.camera.position.clone().sub(this.controls.target).normalize();
    this.flyTo(c.clone().add(dir.multiplyScalar(r * 1.6)), c, 800);
  }
  // the drawing buffer follows the size of its box (it was sized once, often before the page layout, and then stretched: blurred)
  attach(host) {
    this.host = host; host.replaceChildren(this.renderer.domElement); this.resize();
    if (this._ro) this._ro.disconnect();
    this._ro = new ResizeObserver(() => this.resize()); this._ro.observe(host);
  }
  resize() { if (!this.host) return; const w = this.host.clientWidth || 600, h = this.host.clientHeight || 400; this.renderer.setSize(w, h, false); this.composer.setPixelRatio(this.renderer.getPixelRatio()); this.composer.setSize(w, h); this.camera.aspect = w / h; this.camera.updateProjectionMatrix(); }

  async load(url, elMap, storeys) {
    this.elMap = elMap; this.storeys = storeys;
    if (this.nightLights) { this.scene.remove(this.nightLights); this.nightLights = null; }
    if (this.root) { this.scene.remove(this.root); this.root.traverse((o) => { if (o.geometry) o.geometry.dispose(); }); }
    const gltf = await new GLTFLoader().loadAsync(url);
    if (this.skelRoot) { this.scene.remove(this.skelRoot); this.skelRoot.traverse((o) => { if (o.geometry) o.geometry.dispose(); }); this.skelRoot = null; this.skelMeshes = []; }
    this.root = gltf.scene; this.scene.add(this.root);
    this.meshes = []; this.byId = new Map();
    let n0 = 0;
    this.root.traverse((o) => {
      if (!o.isMesh) return;
      let n = o, id = null;
      while (n && !id) { if (elMap[n.name]) id = n.name; n = n.parent; }
      o.userData.eid = id;
      const kind = id ? elMap[id].kind : "other";
      // depth priority: where two elements share a face, the finish (glass, doors, walls) always wins over the structure behind it,
      // and within the same kind a fixed per-element order decides; so coplanar faces never flicker or "bleed" into each other
      const pri = (DEPTH_PRI[kind] ?? 2) + ((n0++ % 4) * 0.15);
      const e0 = id ? elMap[id] : null, glass = isGlass(e0), col0 = (e0 && e0.color) || KIND_COLORS[kind];
      const metal = !glass && (kind === "fence" || kind === "railing" || (kind === "window" && !glass) || /alu|steel/i.test((e0 && e0.material) || "") && kind !== "door");
      const common = { color: KIND_COLORS[kind] || "#c0c0c0", flatShading: kind !== "vegetation" && kind !== "site", side: THREE.DoubleSide, clippingPlanes: [this.clip],
        transparent: glass, opacity: glass ? GLASS_OPACITY : 1, depthWrite: !glass, polygonOffset: true, polygonOffsetFactor: pri, polygonOffsetUnits: pri * 2 };
      // glass: clear, reflective (Fresnel of a physical material); metals: satin; render, wood and stone: matt
      o.material = glass
        ? new THREE.MeshPhysicalMaterial({ ...common, roughness: 0.03, metalness: 0.0, ior: 1.52, specularIntensity: 1.0, envMapIntensity: 1.3, clearcoat: 0.0 })
        : new THREE.MeshStandardMaterial({ ...common, roughness: metal ? 0.38 : (kind === "door" ? 0.55 : (kind === "site" ? 0.95 : 0.88)), metalness: metal ? 0.55 : 0.0, envMapIntensity: 1.0 });
      o.renderOrder = glass ? 2 : 0;
      o.castShadow = !glass && kind !== "site"; o.receiveShadow = true;
      this._shakeable(o.material, kind);
      if (id && elMap[id].tex) this._texture(o, elMap[id]);
      else if (e0 && !glass && PLASTER_KINDS.includes(kind) && isPlasterColor(col0)) this._texture(o, { tex: "plaster", tex_m: 1.6, auto: true });
      else if (e0 && !glass && ["wall", "footing", "column", "beam", "slab", "stair"].includes(kind) && isConcreteGrey(col0)) this._texture(o, { tex: "concrete", tex_m: 2.0, auto: true });
      if (kind === "site") {                                      // ground plates: exact face normals (no screen-space flat shading, whose
        let g = o.geometry.index ? o.geometry.toNonIndexed() : o.geometry;   // derivatives break on long thin triangles and draw lines)
        if (g.attributes.normal) g.deleteAttribute("normal");
        g.computeVertexNormals(); o.geometry = g;
      }
      if (kind === "vegetation") {                                // rounded crowns and bushes: smooth normals
        let g = o.geometry; if (g.attributes.normal) g.deleteAttribute("normal");
        g = mergeVertices(g, 1e-4); g.computeVertexNormals(); o.geometry = g;
      }
      this.meshes.push(o);
      if (id) { if (!this.byId.has(id)) this.byId.set(id, []); this.byId.get(id).push(o); }
    });
    const box = new THREE.Box3().setFromObject(this.root);
    this.bounds = box;
    const bb = new THREE.Box3();                                  // the building itself (without the plot and the planting) frames the views
    for (const m of this.meshes) { const k = (elMap[m.userData.eid] || {}).kind; if (!["site", "vegetation", "fence", "excavation", "other"].includes(k)) bb.expandByObject(m); }
    this.buildingBox = bb.isEmpty() ? box : bb;
    const c = box.getCenter(new THREE.Vector3()), s = box.getSize(new THREE.Vector3());
    const r = Math.max(s.x, s.y, s.z); this.radius = r;
    const bc = this.buildingBox.getCenter(new THREE.Vector3()), br = Math.max(...this.buildingBox.getSize(new THREE.Vector3()).toArray());
    this.camera.position.set(bc.x + br * 0.95, bc.y + br * 0.65, bc.z + br * 1.15);
    this.controls.target.copy(bc); this.controls.minDistance = 0.05; this.controls.maxDistance = r * 3.5; this._fitDepth();
    this.grid.position.set(c.x, box.min.y - 0.03, c.z); this.grid.scale.setScalar(r * 8);
    // sun shadow fitted to the model
    this._placeSun();
    this.setClip(null); this.setMode("real"); this.setQuality(this.quality);
    if (this.night) this.setNight(true);
    return { min: box.min.y, max: box.max.y };
  }

  // the frame model of the "Σκελετός" view (Rhino frame + foundation, stairs and attic of the model): a second scene, loaded once
  async loadSkeleton(url, info) {
    const gltf = await new GLTFLoader().loadAsync(url);
    if (this.skelRoot) { this.scene.remove(this.skelRoot); this.skelRoot.traverse((o) => { if (o.geometry) o.geometry.dispose(); }); }
    this.skelRoot = gltf.scene; this.skelRoot.visible = false; this.scene.add(this.skelRoot);
    this.skelEl = Object.fromEntries(info.map((e) => [e.id, e])); this.skelMeshes = [];
    this.skelRoot.traverse((o) => {
      if (!o.isMesh) return;
      let n = o, id = null;
      while (n && !id) { if (this.skelEl[n.name]) id = n.name; n = n.parent; }
      o.userData.eid = id;
      const k = id ? this.skelEl[id].kind : "beam";
      o.material = new THREE.MeshStandardMaterial({ color: SKEL_COLORS[k] || "#b0aea8", roughness: 0.9, metalness: 0.0, flatShading: true, side: THREE.DoubleSide,
        clippingPlanes: [this.clip], polygonOffset: true, polygonOffsetFactor: DEPTH_PRI[k] ?? 2, polygonOffsetUnits: (DEPTH_PRI[k] ?? 2) * 2 });
      o.castShadow = true; o.receiveShadow = true;
      this.skelMeshes.push(o);
    });
  }
  get skeletonOn() { return this.mode === "skeleton" && !!this.skelRoot; }
  _activeMeshes() { return this.skeletonOn ? this.skelMeshes : this.meshes; }

  // real materials of the Rhino model (wood, tiles, plaster): world-space box mapping, so a texture keeps its real size (tex_m metres
  // per repeat) on every face whatever the element's shape
  _texture(o, e) {
    const g0 = o.geometry, g = g0.index ? g0.toNonIndexed() : g0, P = g.attributes.position, s = e.tex_m || 1.0;
    o.updateMatrixWorld(true);
    const uv = new Float32Array(P.count * 2), a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
    for (let i = 0; i < P.count; i += 3) {
      a.fromBufferAttribute(P, i).applyMatrix4(o.matrixWorld); b.fromBufferAttribute(P, i + 1).applyMatrix4(o.matrixWorld); c.fromBufferAttribute(P, i + 2).applyMatrix4(o.matrixWorld);
      n.subVectors(c, b).cross(new THREE.Vector3().subVectors(a, b)); const ax = Math.abs(n.x), ay = Math.abs(n.y), az = Math.abs(n.z);
      [a, b, c].forEach((v, k) => {
        const j = (i + k) * 2;
        if (ay >= ax && ay >= az) { uv[j] = v.x / s; uv[j + 1] = v.z / s; }          // floors and tops
        else if (ax >= az) { uv[j] = v.z / s; uv[j + 1] = v.y / s; }                 // faces along x
        else { uv[j] = v.x / s; uv[j + 1] = v.y / s; }                                // faces along z
      });
    }
    g.setAttribute("uv", new THREE.BufferAttribute(uv, 2)); o.geometry = g; if (g !== g0) g0.dispose();
    Viewer.TEX = Viewer.TEX || {};
    let t = Viewer.TEX[e.tex];
    const ld = (f, srgb) => { const x = new THREE.TextureLoader().load(`/static/textures/${f}.jpg`); x.wrapS = x.wrapT = THREE.RepeatWrapping; if (srgb) x.colorSpace = THREE.SRGBColorSpace; x.anisotropy = 8; return x; };
    if (!t) { t = ld(e.tex, true); Viewer.TEX[e.tex] = t; }
    let nt = Viewer.TEX[e.tex + "_n"];
    if (!nt) { nt = ld(e.tex + "_n", false); Viewer.TEX[e.tex + "_n"] = nt; }
    o.userData.tex = t; o.userData.nmap = nt; o.userData.autoTex = !!e.auto;
    const k = { plaster: 0.35, concrete: 0.6, stucco: 0.5 }[e.tex] ?? 0.8;
    o.material.normalScale = new THREE.Vector2(k, k);
  }

  // vertex-shader shear: the building sways with the ground motion; site and excavation outline stay still
  _shakeable(mat, kind) {
    const shake = { value: kind === "site" || kind === "excavation" || kind === "vegetation" || kind === "fence" ? 0 : 1 }, U = this.U;
    mat.onBeforeCompile = (sh) => {
      Object.assign(sh.uniforms, { uG: U.uG, uAmp: U.uAmp, uProfY: U.uProfY, uProfV: U.uProfV, uProfN: U.uProfN, uShake: shake });
      sh.vertexShader = sh.vertexShader.replace("#include <common>", "#include <common>\nuniform vec2 uG; uniform vec2 uAmp; uniform float uProfY[16]; uniform float uProfV[16]; uniform int uProfN; uniform float uShake;")
        .replace("#include <begin_vertex>", `#include <begin_vertex>
        if (uShake > 0.5 && uProfN > 1) {
          float wy = (modelMatrix * vec4(transformed, 1.0)).y, f = 0.0;
          for (int i = 0; i < 15; i++) { if (i < uProfN - 1 && wy >= uProfY[i]) f = mix(uProfV[i], uProfV[i + 1], clamp((wy - uProfY[i]) / max(uProfY[i + 1] - uProfY[i], 0.001), 0.0, 1.0)); }
          vec2 dd = uG + uAmp * f; transformed += vec3(dd.x, 0.0, dd.y);
        }`);
    };
    mat.customProgramCacheKey = () => "shake1";
  }

  // night view: moonlight, dark sky with stars, the lamps of the model lit (downlights in the soffits, garden bollards), uplights on
  // the trees and warm light in the rooms behind the glass; bloom makes the lamps glow
  setNight(on) {
    this.night = !!on;
    this.hemi.intensity = on ? 0.05 : 0.24; this.hemi.color.set(on ? 0x3a4b70 : 0xfff4e6);
    if (on) { this.sun.intensity = 0.22; this.sun.color.set(0x9db2ff); }
    this.fill.intensity = on ? 0.03 : 0.2;
    this.scene.environment = on ? this.roomEnv : (this._skyEnv || this.roomEnv); this.scene.environmentIntensity = on ? 0.03 : 0.1;
    this.physSky.visible = !on; this.sky.visible = on;               // gradient dome with the stars only at night
    this.skyU.top.value.set(on ? 0x02060f : 0x6f9fd8); this.skyU.hor.value.set(on ? 0x14203a : 0xd3e0ee); this.skyU.bot.value.set(on ? 0x07090d : 0xd9dccf);
    this.stars.visible = this.night; this.bloom.enabled = this.night;
    if (on) this.renderer.toneMappingExposure = 1.0;
    if (!on) this.setSun(this.sunTime.day, this.sunTime.hour);
    if (on && !this.nightLights) this._buildNightLights();
    if (this.nightLights) this.nightLights.visible = this.night;
    this._nightMats();
    if (this.sel) this._hi(this.sel, true);
  }
  _nightMats() {
    for (const m of this.meshes) {
      const e = this.elMap[m.userData.eid] || {}, mat = m.material; if (!mat.emissive) continue;
      if (e.light) { mat.emissive.set(this.night ? 0xffd9a8 : 0x000000); mat.emissiveIntensity = this.night ? 8 : 1; }
      else if (/^Floor finish interior/.test(e.name || "")) { mat.emissive.set(this.night ? 0xffb066 : 0x000000); mat.emissiveIntensity = this.night ? 0.05 : 1; }
      else if (this.night && isGlass(e) && e.kind === "window") mat.color.set(0x2a3138);
    }
  }
  _buildNightLights() {
    const g = new THREE.Group(), warm = 0xffd29a, box = new THREE.Box3(), c = new THREE.Vector3();
    const center = (ms) => { box.makeEmpty(); ms.forEach((m) => box.expandByObject(m)); return box.getCenter(new THREE.Vector3()); };
    RectAreaLightUniformsLib.init();
    const groups = { down: [], bollard: [], strip: [] }, trunks = [], floors = [];
    for (const [id, ms] of this.byId) {
      const e = this.elMap[id] || {};
      if (e.light === "strip") { box.makeEmpty(); ms.forEach((m) => box.expandByObject(m)); groups.strip.push(box.clone()); }
      else if (e.light && groups[e.light]) groups[e.light].push(center(ms));
      else if (/^Tree trunk/.test(e.name || "")) { box.makeEmpty(); ms.forEach((m) => box.expandByObject(m)); trunks.push(new THREE.Vector3(box.getCenter(c).x, box.min.y, c.z)); }
      else if (/^Floor finish interior/.test(e.name || "") && e.storey !== "basement") { box.makeEmpty(); ms.forEach((m) => box.expandByObject(m)); floors.push(box.clone()); }
    }
    const pick = (a, n) => a.length <= n ? a : a.filter((_, i) => i % Math.ceil(a.length / n) === 0);
    // LED strips: one rectangular area light per straight run, facing down (the longest runs, for the frame rate)
    groups.strip.sort((a, b) => b.getSize(c).length() - a.getSize(c).length());
    for (const b of groups.strip.slice(0, 18)) {
      const s = b.getSize(new THREE.Vector3()), p = b.getCenter(new THREE.Vector3());
      const l = new THREE.RectAreaLight(0xffe2b8, 14, Math.max(s.x, 0.12), Math.max(s.z, 0.12));
      l.position.set(p.x, b.min.y - 0.01, p.z); l.lookAt(p.x, b.min.y - 1, p.z); g.add(l);
    }
    for (const p of pick(groups.down, 26)) {
      const l = new THREE.SpotLight(warm, 7, 6, 0.75, 0.7, 2); l.position.copy(p).add(new THREE.Vector3(0, -0.06, 0));
      l.target.position.copy(p).add(new THREE.Vector3(0, -3, 0)); g.add(l, l.target);
    }
    for (const p of pick(groups.bollard, 10)) { const l = new THREE.PointLight(warm, 1.6, 4, 2); l.position.copy(p).add(new THREE.Vector3(0, 0.05, 0)); g.add(l); }
    const bc = (this.buildingBox || this.bounds).getCenter(new THREE.Vector3());
    trunks.sort((a, b) => a.distanceTo(bc) - b.distanceTo(bc));
    for (const p of trunks.slice(0, 4)) {
      const l = new THREE.SpotLight(0xfff0d0, 30, 14, 0.55, 0.6, 2); l.position.copy(p).add(new THREE.Vector3(0, 0.25, 0));
      l.target.position.copy(p).add(new THREE.Vector3(0, 8, 0)); g.add(l, l.target);
    }
    for (const b of floors) {
      const s = b.getSize(new THREE.Vector3()), y = b.min.y + 2.35;
      for (const fx of [0.27, 0.73]) { const l = new THREE.PointLight(0xffc98a, 14, 10, 2); l.position.set(b.min.x + s.x * fx, y, b.min.z + s.z * 0.5); g.add(l); }
    }
    this.nightLights = g; this.scene.add(g);
  }
  setClip(y) { this.clip.constant = y === null ? 1e4 : y; }
  setStorey(id) { this.storeyId = id || null; this._vis(); }
  setSkeletonSlabs(on) { this.skelNoSlabs = !on; this._vis(); }        // frame view with or without the slabs
  _vis() {
    const id = this.storeyId, skel = this.mode === "skeleton";
    if (this.root) this.root.visible = !this.skeletonOn;
    if (this.skelRoot) {
      this.skelRoot.visible = this.skeletonOn;
      for (const m of this.skelMeshes) { const e = this.skelEl[m.userData.eid]; m.visible = (!id || (e && e.storey === id)) && !(this.skelNoSlabs && e && e.kind === "slab"); }
    }
    for (const m of this.meshes) { const e = this.elMap[m.userData.eid]; m.visible = (!id || (e && e.storey === id)) && (!skel || isStructural(e)); }
  }
  _base(m) { const id = m.userData.eid, e = this.elMap[id] || { kind: "other" }; return e; }
  // every mode starts from the materials view (colours and textures of the real model); the modes only recolour the building
  // elements they are about, so the 3D looks the same in all of them
  setMode(mode, data) {
    this.mode = mode; this.data = data || null;
    const idx = Object.fromEntries(this.storeys.map((s, i) => [s.id, i]));
    for (const m of this.meshes) {
      const e = this._base(m), mat = m.material, land = isLandscape(this.elMap[m.userData.eid]);
      const glass = isGlass(e);
      mat.opacity = glass ? GLASS_OPACITY : 1; mat.transparent = glass; mat.depthWrite = !glass; mat.emissive?.set(0x000000);
      let col = e.color || KIND_COLORS[e.kind] || "#c0c0c0", tex = m.userData.tex || null;
      if (!land) {
        let over = null;
        if (mode === "type") over = KIND_COLORS[e.kind] || "#c0c0c0";
        else if (mode === "storey") over = e.storey != null ? STOREY_PAL[idx[e.storey] % STOREY_PAL.length] : null;
        else if (mode === "skeleton") over = SKEL_COLORS[e.kind] || "#b0aea8";
        else if (mode === "4d" && data) {
          const st = data[m.userData.eid] || "done";
          if (st === "todo") { over = "#9aa5b4"; mat.transparent = true; mat.opacity = 0.07; mat.depthWrite = false; }
          else if (st === "active") over = "#eb6834";
        } else if (mode === "damage" && data) {
          const v = data[m.userData.eid];
          over = v === undefined || v === 0 ? "#3e9f4b" : rampColor(v);
        }
        if (over) { col = over; tex = null; }
      }
      if (mat.map !== tex) { mat.map = tex; mat.needsUpdate = true; }
      if (tex && !m.userData.autoTex) col = e.tint || "#ffffff";              // own texture: its colours; render/concrete: tinted
      mat.color.set(col);
    }
    this._vis();
    this._nightMats();
    if (this.sel) this._hi(this.sel, true);
  }
  _hi(id, on) {
    const ms = this.skeletonOn ? this.skelMeshes.filter((m) => m.userData.eid === id) : this.byId.get(id) || [];
    for (const m of ms) m.material.emissive?.set(on ? 0x2a78d6 : 0x000000);
  }
  select(id) { if (this.sel) this._hi(this.sel, false); this.sel = id; if (id) this._hi(id, true); }
  _pick(ev) {
    const r = this.renderer.domElement.getBoundingClientRect();
    const ndc = new THREE.Vector2(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
    const rc = new THREE.Raycaster(); rc.setFromCamera(ndc, this.camera);
    const hits = rc.intersectObjects(this._activeMeshes().filter((m) => m.visible && m.material.opacity > 0.2), false).filter((h) => { const c = this.clip; return c.distanceToPoint(h.point) >= 0; });
    const id = hits.length ? hits[0].object.userData.eid : null;
    this.select(id); if (this.onPick) this.onPick(id);
  }
}
