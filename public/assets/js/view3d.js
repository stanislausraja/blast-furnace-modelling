/* 3-D cut-away view of the blast furnace, animated and driven by the model output:
   - furnace shell from the geometry profile (a quarter is cut away)
   - ore and coke layers charged by a rotating chute; layer thickness across the radius from the
     2-D model's ore share α(ξ); ore layers mix sinter, pellet, lump ore (and limestone) in the
     proportions of the charge
   - burden descends faster at the wall; ore heats, softens and melts from the computed solid-temperature
     field; coke slits and the dead man remain
   - raceways at every tuyere with the computed raceway depth; iron and slag drip into the hearth
   - gas particles rise along the 2-D gas mass flux G(ξ, z), coloured by the gas temperature
   Time is compressed and particles are enlarged about ten times so that they can be seen. */

import { tempColor } from "./furnace.js";

const NX = 21;
const ORE = "ore", COKE = "coke";
const CUT = 1.5 * Math.PI;                         // visible sector (a quarter is cut away)
const MAT = {
  Coke: { color: [0.11, 0.11, 0.12], size: 0.32, shape: "ico" },
  Sinter: { color: [0.55, 0.27, 0.17], size: 0.21, shape: "dodeca" },
  Pellet: { color: [0.42, 0.45, 0.50], size: 0.15, shape: "sphere" },
  "Lump ore": { color: [0.36, 0.22, 0.15], size: 0.21, shape: "octa" },
  Limestone: { color: [0.80, 0.79, 0.74], size: 0.19, shape: "box" },
};

let THREE = null, OrbitControls = null;

export async function render3D(container, ov) {
  container.innerHTML = "";
  if (!ov || !ov.f2 || !ov.charge) {
    container.innerHTML = `<div class="note" style="padding:20px">Run the model to see the 3-D view.</div>`;
    return;
  }
  const loading = document.createElement("div");
  loading.className = "note"; loading.style.padding = "40px 20px"; loading.textContent = "Loading the 3-D engine…";
  container.appendChild(loading);
  try {
    if (!THREE) {
      THREE = await import("three");
      ({ OrbitControls } = await import("three/addons/controls/OrbitControls.js"));
    }
  } catch (e) {
    loading.textContent = "The 3-D engine could not be loaded (no connection to cdn.jsdelivr.net).";
    return;
  }
  if (!container.isConnected) return;
  container.innerHTML = "";
  build(container, ov);
}

