/* NEURAL CORTEX visualisation prototype.
 *
 * Raw WebGL, no third-party libraries. What is real and what is decoration:
 *   REAL        agent nodes, their division colour, configuration status,
 *               relationship lines, counts in the side panel (all from /api).
 *   ILLUSTRATIVE the ambient particle cloud and its slow drift.
 *   NOT SHOWN   live activity, messages, task progress: there is no runtime yet.
 */
"use strict";

const TARGET = 250;
const GRID_PER_ROW = 10;
const N_AMBIENT = 14000;
const $ = (s) => document.querySelector(s);

// ------------------------------------------------------------------ math
const V = {
  sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]],
  cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  norm: (a) => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; },
  dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2],
};
function perspective(fovy, aspect, near, far) {
  const f = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
  return [f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) * nf, -1, 0, 0, 2 * far * near * nf, 0];
}
function lookAt(eye, center, up) {
  const z = V.norm(V.sub(eye, center)), x = V.norm(V.cross(up, z)), y = V.cross(z, x);
  return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0,
    -V.dot(x, eye), -V.dot(y, eye), -V.dot(z, eye), 1];
}
function mul(a, b) { // column-major a*b
  const o = new Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
    let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k]; o[c * 4 + r] = s;
  }
  return o;
}
function hex(c) { const n = parseInt(c.slice(1), 16); return [(n >> 16) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255]; }
function rand(seed) { // deterministic PRNG (mulberry32)
  let t = seed >>> 0;
  return () => { t += 0x6D2B79F5; let r = Math.imul(t ^ (t >>> 15), 1 | t);
    r ^= r + Math.imul(r ^ (r >>> 7), 61 | r); return ((r ^ (r >>> 14)) >>> 0) / 4294967296; };
}

// ------------------------------------------------------------- geometry
// Brain-like surface: wide ellipsoid with a longitudinal groove on top and
// gentle gyri folding. Used by both the decorative cloud and the node slots.
function brainSurface(d) {
  let [x, y, z] = d;
  const fold = 1 + 0.045 * Math.sin(9 * Math.atan2(z, x)) * Math.sin(7 * Math.acos(Math.max(-1, Math.min(1, y))));
  let p = [x * 1.2 * fold, y * 1.0 * fold, z * 1.65 * fold];
  if (p[1] > 0) p[1] -= 0.32 * Math.exp(-(p[0] * p[0]) / 0.03) * p[1];
  p[1] += 0.25;
  return p;
}
function fibSphere(n, i) {
  const y = 1 - (i + 0.5) / n * 2, r = Math.sqrt(1 - y * y), th = i * 2.399963229728653;
  return [Math.cos(th) * r, y, Math.sin(th) * r];
}
// Region centre on the cortex for each division (unit directions).
const REGION = {
  SHARED: [0, 1, 0.05], SOFTWARE: [-0.75, 0.35, 0.55], RESEARCH: [0.75, 0.35, 0.55],
  SOCIAL: [-0.85, 0.2, -0.5], DATA: [0.85, 0.2, -0.5], GEO: [-0.3, 0.55, -0.85],
  SECURITY: [0.3, 0.55, -0.85], KNOWLEDGE: [0, 0.35, 0.95],
};

// ----------------------------------------------------------------- state
const S = {
  divisions: [], divByKey: {}, agents: [], rels: [], summary: null,
  nodes: [],            // {kind:'agent'|'empty', agent?, slot, pos, target, color, size, alpha}
  view: "cortex", hidden: new Set(), selected: null, hover: null,
  yaw: 1.15, pitch: 0.22, dist: 6.2, distTarget: 6.2, auto: true, allLabels: false, showArchived: false,
  token: sessionStorage.getItem("nc-token") || "", creator: false,
  mvp: null, W: 1, H: 1, t0: performance.now(),
  // Live data from the stub runtime (/api/activity). Empty when no runtime is attached.
  act: { connected: false, states: {}, msgs: [], tasks: [], events: [], cursor: 0, offset: 0, rt: {} },
  health: null,
};

// -------------------------------------------------------------------- GL
const canvas = $("#gl");
const gl = canvas.getContext("webgl", { antialias: true, alpha: false });
if (!gl) { document.body.textContent = "WebGL non disponibile in questo browser."; throw new Error("no webgl"); }
const VS = `
attribute vec3 aPos; attribute vec4 aColor; attribute float aSize; attribute float aSeed;
uniform mat4 uMVP; uniform float uScale; uniform float uTime; uniform float uJitter;
varying vec4 vColor;
void main(){
  vec3 p = aPos + uJitter * vec3(sin(uTime*0.6+aSeed*12.9), cos(uTime*0.5+aSeed*7.3), sin(uTime*0.4+aSeed*3.1));
  gl_Position = uMVP * vec4(p, 1.0);
  gl_PointSize = max(1.0, aSize * uScale / gl_Position.w);
  vColor = aColor;
}`;
const FS = `
precision mediump float; varying vec4 vColor; uniform float uLine;
void main(){
  if (uLine > 0.5) { gl_FragColor = vec4(vColor.rgb * vColor.a, 1.0); return; }
  float d = length(gl_PointCoord - 0.5);
  float glow = pow(smoothstep(0.5, 0.0, d), 1.8);
  float core = smoothstep(0.16, 0.0, d);
  gl_FragColor = vec4((vColor.rgb * glow + vec3(core) * 0.55) * vColor.a, 1.0);
}`;
function shader(type, src) {
  const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
  return s;
}
const prog = gl.createProgram();
gl.attachShader(prog, shader(gl.VERTEX_SHADER, VS));
gl.attachShader(prog, shader(gl.FRAGMENT_SHADER, FS));
gl.linkProgram(prog);
gl.useProgram(prog);
const A = {}, U = {};
for (const n of ["aPos", "aColor", "aSize", "aSeed"]) A[n] = gl.getAttribLocation(prog, n);
for (const n of ["uMVP", "uScale", "uTime", "uJitter", "uLine"]) U[n] = gl.getUniformLocation(prog, n);

