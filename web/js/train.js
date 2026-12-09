/* ============================================================
   Railway hero — real-time 3D scene (Three.js, procedural assets).
   No external models/textures: the train, track, environment and
   effects are built from primitives — fully licence-clean.
   Loads only when #train-canvas exists (dashboard hero).
   ============================================================ */
import * as THREE from "https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js";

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
  renderer.shadowMap.enabled = !mobile;               // shadows off on small screens
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  scene.fog = new THREE.Fog(0x0a0f22, 40, 160);

  /* --- dusk sky gradient (canvas texture) --- */
  const sky = document.createElement("canvas"); sky.width = 4; sky.height = 512;
  const g = sky.getContext("2d");
  const grad = g.createLinearGradient(0, 0, 0, 512);
  grad.addColorStop(0.00, "#05070f");
  grad.addColorStop(0.42, "#101a3d");
  grad.addColorStop(0.62, "#2a2350");
  grad.addColorStop(0.74, "#5a2c40");
  grad.addColorStop(0.82, "#c96a2c");
  grad.addColorStop(0.90, "#f0a04a");
  grad.addColorStop(1.00, "#0a0f22");
  g.fillStyle = grad; g.fillRect(0, 0, 4, 512);
  const skyTex = new THREE.CanvasTexture(sky);
  skyTex.colorSpace = THREE.SRGBColorSpace;
  scene.background = skyTex;

  const camera = new THREE.PerspectiveCamera(55, 2, 0.1, 400);
  const camBase = mobile ? { x: 10, y: 4.6, z: 24 } : { x: 12, y: 5.4, z: 27 };
  camera.position.set(camBase.x, camBase.y, camBase.z);
  const lookTarget = new THREE.Vector3(-7, 0.8, -13); // centre of the consist

  /* --- lights --- */
  scene.add(new THREE.HemisphereLight(0x8fb4ff, 0x1a0f14, 0.75));
  const sun = new THREE.DirectionalLight(0xffb066, 1.35);       // low dusk sun
  sun.position.set(-30, 14, -60);
  sun.castShadow = !mobile;
  sun.shadow.mapSize.set(1024, 1024);
  sun.shadow.camera.left = -45; sun.shadow.camera.right = 45;
  sun.shadow.camera.top = 45; sun.shadow.camera.bottom = -45;
  sun.shadow.camera.far = 160; sun.shadow.bias = -0.0004;
  scene.add(sun);
  const rim = new THREE.DirectionalLight(0x46d8ff, 0.65);        // cool rim
  rim.position.set(30, 10, -40);
  scene.add(rim);
  scene.add(new THREE.AmbientLight(0x2a3a66, 0.5));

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
  };

  /* --- ground & track bed --- */
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(400, 400), M.ground);
  ground.rotation.x = -Math.PI / 2; ground.position.y = -1.62;
  ground.receiveShadow = true;
  scene.add(ground);

  const bed = new THREE.Mesh(new THREE.BoxGeometry(7, 0.5, 400), M.ballast);
  bed.position.set(0, -1.35, -120); scene.add(bed);

  /* rails: long boxes, plus scrolling sleeper instances */
  for (const x of [-0.75, 0.75]) {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.14, 400), M.rail);
    rail.position.set(x, -0.72, -120); scene.add(rail);
  }
  const SLEEP_N = mobile ? 40 : 70;
  const sleeperGeo = new THREE.BoxGeometry(2.6, 0.12, 0.5);
  const sleepers = new THREE.InstancedMesh(sleeperGeo, M.sleeper, SLEEP_N);
  const dummy = new THREE.Object3D();
  const sleeperZ = [];
  for (let i = 0; i < SLEEP_N; i++) {
    sleeperZ.push(-i * 4 - (Math.random() * 2));
    dummy.position.set(0, -0.82, sleeperZ[i]);
    dummy.updateMatrix(); sleepers.setMatrixAt(i, dummy.matrix);
  }
  scene.add(sleepers);

  /* --- helpers --- */
  const box = (w, h, d, mat, x, y, z, parent = scene) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
    m.position.set(x, y, z); parent.add(m); return m;
  };
  const cyl = (rt, rb, h, mat, x, y, z, parent = scene, seg = 20) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, seg), mat);
    m.rotation.z = Math.PI / 2; m.position.set(x, y, z); parent.add(m); return m;
  };

  /* --- TRAIN --- */
  const train = new THREE.Group();
  scene.add(train);
  const WHEEL_R = 0.42, AXLE_Y = -0.85;

  function wheels(parent, xs, z) {
    for (const x of xs) {
      const w = cyl(WHEEL_R, WHEEL_R, 0.12, M.wheel, x, AXLE_Y, z, parent, 24);
      w.rotation.order = "ZYX";
      // flange hint
      const flange = cyl(WHEEL_R * 1.06, WHEEL_R * 1.06, 0.05, M.wheel, x + (x > 0 ? 0.05 : -0.05), AXLE_Y, z, parent, 24);
      flange.rotation.order = "ZYX";
    }
  }

  /* Locomotive — hood + cab + chimney + cowcatcher */
  const loco = new THREE.Group(); train.add(loco);
  box(7.4, 1.5, 2.5, M.locoBody, 0, 0.15, -1, loco);            // hood+body
  box(2.0, 1.9, 2.4, M.locoDark, -3.4, 0.35, -1, loco);        // cab
  box(1.9, 0.7, 2.2, M.cream, -3.4, 1.55, -1, loco);           // cab roof band
  box(1.1, 0.9, 2.0, M.winDim, -4.42, 0.6, -1, loco);          // cab front window
  box(7.6, 0.28, 2.55, M.stripe, 0, -0.42, -1, loco);          // amber waist stripe
  cyl(0.22, 0.3, 1.4, M.locoDark, 3.1, 1.15, -1, loco);        // chimney
  cyl(0.16, 0.16, 0.2, M.wheel, 3.1, 1.95, -1, loco);          // chimney cap
  const dome = new THREE.Mesh(new THREE.SphereGeometry(0.34, 16, 12), M.cream);
  dome.position.set(0.6, 1.05, -1); loco.add(dome);            // sandbox dome
  box(1.4, 0.5, 2.3, M.locoDark, 3.85, -0.35, -1, loco);       // nose taper block
  const catch_ = box(1.2, 0.7, 2.2, M.wheel, 4.5, -0.75, -1, loco);
  catch_.rotation.z = -0.5;                                    // cowcatcher
  // headlight
  const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.16, 12, 10), M.lampGlow);
  lamp.position.set(4.6, 0.35, -1); loco.add(lamp);
  const head = new THREE.SpotLight(0xffd9a0, 60, 60, 0.5, 0.5, 1.6);
  head.position.set(4.6, 0.4, -1);
  head.castShadow = false;
  const headTarget = new THREE.Object3D(); headTarget.position.set(30, -2, -40);
  loco.add(head, headTarget); head.target = headTarget;
  // headlight glow sprite (additive halo)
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
  glow.scale.setScalar(2.4); glow.position.set(4.75, 0.4, -1); loco.add(glow);
  wheels(loco, [-2.6, 0.4, 2.6], -1);
  // side rods
  for (const s of [-1.28, 1.28]) {
    const rod = box(5.4, 0.12, 0.1, M.wheel, 0, AXLE_Y + WHEEL_R * 0.5, s - 1, loco);
  }

  /* Coaches — 3 passenger coaches behind loco */
  const coachXs = [-10.4, -17.4, -24.4];
  coachXs.forEach((cx, i) => {
    const c = new THREE.Group(); train.add(c);
    const bodyMat = i % 2 ? M.coach : M.coach2;
    box(6.4, 1.9, 2.4, bodyMat, 0, 0.25, 0, c);                 // body
    box(6.5, 0.28, 2.45, M.roof, 0, 1.32, 0, c);                // roof
    box(6.6, 0.22, 2.5, M.stripe, 0, -0.35, 0, c);              // stripe
    // window strip (emissive)
    const winMat = i === 1 ? M.winDim : M.win;
    for (let wx = -2.7; wx <= 2.7; wx += 0.9)
      box(0.62, 0.55, 0.06, winMat, wx, 0.55, 1.22, c);
    box(0.5, 1.3, 0.05, M.winDim, 3.15, 0.3, 0, c);             // door
    wheels(c, [-2.2, 2.2], 0);
    c.position.x = cx;
  });

  /* red tail light on last coach */
  const tail = new THREE.Mesh(new THREE.SphereGeometry(0.12, 10, 8),
    new THREE.MeshBasicMaterial({ color: 0xff3b4d }));
  tail.position.set(-24.4 - 3.3, 0.3, 0); train.add(tail);

  /* shadows: everything on the train casts onto the ground */
  if (!mobile) train.traverse(o => { if (o.isMesh) o.castShadow = true; });

  /* --- environment: light poles with glowing lamps --- */
  const poles = [];
  for (let i = 0; i < (mobile ? 4 : 7); i++) {
    const p = new THREE.Group();
    box(0.18, 7.5, 0.18, M.pole, 0, 2.2, 0, p);
    box(1.6, 0.12, 0.12, M.pole, -0.7, 5.8, 0, p);
    const lampMesh = new THREE.Mesh(new THREE.SphereGeometry(0.22, 10, 8), M.lampGlow);
    lampMesh.position.set(-1.4, 5.7, 0); p.add(lampMesh);
    const pl = new THREE.PointLight(0xffb066, 8, 26, 2);
    pl.position.set(-1.4, 5.5, 0); p.add(pl);
    p.position.set(i % 2 ? -7.5 : 7.5, -1.6, -30 - i * 22);
    scene.add(p); poles.push(p);
  }

  /* --- smoke particles (canvas sprite) --- */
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
  const CHIM = new THREE.Vector3(3.1, 2.2, -1);

  /* --- animation --- */
  let t = 0, raf;
  const clock = new THREE.Clock();
  const wheelList = [];
  loco.traverse(o => { if (o.geometry && o.geometry.type === "CylinderGeometry") wheelList.push(o); });
  train.traverse(o => { if (o.geometry && o.geometry.type === "CylinderGeometry" && o.material === M.wheel) wheelList.push(o); });

  function frame() {
    const dt = Math.min(clock.getDelta(), 0.05); t += dt;
    const speed = 26; // world scroll speed u/s

    // sleepers scroll toward camera and wrap
    for (let i = 0; i < SLEEP_N; i++) {
      sleeperZ[i] += speed * dt;
      if (sleeperZ[i] > 30) sleeperZ[i] -= SLEEP_N * 4;
      dummy.position.set(0, -0.82, sleeperZ[i]);
      dummy.updateMatrix(); sleepers.setMatrixAt(i, dummy.matrix);
    }
    sleepers.instanceMatrix.needsUpdate = true;

    // poles drift past
    for (const p of poles) {
      p.position.z += speed * dt;
      if (p.position.z > 25) p.position.z -= (mobile ? 4 : 7) * 22;
    }

    // wheels spin (world moves, train effectively advances)
    const wr = speed * dt / WHEEL_R;
    for (const w of wheelList) w.rotation.x += wr;

    // gentle train bob + sway (baseline lift keeps wheels on the rail)
    train.position.y = 0.62 + Math.sin(t * 2.1) * 0.02;
    train.rotation.z = Math.sin(t * 1.4) * 0.004;

    // entrance: subtle scale-in over the first ~1.2 s
    const k = Math.min(1, t / 1.2);
    const e = 1 - Math.pow(1 - k, 3);
    train.scale.setScalar(0.82 + 0.18 * e);

    // camera drift + mouse parallax
    const mx = (mouse.x || 0), my = (mouse.y || 0);
    camera.position.x += ((camBase.x + mx * 1.8) - camera.position.x) * 0.03;
    camera.position.y += ((camBase.y + my * 1.0) - camera.position.y) * 0.03;
    camera.lookAt(lookTarget);

    // smoke
    smokeT += dt;
    if (smokeT > 0.09) {
      smokeT = 0;
      const i3 = smokeIdx * 3;
      sPos[i3] = CHIM.x + (Math.random() - .5) * .3;
      sPos[i3 + 1] = CHIM.y;
      sPos[i3 + 2] = CHIM.z + (Math.random() - .5) * .3;
      sLife[smokeIdx] = 0; smokeIdx = (smokeIdx + 1) % SMOKE_N;
    }
    for (let i = 0; i < SMOKE_N; i++) {
      if (sLife[i] < 1) {
        sLife[i] = Math.min(1, sLife[i] + dt / 2.6);
        const i3 = i * 3;
        sPos[i3 + 1] += dt * 1.5;
        sPos[i3] += dt * (0.4 + sLife[i]);
        sPos[i3 + 2] -= dt * 0.8;
        if (sLife[i] >= 1) sPos[i3 + 1] = -999;
      }
    }
    smokeGeo.attributes.position.needsUpdate = true;
    smoke.material.opacity = reduced ? .25 : .4;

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

  // Diagnostic: render once synchronously and read a centre pixel —
  // proves the scene actually draws (used by QA; harmless in prod).
  window.__TRAIN_SAMPLE = () => {
    renderer.render(scene, camera);
    const gl = renderer.getContext();
    const px = new Uint8Array(4);
    const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight;
    gl.readPixels(w >> 1, h >> 1, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px);
    return { w, h, px: Array.from(px), calls: renderer.info.render.calls,
             tris: renderer.info.render.triangles };
  };

  // pause when hero off-screen
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(en => {
      if (en[0].isIntersecting && !reduced && !raf) raf = requestAnimationFrame(frame);
      else if (!en[0].isIntersecting && raf) { cancelAnimationFrame(raf); raf = null; }
    }).observe(canvas);
  }
}
