/* Animated illustration of burden charging and descent, driven by the model output:
   - furnace profile, tuyere level and stockline from the geometry
   - ore / coke layer thickness across the radius from the 2-D model's ore share α(ξ)
   - descent faster at the wall, v ∝ 1 + b·ξ² (b = "descent_wall"), and ∝ 1/area down the shaft
   - softening and melting of the ore from the computed solid-temperature field t(ξ, z)
   - raceway depth from the raceway model
   Time is compressed: a layer that takes hours in the furnace crosses the shaft in about 90 s. */

import { tempColor } from "./furnace.js";

const W = 660, H = 900, TOP = 140, BOT = 70;
const NX = 21;                        // points across the half radius (ξ = 0 … 1)
const ORE = "ore", COKE = "coke";

export function renderCharging(container, ov) {
  container.innerHTML = "";
  if (!ov || !ov.f2 || !ov.charge) {
    container.innerHTML = `<div class="note" style="padding:20px">Run the model to see the charging animation.</div>`;
    return;
  }
  const reduce = document.documentElement.hasAttribute("data-reduce-motion") ||
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ------------------------------------------------------------------ geometry
  const zTop = ov.z_top, zt = ov.z_tuyere, zs = ov.z_stockline;
  const k = (H - TOP - BOT) / zTop;
  const prof = ov.profile;
  const Rmax = Math.max(...prof.map((p) => p[1]));
  const cx = 70 + (Rmax + 2.2) * k;
  const X = (r) => cx + r * k;
  const Y = (z) => H - BOT - z * k;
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
  const Rs = radius(zs);
  const xis = Array.from({ length: NX }, (_, i) => i / (NX - 1));

  // ------------------------------------------------------------------ model data
  const f2 = ov.f2, ch = ov.charge;
  const alphaAt = (xi) => {                          // ring-centre values → any ξ
    const xs = f2.xi, a = ch.alpha;
    if (xi <= xs[0]) return a[0];
    if (xi >= xs[xs.length - 1]) return a[a.length - 1];
    for (let i = 1; i < xs.length; i++) if (xi <= xs[i]) {
      const w = (xi - xs[i - 1]) / (xs[i] - xs[i - 1]);
      return a[i - 1] * (1 - w) + a[i] * w;
    }
    return a[a.length - 1];
  };
  const tAt = (xi, z) => {                           // bilinear in the 2-D solid-temperature field
    const zz = f2.z, xs = f2.xi, t = f2.t;
    if (z >= zz[zz.length - 1]) return t[zz.length - 1][nearest(xs, xi)] + (z - zz[zz.length - 1]) * -40;
    if (z <= zz[0]) return t[0][nearest(xs, xi)];
    let j = 1; while (j < zz.length - 1 && zz[j] < z) j++;
    const wz = (z - zz[j - 1]) / (zz[j] - zz[j - 1]);
    let i = 1; while (i < xs.length - 1 && xs[i] < xi) i++;
    const wx = Math.min(Math.max((xi - xs[i - 1]) / (xs[i] - xs[i - 1]), 0), 1);
    const a = t[j - 1][i - 1] * (1 - wx) + t[j - 1][i] * wx;
    const b = t[j][i - 1] * (1 - wx) + t[j][i] * wx;
    return a * (1 - wz) + b * wz;
  };
  function nearest(arr, v) { let b = 0; for (let i = 1; i < arr.length; i++) if (Math.abs(arr[i] - v) < Math.abs(arr[b] - v)) b = i; return b; }
  const tSoft = ov.t_soft, tMelt = ov.t_melt;
  const bDesc = ch.descent_wall ?? 0.3;
  // the descent profile is applied at a quarter of its strength so the layers stay readable over the whole
  // shaft (a real furnace also charges a V-shaped burden surface that offsets the faster descent at the wall)
  const bVis = 0.25 * bDesc;
  const normV = (() => { let s = 0, w = 0; xis.forEach((x) => { s += (1 + bVis * x * x) * x; w += x; }); return s / w; })();
  const PAIR = 1.35;                                 // m of ore + coke at the stockline (illustrative)
  const thick = (type, xi) => PAIR * (type === ORE ? alphaAt(xi) : 1 - alphaAt(xi));

  // ------------------------------------------------------------------ canvas + controls
  const wrap = document.createElement("div");
  wrap.className = "charge-wrap";
  wrap.innerHTML = `<div class="charge-controls">
      <button type="button" class="charge-play"></button>
      <label>Speed <select class="charge-speed"><option value="0.5">0.5×</option><option value="1" selected>1×</option><option value="2">2×</option><option value="4">4×</option></select></label>
      <span class="charge-status"></span></div>`;
  const canvas = document.createElement("canvas");
  canvas.setAttribute("role", "img");
  canvas.setAttribute("aria-label", "Animated cross-section of the blast furnace: a rotating chute charges alternate ore and coke layers, which descend, soften and melt in the cohesive zone above the raceways; molten iron and slag drip into the hearth.");
  canvas.style.width = "100%"; canvas.style.maxWidth = `${W}px`; canvas.style.display = "block"; canvas.style.margin = "0 auto";
  wrap.appendChild(canvas);
  const cap = document.createElement("p");
  cap.className = "note"; cap.style.padding = "0 12px 8px";
  cap.textContent = `Illustration driven by this model run: layer thickness across the radius from the ore share α(ξ) (axis ${ch.alpha[0].toFixed(2)}, wall ${ch.alpha[ch.alpha.length - 1].toFixed(2)}), faster descent at the wall (model: 1 + ${bDesc.toFixed(2)}·ξ², drawn at reduced strength), softening at ${tSoft} °C and melting at ${tMelt} °C from the computed solid-temperature field, raceway depth ${ch.l_race.toFixed(2)} m. Time is compressed: hours of descent are shown in about 90 seconds.`;
  wrap.appendChild(cap);
  container.appendChild(wrap);
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = W * dpr; canvas.height = H * dpr;
  const ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);

  // ------------------------------------------------------------------ simulation state
  const V0 = 0.30;                                   // m/s at the stockline (compressed time)
  let bounds = [];                                   // boundary = Float64Array of z at each ξ
  let layers = [];                                   // {type, b: index of lower boundary}
  let forming = null;                                // {type, phi, h: Float64Array}
  let nextType = ORE, simT = 0;
  const drops = [];

  // fill the column flat from below the tuyeres to the stockline, then let it develop
  { let z = zt - 1.0, type = COKE; bounds.push(new Float64Array(NX).fill(z));
    while (z < zs) { const h = PAIR * (type === ORE ? 0.5 : 0.5); z += h; bounds.push(new Float64Array(NX).fill(Math.min(z, zs)));
      layers.push({ type, b: bounds.length - 2 }); type = type === ORE ? COKE : ORE; }
    nextType = layers[layers.length - 1].type === ORE ? COKE : ORE; }

  function vAt(xi, z) {
    const r = radius(Math.max(z, zt));
    return V0 * (1 + bVis * xi * xi) / normV * (Rs / r) ** 2;
  }

  function step(dt) {
    simT += dt;
    // descend every boundary except the forming layer's top (computed from its bottom)
    for (const b of bounds) for (let i = 0; i < NX; i++) b[i] -= vAt(xis[i], b[i]) * dt;
    // forming layer grows from the chute
    const top = bounds[bounds.length - 1];
    if (forming) {
      forming.phi = Math.min(1, forming.phi + dt / forming.dur);
      const base = bounds[bounds.length - 2];
      for (let i = 0; i < NX; i++) top[i] = base[i] + forming.h[i] * forming.phi;
      if (forming.phi >= 1) forming = null;
    } else {
      const mean = top.reduce((a, v) => a + v, 0) / NX;
      if (mean < zs - 0.02) {
        const h = new Float64Array(NX).map((_, i) => thick(nextType, xis[i]));
        const hMean = h.reduce((a, v) => a + v, 0) / NX;
        bounds.push(Float64Array.from(top));
        layers.push({ type: nextType, b: bounds.length - 2 });
        forming = { type: nextType, phi: 0, h, dur: Math.max(hMean / V0 * 0.9, 0.6) };
        nextType = nextType === ORE ? COKE : ORE;
      }
    }
    // consume layers that have gone below the tuyeres (burnt in the raceway / into the dead man)
    while (layers.length > 2 && Math.max(...bounds[layers[0].b + 1]) < zt - 0.6) {
      layers.shift(); bounds.shift(); layers.forEach((l) => l.b--);
    }
    // dripping metal and slag from the melting front
    if (Math.random() < dt * 6) {
      const xi = Math.random() * 0.98, sgn = Math.random() < 0.5 ? -1 : 1;
      const zm = meltZ(xi);
      if (zm) drops.push({ xi: sgn * xi, z: zm, v: 0, slag: Math.random() < 0.3 });
    }
    for (const d of drops) { d.v += 9.81 * 0.25 * dt; d.z -= d.v * dt; }
    for (let i = drops.length - 1; i >= 0; i--) if (drops[i].z < 1.9) drops.splice(i, 1);
  }

  function isoZ(xi, T) {                             // highest z where the solid reaches T
    const zz = f2.z;
    for (let j = zz.length - 1; j > 0; j--) {
      const a = tAt(xi, zz[j]), b = tAt(xi, zz[j - 1]);
      if (a < T && b >= T) return zz[j] - (T - a) / (b - a) * (zz[j] - zz[j - 1]);
    }
    return tAt(xi, zz[0]) >= T ? zz[0] : null;
  }
  const isoCache = { soft: xis.map((x) => isoZ(x, tSoft)), melt: xis.map((x) => isoZ(x, tMelt)) };
  function meltZ(xi) { const i = Math.round(xi * (NX - 1)); return isoCache.melt[i]; }
  for (let i = 0; i < 900; i++) step(0.1);           // ~90 s of descent before the first frame
  drops.length = 0;

  // ------------------------------------------------------------------ drawing
  const ORE_RGB = [140, 74, 46], COKE_RGB = [38, 38, 40], SOFT_RGB = [214, 110, 40];
  const mix = (a, b, w) => a.map((v, i) => Math.round(v * (1 - w) + b[i] * w));
  const rgb = (c, al = 1) => `rgba(${c[0]},${c[1]},${c[2]},${al})`;

  function cellColor(type, xi, z) {
    const T = tAt(xi, z);
    const heat = Math.min(Math.max((T - 300) / 1500, 0), 1);
    if (type === COKE) return rgb(mix(COKE_RGB, [150, 70, 35], 0.55 * heat));
    if (T >= tMelt) return null;                     // melted: the ore is gone, coke remains
    if (T >= tSoft) return rgb(mix(ORE_RGB, SOFT_RGB, 0.35 + 0.65 * (T - tSoft) / (tMelt - tSoft)), 0.95);
    const glow = hexToRgb(tempColor(Math.max(T, 0)));
    return rgb(mix(ORE_RGB, glow, 0.30 * heat));
  }
  function hexToRgb(c) {
    if (c.startsWith("rgb")) return c.match(/[\d.]+/g).slice(0, 3).map(Number);
    const h = c.replace("#", ""); return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
  }

  const innerPath = () => {
    const p = new Path2D();
    p.moveTo(X(prof[0][1]), Y(0));
    for (const [z, r] of prof) p.lineTo(X(r), Y(z));
    for (const [z, r] of [...prof].reverse()) p.lineTo(X(-r), Y(z));
    p.closePath(); return p;
  };
  const inner = innerPath();

  function draw(t) {
    ctx.clearRect(0, 0, W, H);
    // shell
    ctx.save();
    ctx.fillStyle = "#12161d"; ctx.fill(inner);
    ctx.clip(inner);
    // hearth: dead man coke above the pool, then slag and hot metal
    const rh = radius(0.5);
    ctx.fillStyle = "#26282c"; ctx.fillRect(X(-rh), Y(zt), 2 * rh * k, (zt - 1.9) * k);
    for (let i = 0; i < 60; i++) {                   // coke lumps of the dead man
      const rr = (Math.sin(i * 12.9898) * 0.5 + 0.5) * rh * 0.95, side = i % 2 ? 1 : -1;
      const zz = 2.0 + ((Math.sin(i * 78.233) * 0.5 + 0.5) * (zt - 2.1));
      ctx.fillStyle = "#3a3b3f"; ctx.beginPath(); ctx.arc(X(side * rr), Y(zz), 3.2, 0, 7); ctx.fill();
    }
    ctx.fillStyle = "#b88a2b"; ctx.fillRect(X(-rh), Y(1.9), 2 * rh * k, 0.6 * k);
    const pulse = 0.85 + 0.15 * Math.sin(t / 400);
    ctx.fillStyle = `rgba(255,192,74,${pulse})`; ctx.fillRect(X(-rh), Y(1.3), 2 * rh * k, 1.3 * k);

    // burden layers
    for (const L of layers) {
      const lo = bounds[L.b], hi = bounds[L.b + 1];
      for (let i = 0; i < NX - 1; i++) {
        const zMid = (lo[i] + hi[i] + lo[i + 1] + hi[i + 1]) / 4;
        if (zMid < zt - 0.2) continue;
        const col = cellColor(L.type, (xis[i] + xis[i + 1]) / 2, Math.max(zMid, zt));
        if (!col) continue;
        ctx.fillStyle = col;
        for (const s of [1, -1]) {
          const r = (xi, z) => s * xi * radius(Math.max(z, 0));
          ctx.beginPath();
          ctx.moveTo(X(r(xis[i], lo[i])), Y(lo[i]));
          ctx.lineTo(X(r(xis[i + 1], lo[i + 1])), Y(lo[i + 1]));
          ctx.lineTo(X(r(xis[i + 1], hi[i + 1])), Y(hi[i + 1]));
          ctx.lineTo(X(r(xis[i], hi[i])), Y(hi[i]));
          ctx.closePath(); ctx.fill();
        }
      }
    }
    // cohesive-zone isotherms
    ctx.setLineDash([7, 6]); ctx.lineWidth = 2; ctx.strokeStyle = "#7CFC9A";
    for (const key of ["soft", "melt"]) for (const s of [1, -1]) {
      ctx.beginPath(); let started = false;
      xis.forEach((xi, i) => { const z = isoCache[key][i]; if (z == null) return;
        const x = X(s * xi * radius(z)), y = Y(z); if (!started) { ctx.moveTo(x, y); started = true; } else ctx.lineTo(x, y); });
      ctx.stroke();
    }
    ctx.setLineDash([]);
    // raceways
    const lr = ch.l_race, rT = radius(zt);
    for (const s of [1, -1]) {
      const flick = 0.75 + 0.25 * Math.sin(t / 90 + s * 2) * Math.sin(t / 37);
      const gx = X(s * (rT - lr / 2)), gy = Y(zt);
      const g = ctx.createRadialGradient(gx, gy, 2, gx, gy, lr * k * 0.75);
      g.addColorStop(0, `rgba(255,250,210,${0.95 * flick})`); g.addColorStop(0.5, `rgba(255,190,70,${0.75 * flick})`);
      g.addColorStop(1, "rgba(255,120,30,0)");
      ctx.fillStyle = g; ctx.beginPath(); ctx.ellipse(gx, gy, lr * k * 0.6, 0.8 * k, 0, 0, 7); ctx.fill();
    }
    // droplets
    for (const d of drops) {
      ctx.fillStyle = d.slag ? "#d9a441" : "#ffd27a";
      ctx.beginPath(); ctx.arc(X(d.xi * radius(d.z)), Y(d.z), 2.2, 0, 7); ctx.fill();
    }
    ctx.restore();

    // shell outline, tuyeres and top
    ctx.lineWidth = 6; ctx.strokeStyle = "#5c6470"; ctx.stroke(inner);
    for (const s of [1, -1]) {                       // tuyere nozzles
      ctx.fillStyle = "#8a94a6"; ctx.fillRect(s > 0 ? X(rT) : X(-rT) - 26, Y(zt) - 5, 26, 10);
    }
    // throat, hopper and rotating chute
    const yS = Y(zs), yTop = Y(zTop);
    ctx.fillStyle = "#1c222c"; ctx.strokeStyle = "#5c6470"; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(cx - 70, yTop - 95); ctx.lineTo(cx + 70, yTop - 95); ctx.lineTo(cx + 14, yTop - 40);
    ctx.lineTo(cx - 14, yTop - 40); ctx.closePath(); ctx.fill(); ctx.stroke();
    ctx.fillStyle = forming ? (forming.type === ORE ? rgb(ORE_RGB) : "#3a3b3f") : "#3a3b3f";
    ctx.beginPath(); ctx.moveTo(cx - 58, yTop - 88); ctx.lineTo(cx + 58, yTop - 88); ctx.lineTo(cx + 12, yTop - 46);
    ctx.lineTo(cx - 12, yTop - 46); ctx.closePath(); ctx.fill();
    ctx.fillStyle = "#8a94a6"; ctx.fillRect(cx - 6, yTop - 40, 12, 22);
    const ang = simT * 1.6;                          // chute rotation (projected)
    const reach = forming ? Rs * (0.92 - 0.8 * forming.phi) : Rs * 0.5;
    const tipX = X(Math.sin(ang) * reach), tipY = yTop + 26;
    ctx.strokeStyle = "#aab4c3"; ctx.lineWidth = 7; ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(cx, yTop - 18); ctx.lineTo(tipX, tipY); ctx.stroke(); ctx.lineCap = "butt";
    if (forming) {                                   // falling stream onto the burden surface
      const xiS = Math.min(Math.abs(Math.sin(ang) * reach) / Rs, 1);
      const surf = bounds[bounds.length - 1][Math.round(xiS * (NX - 1))];
      ctx.fillStyle = forming.type === ORE ? rgb(ORE_RGB) : "#4a4b50";
      for (let i = 0; i < 14; i++) {
        const fy = tipY + ((t / 6 + i * 11) % (Y(surf) - tipY));
        ctx.beginPath(); ctx.arc(tipX + Math.sin(i * 3.1) * 3, fy, 2.6, 0, 7); ctx.fill();
      }
    }
    // stockline marker
    ctx.setLineDash([4, 5]); ctx.strokeStyle = "#8fb3d9"; ctx.lineWidth = 1.2;
    ctx.beginPath(); ctx.moveTo(X(-Rs) - 8, yS); ctx.lineTo(X(Rs) + 8, yS); ctx.stroke(); ctx.setLineDash([]);

    // labels on the right
    const lx = X(Rmax) + 40;
    ctx.font = "600 13px Inter, system-ui, sans-serif"; ctx.textBaseline = "middle";
    const label = (text, sub, ax, ay, ly, color = "#e8ebf0") => {
      ctx.strokeStyle = "rgba(200,210,225,0.55)"; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(lx - 6, ly); ctx.stroke();
      ctx.fillStyle = color; ctx.fillText(text, lx, ly);
      if (sub) { ctx.font = "12px Inter, system-ui, sans-serif"; ctx.fillStyle = "#8a94a6"; ctx.fillText(sub, lx, ly + 16);
        ctx.font = "600 13px Inter, system-ui, sans-serif"; }
    };
    label("Rotating chute", forming ? `charging ${forming.type}` : "waiting", tipX, tipY, yTop - 40);
    label("Stockline", `${zs.toFixed(1)} m`, X(Rs), yS, yS + 22, "#8fb3d9");
    const zOre = zs - 4;
    label("Ore layer", "sinter, pellet, lump", X(0.7 * radius(zOre)), Y(zOre), Y(zOre) - 8, "#d49a7a");
    label("Coke layer", "keeps the bed open to gas", X(0.45 * radius(zOre - 1)), Y(zOre - 1), Y(zOre - 1) + 34, "#b6bcc6");
    const zc = isoCache.soft[Math.round(0.6 * (NX - 1))] ?? zt + 6;
    label("Cohesive zone", "ore softens, then melts", X(0.6 * radius(zc)), Y(zc), Y(zc), "#7CFC9A");
    label("Raceway", `depth ${lr.toFixed(2)} m`, X(rT - lr / 2), Y(zt), Y(zt) - 10, "#ffd27a");
    label("Dead man and hearth", "coke bed, slag, hot metal", X(rh * 0.5), Y(2.2), Y(1.6), "#ffc04a");
  }

  // ------------------------------------------------------------------ loop
  const btn = wrap.querySelector(".charge-play"), speedSel = wrap.querySelector(".charge-speed");
  const status = wrap.querySelector(".charge-status");
  let playing = !reduce, last = performance.now(), speed = 1;
  const setBtn = () => { btn.textContent = playing ? "❚❚ Pause" : "▶ Play"; status.textContent = reduce && !playing ? "Motion reduced: press Play to animate" : ""; };
  btn.addEventListener("click", () => { playing = !playing; last = performance.now(); setBtn(); if (playing) requestAnimationFrame(loop); });
  speedSel.addEventListener("change", () => { speed = +speedSel.value; });
  setBtn();
  function loop(now) {
    if (!canvas.isConnected) return;               // tab or mode changed: stop
    const dt = Math.min((now - last) / 1000, 0.05) * speed;
    last = now;
    if (playing) { step(dt); }
    draw(now);
    if (playing) requestAnimationFrame(loop);
  }
  draw(performance.now());
  if (playing) requestAnimationFrame(loop);
}