function makeBatch(n) {
  return { n, pos: new Float32Array(n * 3), col: new Float32Array(n * 4), size: new Float32Array(n),
    seed: new Float32Array(n), buf: { pos: gl.createBuffer(), col: gl.createBuffer(), size: gl.createBuffer(), seed: gl.createBuffer() } };
}
function upload(b, which) {
  const put = (buf, data) => { gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW); };
  if (!which || which.includes("pos")) put(b.buf.pos, b.pos);
  if (!which || which.includes("col")) put(b.buf.col, b.col);
  if (!which || which.includes("size")) put(b.buf.size, b.size);
  if (!which || which.includes("seed")) put(b.buf.seed, b.seed);
}
function bind(b, count) {
  const at = (loc, buf, size) => { gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0); };
  at(A.aPos, b.buf.pos, 3); at(A.aColor, b.buf.col, 4); at(A.aSize, b.buf.size, 1); at(A.aSeed, b.buf.seed, 1);
  return count;
}

// ------------------------------------------------- ambient (illustrative)
const amb = makeBatch(N_AMBIENT);
const ambCur = new Float32Array(N_AMBIENT * 3);
const ambDir = [];   // stable random direction + shell factor per particle
(function initAmbient() {
  const r = rand(7);
  for (let i = 0; i < N_AMBIENT; i++) {
    const u = r() * 2 - 1, th = r() * Math.PI * 2, s = Math.sqrt(1 - u * u);
    ambDir.push({ d: [s * Math.cos(th), u, s * Math.sin(th)], shell: 0.78 + 0.22 * Math.sqrt(r()), r1: r(), r2: r(), r3: r() });
    amb.seed[i] = r(); amb.size[i] = 0.22 + r() * 0.5;
  }
})();
function nearestDivision(d) {
  let best = "SHARED", bd = -2;
  for (const k in REGION) { const v = V.dot(d, V.norm(REGION[k])); if (v > bd) { bd = v; best = k; } }
  return best;
}
function ambientTargets() {
  const out = new Float32Array(N_AMBIENT * 3);
  const keys = S.divisions.map((d) => d.key);
  const clusters = divisionClusters();
  for (let i = 0; i < N_AMBIENT; i++) {
    const p = ambDir[i]; let pos, divKey;
    if (S.view === "cortex") {
      if (i < N_AMBIENT * 0.13) { // brainstem + spinal trail
        const t = p.r1, ang = p.r2 * Math.PI * 2, rad = (0.32 - 0.24 * t) * Math.sqrt(p.r3);
        pos = [Math.cos(ang) * rad, -0.55 - t * 2.6, -0.35 - 0.25 * t + Math.sin(ang) * rad];
        divKey = null;
      } else if (i < N_AMBIENT * 0.2) { // cerebellum
        const d = p.d; pos = [d[0] * 0.75, -0.65 + d[1] * 0.38, -0.95 + d[2] * 0.45]; divKey = null;
      } else {
        const s = brainSurface(p.d); pos = [s[0] * p.shell, (s[1] - 0.25) * p.shell + 0.25, s[2] * p.shell];
        divKey = nearestDivision(p.d);
      }
    } else if (S.view === "divisions") {
      const c = clusters[i % clusters.length];
      const rr = c.r * 1.08 * Math.cbrt(p.r1);
      pos = [c.c[0] + p.d[0] * rr, c.c[1] + p.d[1] * rr, c.c[2] + p.d[2] * rr]; divKey = c.key;
    } else { // grid: flat coloured tiles behind each division row
      const rows = gridRows(); const row = rows[i % rows.length];
      pos = [row.x0 + p.r1 * row.w, row.y - 0.08 + p.r2 * 0.16, -0.25 - p.r3 * 0.05]; divKey = row.key;
    }
    out.set(pos, i * 3);
    const base = divKey && S.divByKey[divKey] ? hex(S.divByKey[divKey].color) : [0.55, 0.6, 0.75];
    const tint = 0.55 + 0.45 * p.r2, a = S.hidden.has(divKey) ? 0.04 : (divKey ? 0.5 : 0.42);
    amb.col.set([base[0] * tint + 0.1, base[1] * tint + 0.1, base[2] * tint + 0.12, a], i * 4);
  }
  if (!keys.length) return out;
  return out;
}
let ambTarget = new Float32Array(N_AMBIENT * 3);
upload(amb);

