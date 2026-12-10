/* ============================================================
   Railway hero — real-time 3D scene (Three.js).
   Primary asset: web/models/train.glb  (built in Blender,
   see assets/blender/build_train.py — licence-clean, procedural).
   Fallback: procedural primitive train if the GLB fails.
   World convention: track runs along X, consist nose points +X,
   world scrolls -X (train travels +X). Wheel axle = lateral (Z).
   ============================================================ */
import * as THREE from "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js";
import { GLTFLoader } from "https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/loaders/GLTFLoader.js";

const canvas = document.getElementById("train-canvas");
if (!canvas) { /* not on dashboard — nothing to do */ }
else {
  try { init(); }
  catch (e) {
    console.error("[train] init failed:", e);
    window.__TRAIN_ERROR = String(e && e.stack || e);
    canvas.style.display = "none"; // reveal the CSS gradient fallback
  }
}
window.__TRAIN_DEBUG = { started: !!canvas };

function init() {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const mobile = matchMedia("(max-width: 960px)").matches || innerWidth < 700;

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: !mobile, alpha: false });
  renderer.setPixelRatio(Math.min(devicePixelRatio, mobile ? 1.5 : 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = !mobile;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0xd9a066, 40, 160);

  /* --- sky: golden hour (t=0) -> evening (t=1), driven by journey scroll --- */
  const sky = document.createElement("canvas"); sky.width = 4; sky.height = 512;
  const g = sky.getContext("2d");
  const skyTex = new THREE.CanvasTexture(sky);
  skyTex.colorSpace = THREE.SRGBColorSpace;
  scene.background = skyTex;
  const SKY_TOP = [new THREE.Color(0x2e4f8f), new THREE.Color(0x0a1030)];
  const SKY_MID = [new THREE.Color(0x6a7ab8), new THREE.Color(0x3a2a55)];
  const SKY_LOW = [new THREE.Color(0xffb35c), new THREE.Color(0xd96a35)];
  const SKY_HOR = [new THREE.Color(0xffd9a0), new THREE.Color(0x8a4a3a)];
  const _c1 = new THREE.Color(), _c2 = new THREE.Color();
  let lastSkyT = -1;
  function paintSky(t) {
    const grad = g.createLinearGradient(0, 0, 0, 512);
    const mix = (a, b, k) => _c1.copy(a).lerp(b, k);
    grad.addColorStop(0.00, mix(SKY_TOP[0], SKY_TOP[1], t).getStyle());
    grad.addColorStop(0.42, mix(SKY_MID[0], SKY_MID[1], t).getStyle());
    grad.addColorStop(0.62, mix(SKY_MID[0], SKY_MID[1], t).getStyle());
    grad.addColorStop(0.74, mix(SKY_LOW[0], SKY_LOW[1], t).getStyle());
    grad.addColorStop(0.84, mix(SKY_HOR[0], SKY_HOR[1], t).getStyle());
    grad.addColorStop(0.92, mix(SKY_HOR[0], SKY_HOR[1], t).getStyle());
    grad.addColorStop(1.00, mix(SKY_TOP[0], SKY_TOP[1], t * 0.7).getStyle());
    g.fillStyle = grad; g.fillRect(0, 0, 4, 512);
    skyTex.needsUpdate = true;
  }
  paintSky(0);
  window.__TRAIN_TIME = { value: 0 };   // journey.js drives 0..1

  /* --- lighting: golden afternoon -> dusk --- */
  const hemi = new THREE.HemisphereLight(0xffd9a8, 0x4a5a3a, 0.85);
  scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xffd9a0, 1.55);
  sun.position.set(-30, 14, -60);
  sun.castShadow = !mobile;
  sun.shadow.mapSize.set(1024, 1024);
  sun.shadow.camera.left = -45; sun.shadow.camera.right = 45;
  sun.shadow.camera.top = 45; sun.shadow.camera.bottom = -45;
  sun.shadow.camera.far = 160; sun.shadow.bias = -0.0004;
  scene.add(sun);
  const rim = new THREE.DirectionalLight(0x7ab8ff, 0.55);
  rim.position.set(30, 10, -40);
  scene.add(rim);
  const amb = new THREE.AmbientLight(0x504a3a, 0.45);
  scene.add(amb);
  const SUN_C = [new THREE.Color(0xffd9a0), new THREE.Color(0xff7a3c)];
  const HEMI_C = [new THREE.Color(0xffd9a8), new THREE.Color(0x4a3a5a)];
  const FOG_C = [new THREE.Color(0xe8b878), new THREE.Color(0x3a2a44)];

  const camera = new THREE.PerspectiveCamera(55, 2, 0.1, 400);
  const camBase = mobile ? { x: -2, y: 4.6, z: 30 } : { x: -4, y: 4.8, z: 25 };
  camera.position.set(camBase.x, camBase.y, camBase.z);
  const lookTarget = new THREE.Vector3(-11, 0.9, 0); // centre of the consist

  /* cinematic shot presets — journey.js switches these per station */
  const SHOTS = {
    wide:      { pos: [-4, 4.8, 25],  look: [-11, 0.9, 0] },
    low:       { pos: [7, 1.7, 11],   look: [3, 1.1, 0] },
    front34:   { pos: [15, 3.4, 10],  look: [2, 1.3, 0] },
    side:      { pos: [-4, 2.7, 14],  look: [-11, 1.0, 0] },
    wheel:     { pos: [-16, 0.55, 2.1],  look: [-18.5, -0.25, 0.2] },
    elevated:  { pos: [-15, 11, 17],  look: [-12, 0, 0] },
    platform:  { pos: [-5, 1.9, 7.5],  look: [-10, 1.1, 4] },
    depart:    { pos: [11, 3.6, 13],  look: [-6, 1.2, 0] },
    window:    { pos: [-23.5, 2.1, 5.2], look: [-58, 1.9, -6] },
    arrive:    { pos: [-6, 2.2, -6.5], look: [-13, 1.0, 1.5] },
  };
  const camGoal = new THREE.Vector3(camBase.x, camBase.y, camBase.z);
  const lookGoal = lookTarget.clone();
  window.__TRAIN_CAM = {
    set(name) {
      const s = SHOTS[name];
      if (!s) return;
      camGoal.fromArray(s.pos); lookGoal.fromArray(s.look);
    },
    shots: Object.keys(SHOTS),
  };

  /* --- lights are created above (golden-hour rig) --- */

  /* --- materials --- */
  const M = {
    locoBody:  new THREE.MeshStandardMaterial({ color: 0x1d3a6e, metalness: .75, roughness: .32 }),
    locoDark:  new THREE.MeshStandardMaterial({ color: 0x142544, metalness: .7, roughness: .4 }),
    cream:     new THREE.MeshStandardMaterial({ color: 0xe8e0cc, metalness: .35, roughness: .5 }),
    coach:     new THREE.MeshStandardMaterial({ color: 0x274b8f, metalness: .6, roughness: .38 }),
    coach2:    new THREE.MeshStandardMaterial({ color: 0x31548f, metalness: .55, roughness: .42 }),
    roof:      new THREE.MeshStandardMaterial({ color: 0x9aa7bd, metalness: .8, roughness: .3 }),
    stripe:    new THREE.MeshStandardMaterial({ color: 0xffb347, metalness: .4, roughness: .45,
                    emissive: 0xff9d2e, emissiveIntensity: .25 }),
    win:       new THREE.MeshStandardMaterial({ color: 0xffd9a0, emissive: 0xffc873,
                    emissiveIntensity: 1.4, metalness: .1, roughness: .4 }),
    winDim:    new THREE.MeshStandardMaterial({ color: 0x33456e, emissive: 0x223a66,
                    emissiveIntensity: .5, metalness: .2, roughness: .5 }),
    wheel:     new THREE.MeshStandardMaterial({ color: 0x1a1d26, metalness: .9, roughness: .35 }),
    rail:      new THREE.MeshStandardMaterial({ color: 0xb8c4d8, metalness: .95, roughness: .25 }),
    sleeper:   new THREE.MeshStandardMaterial({ color: 0x241a12, roughness: .9 }),
    ground:    new THREE.MeshStandardMaterial({ color: 0x0b0e18, roughness: 1 }),
    ballast:   new THREE.MeshStandardMaterial({ color: 0x141824, roughness: 1 }),
    pole:      new THREE.MeshStandardMaterial({ color: 0x2a3350, metalness: .6, roughness: .5 }),
    lampGlow:  new THREE.MeshBasicMaterial({ color: 0xffcf8a }),
    platform:  new THREE.MeshStandardMaterial({ color: 0x8d97a8, roughness: .9 }),
    canopy:    new THREE.MeshStandardMaterial({ color: 0x274b8f, metalness: .5, roughness: .5 }),
    sign:      new THREE.MeshStandardMaterial({ color: 0xffb347, emissive: 0xff9d2e,
                    emissiveIntensity: .6, roughness: .5 }),
    leaf:      new THREE.MeshStandardMaterial({ color: 0x3f6b2e, roughness: 1 }),
    trunk:     new THREE.MeshStandardMaterial({ color: 0x4a3524, roughness: 1 }),
    mtn:       new THREE.MeshStandardMaterial({ color: 0x5a5a80, roughness: 1 }),
    rock:      new THREE.MeshStandardMaterial({ color: 0x8a8578, roughness: 1 }),
    bush:      new THREE.MeshStandardMaterial({ color: 0x4a7038, roughness: 1 }),
    signal:    new THREE.MeshStandardMaterial({ color: 0x3a4048, metalness: .5, roughness: .6 }),
  };

  /* ground texture — Poly Haven aerial_grass_rock (CC0, 1k jpg) */
  const tl = new THREE.TextureLoader();
  const grassMap = tl.load("models/tex/grass.jpg", t => { t.needsUpdate = true; });
  grassMap.wrapS = grassMap.wrapT = THREE.RepeatWrapping;
  grassMap.repeat.set(280, 70);
  grassMap.colorSpace = THREE.SRGBColorSpace;
  const grassRough = tl.load("models/tex/grass_rough.jpg");
  grassRough.wrapS = grassRough.wrapT = THREE.RepeatWrapping;
  grassRough.repeat.set(280, 70);
  M.ground.map = grassMap; M.ground.roughnessMap = grassRough;
  M.ground.color.set(0x7d8f5e);   // sunlit grass, warmed by golden-hour light

  /* terrain height function — shared by ground mesh AND prop placement
     so rocks/bushes/trees always sit on the surface. worldY = -1.62 + h */
  function terrainH(x, z) {
    const mask = Math.min(1, Math.max(0, (Math.abs(z) - 7) / 14));
    return mask * mask * (1 - mask * 0.3) *
      (Math.sin(x * 0.045) * 1.6 + Math.sin(z * 0.11 + 1.7) * 1.1 +
       Math.sin((x * 0.6 + z) * 0.02) * 2.2);
  }

  /* --- ground & track bed — track along X; gentle terrain away from corridor --- */
  const gGeo = new THREE.PlaneGeometry(1600, 400, 96, 24);
  gGeo.rotateX(-Math.PI / 2);
  {
    const pos = gGeo.attributes.position;
    for (let i = 0; i < pos.count; i++)
      // mesh is offset x=-200: sample the height field in world coords
      pos.setY(i, terrainH(pos.getX(i) - 200, pos.getZ(i)));
    gGeo.computeVertexNormals();
  }
  const ground = new THREE.Mesh(gGeo, M.ground);
  ground.position.set(-200, -1.62, 0);
  ground.receiveShadow = true;
  scene.add(ground);

  const bed = new THREE.Mesh(new THREE.BoxGeometry(400, 0.5, 2.6), M.ballast);
  bed.position.set(-120, -1.35, 0); scene.add(bed);

  // gauge matched to the IR models: wheel contact at z = ±0.30
  for (const z of [-0.30, 0.30]) {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(400, 0.14, 0.07), M.rail);
    rail.position.set(-120, -0.72, z); scene.add(rail);
  }
  const SLEEP_N = mobile ? 40 : 70;
  const sleeperGeo = new THREE.BoxGeometry(0.5, 0.12, 1.5);
  const sleepers = new THREE.InstancedMesh(sleeperGeo, M.sleeper, SLEEP_N);
  const dummy = new THREE.Object3D();
  const sleeperX = [];
  for (let i = 0; i < SLEEP_N; i++) {
    sleeperX.push(30 - i * 4 - (Math.random() * 2));
    dummy.position.set(sleeperX[i], -0.82, 0);
    dummy.updateMatrix(); sleepers.setMatrixAt(i, dummy.matrix);
  }
  scene.add(sleepers);

  /* --- helpers --- */
  const box = (w, h, d, mat, x, y, z, parent = scene) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
    m.position.set(x, y, z); parent.add(m); return m;
  };
  // cylinder with axle along local Z (lateral): geometry axis stays local Y
  const wheelMesh = (r, mat, x, y, z, parent, seg = 14) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(r, r, 0.12, seg), mat);
    m.rotation.x = -Math.PI / 2;      // local Y (cyl axis) -> world -Z? see note
    m.position.set(x, y, z); parent.add(m); return m;
  };

  /* ================= PROCEDURAL FALLBACK TRAIN (along X, nose +X) ====== */
  function buildProcedural() {
    const train = new THREE.Group();
    const wheels = [];
    const WHEEL_R = 0.42, AXLE_Y = -0.23;   // group origin at rail top: y offset handled by group pos
    function wheelset(parent, xs, z) {
      for (const x of xs) for (const zz of [-0.85, 0.85]) {
        const w = wheelMesh(WHEEL_R, M.wheel, x, AXLE_Y, zz + z * 0, parent);
        wheels.push(w);
      }
    }
    /* locomotive */
    const loco = new THREE.Group(); train.add(loco);
    box(7.4, 1.5, 2.5, M.locoBody, 0, 1.45, 0, loco);
    box(2.0, 1.9, 2.4, M.locoDark, -3.4, 1.65, 0, loco);
    box(1.9, 0.7, 2.2, M.cream, -3.4, 2.85, 0, loco);
    box(1.1, 0.9, 2.0, M.winDim, -4.42, 1.9, 0, loco);
    box(7.6, 0.28, 2.55, M.stripe, 0, 0.68, 0, loco);
    const ch = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.3, 1.4, 14), M.locoDark);
    ch.position.set(3.1, 2.45, 0); loco.add(ch);
    const dome = new THREE.Mesh(new THREE.SphereGeometry(0.34, 16, 12), M.cream);
    dome.position.set(0.6, 2.35, 0); loco.add(dome);
    box(1.4, 0.5, 2.3, M.locoDark, 3.85, 1.25, 0, loco);
    const catch_ = box(1.2, 0.7, 2.2, M.wheel, 4.5, 0.55, 0, loco);
    catch_.rotation.z = -0.5;
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.16, 12, 10), M.lampGlow);
    lamp.position.set(4.6, 1.65, 0); loco.add(lamp);
    wheelset(loco, [-2.6, 0.4, 2.6], 0);
    /* coaches */
    [-10.4, -17.4, -24.4].forEach((cx, i) => {
      const c = new THREE.Group(); train.add(c); c.position.x = cx;
      const bodyMat = i % 2 ? M.coach : M.coach2;
      box(6.4, 1.9, 2.4, bodyMat, 0, 1.85, 0, c);
      box(6.5, 0.28, 2.45, M.roof, 0, 2.62, 0, c);
      box(6.6, 0.22, 2.5, M.stripe, 0, 0.93, 0, c);
      const winMat = i === 1 ? M.winDim : M.win;
      for (let wx = -2.7; wx <= 2.7; wx += 0.9)
        box(0.62, 0.55, 0.06, winMat, wx, 1.85, 1.22, c);
      box(0.5, 1.3, 0.05, M.winDim, 3.15, 1.6, 0, c);
      wheelset(c, [-2.2, 2.2], 0);
    });
    const tail = new THREE.Mesh(new THREE.SphereGeometry(0.12, 10, 8),
      new THREE.MeshBasicMaterial({ color: 0xff3b4d }));
    tail.position.set(-27.7, 1.6, 0); train.add(tail);
    train.traverse(o => { if (o.isMesh) o.castShadow = true; });
    return { group: train, wheels, mode: "procedural" };
  }

  /* ================= ACTIVE TRAIN (GLB preferred) ======================= */
  const trainBox = new THREE.Group();   // positioned/scaled consist
  scene.add(trainBox);
  const state = { wheels: [], mode: "loading", group: null,
                  baseY: 0.65, anchors: {} };

  // Car spacing in model metres (front = +X, y=0 is the rail-top plane).
  // WAP-7 20.56 m, LHB 24 m, ICF 22.3 m; ~1.4 m coupler gaps.
  const CARS = [
    { url: "models/wap7.glb", x: 0 },
    { url: "models/lhb.glb",  x: -23.68 },
    { url: "models/lhb.glb",  x: -49.08, clone: true },
    { url: "models/icf.glb",  x: -73.63 },
  ];
  const REAR_X = -84.78; // tail of the ICF coach (model metres)

  function activate(root, wheels, mode, anchors) {
    if (state.group) trainBox.remove(state.group);
    state.group = root; state.wheels = wheels; state.mode = mode;
    state.anchors = anchors || {};
    // headlight: spot + glow at anchor (world space, static — bob is tiny)
    if (anchors && anchors.headlight) {
      const p = anchors.headlight.getWorldPosition(new THREE.Vector3());
      const head = new THREE.SpotLight(0xffd9a0, 60, 60, 0.5, 0.5, 1.6);
      head.position.copy(p);
      const tgt = new THREE.Object3D(); tgt.position.set(p.x + 30, p.y - 2, p.z);
      scene.add(head, tgt); head.target = tgt;
      const glowTex = (() => {
        const c = document.createElement("canvas"); c.width = c.height = 128;
        const x = c.getContext("2d");
        const r = x.createRadialGradient(64, 64, 2, 64, 64, 62);
        r.addColorStop(0, "rgba(255,220,160,1)"); r.addColorStop(.35, "rgba(255,180,90,.45)");
        r.addColorStop(1, "rgba(255,150,50,0)");
        x.fillStyle = r; x.fillRect(0, 0, 128, 128);
        return new THREE.CanvasTexture(c);
      })();
      const glow = new THREE.Sprite(new THREE.SpriteMaterial({
        map: glowTex, blending: THREE.AdditiveBlending, depthWrite: false,
        transparent: true, opacity: .9 }));
      glow.scale.setScalar(2.4); glow.position.copy(p); scene.add(glow);
      state.headFx = [head, tgt, glow];
    }
    if (anchors && anchors.taillight) {
      const p = anchors.taillight.getWorldPosition(new THREE.Vector3());
      const tl = new THREE.Mesh(new THREE.SphereGeometry(0.14, 10, 8),
        new THREE.MeshBasicMaterial({ color: 0xff3b4d }));
      tl.position.copy(p); scene.add(tl);
      state.tailFx = tl;
    }
    if (!mobile) root.traverse(o => { if (o.isMesh) o.castShadow = true; });
  }

  // procedural fallback — visible immediately, replaced if GLB arrives
  const proc = buildProcedural();
  proc.group.position.set(0, 0, 0);         // consist already centred ~x=-11, nose +X
  state.group = proc.group; state.wheels = proc.wheels; state.mode = "procedural";
  state.baseY = 0;                          // wheel bottoms already sit at rail top
  trainBox.add(proc.group);
  scene.updateMatrixWorld(true);

  // Rail-Island GLB consist (CC0 site models / MIT generator) — replaces
  // the procedural train when all cars load; kept as automatic fallback.
  const loader = new GLTFLoader();
  const cache = new Map();
  const load = url => {
    if (!cache.has(url)) cache.set(url, loader.loadAsync(url));
    return cache.get(url);
  };
  Promise.all(CARS.map(c => load(c.url))).then(gltfs => {
    const consist = new THREE.Group();
    CARS.forEach((c, i) => {
      let scene = gltfs[i].scene;
      if (c.clone) scene = scene.clone(true);
      scene.position.x = c.x;
      consist.add(scene);
    });
    // anchors: headlight at the WAP-7 nose, tail light on the ICF rear
    const hl = new THREE.Object3D(); hl.name = "Headlight";
    hl.position.set(10.4, 2.7, 0); gltfs[0].scene.add(hl);
    const tl = new THREE.Object3D(); tl.name = "TailLight";
    tl.position.set(REAR_X, 1.6, 0); consist.add(tl);
    // ---- split merged bogie wheel meshes into per-axle spin pivots ----
    // Each bogie "wheel" primitive holds 2 axles (wheels+axle, z=+-0.82).
    // Cluster its triangles by centroid-x sign -> one pivot per axle.
    const wheelPivots = [];
    let wheelCand = 0, wheelNoIdx = 0;
    consist.traverse(o => {
      if (!o.isMesh || !o.material || o.material.name !== "wheel") return;
      wheelCand++;
      const geo = o.geometry, pos = geo.attributes.position;
      const nrm = geo.attributes.normal;
      if (!pos) { wheelNoIdx++; return; }
      // these GLBs are non-indexed: every 3 verts form a triangle
      const groups = [[], []];
      const nTri = Math.floor(pos.count / 3);
      for (let t = 0; t < nTri; t++) {
        const a = t * 3, b = a + 1, c = a + 2;
        const cx = (pos.getX(a) + pos.getX(b) + pos.getX(c)) / 3;
        groups[cx < 0 ? 0 : 1].push(a, b, c);
      }
      o.visible = false; // replaced by spinning pivots
      for (const tris of groups) {
        if (!tris.length) continue;
        // centroid of this axle cluster (model-local coords)
        let sx = 0, cnt = 0;
        const seen = new Set();
        for (const i of tris) if (!seen.has(i)) { seen.add(i); sx += pos.getX(i); cnt++; }
        const axleX = sx / cnt;
        const vp = [], vn = [];
        for (const i of tris) {
          vp.push(pos.getX(i) - axleX, pos.getY(i), pos.getZ(i));
          vn.push(nrm ? nrm.getX(i) : 0, nrm ? nrm.getY(i) : 0, nrm ? nrm.getZ(i) : 1);
        }
        const g = new THREE.BufferGeometry();
        g.setAttribute("position", new THREE.Float32BufferAttribute(vp, 3));
        g.setAttribute("normal", new THREE.Float32BufferAttribute(vn, 3));
        const pivot = new THREE.Object3D();
        pivot.position.set(axleX, 0, 0);
        const wm = new THREE.Mesh(g, o.material);
        wm.castShadow = true;
        pivot.add(wm); o.parent.add(pivot);
        wheelPivots.push(pivot);
      }
    });
    state.wheelPivots = wheelPivots;

    // normalise consist length to ~31 world units; y=0 plane -> rail top
    consist.updateMatrixWorld(true);
    const bb1 = new THREE.Box3().setFromObject(consist);
    consist.scale.setScalar(31 / (bb1.max.x - bb1.min.x));
    consist.scale.z *= 1.08;   // presence: ~8% wider body, wheels stay on rail
    state.wheelRadius = 0.44 * consist.scale.x; // model wheel r=0.44 m -> world units
    trainBox.add(consist);
    scene.updateMatrixWorld(true);
    const bb2 = new THREE.Box3().setFromObject(consist);
    const c = bb2.getCenter(new THREE.Vector3());
    state.baseY = -0.65 - bb2.min.y;
    trainBox.position.set(-11 - c.x, state.baseY, -c.z);
    activate(consist, [], "glb-consist", { headlight: hl, taillight: tl });
    const matNames = new Set();
    consist.traverse(o => { if (o.isMesh && o.material) matNames.add(o.material.name); });
    window.__TRAIN_INFO = { mode: "glb-consist", cars: CARS.length,
                            wheelPivots: wheelPivots.length,
                            wheelCand, wheelNoIdx,
                            mats: [...matNames].slice(0, 40) };
  }).catch(err => {
    console.warn("[train] consist load failed, keeping procedural:", err);
    window.__TRAIN_INFO = { mode: "procedural" };
  });

  /* --- environment: light poles --- */
  const poles = [];
  for (let i = 0; i < (mobile ? 4 : 7); i++) {
    const p = new THREE.Group();
    box(0.18, 7.5, 0.18, M.pole, 0, 2.2, 0, p);
    box(1.6, 0.12, 0.12, M.pole, -0.7, 5.8, 0, p);
    const lampMesh = new THREE.Mesh(new THREE.SphereGeometry(0.22, 10, 8), M.lampGlow);
    lampMesh.position.set(-1.4, 5.7, 0); p.add(lampMesh);
    const pl = new THREE.PointLight(0xffb066, 8, 26, 2);
    pl.position.set(-1.4, 5.5, 0); p.add(pl);
    p.position.set(-30 - i * 22, -1.6, i % 2 ? -5 : 5);
    scene.add(p); poles.push(p);
  }

  /* --- environment: scattered parallax (mountains, trees, stations) --- */
  const parallax = [];   // {obj, f} — f=1 scrolls with world, <1 is distant

  // mountain ridges far behind the track
  for (let i = 0; i < 5; i++) {
    const m = new THREE.Mesh(
      new THREE.ConeGeometry(26 + (i % 3) * 14, 16 + (i * 7) % 12, 5), M.mtn);
    m.position.set(-60 - i * 150, -2, -58 - (i % 3) * 10);
    scene.add(m); parallax.push({ obj: m, f: 0.12 });
  }

  // instanced trees flanking the track
  const NT = mobile ? 22 : 46;
  const trunks = new THREE.InstancedMesh(
    new THREE.CylinderGeometry(0.14, 0.22, 1.7, 6), M.trunk, NT);
  const tops = new THREE.InstancedMesh(
    new THREE.ConeGeometry(1.25, 3.4, 7), M.leaf, NT);
  const trees = [];
  for (let i = 0; i < NT; i++) {
    const x = -170 + Math.random() * 380;
    const side = i % 2 ? 1 : -1;
    const z = side * (7 + Math.random() * 26);
    const s = 0.7 + Math.random() * 0.9;
    trees.push({ x, z, s });
    dummy.position.set(x, -0.75, z); dummy.scale.setScalar(s); dummy.updateMatrix();
    trunks.setMatrixAt(i, dummy.matrix);
    dummy.position.set(x, 0.9 * s, z); dummy.updateMatrix();
    tops.setMatrixAt(i, dummy.matrix);
  }
  dummy.scale.setScalar(1);
  scene.add(trunks, tops);

  // instanced rocks + bushes scattered across the fields (scroll per-instance)
  const NR = mobile ? 16 : 34, NB = mobile ? 20 : 44;
  const rocks = new THREE.InstancedMesh(
    new THREE.DodecahedronGeometry(0.7, 0), M.rock, NR);
  const bushes = new THREE.InstancedMesh(
    new THREE.IcosahedronGeometry(0.9, 0), M.bush, NB);
  const rockData = [], bushData = [];
  for (let i = 0; i < NR; i++) {
    rockData.push({ x: -180 + Math.random() * 400,
      z: (Math.random() < .5 ? -1 : 1) * (9 + Math.random() * 40),
      s: 0.4 + Math.random() * 1.4, ry: Math.random() * 6 });
  }
  for (let i = 0; i < NB; i++) {
    bushData.push({ x: -180 + Math.random() * 400,
      z: (Math.random() < .5 ? -1 : 1) * (8 + Math.random() * 34),
      s: 0.5 + Math.random() * 1.1, ry: Math.random() * 6 });
  }
  dummy.rotation.set(0, 0, 0); dummy.scale.setScalar(1);
  scene.add(rocks, bushes);

  // trackside signals (scrolling, like poles)
  const signals = [];
  for (let i = 0; i < (mobile ? 3 : 5); i++) {
    const s = new THREE.Group();
    box(0.12, 3.4, 0.12, M.signal, 0, 0.2, 0, s);
    box(0.5, 0.7, 0.3, M.signal, 0, 2.2, 0, s);
    const lampM = new THREE.Mesh(new THREE.SphereGeometry(0.09, 8, 6), M.lampGlow);
    lampM.position.set(0, 2.35, 0.17); s.add(lampM);
    s.position.set(-50 - i * 110, -1.6, i % 2 ? -3.2 : 3.2);
    scene.add(s); signals.push(s); parallax.push({ obj: s, f: 1, lim: -600, span: 640 });
  }

  /* canvas text plates for station signage (name boards, departure board) */
  function textPlate(w, h, draw) {
    const c = document.createElement("canvas"); c.width = w; c.height = h;
    draw(c.getContext("2d"), w, h);
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    tex.anisotropy = 4;
    return tex;
  }
  function nameTex(name) {
    return textPlate(1024, 160, (x, w, h) => {
      x.fillStyle = "#141a2e"; x.fillRect(0, 0, w, h);
      x.strokeStyle = "#ffb347"; x.lineWidth = 8; x.strokeRect(10, 10, w - 20, h - 20);
      x.fillStyle = "#ffb347"; x.font = "bold 84px Georgia, serif";
      x.textAlign = "center"; x.textBaseline = "middle";
      x.fillText(name, w / 2, h / 2 + 4);
    });
  }
  function boardTex(title, rows) {
    return textPlate(1024, 512, (x, w, h) => {
      x.fillStyle = "#0d1119"; x.fillRect(0, 0, w, h);
      x.strokeStyle = "#46d8ff"; x.lineWidth = 6; x.strokeRect(8, 8, w - 16, h - 16);
      x.fillStyle = "#46d8ff"; x.font = "bold 52px Georgia, serif";
      x.textAlign = "center"; x.fillText(title, w / 2, 74);
      x.font = "44px monospace"; x.textAlign = "left";
      rows.forEach((r, i) => {
        x.fillStyle = i === 0 ? "#ffb347" : "#cfd8ea";
        x.fillText(r, 48, 160 + i * 74);
      });
    });
  }
  const JOURNEY_STOPS = ["09:15 NEW DELHI", "09:40 CACHE NAGAR",
    "10:05 MEMORY NAGAR", "10:30 VM PUR", "11:00 FARE NAGAR",
    "11:30 DMA NAGAR", "12:00 PARALLEL NAGAR", "12:30 EXPERIMENT NAGAR",
    "13:00 TERMINUS"];
  const pfTex = textPlate(256, 128, (x, w, h) => {
    x.fillStyle = "#141a2e"; x.fillRect(0, 0, w, h);
    x.strokeStyle = "#ffb347"; x.lineWidth = 6; x.strokeRect(6, 6, w - 12, h - 12);
    x.fillStyle = "#ffb347"; x.font = "bold 72px Georgia, serif";
    x.textAlign = "center"; x.textBaseline = "middle";
    x.fillText("PF 1", w / 2, h / 2 + 4);
  });

  // two full stations that drift past (departure + a mid-journey halt)
  const stations = [];
  const stNames = ["NEW DELHI", "CACHE NAGAR"];
  for (let si = 0; si < 2; si++) {
    const sx = si ? -370 : -70;
    const st = new THREE.Group();
    // platform: solid slab from ground (-1.62) to boarding height 0.25
    box(30, 1.85, 3.4, M.platform, 0, -0.675, 2.8, st);
    box(30, 0.1, 0.32, M.rail, 0, 0.30, 1.24, st);          // platform edge
    // canopy on columns rising from platform surface
    for (const px of [-13, -4.5, 4.5, 13])
      box(0.18, 3.8, 0.18, M.pole, px, 2.15, 4.4, st);
    box(28, 0.22, 4.2, M.canopy, 0, 4.15, 3.4, st);
    // station building behind platform (base on ground y=-1.62)
    box(10, 3.4, 3.2, M.cream, -14, 0.08, 7.0, st);
    box(10.6, 0.3, 3.8, M.roof, -14, 1.93, 7.0, st);
    for (const wx of [-16.6, -14, -11.4])
      box(1.1, 1.0, 0.08, M.win, wx, 0.3, 5.38, st);
    box(1.4, 2.0, 0.1, M.winDim, -11.4, -0.6, 5.38, st);
    // name board on the platform, facing the track (-z)
    box(7.0, 1.0, 0.16, M.locoDark, 8, 2.3, 1.95, st);
    const nb = new THREE.Mesh(new THREE.PlaneGeometry(6.4, 0.86),
      new THREE.MeshBasicMaterial({ map: nameTex(stNames[si]) }));
    nb.position.set(8, 2.3, 1.84); nb.rotation.y = Math.PI; st.add(nb);
    // platform number plate near the edge, on a post
    box(0.08, 1.0, 0.08, M.pole, -2, 0.75, 1.35, st);
    const pf = new THREE.Mesh(new THREE.PlaneGeometry(1.1, 0.55),
      new THREE.MeshBasicMaterial({ map: pfTex }));
    pf.position.set(-2, 1.5, 1.35); pf.rotation.y = Math.PI; st.add(pf);
    // benches on the platform
    for (const bx of [-6, 2]) {
      box(2.2, 0.1, 0.5, M.trunk, bx, 0.72, 3.0, st);
      box(2.2, 0.5, 0.08, M.trunk, bx, 1.0, 2.78, st);
      box(0.12, 0.45, 0.5, M.trunk, bx - 0.9, 0.475, 3.0, st);
      box(0.12, 0.45, 0.5, M.trunk, bx + 0.9, 0.475, 3.0, st);
    }
    // lamp posts rising from the platform
    for (const lx of [-10, 6]) {
      box(0.14, 4.4, 0.14, M.pole, lx, 2.45, 3.8, st);
      const lampM = new THREE.Mesh(new THREE.SphereGeometry(0.26, 10, 8), M.lampGlow);
      lampM.position.set(lx, 4.6, 3.8); st.add(lampM);
    }
    // departure board facing the platform
    box(3.6, 1.7, 0.16, M.locoDark, 12, 3.3, 2.2, st);
    const db = new THREE.Mesh(new THREE.PlaneGeometry(3.3, 1.45),
      new THREE.MeshBasicMaterial({ map: boardTex("DEPARTURES", JOURNEY_STOPS.slice(0, 5)) }));
    db.position.set(12, 3.3, 2.11); db.rotation.y = Math.PI; st.add(db);
    st.position.set(sx, 0, 0);
    st.userData.name = stNames[si];
    scene.add(st); stations.push(st); parallax.push({ obj: st, f: 1 });
  }
  window.__TRAIN_STATIONS = stations;   // e2e/debug hook

  // catenary: continuous contact wire (uniform -> correctly static) + masts
  const wire = new THREE.Mesh(new THREE.BoxGeometry(600, 0.02, 0.02), M.pole);
  wire.position.set(-160, 1.62, 0); scene.add(wire);
  for (let i = 0; i < 8; i++) {
    const sz = i % 2 ? -4.5 : 4.5;
    const m = new THREE.Group();
    box(0.12, 2.5, 0.12, M.pole, 0, 0.4, 0, m);
    box(0.1, 0.1, 5.0, M.pole, 0, 1.5, -Math.sign(sz) * 2.2, m); // arm reaches track
    m.position.set(-40 - i * 80, -1.6, sz);
    scene.add(m); parallax.push({ obj: m, f: 1, lim: -520, span: 640 });
  }

  /* --- smoke particles --- */
  const smokeTex = (() => {
    const c = document.createElement("canvas"); c.width = c.height = 64;
    const x = c.getContext("2d");
    const r = x.createRadialGradient(32, 32, 4, 32, 32, 30);
    r.addColorStop(0, "rgba(200,200,215,.5)"); r.addColorStop(1, "rgba(200,200,215,0)");
    x.fillStyle = r; x.fillRect(0, 0, 64, 64);
    return new THREE.CanvasTexture(c);
  })();
  const SMOKE_N = mobile ? 24 : 42;
  const smokeGeo = new THREE.BufferGeometry();
  const sPos = new Float32Array(SMOKE_N * 3), sLife = new Float32Array(SMOKE_N);
  for (let i = 0; i < SMOKE_N; i++) { sPos[i*3+1] = -999; sLife[i] = Math.random(); }
  smokeGeo.setAttribute("position", new THREE.BufferAttribute(sPos, 3));
  const smoke = new THREE.Points(smokeGeo, new THREE.PointsMaterial({
    map: smokeTex, size: 1.6, transparent: true, opacity: .4,
    depthWrite: false, color: 0xaab4cc, sizeAttenuation: true }));
  scene.add(smoke);
  let smokeIdx = 0, smokeT = 0;
  const chimV = new THREE.Vector3(4.1, 2.5, 0);   // procedural chimney (local)
  const chimWorld = new THREE.Vector3();

  /* --- animation --- */
  let t = 0, raf;
  const clock = new THREE.Clock();
  const WHEEL_R = 0.42;
  let worldSpeed = 26;   // journey controller can override (station stops)
  window.__TRAIN_CTRL = {
    setSpeed(v) { worldSpeed = v; },
    get speed() { return worldSpeed; },
    get mode() { return state.mode; },
  };

  function frame() {
    const dt = Math.min(clock.getDelta(), 0.05); t += dt;
    const speed = worldSpeed; // world scroll speed u/s (+X travel => scroll -X)

    for (let i = 0; i < SLEEP_N; i++) {
      sleeperX[i] -= speed * dt;
      if (sleeperX[i] < -140) sleeperX[i] += SLEEP_N * 4;
      dummy.position.set(sleeperX[i], -0.82, 0);
      dummy.updateMatrix(); sleepers.setMatrixAt(i, dummy.matrix);
    }
    sleepers.instanceMatrix.needsUpdate = true;

    for (const p of poles) {
      p.position.x -= speed * dt;
      if (p.position.x < -190) p.position.x += (mobile ? 4 : 7) * 22;
    }

    // distant parallax (mountains crawl, stations/trees run with the world)
    for (const p of parallax) {
      p.obj.position.x -= speed * dt * p.f;
      const lim = p.lim ?? (p.f < 1 ? -720 : -430);
      const span = p.span ?? (p.f < 1 ? 760 : 600);
      if (p.obj.position.x < lim) p.obj.position.x += span;
    }
    for (let i = 0; i < NT; i++) {
      const tr = trees[i];
      tr.x -= speed * dt;
      if (tr.x < -190) tr.x += 380;
      const gy = -1.62 + terrainH(tr.x, tr.z);   // sit on displaced terrain
      dummy.position.set(tr.x, gy + 0.85 * tr.s, tr.z);
      dummy.scale.setScalar(tr.s); dummy.updateMatrix();
      trunks.setMatrixAt(i, dummy.matrix);
      dummy.position.set(tr.x, gy + 2.35 * tr.s, tr.z); dummy.updateMatrix();
      tops.setMatrixAt(i, dummy.matrix);
    }
    trunks.instanceMatrix.needsUpdate = tops.instanceMatrix.needsUpdate = true;

    // rocks & bushes scroll with the world, wrapping around
    for (let i = 0; i < NR; i++) {
      const d = rockData[i];
      d.x -= speed * dt;
      if (d.x < -190) d.x += 400;
      // sit on the displaced terrain (half-height embed so they never float)
      const gy = -1.62 + terrainH(d.x, d.z);
      dummy.position.set(d.x, gy + d.s * 0.18, d.z);
      dummy.scale.set(d.s, d.s * 0.6, d.s);
      dummy.rotation.set(0, d.ry, 0); dummy.updateMatrix();
      rocks.setMatrixAt(i, dummy.matrix);
    }
    for (let i = 0; i < NB; i++) {
      const d = bushData[i];
      d.x -= speed * dt;
      if (d.x < -190) d.x += 400;
      const gy = -1.62 + terrainH(d.x, d.z);
      dummy.position.set(d.x, gy + d.s * 0.28, d.z);
      dummy.scale.set(d.s, d.s * 0.55, d.s);
      dummy.rotation.set(0, d.ry, 0); dummy.updateMatrix();
      bushes.setMatrixAt(i, dummy.matrix);
    }
    rocks.instanceMatrix.needsUpdate = bushes.instanceMatrix.needsUpdate = true;
    dummy.rotation.set(0, 0, 0); dummy.scale.setScalar(1);

    // wheels roll forward (+X travel). rotateY = spin about cylinder axis.
    const wr = speed * dt / WHEEL_R;
    for (const w of state.wheels) w.rotateY(wr);
    // consist wheels: spin each axle pivot about its lateral (Z) axis
    if (state.wheelPivots) {
      const wr2 = speed * dt / (state.wheelRadius || 0.15);
      for (const p of state.wheelPivots) p.rotation.z -= wr2;
    }

    // gentle bob + sway on top of the rail-seated baseline
    trainBox.position.y = state.baseY + Math.sin(t * 2.1) * 0.02;
    trainBox.rotation.z = Math.sin(t * 1.4) * 0.004;

    // entrance: subtle scale-in over the first ~1.2 s
    const k = Math.min(1, t / 1.2);
    const e = 1 - Math.pow(1 - k, 3);
    trainBox.scale.setScalar(0.82 + 0.18 * e);

    const mx = (mouse.x || 0), my = (mouse.y || 0);
    // cinematic camera: ease toward the active shot, plus subtle parallax
    camera.position.x += ((camGoal.x + mx * 1.4) - camera.position.x) * 0.035;
    camera.position.y += ((camGoal.y + my * 0.9) - camera.position.y) * 0.035;
    camera.position.z += (camGoal.z - camera.position.z) * 0.035;
    lookTarget.lerp(lookGoal, 0.045);
    camera.lookAt(lookTarget);

    // smoke from chimney anchor
    smokeT += dt;
    const chimActive = state.anchors.chimney || state.group === proc.group;
    if (smokeT > 0.09 && chimActive) {
      smokeT = 0;
      if (state.anchors.chimney) {
        state.anchors.chimney.getWorldPosition(chimWorld);
      } else {
        chimWorld.copy(chimV).applyMatrix4(proc.group.matrixWorld);
      }
      const i3 = smokeIdx * 3;
      sPos[i3] = chimWorld.x + (Math.random() - .5) * .3;
      sPos[i3 + 1] = chimWorld.y;
      sPos[i3 + 2] = chimWorld.z + (Math.random() - .5) * .3;
      sLife[smokeIdx] = 0; smokeIdx = (smokeIdx + 1) % SMOKE_N;
    }
    for (let i = 0; i < SMOKE_N; i++) {
      if (sLife[i] < 1) {
        sLife[i] = Math.min(1, sLife[i] + dt / 2.6);
        const i3 = i * 3;
        sPos[i3] -= dt * 1.2;          // exhaust trails behind (-X) as train advances +X
        sPos[i3 + 1] += dt * 0.9;
        sPos[i3 + 2] += dt * 0.4;
        if (sLife[i] >= 1) sPos[i3 + 1] = -999;
      }
    }
    smokeGeo.attributes.position.needsUpdate = true;
    smoke.material.opacity = reduced ? .25 : .4;

    // golden hour -> evening: repaint sky + relight when progress changes
    const tod = window.__TRAIN_TIME ? window.__TRAIN_TIME.value : 0;
    if (Math.abs(tod - lastSkyT) > 0.004) {
      lastSkyT = tod;
      paintSky(tod);
      sun.color.copy(SUN_C[0]).lerp(SUN_C[1], tod);
      sun.intensity = 1.55 - tod * 0.85;
      hemi.color.copy(HEMI_C[0]).lerp(HEMI_C[1], tod);
      hemi.intensity = 0.85 - tod * 0.35;
      amb.intensity = 0.45 - tod * 0.2;
      rim.intensity = 0.55 + tod * 0.35;
      scene.fog.color.copy(FOG_C[0]).lerp(FOG_C[1], tod);
      renderer.toneMappingExposure = 1.05 - tod * 0.18;
    }

    renderer.render(scene, camera);
    if (!reduced) raf = requestAnimationFrame(frame);
  }

  const mouse = { x: 0, y: 0 };
  addEventListener("pointermove", e => {
    mouse.x = (e.clientX / innerWidth - .5) * 2;
    mouse.y = -(e.clientY / innerHeight - .5) * 2;
  }, { passive: true });
  addEventListener("resize", () => {
    const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || 400;
    renderer.setSize(w, h, false);
    camera.aspect = w / h; camera.updateProjectionMatrix();
  });
  const w = canvas.clientWidth || innerWidth, h = canvas.clientHeight || innerHeight * .8;
  renderer.setSize(w, h, false);
  camera.aspect = w / h; camera.updateProjectionMatrix();

  if (reduced) { frame(); } else { raf = requestAnimationFrame(frame); }

  window.__TRAIN_SAMPLE = () => {
    renderer.render(scene, camera);
    const gl = renderer.getContext();
    const px = new Uint8Array(4);
    const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    gl.readPixels(w >> 1, h >> 1, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    // world bbox of active consist for alignment QA
    let bb = null;
    if (state.group) {
      const b = new THREE.Box3().setFromObject(state.group);
      bb = { min: b.min.toArray().map(v => +v.toFixed(2)),
             max: b.max.toArray().map(v => +v.toFixed(2)) };
    }
    return { w, h, px: Array.from(px), calls: renderer.info.render.calls,
             tris: renderer.info.render.triangles, mode: state.mode, bb };
  };

  if ("IntersectionObserver" in window) {
    new IntersectionObserver(en => {
      if (en[0].isIntersecting && !reduced && !raf) raf = requestAnimationFrame(frame);
      else if (!en[0].isIntersecting && raf) { cancelAnimationFrame(raf); raf = null; }
    }).observe(canvas);
  }
}
