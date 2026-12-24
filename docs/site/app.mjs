// Sahaba's page: the register, the frontier, one app replayed, groups and the sorted curves.
const NS = "http://www.w3.org/2000/svg";
const $ = (id) => document.getElementById(id);
const svg = (tag, attrs = {}, text) => {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (text !== undefined) el.textContent = text;
  return el;
};
const make = (tag, cls, text) => {
  const el = document.createElement(tag);
  if (cls) el.className = cls;
  if (text !== undefined) el.textContent = text;
  return el;
};
const fmt = (n) => n.toLocaleString("en-US");
const HYBRID = "hybrid 5/99 (the paper's)";

// Cloud cover in eighths, as observers draw it: an empty circle is clear, a full one overcast.
function octa(share) {
  const eighths = Math.round(Math.max(0, Math.min(100, share)) / 12.5);
  const s = svg("svg", { viewBox: "-24 -24 48 48", class: "octa", "aria-hidden": "true" });
  s.append(svg("circle", { r: 21, fill: "#fff", stroke: "#1c2229", "stroke-width": 2.5 }));
  if (eighths === 8) s.append(svg("circle", { r: 21, fill: "#2f68a8" }));
  else if (eighths > 0) {
    const a = (eighths / 8) * 2 * Math.PI;
    const x = 21 * Math.sin(a), y = -21 * Math.cos(a);
    s.append(svg("path", { class: "fill", fill: "#2f68a8", d: `M0 0 L0 -21 A21 21 0 ${a > Math.PI ? 1 : 0} 1 ${x.toFixed(2)} ${y.toFixed(2)} Z` }));
  }
  s.append(svg("circle", { r: 21, fill: "none", stroke: "#1c2229", "stroke-width": 2.5 }));
  return s;
}

function register(results) {
  const rows = [
    ["fixed 10", "Fixed, 10 minutes", "the default the paper compares against"],
    ["fixed 60", "Fixed, 60 minutes", "keep everything an hour"],
    ["fixed 240", "Fixed, 4 hours", "keep everything half a working day"],
    [HYBRID, "Hybrid histogram", "learns each app's idle times"],
    ["tuned 1", "Tuned per app", "each app picks what worked in week one"],
  ];
  $("register").replaceChildren(...rows.map(([key, name, sub]) => {
    const p = results.policies[key];
    const li = make("li");
    const label = make("div");
    label.append(make("span", "name", name), make("span", "sub", sub));
    const fig = make("div", "fig");
    fig.append(make("b", "", `${p.cold_p75}%`), document.createTextNode(` cold · ${p.memory.toFixed(2)}× memory`));
    li.append(octa(p.cold_p75), label, fig);
    li.setAttribute("aria-label", `${name}: third-quartile cold share ${p.cold_p75}%, memory ${p.memory.toFixed(2)} times a ten-minute keep-alive`);
    return li;
  }));
}

function frontier(results) {
  const s = $("frontier");
  const W = 640, H = 380, L = 56, R = 18, T = 14, B = 44;
  const xs = (v) => L + ((v - 0.2) / (1.9 - 0.2)) * (W - L - R);
  const ys = (v) => T + (1 - v / 100) * (H - T - B);
  const g = [];
  for (let v = 0; v <= 100; v += 25) {
    g.push(svg("line", { x1: L, x2: W - R, y1: ys(v), y2: ys(v), stroke: "#e3dfd6" }));
    g.push(svg("text", { x: L - 8, y: ys(v) + 4, "text-anchor": "end" }, `${v}%`));
  }
  for (const v of [0.5, 1, 1.5]) {
    g.push(svg("line", { x1: xs(v), x2: xs(v), y1: T, y2: H - B, stroke: "#e3dfd6" }));
    g.push(svg("text", { x: xs(v), y: H - B + 18, "text-anchor": "middle" }, `${v}×`));
  }
  g.push(svg("text", { x: (L + W - R) / 2, y: H - 6, "text-anchor": "middle" }, "memory wasted, relative to fixed 10"));
  g.push(svg("text", { x: 14, y: T + 4, transform: `rotate(-90 14 ${T + 4})`, "text-anchor": "end" }, "cold share, 3rd quartile"));
  const P = results.policies;
  const series = (prefix, color) => Object.entries(P).filter(([k]) => k.startsWith(prefix))
    .map(([k, v]) => ({ k, x: v.memory, y: v.cold_p75, color }));
  const fixed = series("fixed", "#6d7883"), tuned = series("tuned", "#3f7d5b"), hybrid = series("hybrid", "#b8741f");
  for (const line of [fixed, tuned]) {
    const pts = line.filter((p) => p.x >= 0.2 && p.x <= 1.9).sort((a, b) => a.x - b.x);
    g.push(svg("polyline", { points: pts.map((p) => `${xs(p.x)},${ys(p.y)}`).join(" "), fill: "none", stroke: pts[0].color, "stroke-width": 2 }));
  }
  for (const p of [...fixed, ...tuned, ...hybrid]) {
    if (p.x < 0.2 || p.x > 1.9) continue;
    const c = svg("circle", { cx: xs(p.x), cy: ys(p.y), r: 5.5, fill: p.color, stroke: "#fbfaf6", "stroke-width": 2 });
    c.append(svg("title", {}, `${p.k}: ${p.y}% cold, ${p.x.toFixed(2)}× memory`));
    g.push(c);
  }
  const lab = (key, text, dx, dy, anchor = "start") => {
    const p = P[key];
    g.push(svg("text", { class: "lab", x: xs(p.memory) + dx, y: ys(p.cold_p75) + dy, "text-anchor": anchor }, text));
  };
  lab("fixed 10", "fixed 10 min", 9, -8);
  lab("fixed 240", "fixed 4 h", 4, 22, "middle");
  lab(HYBRID, "the paper's", 0, -14, "middle");
  lab("tuned 1", "tuned λ=1", -9, 18, "end");
  s.replaceChildren(s.querySelector("desc"), ...g);
}