// -------------------------------------------------- layout of real nodes
function visibleAgents() { return S.agents.filter((a) => S.showArchived || a.status !== "ARCHIVED"); }
function divisionClusters() {
  const divs = S.divisions.length ? S.divisions : [];
  const counts = {}; for (const a of visibleAgents()) counts[a.division] = (counts[a.division] || 0) + 1;
  const empty = Math.max(0, TARGET - visibleAgents().filter((a) => a.status !== "ARCHIVED").length);
  const out = divs.map((d, i) => {
    const ang = (i / divs.length) * Math.PI * 2 + Math.PI / 2;
    return { key: d.key, c: [Math.cos(ang) * 3.4, Math.sin(ang) * 2.3, 0], r: 0.32 + Math.sqrt((counts[d.key] || 0) + 2) * 0.13 };
  });
  out.push({ key: "__EMPTY", c: [0, 0, 0], r: 0.3 + Math.sqrt(empty + 2) * 0.07 });
  return out;
}
function gridRows() {
  const rows = []; let y = 1.6;
  for (const d of S.divisions) {
    const n = visibleAgents().filter((a) => a.division === d.key).length;
    const lines = Math.max(1, Math.ceil(n / GRID_PER_ROW));
    rows.push({ key: d.key, y, x0: -2.4, w: 4.8, lines }); y -= 0.12 + 0.36 * lines;
  }
  rows.push({ key: "__EMPTY", y, x0: -2.4, w: 4.8, lines: 1 });
  return rows;
}
function buildNodes() {
  const agents = visibleAgents();
  const live = agents.filter((a) => a.status !== "ARCHIVED").length;
  const empty = Math.max(0, TARGET - live);
  const old = new Map(S.nodes.map((n) => [n.agent ? n.agent.id : "e" + n.slot, n]));
  const nodes = [];
  // Cortex slots: TARGET (+ archived overflow) fibonacci points on the upper surface.
  const nSlots = Math.max(TARGET, agents.length);
  const slots = []; for (let i = 0; i < nSlots; i++) { const d = fibSphere(nSlots * 1.25, i); if (slots.length < nSlots) slots.push(d); }
  const taken = new Array(slots.length).fill(false);
  const claim = (dir) => { let b = -1, bd = -9; for (let i = 0; i < slots.length; i++) if (!taken[i]) { const v = V.dot(slots[i], dir); if (v > bd) { bd = v; b = i; } } taken[b] = true; return b; };
  const sorted = [...agents].sort((a, b) => (a.created_at + a.id).localeCompare(b.created_at + b.id));
  for (const a of sorted) {
    const slot = claim(V.norm(REGION[a.division] || [0, 1, 0]));
    const prev = old.get(a.id);
    nodes.push({ kind: "agent", agent: a, slot, pos: prev ? prev.pos : brainSurface(slots[slot]) });
  }
  let k = 0;
  for (let i = 0; i < slots.length && k < empty; i++) if (!taken[i]) {
    const prev = old.get("e" + k);
    nodes.push({ kind: "empty", slot: i, idx: k, pos: prev ? prev.pos : brainSurface(slots[i]) }); k++;
  }
  S.nodes = nodes; S.slots = slots;
  layoutNodes();
}
function layoutNodes() {
  const clusters = divisionClusters(), byKey = Object.fromEntries(clusters.map((c) => [c.key, c]));
  const perDiv = {}; const rows = Object.fromEntries(gridRows().map((r) => [r.key, r]));
  const emptyCount = S.nodes.filter((n) => n.kind === "empty").length;
  for (const n of S.nodes) {
    const key = n.kind === "agent" ? n.agent.division : "__EMPTY";
    const i = (perDiv[key] = (perDiv[key] || 0) + 1) - 1;
    const total = n.kind === "agent" ? S.nodes.filter((m) => m.agent && m.agent.division === key).length : emptyCount;
    if (S.view === "cortex") {
      const s = brainSurface(S.slots[n.slot]); n.target = [s[0] * 1.02, (s[1] - 0.25) * 1.02 + 0.25, s[2] * 1.02];
    } else if (S.view === "divisions") {
      const c = byKey[key], d = fibSphere(Math.max(total, 1), i);
      n.target = [c.c[0] + d[0] * c.r, c.c[1] + d[1] * c.r, c.c[2] + d[2] * c.r];
    } else {
      const r = rows[key];
      if (key === "__EMPTY") n.target = [r.x0 + (i % 25) * 0.19 + 0.1, r.y - Math.floor(i / 25) * 0.19, 0];
      else n.target = [r.x0 + (i % GRID_PER_ROW) * (4.6 / (GRID_PER_ROW - 1)) + 0.1, r.y - Math.floor(i / GRID_PER_ROW) * 0.36, 0];
    }
  }
}

const nodeBatch = makeBatch(TARGET * 2);
const edgeBatch = makeBatch(4000);
const msgBatch = makeBatch(2000);
const pulseBatch = makeBatch(500);
upload(nodeBatch); upload(edgeBatch); upload(msgBatch); upload(pulseBatch);
const MSG_TTL = 10, PULSE_S = 1.4;
const MSG_COLOR = { task: [0.75, 0.9, 1], result: [0.5, 1, 0.6], error: [1, 0.3, 0.25],
  finding: [1, 0.85, 0.4], objection: [1, 0.6, 0.2], proposal: [0.9, 0.6, 1], status: [0.8, 0.8, 0.8] };

function neighbours(id) {
  const s = new Set();
  for (const r of S.rels) { if (r.source === id) s.add(r.target); if (r.target === id) s.add(r.source); }
  return s;
}
function nodeStyle(n, nb) {
  if (n.kind === "empty") return { c: [0.32, 0.34, 0.38], a: S.hidden.has("__EMPTY") ? 0.05 : 0.5, s: 5 };
  const a = n.agent, base = hex((S.divByKey[a.division] || { color: "#ffffff" }).color);
  let c = base, al = 1, s = 13;
  if (a.status === "DRAFT") { c = base.map((v) => v * 0.5); s = 10; }
  if (a.status === "TESTING") { c = base.map((v) => v * 0.75); s = 11; }
  if (a.status === "SUSPENDED") { c = [1, 0.72, 0.3]; s = 11; }
  if (a.status === "ARCHIVED") { c = [0.4, 0.4, 0.4]; al = 0.35; s = 7; }
  if (a.organisational_role) s += 5;
  const rs = S.act.connected ? S.act.states[a.id] : undefined;   // real runtime state
  if (rs === "active") { c = base.map((v) => Math.min(1, v * 1.25)); s += 4 + 3 * Math.sin(performance.now() / 160); }
  else if (rs === "idle") { c = base; }
  else if (rs === "error") { c = [1, 0.22, 0.2]; s += 3; }
  else if (rs === "stopped") { c = [0.45, 0.55, 0.75]; }
  if (S.hidden.has(a.division)) al = 0.06;
  if (S.wave && a.wave !== S.wave) al *= 0.12;
  if (S.selected) {
    if (S.selected === a.id) { c = [1, 1, 1]; s += 9; }
    else if (!nb.has(a.id)) al *= 0.35;
  }
  if (S.hover === a.id) s += 5;
  return { c, a: al, s };
}

// --------------------------------------------------------------- render
function resize() {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  S.W = canvas.clientWidth; S.H = canvas.clientHeight;
  canvas.width = Math.floor(S.W * dpr); canvas.height = Math.floor(S.H * dpr);
  gl.viewport(0, 0, canvas.width, canvas.height); S.dpr = dpr;
}
window.addEventListener("resize", resize);