function build(container, ov) {
  const reduce = document.documentElement.hasAttribute("data-reduce-motion") ||
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ------------------------------------------------------------------ geometry
  const zTop = ov.z_top, zt = ov.z_tuyere, zs = ov.z_stockline;
  const prof = ov.profile;
  const radius = (z) => {
    if (z <= prof[0][0]) return prof[0][1];
    for (let i = 1; i < prof.length; i++) {
      if (z <= prof[i][0]) {
        const [z0, r0] = prof[i - 1], [z1, r1] = prof[i];
        return z1 === z0 ? r1 : r0 + (r1 - r0) * (z - z0) / (z1 - z0);
      }
    }
    return prof[prof.length - 1][1];
  };
  const Rs = radius(zs), Rh = radius(0.5), Rmax = Math.max(...prof.map((p) => p[1]));
  const xis = Array.from({ length: NX }, (_, i) => i / (NX - 1));

  // ------------------------------------------------------------------ model fields on a regular grid
  const f2 = ov.f2, ch = ov.charge;
  const z0 = f2.z[0], z1 = f2.z[f2.z.length - 1], NZG = 140, dzG = (z1 - z0) / (NZG - 1);
  const grid = (F) => {
    const g = new Float32Array(NZG * NX);
    for (let a = 0; a < NZG; a++) for (let b = 0; b < NX; b++) g[a * NX + b] = bilinear(F, z0 + a * dzG, xis[b]);
    return g;
  };
  function bilinear(F, z, xi) {
    const zz = f2.z, xs = f2.xi;
    let j = 1; while (j < zz.length - 1 && zz[j] < z) j++;
    const wz = Math.min(Math.max((z - zz[j - 1]) / (zz[j] - zz[j - 1]), 0), 1);
    let i = 1; while (i < xs.length - 1 && xs[i] < xi) i++;
    const wx = Math.min(Math.max((xi - xs[i - 1]) / (xs[i] - xs[i - 1]), 0), 1);
    const a = F[j - 1][i - 1] * (1 - wx) + F[j - 1][i] * wx, b = F[j][i - 1] * (1 - wx) + F[j][i] * wx;
    return a * (1 - wz) + b * wz;
  }
  const gT = grid(f2.t), gTg = grid(f2.T), gGz = grid(f2.Gz), gGr = grid(f2.Gr);
  const look = (g, xi, z) => {
    const a = Math.min(Math.max((z - z0) / dzG, 0), NZG - 1.001), b = Math.min(Math.max(xi, 0), 1) * (NX - 1);
    const ia = a | 0, ib = Math.min(b | 0, NX - 2), wa = a - ia, wb = b - ib;
    const p = ia * NX + ib, q = Math.min(ia + 1, NZG - 1) * NX + ib;
    return (g[p] * (1 - wb) + g[p + 1] * wb) * (1 - wa) + (g[q] * (1 - wb) + g[q + 1] * wb) * wa;
  };
  const tSolid = (xi, z) => z > z1 ? Math.max(look(gT, xi, z1) - (z - z1) * 60, 25) : look(gT, xi, z);
  const alphaAt = (xi) => {
    const xs = f2.xi, a = ch.alpha;
    if (xi <= xs[0]) return a[0];
    if (xi >= xs[xs.length - 1]) return a[a.length - 1];
    for (let i = 1; i < xs.length; i++) if (xi <= xs[i]) {
      const w = (xi - xs[i - 1]) / (xs[i] - xs[i - 1]); return a[i - 1] * (1 - w) + a[i] * w;
    }
    return a[a.length - 1];
  };
  const tSoft = ov.t_soft, tMelt = ov.t_melt;
  const bVis = 0.25 * (ch.descent_wall ?? 0.3);
  const normV = (() => { let s = 0, w = 0; xis.forEach((x) => { s += (1 + bVis * x * x) * x; w += x; }); return s / w; })();
  const PAIR = 1.35;
  const thick = (type, xi) => PAIR * (type === ORE ? alphaAt(xi) : 1 - alphaAt(xi));
  const oreMix = Object.entries(ch.ores || { Sinter: 1 }).filter(([, v]) => v > 0);
  const oreTot = oreMix.reduce((a, [, v]) => a + v, 0) || 1;
  const pickOre = () => { let r = Math.random() * oreTot; for (const [n, v] of oreMix) { r -= v; if (r <= 0) return n; } return oreMix[0][0]; };

  const isoZ = (xi, T) => {
    for (let a = NZG - 1; a > 0; a--) {
      const za = z0 + a * dzG, zb = za - dzG, ta = look(gT, xi, za), tb = look(gT, xi, zb);
      if (ta < T && tb >= T) return za - (T - ta) / (tb - ta) * dzG;
    }
    return look(gT, xi, z0) >= T ? z0 : null;
  };
  const iso = { soft: xis.map((x) => isoZ(x, tSoft)), melt: xis.map((x) => isoZ(x, tMelt)) };

  // ------------------------------------------------------------------ DOM: canvas, controls, legend
  const wrap = document.createElement("div");
  wrap.className = "charge-wrap";
  wrap.innerHTML = `<div class="charge-controls">
      <button type="button" data-a="play"></button>
      <label>Speed <select data-a="speed"><option value="0.5">0.5×</option><option value="1" selected>1×</option><option value="2">2×</option><option value="4">4×</option></select></label>
      <label><input type="checkbox" data-a="gas" checked> Gas</label>
      <label><input type="checkbox" data-a="cz" checked> Cohesive zone</label>
      <button type="button" data-a="reset">Reset view</button>
      <span class="charge-status"></span></div>
    <div class="v3d-stage"></div>`;
  container.appendChild(wrap);
  const stage = wrap.querySelector(".v3d-stage");
  const legend = document.createElement("div");
  legend.className = "legend"; legend.style.padding = "8px 12px 0";
  const sw = (c) => `rgb(${c.map((v) => Math.round(v * 255)).join(",")})`;
  legend.innerHTML = oreMix.map(([n, v]) => `<span><i style="background:${sw(MAT[n].color)}"></i>${n} ${(v / oreTot * 100).toFixed(0)} % of ore</span>`).join("") +
    `<span><i style="background:${sw(MAT.Coke.color)}"></i>Coke</span>
     <span><i style="background:linear-gradient(90deg,#5a1a6e,#f37819,#fcf3a4)"></i>Gas (colour = gas temperature)</span>
     <span><i style="background:rgba(124,252,154,.5)"></i>Cohesive zone (${tSoft}–${tMelt} °C)</span>
     <span><i style="background:#ffc04a"></i>Hot metal</span><span><i style="background:#b88a2b"></i>Slag</span>
     <span><i style="background:#fff3a0"></i>Raceway</span>`;
  wrap.appendChild(legend);
  const cap = document.createElement("p");
  cap.className = "note"; cap.style.padding = "6px 12px 8px";
  cap.textContent = `Driven by this model run: ore share across the radius ${ch.alpha[0].toFixed(2)} (axis) → ${ch.alpha[ch.alpha.length - 1].toFixed(2)} (wall), ` +
    `ore mix from the charge, softening and melting from the 2-D solid-temperature field, gas paths from the 2-D gas mass flux, ` +
    `${ch.n_tuyeres} tuyeres with a raceway depth of ${ch.l_race.toFixed(2)} m. Drag to rotate, scroll to zoom. ` +
    `Time is compressed (hours shown in about 90 s) and particles are drawn about ten times larger than real.`;
  wrap.appendChild(cap);

  // ------------------------------------------------------------------ three.js scene
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setClearColor(0x0f1318);
  stage.appendChild(renderer.domElement);
  renderer.domElement.setAttribute("role", "img");
  renderer.domElement.setAttribute("aria-label", "3-D cut-away of the blast furnace: a rotating chute charges sinter, pellet, lump ore and coke layers that descend, soften and melt in the cohesive zone above glowing raceways, while gas particles rise through the burden.");
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 400);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = true;
  const target = new THREE.Vector3(0, zTop * 0.48, 0);
  const homeCam = () => { camera.position.set(-zTop * 1.2, zTop * 0.8, zTop * 1.4); controls.target.copy(target); controls.update(); };  // looks into the cut-away quadrant (x < 0, z > 0)
  homeCam();
  const resize = () => {
    const w = stage.clientWidth || 640, h = Math.min(Math.max(w * 1.1, 460), 760);
    renderer.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix();
  };
  resize();
  const ro = new ResizeObserver(resize); ro.observe(stage);

  scene.add(new THREE.AmbientLight(0xffffff, 0.55));
  const sun = new THREE.DirectionalLight(0xffffff, 1.1); sun.position.set(20, 40, 25); scene.add(sun);
  const fill = new THREE.DirectionalLight(0x8fb3d9, 0.35); fill.position.set(-20, 10, -15); scene.add(fill);

  // shell (cut-away lathe) and outline
  const pts = prof.map(([z, r]) => new THREE.Vector2(r + 0.06, z));
  const shellMat = new THREE.MeshStandardMaterial({ color: 0x48505e, metalness: 0.55, roughness: 0.55, side: THREE.DoubleSide });
  scene.add(new THREE.Mesh(new THREE.LatheGeometry(pts, 72, 0, CUT), shellMat));
  const outer = prof.map(([z, r]) => new THREE.Vector2(r + 0.75, z));
  scene.add(new THREE.Mesh(new THREE.LatheGeometry(outer, 72, 0, CUT),
    new THREE.MeshStandardMaterial({ color: 0x2a3039, metalness: 0.4, roughness: 0.7, side: THREE.DoubleSide })));
  const edgeMat = new THREE.LineBasicMaterial({ color: 0x9aa6b8 });
  for (const th of [0, CUT]) {
    const g = new THREE.BufferGeometry().setFromPoints(prof.map(([z, r]) => new THREE.Vector3((r + 0.06) * Math.sin(th), z, (r + 0.06) * Math.cos(th))));
    scene.add(new THREE.Line(g, edgeMat));
  }
  // bottom plate, hopper on top
  const plate = new THREE.Mesh(new THREE.CylinderGeometry(Rh + 0.8, Rh + 0.8, 0.4, 64, 1, false, 0, CUT),
    new THREE.MeshStandardMaterial({ color: 0x2a3039, side: THREE.DoubleSide }));
  plate.position.y = -0.2; scene.add(plate);
  const hopper = new THREE.Mesh(new THREE.CylinderGeometry(2.4, 0.5, 2.0, 40, 1, true),
    new THREE.MeshStandardMaterial({ color: 0x5c6470, metalness: 0.6, roughness: 0.4, side: THREE.DoubleSide }));
  hopper.position.y = zTop + 2.2; scene.add(hopper);
  const stock = new THREE.Mesh(new THREE.TorusGeometry(Rs + 0.1, 0.03, 6, 80, CUT),
    new THREE.MeshBasicMaterial({ color: 0x8fb3d9 }));
  stock.rotation.x = Math.PI / 2; stock.rotation.z = -Math.PI / 2; stock.position.y = zs; scene.add(stock);

  // hearth: hot metal and slag pools
  const pool = (h, y, color, emissive) => {
    const m = new THREE.Mesh(new THREE.CylinderGeometry(Rh, Rh, h, 64, 1, false, 0, CUT),
      new THREE.MeshStandardMaterial({ color, emissive, emissiveIntensity: 0.9, roughness: 0.35, side: THREE.DoubleSide }));
    m.position.y = y; scene.add(m); return m;
  };
  const hmPool = pool(1.3, 0.65, 0xffb340, 0xff8a1a);
  pool(0.6, 1.6, 0xb88a2b, 0x5a3a08);

  // cohesive zone surfaces
  const czGroup = new THREE.Group(); scene.add(czGroup);
  for (const key of ["soft", "melt"]) {
    const p2 = []; xis.forEach((xi, i) => { const z = iso[key][i]; if (z != null) p2.push(new THREE.Vector2(Math.max(xi * radius(z), 0.001), z)); });
    if (p2.length > 2) {
      czGroup.add(new THREE.Mesh(new THREE.LatheGeometry(p2, 72, 0, CUT), new THREE.MeshBasicMaterial({
        color: 0x7cfc9a, transparent: true, opacity: key === "soft" ? 0.10 : 0.16, side: THREE.DoubleSide, depthWrite: false })));
      for (const th of [0, CUT]) {
        const g = new THREE.BufferGeometry().setFromPoints(p2.map((p) => new THREE.Vector3(p.x * Math.sin(th), p.y, p.x * Math.cos(th))));
        czGroup.add(new THREE.Line(g, new THREE.LineDashedMaterial({ color: 0x7cfc9a, dashSize: 0.5, gapSize: 0.35 })));
      }
    }
  }
  czGroup.children.forEach((o) => o.computeLineDistances && o.computeLineDistances());

  // tuyeres and raceways
  const rT = radius(zt), lr = ch.l_race, nT = ch.n_tuyeres || 30;
  const glowMat = new THREE.MeshBasicMaterial({ color: 0xfff0a0, transparent: true, opacity: 0.85, blending: THREE.AdditiveBlending, depthWrite: false });
  const nozzleMat = new THREE.MeshStandardMaterial({ color: 0x9aa6b8, metalness: 0.8, roughness: 0.3 });
  const raceways = [];
  for (let i = 0; i < nT; i++) {
    const th = (i + 0.5) / nT * 2 * Math.PI;
    if (th > CUT) continue;
    const dx = Math.sin(th), dz = Math.cos(th);
    const noz = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 1.2, 10), nozzleMat);
    noz.position.set(dx * (rT + 0.5), zt, dz * (rT + 0.5));
    noz.lookAt(0, zt, 0); noz.rotateX(Math.PI / 2); scene.add(noz);
    const g = new THREE.Mesh(new THREE.SphereGeometry(1, 16, 12), glowMat.clone());
    g.scale.set(0.45, 0.55, lr / 2); g.position.set(dx * (rT - lr / 2), zt, dz * (rT - lr / 2));
    g.lookAt(0, zt, 0); scene.add(g); raceways.push(g);
  }
  const rLights = [0.15, 0.5, 0.85].map((f) => {
    const th = f * CUT, L = new THREE.PointLight(0xffa040, 30, 9, 1.6);
    L.position.set(Math.sin(th) * (rT - lr / 2), zt + 0.3, Math.cos(th) * (rT - lr / 2)); scene.add(L); return L;
  });
  const hmLight = new THREE.PointLight(0xff9a30, 25, 10, 1.6); hmLight.position.set(0, 2.2, 0); scene.add(hmLight);

  // ------------------------------------------------------------------ burden particles (instanced)
  const geoms = {
    ico: new THREE.IcosahedronGeometry(1, 0), dodeca: new THREE.DodecahedronGeometry(1, 0),
    sphere: new THREE.SphereGeometry(1, 10, 8), octa: new THREE.OctahedronGeometry(1, 0), box: new THREE.BoxGeometry(1.4, 1.1, 1.2),
  };
  const CAP = { Coke: 11000, Sinter: 9000, Pellet: 5000, "Lump ore": 3000, Limestone: 2000 };
  const meshes = {};
  for (const [n, m] of Object.entries(MAT)) {
    const mesh = new THREE.InstancedMesh(geoms[m.shape], new THREE.MeshStandardMaterial({ roughness: 0.85, metalness: 0.05 }), CAP[n]);
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(CAP[n] * 3), 3);
    mesh.instanceColor.setUsage(THREE.DynamicDrawUsage);
    mesh.count = 0; mesh.frustumCulled = false; scene.add(mesh); meshes[n] = mesh;
  }
  // glow colours by temperature (look-up table)
  const LUT = []; for (let T = 0; T <= 2100; T += 10) LUT.push(tempColor(T).match(/\d+/g).map((v) => v / 255));
  const glowAt = (T) => LUT[Math.min(Math.max(Math.round(T / 10), 0), LUT.length - 1)];
  const SOFT = [0.86, 0.44, 0.15];

  let bounds = [], layers = [], forming = null, nextType = ORE, simT = 0;
  const V0 = 0.30, DENS = 16.0;
  const makeParticles = (type, hMean) => {
    const vol = (CUT / (2 * Math.PI)) * Math.PI * Rs * Rs * hMean;
    const n = Math.round(vol * DENS * (type === COKE ? 0.55 : 1.0));
    const arr = [];
    for (let i = 0; i < n; i++) {
      const name = type === COKE ? "Coke" : pickOre();
      const m = MAT[name], s = m.size * (0.75 + 0.5 * Math.random());
      const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.random() * 6.3, Math.random() * 6.3, Math.random() * 6.3));
      const e = new THREE.Matrix4().compose(new THREE.Vector3(), q, new THREE.Vector3(s, s, s)).elements;
      // most particles sit on the two cut faces so the layers read clearly; the rest fill the volume
      let xi, th;
      if (Math.random() < 0.65) {
        xi = Math.random() * 0.985;
        const d = 0.55 / Math.max(xi * Rs, 0.55) * Math.random();
        th = Math.random() < 0.5 ? d : CUT - d;
      } else { xi = Math.sqrt(Math.random()) * 0.985; th = Math.random() * CUT; }
      arr.push({ name, xi, th, f: Math.random(),
        e: [e[0], e[1], e[2], e[4], e[5], e[6], e[8], e[9], e[10]], c: m.color, tint: 0.85 + 0.3 * Math.random() });
    }
    return arr;
  };
  { let z = zt - 1.0, type = COKE; bounds.push(new Float64Array(NX).fill(z));
    while (z < zs) { z += PAIR * 0.5; bounds.push(new Float64Array(NX).fill(Math.min(z, zs)));
      layers.push({ type, b: bounds.length - 2, p: makeParticles(type, PAIR * 0.5) }); type = type === ORE ? COKE : ORE; }
    nextType = layers[layers.length - 1].type === ORE ? COKE : ORE; }

  function vAt(xi, z) { const r = radius(Math.max(z, zt)); return V0 * (1 + bVis * xi * xi) / normV * (Rs / r) ** 2; }
  function step(dt) {
    simT += dt;
    for (const b of bounds) for (let i = 0; i < NX; i++) b[i] -= vAt(xis[i], b[i]) * dt;
    const top = bounds[bounds.length - 1];
    if (forming) {
      forming.phi = Math.min(1, forming.phi + dt / forming.dur);
      const base = bounds[bounds.length - 2];
      for (let i = 0; i < NX; i++) top[i] = base[i] + forming.h[i] * forming.phi;
      if (forming.phi >= 1) forming = null;
    } else if (top.reduce((a, v) => a + v, 0) / NX < zs - 0.02) {
      const h = new Float64Array(NX).map((_, i) => thick(nextType, xis[i]));
      const hMean = h.reduce((a, v) => a + v, 0) / NX;
      bounds.push(Float64Array.from(top));
      layers.push({ type: nextType, b: bounds.length - 2, p: makeParticles(nextType, hMean) });
      forming = { type: nextType, phi: 0, h, dur: Math.max(hMean / V0 * 0.9, 0.6) };
      nextType = nextType === ORE ? COKE : ORE;
    }
    while (layers.length > 2 && Math.max(...bounds[layers[0].b + 1]) < zt - 0.6) {
      layers.shift(); bounds.shift(); layers.forEach((l) => l.b--);
    }
  }
  for (let i = 0; i < 900; i++) step(0.1);

  const bAt = (b, xi) => { const x = xi * (NX - 1), i = Math.min(x | 0, NX - 2), w = x - i; return b[i] * (1 - w) + b[i + 1] * w; };
  function updateBurden() {
    const cnt = {}; for (const n in meshes) cnt[n] = 0;
    for (const L of layers) {
      const lo = bounds[L.b], hi = bounds[L.b + 1];
      const growing = forming && L === layers[layers.length - 1];
      for (const p of L.p) {
        if (growing && p.f > forming.phi) continue;
        const zl = bAt(lo, p.xi), zh = bAt(hi, p.xi);
        const z = growing ? zl + (zh - zl) * (p.f / Math.max(forming.phi, 1e-3)) : zl + (zh - zl) * p.f;
        if (z < zt - 0.3) continue;
        const T = tSolid(p.xi, Math.max(z, zt));
        if (L.type === ORE && T >= tMelt) continue;          // melted
        const mesh = meshes[p.name], k = cnt[p.name]++;
        if (k >= CAP[p.name]) continue;
        const r = p.xi * radius(z), x = r * Math.sin(p.th), y = z, zz = r * Math.cos(p.th);
        const a = mesh.instanceMatrix.array, o = k * 16, e = p.e;
        const sq = L.type === ORE && T >= tSoft ? 0.6 : 1;   // softened ore flattens
        a[o] = e[0]; a[o + 1] = e[1] * sq; a[o + 2] = e[2]; a[o + 3] = 0;
        a[o + 4] = e[3]; a[o + 5] = e[4] * sq; a[o + 6] = e[5]; a[o + 7] = 0;
        a[o + 8] = e[6]; a[o + 9] = e[7] * sq; a[o + 10] = e[8]; a[o + 11] = 0;
        a[o + 12] = x; a[o + 13] = y; a[o + 14] = zz; a[o + 15] = 1;
        const heat = Math.min(Math.max((T - 400) / 1300, 0), 1);
        let c = p.c;
        if (L.type === ORE && T >= tSoft) { const w = (T - tSoft) / (tMelt - tSoft); c = c.map((v, j) => v * (1 - w) + SOFT[j] * w); }
        const g = glowAt(T), ca = mesh.instanceColor.array, oc = k * 3, wg = (L.type === COKE ? 0.45 : 0.35) * heat;
        ca[oc] = (c[0] * (1 - wg) + g[0] * wg) * p.tint; ca[oc + 1] = (c[1] * (1 - wg) + g[1] * wg) * p.tint; ca[oc + 2] = (c[2] * (1 - wg) + g[2] * wg) * p.tint;
      }
    }
    for (const n in meshes) {
      const m = meshes[n]; m.count = Math.min(cnt[n], CAP[n]);
      m.instanceMatrix.needsUpdate = true; m.instanceColor.needsUpdate = true;
    }
  }

  // dead man: static coke in the hearth
  {
    const n = 900, mesh = new THREE.InstancedMesh(geoms.ico, new THREE.MeshStandardMaterial({ roughness: 0.9 }), n);
    const mtx = new THREE.Matrix4(), col = new THREE.Color();
    for (let i = 0; i < n; i++) {
      const y = 1.9 + Math.random() * (zt - 2.2), rr = Math.sqrt(Math.random()) * (Rh - 0.3) * (1 - 0.35 * (y - 1.9) / (zt - 1.9));
      const th = Math.random() * CUT, s = 0.3 * (0.75 + 0.5 * Math.random());
      mtx.compose(new THREE.Vector3(rr * Math.sin(th), y, rr * Math.cos(th)),
        new THREE.Quaternion().setFromEuler(new THREE.Euler(Math.random() * 6, Math.random() * 6, 0)), new THREE.Vector3(s, s, s));
      mesh.setMatrixAt(i, mtx); col.setRGB(0.36, 0.22, 0.14); mesh.setColorAt(i, col);
    }
    scene.add(mesh);
  }

  // ------------------------------------------------------------------ chute and stream
  const chute = new THREE.Group(); chute.position.y = zTop + 1.1; scene.add(chute);
  const chuteArm = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.22, 1, 12, 1, true),
    new THREE.MeshStandardMaterial({ color: 0xb8c2cf, metalness: 0.8, roughness: 0.3, side: THREE.DoubleSide }));
  chute.add(chuteArm);
  const NS = 40, stream = new THREE.InstancedMesh(geoms.dodeca, new THREE.MeshStandardMaterial({ roughness: 0.8 }), NS);
  stream.instanceColor = new THREE.InstancedBufferAttribute(new Float32Array(NS * 3), 3);
  stream.frustumCulled = false; scene.add(stream);
  const sPh = Array.from({ length: NS }, () => Math.random());
  const tmpM = new THREE.Matrix4(), tmpQ = new THREE.Quaternion(), tmpV = new THREE.Vector3(), tmpS = new THREE.Vector3(), tmpC = new THREE.Color();
  function updateChute() {
    const ang = simT * 1.6;
    const reach = forming ? Rs * (0.92 - 0.8 * forming.phi) : Rs * 0.45;
    const tipY = zs + 1.0 - chute.position.y, len = Math.hypot(reach, tipY);
    const tilt = Math.atan2(reach, -tipY);
    chute.rotation.y = ang;
    chuteArm.scale.set(1, len, 1); chuteArm.rotation.z = tilt; chuteArm.position.set(Math.sin(tilt) * len / 2, -Math.cos(tilt) * len / 2, 0);
    const tip = new THREE.Vector3(reach, chute.position.y + tipY, 0).applyAxisAngle(new THREE.Vector3(0, 1, 0), ang);
    const surf = bAt(bounds[bounds.length - 1], Math.min(reach / Rs, 1));
    const visible = forming && ((ang + Math.PI / 2) % (2 * Math.PI)) < CUT;
    stream.count = visible ? NS : 0;
    if (!visible) return;
    const col = forming.type === COKE ? MAT.Coke.color : MAT.Sinter.color;
    for (let i = 0; i < NS; i++) {
      sPh[i] = (sPh[i] + 0.02) % 1;
      tmpV.set(tip.x + (Math.random() - 0.5) * 0.15, tip.y - sPh[i] * (tip.y - surf), tip.z + (Math.random() - 0.5) * 0.15);
      tmpM.compose(tmpV, tmpQ, tmpS.setScalar(0.13)); stream.setMatrixAt(i, tmpM);
      stream.setColorAt(i, tmpC.setRGB(col[0], col[1], col[2]));
    }
    stream.instanceMatrix.needsUpdate = true; stream.instanceColor.needsUpdate = true;
  }

  // ------------------------------------------------------------------ dripping iron and slag
  const ND = 160, drops = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 8, 6),
    new THREE.MeshBasicMaterial({ color: 0xffd27a }), ND);
  drops.frustumCulled = false; scene.add(drops);
  const dropS = [];
  function updateDrops(dt) {
    if (Math.random() < dt * 25 && dropS.length < ND) {
      const xi = Math.random() * 0.97, z = iso.melt[Math.round(xi * (NX - 1))];
      if (z != null) dropS.push({ xi, th: Math.random() * CUT, z, v: 0 });
    }
    for (const d of dropS) { d.v += 9.81 * 0.25 * dt; d.z -= d.v * dt; }
    for (let i = dropS.length - 1; i >= 0; i--) if (dropS[i].z < 1.9) dropS.splice(i, 1);
    dropS.forEach((d, i) => {
      const r = d.xi * radius(d.z);
      tmpM.compose(tmpV.set(r * Math.sin(d.th), d.z, r * Math.cos(d.th)), tmpQ, tmpS.setScalar(0.09)); drops.setMatrixAt(i, tmpM);
    });
    drops.count = dropS.length; drops.instanceMatrix.needsUpdate = true;
  }

  // ------------------------------------------------------------------ gas particles along G(ξ, z)
  const NGAS = 2200, gasPos = new Float32Array(NGAS * 3), gasCol = new Float32Array(NGAS * 3);
  const gasGeo = new THREE.BufferGeometry();
  gasGeo.setAttribute("position", new THREE.BufferAttribute(gasPos, 3));
  gasGeo.setAttribute("color", new THREE.BufferAttribute(gasCol, 3));
  const gas = new THREE.Points(gasGeo, new THREE.PointsMaterial({ size: 0.22, vertexColors: true, transparent: true,
    opacity: 0.85, blending: THREE.AdditiveBlending, depthWrite: false }));
  gas.frustumCulled = false; scene.add(gas);
  const rRace = Math.max(1 - lr / rT, 0.4);
  const spawn = (g) => { g.xi = rRace + (1 - rRace) * Math.random() * 0.9; g.z = zt + Math.random() * 0.4; g.th = Math.random() * CUT; };
  const gasS = Array.from({ length: NGAS }, () => { const g = {}; spawn(g); g.z = zt + Math.random() * (zs - zt); g.xi = Math.random() * 0.97; return g; });
  const GAS_FAST = 2.5;
  function updateGas(dt) {
    for (let i = 0; i < NGAS; i++) {
      const g = gasS[i];
      const T = look(gTg, g.xi, g.z), rho = 3.0 * 29 / (0.08206 * (T + 273.15));
      const uz = look(gGz, g.xi, g.z) / rho * GAS_FAST, ur = look(gGr, g.xi, g.z) / rho * GAS_FAST;
      let r = g.xi * radius(g.z) + ur * dt;
      g.z += uz * dt;
      g.xi = Math.min(Math.max(r / radius(g.z), 0.0), 0.985);
      if (g.z > zs || g.z < zt - 0.5) spawn(g);
      const rr = g.xi * radius(g.z), c = glowAt(look(gTg, g.xi, g.z)), o = i * 3;
      gasPos[o] = rr * Math.sin(g.th); gasPos[o + 1] = g.z; gasPos[o + 2] = rr * Math.cos(g.th);
      gasCol[o] = c[0]; gasCol[o + 1] = c[1]; gasCol[o + 2] = c[2];
    }
    gasGeo.attributes.position.needsUpdate = true; gasGeo.attributes.color.needsUpdate = true;
  }

  // ------------------------------------------------------------------ controls and loop
  const q = (a) => wrap.querySelector(`[data-a="${a}"]`);
  const status = wrap.querySelector(".charge-status");
  let playing = !reduce, speed = 1, last = performance.now();
  const setBtn = () => { q("play").textContent = playing ? "❚❚ Pause" : "▶ Play"; status.textContent = reduce && !playing ? "Motion reduced: press Play to animate" : ""; };
  q("play").addEventListener("click", () => { playing = !playing; last = performance.now(); setBtn(); });
  q("speed").addEventListener("change", (e) => { speed = +e.target.value; });
  q("gas").addEventListener("change", (e) => { gas.visible = e.target.checked; });
  q("cz").addEventListener("change", (e) => { czGroup.visible = e.target.checked; });
  q("reset").addEventListener("click", homeCam);
  setBtn();
  updateBurden(); updateGas(0); updateChute();

  function loop(now) {
    if (!renderer.domElement.isConnected) {              // tab or mode changed: release the GPU
      ro.disconnect(); controls.dispose(); renderer.dispose(); return;
    }
    const dt = Math.min((now - last) / 1000, 0.05) * speed; last = now;
    if (playing) {
      step(dt); updateBurden(); updateChute(); updateDrops(dt); if (gas.visible) updateGas(dt);
      const fl = 0.75 + 0.25 * Math.sin(now / 90) * Math.sin(now / 37);
      raceways.forEach((g, i) => { g.material.opacity = 0.55 + 0.35 * fl * (0.8 + 0.2 * Math.sin(now / 60 + i)); });
      rLights.forEach((L) => { L.intensity = 22 + 12 * fl; });
      hmPool.material.emissiveIntensity = 0.8 + 0.15 * Math.sin(now / 500);
    }
    controls.update();
    renderer.render(scene, camera);
    requestAnimationFrame(loop);
  }
  requestAnimationFrame(loop);
}