// One made-up application, replayed with the simulator's rules, for the strip.
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const DAYS = 8, DAY = 1440;
function calls(pattern) {
  const r = rng(7), out = [];
  for (let t = 0; t < DAYS * DAY; t++) {
    const hour = (t % DAY) / 60;
    if (pattern === "timer" && t % 30 === 0) out.push(t);
    if (pattern === "busy" && hour >= 12 && hour < 18 ? r() < 0.25 : pattern === "busy" && r() < 0.004) out.push(t);
    if (pattern === "rare" && r() < 0.003) out.push(t);
  }
  return [...new Set(out)].sort((a, b) => a - b);
}
function replay(policy, ts) {
  const bins = new Array(241).fill(0);
  let n = 0, oob = 0, lastOob = [], cv = 0, cvN = 0;
  let from = -1, to = -2, prev = -1;
  const loaded = [], marks = [];
  const rank = (k) => { let seen = 0; for (let b = 1; b <= 240; b++) { seen += bins[b]; if (seen >= k) return b; } return 241; };
  const coef = () => { let s = 0, s2 = 0; for (let b = 1; b <= 240; b++) { s += bins[b]; s2 += bins[b] ** 2; } const m = s / 240; return m > 0 ? Math.sqrt(Math.max(s2 / 240 - m * m, 0)) / m : 0; };
  for (const t of ts) {
    marks.push({ t, warm: t >= from && t <= to });
    if (prev >= 0) {
      const it = t - prev;
      if (it > 240) { oob++; lastOob = [...lastOob, it].slice(-4); } else bins[it]++;
      n++;
    }
    if (policy.startsWith("fixed")) { from = t + 1; to = t + Number(policy.slice(5)); }
    else if (n >= 10 && oob * 2 > n) {
      const mean = lastOob.reduce((a, b) => a + b, 0) / lastOob.length;
      from = t + Math.floor(0.85 * mean); to = t + Math.ceil(1.15 * mean);
    } else {
      if (n >= 10 && (cvN === 0 || n - cvN >= Math.max(Math.floor(cvN / 8), 16))) { cv = coef(); cvN = n; }
      if (n >= 10 && n - oob > 0 && cv >= 2) {
        const inb = n - oob;
        const head = rank(Math.ceil(Math.max(0.05 * inb, 1))), tail = rank(Math.ceil(0.99 * inb));
        from = t + Math.max(Math.floor(head * 0.9), 1); to = t + Math.ceil(tail * 1.1);
      } else { from = t + 1; to = t + 240; }
    }
    loaded.push([from, to]);
    prev = t;
  }
  return { marks, loaded };
}
function strip() {
  const pattern = $("pattern").value, policy = $("policy").value;
  const ts = calls(pattern);
  const { marks, loaded } = replay(policy, ts);
  const lo = (DAYS - 1) * DAY + 11 * 60, hi = lo + 360; // 11:00 to 17:00 on the last day
  const W = 640, L = 10, R = 10, x = (t) => L + ((t - lo) / (hi - lo)) * (W - L - R);
  const g = [svg("rect", { x: L, y: 30, width: W - L - R, height: 44, fill: "#eef0f2" })];
  let busy = 0;
  const covered = new Uint8Array(hi - lo);
  for (let i = 0; i < loaded.length; i++) {
    // An app is loaded in its window until the next call replaces it.
    const end = Math.min(loaded[i][1], i + 1 < ts.length ? ts[i + 1] : Infinity);
    for (let t = Math.max(loaded[i][0], lo); t <= Math.min(end, hi - 1); t++) covered[t - lo] = 1;
  }
  for (let t = 0; t < covered.length; t++) {
    if (!covered[t]) continue;
    let e = t;
    while (e + 1 < covered.length && covered[e + 1]) e++;
    g.push(svg("rect", { x: x(lo + t), y: 30, width: Math.max(x(lo + e + 1) - x(lo + t), 1), height: 44, fill: "#c9d2db" }));
    busy += e - t + 1;
    t = e;
  }
  let cold = 0, warm = 0;
  for (const m of marks) {
    if (m.t < lo || m.t >= hi) continue;
    if (m.warm) { warm++; g.push(svg("line", { x1: x(m.t), x2: x(m.t), y1: 34, y2: 70, stroke: "#1c2229", "stroke-width": 1.5 })); }
    else { cold++; g.push(svg("path", { d: `M${x(m.t)} 82 c-5 7 -5 12 0 12 c5 0 5 -5 0 -12z`, fill: "#2f68a8" })); g.push(svg("line", { x1: x(m.t), x2: x(m.t), y1: 34, y2: 70, stroke: "#2f68a8", "stroke-width": 2 })); }
  }
  for (let h = 0; h <= 6; h++) g.push(svg("text", { x: x(lo + h * 60), y: 20, "text-anchor": h === 0 ? "start" : h === 6 ? "end" : "middle" }, `${11 + h}:00`));
  const s = $("strip");
  s.replaceChildren(s.querySelector("desc"), ...g);
  const idle = busy - warm; // loaded minutes with no call in them
  $("strip-sum").textContent = `${cold + warm} calls: ${cold} cold, ${warm} warm · loaded ${busy} of 360 minutes, ${Math.max(idle, 0)} of them idle`;
}