let last = performance.now();
function frame(now) {
  const dt = Math.min(0.05, (now - last) / 1000); last = now;
  const t = (now - S.t0) / 1000;
  if (S.auto && !drag) S.yaw += dt * 0.08;
  S.dist += (S.distTarget - S.dist) * Math.min(1, dt * 6);

  // ease ambient + nodes towards targets
  const k = Math.min(1, dt * 2.6);
  for (let i = 0; i < ambCur.length; i++) ambCur[i] += (ambTarget[i] - ambCur[i]) * k;
  amb.pos.set(ambCur);
  for (const n of S.nodes) for (let j = 0; j < 3; j++) n.pos[j] += (n.target[j] - n.pos[j]) * k;

  const eye = [Math.sin(S.yaw) * Math.cos(S.pitch) * S.dist, Math.sin(S.pitch) * S.dist, Math.cos(S.yaw) * Math.cos(S.pitch) * S.dist];
  const center = S.view === "cortex" ? [0, -0.2, 0] : S.view === "grid" ? [0, gridCenterY(), 0] : [0, 0, 0];
  const e2 = [eye[0] + center[0], eye[1] + center[1], eye[2] + center[2]];
  S.mvp = mul(perspective(0.85, S.W / S.H, 0.05, 100), lookAt(e2, center, [0, 1, 0]));

  gl.clearColor(0, 0, 0, 1); gl.clear(gl.COLOR_BUFFER_BIT);
  gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE); gl.disable(gl.DEPTH_TEST);
  gl.uniformMatrix4fv(U.uMVP, false, new Float32Array(S.mvp));
  gl.uniform1f(U.uScale, S.H * S.dpr * 0.06); gl.uniform1f(U.uTime, t);

  // ambient (illustrative)
  upload(amb, ["pos", "col"]);
  gl.uniform1f(U.uJitter, 0.025); gl.uniform1f(U.uLine, 0);
  gl.drawArrays(gl.POINTS, 0, bind(amb, N_AMBIENT));

  // edges (configured relationships)
  const idx = new Map(); S.nodes.forEach((n, i) => n.agent && idx.set(n.agent.id, i));
  const nb = S.selected ? neighbours(S.selected) : new Set();
  let e = 0;
  for (const r of S.rels) {
    const a = idx.get(r.source), b = idx.get(r.target);
    if (a === undefined || b === undefined || e >= 1998) continue;
    const na = S.nodes[a], nbb = S.nodes[b];
    if (S.hidden.has(na.agent.division) && S.hidden.has(nbb.agent.division)) continue;
    const hot = S.selected && (r.source === S.selected || r.target === S.selected);
    const ca = hex(S.divByKey[na.agent.division].color), cb = hex(S.divByKey[nbb.agent.division].color);
    const al = S.selected ? (hot ? 0.9 : 0.06) : 0.28;
    edgeBatch.pos.set(na.pos, e * 3); edgeBatch.col.set([...ca, al], e * 4); e++;
    edgeBatch.pos.set(nbb.pos, e * 3); edgeBatch.col.set([...cb, al], e * 4); e++;
  }
  if (e) {
    upload(edgeBatch, ["pos", "col"]);
    gl.uniform1f(U.uJitter, 0); gl.uniform1f(U.uLine, 1);
    gl.drawArrays(gl.LINES, 0, bind(edgeBatch, e));
  }

  // live message pathways (real messages from the stub runtime)
  let pe = 0, pp = 0;
  if (S.act.connected && S.act.msgs.length) {
    const nowS = Date.now() / 1000 + S.act.offset;
    for (const m of S.act.msgs) {
      const age = nowS - m.created_at;
      const a = idx.get(m.sender), b = idx.get(m.recipient);
      if (age > MSG_TTL || a === undefined || b === undefined || pe >= 1998) continue;
      const pa = S.nodes[a].pos, pb = S.nodes[b].pos, col = MSG_COLOR[m.type] || [1, 1, 1];
      const al = 0.95 * (1 - age / MSG_TTL);
      msgBatch.pos.set(pa, pe * 3); msgBatch.col.set([...col, al], pe * 4); pe++;
      msgBatch.pos.set(pb, pe * 3); msgBatch.col.set([...col, al], pe * 4); pe++;
      if (age < PULSE_S && pp < 500) {               // one pulse = one stored message
        const f = Math.max(0, age) / PULSE_S;
        pulseBatch.pos.set([pa[0] + (pb[0] - pa[0]) * f, pa[1] + (pb[1] - pa[1]) * f, pa[2] + (pb[2] - pa[2]) * f], pp * 3);
        pulseBatch.col.set([...col, 1], pp * 4); pulseBatch.size[pp] = 9; pp++;
      }
    }
  }
  if (pe) {
    upload(msgBatch, ["pos", "col"]);
    gl.uniform1f(U.uJitter, 0); gl.uniform1f(U.uLine, 1);
    gl.drawArrays(gl.LINES, 0, bind(msgBatch, pe));
  }

  // nodes (real)
  S.nodes.forEach((n, i) => {
    const st = nodeStyle(n, nb);
    nodeBatch.pos.set(n.pos, i * 3); nodeBatch.col.set([...st.c, st.a], i * 4); nodeBatch.size[i] = st.s;
  });
  upload(nodeBatch, ["pos", "col", "size"]);
  gl.uniform1f(U.uJitter, 0); gl.uniform1f(U.uLine, 0);
  gl.drawArrays(gl.POINTS, 0, bind(nodeBatch, S.nodes.length));

  if (pp) {
    upload(pulseBatch, ["pos", "col", "size"]);
    gl.uniform1f(U.uJitter, 0); gl.uniform1f(U.uLine, 0);
    gl.drawArrays(gl.POINTS, 0, bind(pulseBatch, pp));
  }

  drawLabels(nb);
  requestAnimationFrame(frame);
}
function gridCenterY() {
  const r = gridRows(), empty = S.nodes.filter((n) => n.kind === "empty").length;
  return (r[0].y + r[r.length - 1].y - Math.ceil(empty / 25) * 0.19) / 2;
}

function project(p) {
  const m = S.mvp, x = m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], y = m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13],
    w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15];
  if (w <= 0.01) return null;
  return [(x / w * 0.5 + 0.5) * S.W, (1 - (y / w * 0.5 + 0.5)) * S.H, w];
}

// --------------------------------------------------------------- labels
const labelsEl = $("#labels"); const labelPool = new Map();
function label(key, text, cls) {
  let el = labelPool.get(key);
  if (!el) { el = document.createElement("div"); labelsEl.appendChild(el); labelPool.set(key, el); }
  el.className = "lbl " + (cls || ""); if (el.textContent !== text) el.textContent = text;
  return el;
}
function drawLabels(nb) {
  const used = new Set(), want = [];
  const place = (key, text, cls, p, prio) => { const s = project(p); if (s) want.push({ key, text, cls, s, prio }); };
  for (const n of S.nodes) {
    if (n.kind !== "agent") continue;
    const id = n.agent.id;
    const show = S.allLabels || S.hover === id || S.selected === id || nb.has(id) || n.agent.organisational_role && S.view !== "grid";
    const prio = S.selected === id ? 0 : S.hover === id ? 1 : n.agent.organisational_role ? 3 : 4;
    if (show && !S.hidden.has(n.agent.division)) place(id, n.agent.name, S.selected === id ? "sel" : "", n.pos, prio);
  }
  if (S.view !== "cortex") {
    const clusters = S.view === "divisions" ? divisionClusters() : gridRows();
    for (const c of clusters) {
      const name = c.key === "__EMPTY" ? `Slot liberi: ${S.nodes.filter((n) => n.kind === "empty").length}` : S.divByKey[c.key].name;
      const p = S.view === "divisions" ? [c.c[0], c.c[1] - c.r - 0.28, 0] : [c.x0 - 0.55, c.y, 0];
      place("div:" + c.key, name, "div", p, 2);
    }
  }
  // Collision avoidance: higher-priority labels keep their place; others move up or down
  // in label-height steps, and are hidden if no free slot is close (never the selected one).
  want.sort((a, b) => a.prio - b.prio);
  const boxes = [];
  const hits = (r) => boxes.some((b) => r.x < b.x + b.w && b.x < r.x + r.w && r.y < b.y + b.h && b.y < r.y + r.h);
  for (const w of want) {
    const el = label(w.key, w.text, w.cls);
    const bw = el.offsetWidth + 4, bh = el.offsetHeight + 2;
    let dy = 0, ok = false;
    for (const k of [0, -1, 1, -2, 2, -3, 3]) {
      const r = { x: w.s[0] - bw / 2, y: w.s[1] - 1.35 * bh + k * bh, w: bw, h: bh };
      if (!hits(r)) { dy = k * bh; boxes.push(r); ok = true; break; }
    }
    if (!ok && w.prio > 0) continue;
    el.style.left = w.s[0] + "px"; el.style.top = (w.s[1] + dy) + "px"; used.add(w.key);
  }
  for (const [k, el] of labelPool) if (!used.has(k)) { el.remove(); labelPool.delete(k); }
}

// ------------------------------------------------------------ interaction
let drag = null;
canvas.addEventListener("pointerdown", (e) => { drag = { x: e.clientX, y: e.clientY, moved: 0 }; canvas.setPointerCapture(e.pointerId); });
canvas.addEventListener("pointermove", (e) => {
  if (drag) {
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.moved += Math.abs(dx) + Math.abs(dy);
    S.yaw -= dx * 0.006; S.pitch = Math.max(-1.3, Math.min(1.3, S.pitch + dy * 0.006));
    drag.x = e.clientX; drag.y = e.clientY;
  } else {
    const n = pick(e.clientX, e.clientY); S.hover = n && n.agent ? n.agent.id : null;
  }
});
canvas.addEventListener("pointerup", (e) => {
  if (drag && drag.moved < 5) { const n = pick(e.clientX, e.clientY); select(n); }
  drag = null;
});
canvas.addEventListener("wheel", (e) => { e.preventDefault(); S.distTarget = Math.max(1.6, Math.min(22, S.distTarget * Math.exp(e.deltaY * 0.001))); }, { passive: false });
function pick(x, y) {
  let best = null, bd = 14;
  for (const n of S.nodes) {
    if (n.agent && S.hidden.has(n.agent.division)) continue;
    const s = project(n.pos); if (!s) continue;
    const d = Math.hypot(s[0] - x, s[1] - y); if (d < bd) { bd = d; best = n; }
  }
  return best;
}

function setView(v) {
  S.view = v; for (const b of document.querySelectorAll("#views button")) b.classList.toggle("on", b.dataset.view === v);
  S.distTarget = v === "cortex" ? 6.2 : v === "divisions" ? 10.5 : 7.5;
  if (v !== "cortex") { S.yaw = 0; S.pitch = 0; S.auto = false; $("#autoRotate").checked = false; }
  layoutNodes(); ambTarget = ambientTargets();
}
document.querySelectorAll("#views button").forEach((b) => b.addEventListener("click", () => setView(b.dataset.view)));
$("#allLabels").addEventListener("change", (e) => { S.allLabels = e.target.checked; });
$("#autoRotate").addEventListener("change", (e) => { S.auto = e.target.checked; });
$("#showArchived").addEventListener("change", (e) => { S.showArchived = e.target.checked; buildNodes(); ambTarget = ambientTargets(); });
$("#closeRight").addEventListener("click", () => select(null));
document.querySelectorAll("#waves button").forEach((b) => b.addEventListener("click", () => {
  S.wave = Number(b.dataset.wave) || 0;
  for (const x of document.querySelectorAll("#waves button")) x.classList.toggle("on", x === b);
}));