function groups(results) {
  const body = $("groups").querySelector("tbody");
  const cell = (r, base) => {
    const td = make("td", "n", `${r.cold_p75}% `);
    td.append(make("span", "mem", `· ${r.memory.toFixed(2)}×`));
    if (r.cold_p75 < base) td.classList.add("best");
    return td;
  };
  body.replaceChildren(...Object.entries(results.groups).map(([name, r]) => {
    const tr = make("tr");
    const th = make("th", "", name.replace("trigger ", ""));
    th.scope = "row";
    tr.append(th, make("td", "n", fmt(r.apps)), cell(r["fixed 10"], -Infinity), cell(r[HYBRID], r["fixed 10"].cold_p75), cell(r["tuned 1"], r["fixed 10"].cold_p75));
    return tr;
  }));
}

function cdf(results) {
  const s = $("cdf");
  const W = 640, H = 300, L = 48, R = 14, T = 12, B = 36;
  const xs = (p) => L + (p / 100) * (W - L - R), ys = (v) => T + (1 - v / 100) * (H - T - B);
  const g = [];
  for (let v = 0; v <= 100; v += 25) {
    g.push(svg("line", { x1: L, x2: W - R, y1: ys(v), y2: ys(v), stroke: "#e3dfd6" }));
    g.push(svg("text", { x: L - 8, y: ys(v) + 4, "text-anchor": "end" }, `${v}%`));
    g.push(svg("text", { x: xs(v), y: H - B + 18, "text-anchor": "middle" }, `${v}`));
  }
  g.push(svg("text", { x: (L + W - R) / 2, y: H - 2, "text-anchor": "middle" }, "applications, percentile"));
  const colors = { "fixed 10": "#6d7883", "fixed 60": "#a3adb7", [HYBRID]: "#b8741f", "tuned 1": "#3f7d5b" };
  const names = { "fixed 10": "fixed 10 min", "fixed 60": "fixed 60 min", [HYBRID]: "hybrid", "tuned 1": "tuned λ=1" };
  const legend = [];
  for (const [k, curve] of Object.entries(results.cdf)) {
    g.push(svg("polyline", { points: curve.map((v, i) => `${xs(i)},${ys(v)}`).join(" "), fill: "none", stroke: colors[k], "stroke-width": 2.2 }));
    const item = make("span", "", names[k]);
    item.style.borderBottom = `3px solid ${colors[k]}`;
    legend.push(item);
  }
  s.replaceChildren(s.querySelector("desc"), ...g);
  $("cdf-legend").replaceChildren(...legend);
}

const results = await (await fetch("results.json")).json();
$("h-apps").textContent = fmt(results.apps);
register(results);
frontier(results);
groups(results);
cdf(results);
strip();
$("pattern").addEventListener("change", strip);
$("policy").addEventListener("change", strip);