// ------------------------------------------------------------ side panels
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
function renderSystem() {
  const s = S.summary; if (!s) return;
  const t = $("#sysTable"); t.replaceChildren();
  const row = (k, v, na) => { const tr = el("tr"); tr.append(el("td", "", k), el("td", na ? "na" : "", v)); t.append(tr); };
  row("Obiettivo agenti", String(s.target));
  row("Configurati", `${s.configured} / ${s.target}`);
  row("Bozza (draft)", String(s.by_status.DRAFT));
  row("In test", String(s.by_status.TESTING));
  row("Attivi (configurazione)", String(s.by_status.ACTIVE));
  row("Sospesi", String(s.by_status.SUSPENDED));
  row("Archiviati", String(s.by_status.ARCHIVED));
  const r = s.runtime || {};
  if (r.connected) {
    row("Capacità directory", String(r.capacity));
    row("Attivi (runtime stub)", String(r.active_agents));
    row("Concorrenti ora", `${r.concurrent_agents} / max ${r.max_concurrency}`);
  } else row("Concorrenti (runtime)", "n/d", true);
  row("Coordinatore", s.coordinator ? "assegnato" : "NESSUNO", !s.coordinator);
  row("Ledger audit", S.ledgerOk === undefined ? "…" : S.ledgerOk ? `integro (${s.ledger.entries})` : "ALTERATO", S.ledgerOk === false);
  row("Ondata 1 / 2 / 3 / 4", ["1", "2", "3", "4"].map((w) => s.by_wave[w]).join(" / "));
  const m = S.models || {};
  if (m.policy) {
    row("API a pagamento", m.policy.paid_enabled ? `attive · budget €${m.policy.monthly_budget_eur}` : "disattivate · nessun budget", !m.policy.paid_enabled);
    row("Modelli registrati", String(m.models.length));
    row("Spesa del mese (stima)", `€${m.usage.spent_eur.toFixed(2)} · proiezione €${m.usage.projected_month_eur.toFixed(2)}`);
  }
  if (S.cusage) row("Tuo uso (stima dal ledger)", `${S.cusage.estimated_active_hours} h · ${S.cusage.sessions} sessioni · ${S.cusage.active_days} giorni`);
  $("#hudData").textContent = `DIRECTORY: ${s.configured} agenti configurati · obiettivo ${s.target}`;
}
function renderDivisions() {
  const ul = $("#divList"); ul.replaceChildren();
  const items = [...S.divisions.map((d) => ({ key: d.key, name: d.name, color: d.color })), { key: "__EMPTY", name: "Slot non configurati", color: "#444" }];
  for (const d of items) {
    const n = d.key === "__EMPTY" ? S.nodes.filter((x) => x.kind === "empty").length : visibleAgents().filter((a) => a.division === d.key).length;
    const li = el("li", S.hidden.has(d.key) ? "off" : ""); const sw = el("i", "sw"); sw.style.background = d.color;
    li.append(sw, el("span", "", d.name), el("span", "n", String(n)));
    li.addEventListener("click", () => { S.hidden.has(d.key) ? S.hidden.delete(d.key) : S.hidden.add(d.key); renderDivisions(); ambTarget = ambientTargets(); });
    ul.append(li);
  }
}
const STATUS_IT = { DRAFT: "bozza", TESTING: "in test", ACTIVE: "attivo", SUSPENDED: "sospeso", ARCHIVED: "archiviato" };
const NEXT = { DRAFT: ["TESTING", "ARCHIVED"], TESTING: ["DRAFT", "ACTIVE", "ARCHIVED"], ACTIVE: ["SUSPENDED", "ARCHIVED"], SUSPENDED: ["TESTING", "ACTIVE", "ARCHIVED"], ARCHIVED: [] };
async function select(n) {
  if (!n) { S.selected = null; $("#right").classList.add("hidden"); return; }
  $("#right").classList.remove("hidden");
  const p = $("#profile"); p.replaceChildren(); $("#history").replaceChildren(); $("#creator").classList.add("hidden");
  if (n.kind === "empty") {
    S.selected = null;
    p.append(el("div", "name", "Slot non configurato"),
      el("div", "desc", `Posizione libera ${n.idx + 1} di ${Math.max(0, TARGET - S.summary.configured)}. Nessun agente esiste qui: il creatore può crearlo dalla Directory.`));
    return;
  }
  const a = n.agent; S.selected = a.id;
  const div = S.divByKey[a.division];
  p.append(el("div", "h", div ? div.name : a.division));
  const nm = el("div", "name", a.name); p.append(nm);
  p.append(el("div", "id", a.id));
  p.append(el("div", "desc", a.description || "—"));
  const kv = el("table", "kv");
  const row = (k, v) => { const tr = el("tr"); tr.append(el("td", "", k), el("td", "", v)); kv.append(tr); };
  row("Specializzazione", a.specialisation || "—"); row("Stato", STATUS_IT[a.status] || a.status);
  row("Permesso massimo", a.permission_level);
  if (a.proposal_scope.length) row("Può proporre", a.proposal_scope.join(", "));
  row("Ruolo", a.organisational_role || "—"); row("Ondata", a.wave ? String(a.wave) : "—");
  row("Stile", a.communication_style); row("Modello", a.model);
  row("Versione profilo", String(a.version)); row("Origine", a.source);
  row("Creato", a.created_at.slice(0, 10)); row("Aggiornato", a.updated_at.slice(0, 19).replace("T", " "));
  p.append(kv);
  if (a.capabilities.length) { p.append(el("div", "h", "Capacità")); p.append(el("div", "desc", a.capabilities.join(", "))); }
  if (a.permitted_tools.length) { p.append(el("div", "h", "Strumenti permessi")); p.append(el("div", "desc", a.permitted_tools.join(", "))); }
  const rels = S.rels.filter((r) => r.source === a.id || r.target === a.id);
  p.append(el("div", "h", `Relazioni configurate (${rels.length})`));
  const ul = el("ul", "links");
  for (const r of rels) {
    const other = r.source === a.id ? r.target : r.source, o = S.agents.find((x) => x.id === other);
    const li = el("li", "", o ? o.name : other); li.append(" ", el("span", "", (r.source === a.id ? "→ " : "← ") + r.kind.toLowerCase()));
    li.addEventListener("click", () => select(S.nodes.find((x) => x.agent && x.agent.id === other)));
    ul.append(li);
  }
  p.append(ul);
  renderCreator(a);
  try {
    const h = await api(`/api/agents/${a.id}/history`);
    if (S.selected !== a.id) return;
    const ol = $("#history"); ol.replaceChildren();
    for (const e of h.slice(-12).reverse()) {
      const li = el("li"); li.append(el("b", "", e.action), ` · ${e.actor} · ${e.ts.slice(0, 19).replace("T", " ")}`);
      if (e.action === "RENAME") li.append(` · «${e.payload.from}» → «${e.payload.to}»`);
      if (e.action === "SET_STATUS" || e.action === "SET_PERMISSION") li.append(` · ${e.payload.from} → ${e.payload.to}`);
      ol.append(li);
    }
  } catch (err) { toast("Cronologia non disponibile: " + err.message); }
}
function renderCreator(a) {
  const box = $("#creator"); box.replaceChildren();
  if (!S.creator) return;
  box.classList.remove("hidden");
  box.append(el("div", "h", "Controllo del creatore"));
  if (a.status === "ARCHIVED") { box.append(el("div", "desc", "Archiviato: record conservato, non modificabile.")); return; }
  const inp = el("input"); inp.value = a.name; inp.maxLength = 80;
  const rb = el("button", "", "Rinomina");
  rb.addEventListener("click", () => mutate(`/api/agents/${a.id}/rename`, { name: inp.value, expected_version: a.version }));
  box.append(inp, rb, el("div", "h", "Stato"));
  for (const s of ["DRAFT", "TESTING", "ACTIVE", "SUSPENDED", "ARCHIVED"]) {
    const b = el("button", "", STATUS_IT[s]); b.disabled = !NEXT[a.status].includes(s);
    b.addEventListener("click", () => {
      if (s === "ARCHIVED" && !confirm(`Archiviare «${a.name}»? L'archiviazione è definitiva.`)) return;
      mutate(`/api/agents/${a.id}/status`, { status: s, expected_version: a.version });
    });
    box.append(b);
  }
  box.append(el("div", "h", "Permesso massimo"));
  const sel = el("select");
  for (const l of ["READ", "ANALYSE", "CREATE", "PROPOSE"]) { const o = el("option", "", l); o.value = l; o.selected = l === a.permission_level; sel.append(o); }
  const pb = el("button", "", "Applica");
  pb.addEventListener("click", () => mutate(`/api/agents/${a.id}/permission`, { level: sel.value, expected_version: a.version }));
  box.append(sel, pb);
}

// -------------------------------------------------------------------- api
async function api(path, body, token) {
  const opt = body ? { method: "POST", headers: { "Content-Type": "application/json", "X-Creator-Token": token ?? S.token }, body: JSON.stringify(body) } : {};
  const r = await fetch(path, opt);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || r.statusText);
  return data;
}
async function mutate(path, body) {
  try {
    const r = await api(path, body);
    toast((r.warnings && r.warnings.length) ? "Fatto, con avviso: " + r.warnings.join("; ") : "Modifica registrata nel ledger.");
    await load();
    const n = S.nodes.find((x) => x.agent && r.agent && x.agent.id === r.agent.id); if (n) select(n);
  } catch (e) { toast("Rifiutato: " + e.message); }
}
let toastTimer;
function toast(msg) { const t = $("#toast"); t.textContent = msg; t.classList.remove("hidden"); clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.add("hidden"), 4200); }
$("#creatorBtn").addEventListener("click", async () => {
  if (S.creator) { S.creator = false; $("#creatorBtn").textContent = "Modalità creatore"; renderLive(); return S.selected && renderCreator(S.agents.find((a) => a.id === S.selected)); }
  const t = prompt("Token del creatore: nel Terminale, nella cartella del progetto, esegui\n  python3 -m neural_cortex token\ne incolla qui la riga stampata. Resta solo in questa scheda.", "");
  if (!t) return;
  // Tokens only use A-Z a-z 0-9 - _ : drop spaces, newlines and the "%" zsh shows after output.
  const clean = t.replace(/[^A-Za-z0-9_-]/g, "");
  try {
    await api("/api/auth/check", {}, clean);
  } catch (e) {
    sessionStorage.removeItem("nc-token");
    return toast("Token non valido per questo server. Copia di nuovo la riga stampata da: python3 -m neural_cortex token (nella stessa cartella da cui hai avviato serve).");
  }
  S.token = clean; sessionStorage.setItem("nc-token", S.token); S.creator = true;
  $("#creatorBtn").textContent = "Esci da modalità creatore"; renderLive(); toast("Modalità creatore attiva.");
  if (S.selected) renderCreator(S.agents.find((a) => a.id === S.selected));
});

let sig = "";
async function load() {
  const [divs, agents, rels, summary, ver, models, cusage] = await Promise.all([
    api("/api/divisions"), api("/api/agents"), api("/api/relationships"), api("/api/summary"), api("/api/ledger/verify"),
    api("/api/models"), api("/api/usage/creator")]);
  S.models = models; S.cusage = cusage;
  S.ready = await api("/api/readiness");
  const st = S.ready.emergency_stop;
  $("#hudEnv").textContent = (st && st.stopped ? "ARRESTO DI EMERGENZA ATTIVO · " : "")
    + `SVILUPPO · non pronto per la produzione (${S.ready.substitutes} sostituti)`;
  const newSig = JSON.stringify([agents.map((a) => a.id + a.version), rels.length]);
  S.divisions = divs; S.divByKey = Object.fromEntries(divs.map((d) => [d.key, d]));
  S.agents = agents; S.rels = rels; S.summary = summary; S.ledgerOk = ver.ok;
  if (newSig !== sig) { sig = newSig; buildNodes(); ambTarget = ambientTargets(); renderDivisions(); }
  renderSystem();
}

// ------------------------------------------------------- live activity
function nameOf(id) { const a = S.agents.find((x) => x.id === id); return a ? a.name : id === "creator" ? "creatore" : id.slice(0, 10); }
const TASK_IT = { queued: "in coda", running: "in esecuzione", done: "completato", failed: "fallito", outcome_unknown: "esito sconosciuto" };
const RS_IT = { active: "attivo", idle: "inattivo", suspended: "sospeso", unavailable: "non disponibile", error: "errore" };
async function pollActivity() {
  const a = await api(`/api/activity?since=${S.act.cursor}`);
  if (!a.runtime) { S.act.connected = false; renderLive(); return; }
  S.act.connected = true;
  S.act.offset = a.now - Date.now() / 1000;
  S.act.states = a.agent_states; S.act.tasks = a.tasks; S.act.events = a.events; S.act.rt = a.agent_runtime;
  S.act.cursor = Math.max(S.act.cursor, a.cursor);
  const known = new Set(S.act.msgs.map((m) => m.msg_id));
  for (const m of a.messages) if (!known.has(m.msg_id)) S.act.msgs.push(m);
  S.act.msgs = S.act.msgs.filter((m) => a.now - m.created_at < 60);
  renderLive();
}
async function pollHealth() { if (S.act.connected) { S.health = await api("/api/health"); renderLive(); } }
function renderLive() {
  const hud = $("#hudRuntime");
  if (!S.act.connected) { hud.textContent = "RUNTIME: non collegato"; hud.className = "warn"; $("#live").classList.add("hidden"); return; }
  hud.textContent = "RUNTIME: stub collegato · dati reali"; hud.className = "ok";
  $("#live").classList.remove("hidden");
  const h = S.health, hb = $("#healthBox"); hb.replaceChildren();
  if (h) {
    hb.append(el("div", "hstat " + h.status, h.status === "ok" ? "Sistema: OK" : "Sistema: DEGRADATO"));
    for (const c of h.checks) { const d = el("div", "chk " + (c.ok ? "ok" : "bad")); d.append(el("b", "", (c.ok ? "✓ " : "✗ ") + c.name), " · " + c.detail); hb.append(d); }
    const p = h.process;
    hb.append(el("div", "chk", `CPU processo ${p.cpu_user_s}s utente / ${p.cpu_system_s}s sistema · RSS max ${p.max_rss_mb} MB · carico ${p.load_1m === null ? "n/d" : p.load_1m.toFixed(2)}`));
    hb.append(el("div", "chk", `Coda: ${h.queued_tasks} · errori 5 min: ${h.errors_5min} · avvisi 5 min: ${h.warnings_5min}`));
  }
  const counts = {}; for (const v of Object.values(S.act.states)) counts[v] = (counts[v] || 0) + 1;
  $("#stateCounts").textContent = Object.entries(RS_IT).map(([k, v]) => `${v} ${counts[k] || 0}`).join(" · ");
  const tl = $("#taskList"); tl.replaceChildren();
  for (const t of S.act.tasks.slice(0, 8)) {
    const li = el("li", "task " + t.state);
    li.append(el("div", "tt", `${t.title} · passo ${t.step + 1}/${t.pipeline.length}`),
      el("div", "tm", `${TASK_IT[t.state]} · ${t.assigned_to ? nameOf(t.assigned_to) : t.capability}`));
    const bar = el("div", "bar"), fill = el("i"); fill.style.width = Math.round(t.progress * 100) + "%"; bar.append(fill); li.append(bar);
    if (t.state === "done" && t.result && /\s/.test(t.result)) li.append(el("div", "ans", "Risposta (ipotesi, non verificata): " + t.result));
    tl.append(li);
  }
  if (!S.act.tasks.length) tl.append(el("li", "empty", "Nessun task recente."));
  const ml = $("#msgList"); ml.replaceChildren();
  for (const m of S.act.msgs.slice(-8).reverse()) {
    const li = el("li"); li.append(el("b", "mt " + m.type, m.type), ` ${nameOf(m.sender)} → ${nameOf(m.recipient)}`, el("span", "mid", ` ${m.msg_id.slice(4, 12)} · ledger #${m.ledger_seq}`));
    ml.append(li);
  }
  if (!S.act.msgs.length) ml.append(el("li", "empty", "Nessun messaggio nell'ultimo minuto."));
  const ev = $("#eventList"); ev.replaceChildren();
  for (const e of S.act.events.slice(0, 6)) ev.append(el("li", "ev " + e.level, `${e.level} · ${e.source === "runtime" ? "runtime" : nameOf(e.source)}: ${e.message}`));
  if (!S.act.events.length) ev.append(el("li", "empty", "Nessun avviso."));
  $("#taskForm").classList.toggle("hidden", !S.creator);
}
$("#taskSubmit").addEventListener("click", async () => {
  const preset = $("#taskPreset").value;
  if (!preset) { toast("Scegli un tipo di task."); return; }
  try {
    await api("/api/tasks", { title: $("#taskTitle").value || "Task di prova", pipeline: preset.split("|"), work_units: 6 });
    toast("Task inviato e registrato nel ledger.");
    $("#taskTitle").value = "";
  } catch (e) { toast("Rifiutato: " + e.message); }
});

for (const [id, path, msg] of [["#estopBtn", "/api/emergency-stop", "Arresto di emergenza attivato."],
  ["#resumeBtn", "/api/emergency-resume", "Ripresa registrata nel ledger."]]) {
  $(id).addEventListener("click", async () => {
    try { await api(path, { reason: "dalla console" }); toast(msg); load(); } catch (e) { toast("Rifiutato: " + e.message); }
  });
}

resize();
load().then(() => {
  const q = new URLSearchParams(location.search); // e.g. ?view=divisions&labels=1
  if (q.get("labels") === "1") { S.allLabels = true; $("#allLabels").checked = true; }
  if (["divisions", "grid"].includes(q.get("view"))) setView(q.get("view"));
  ambCur.set(ambTarget);
  if (q.get("snap") === "1") { for (const n of S.nodes) n.pos = [...n.target]; S.dist = S.distTarget; }
  requestAnimationFrame(frame);
})
  .catch((e) => { document.body.textContent = "Impossibile caricare la Directory: " + e.message; });
setInterval(() => load().catch(() => { $("#hudData").textContent = "DIRECTORY: connessione persa"; }), 5000);
setInterval(() => pollActivity().catch(() => { $("#hudRuntime").textContent = "RUNTIME: connessione persa"; $("#hudRuntime").className = "warn"; }), 1000);
setInterval(() => pollHealth().catch(() => {}), 3000);
