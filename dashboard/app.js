/* TrueLift dashboard. Plain JS + SVG, no dependencies.
   Every number comes from window.TRUELIFT (dashboard/data.js), which `python -m src.dashboard` writes from
   results/. The browser only sorts, bins and formats. */
(() => {
  "use strict";
  const D = window.TRUELIFT;
  if (!D) { document.body.insertAdjacentHTML("afterbegin", "<p style='padding:20px'>data.js is missing: run <code>make dashboard</code>.</p>"); return; }

  /* ------------------------------------------------------------------ helpers */
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const NS = "http://www.w3.org/2000/svg";
  const STILL = /[?&]still\b/.test(location.search);   // for screenshots: no motion, everything visible
  const REDUCED = STILL || matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (STILL) document.documentElement.classList.add("still");
  const ALPHA = D.meta.alpha;

  function S(tag, attrs = {}, parent) {
    const e = document.createElementNS(NS, tag);
    for (const k in attrs) {
      const v = attrs[k];
      if (v == null || v === false) continue;
      if (k === "text") e.textContent = v; else e.setAttribute(k, v);
    }
    if (parent) parent.appendChild(e);
    return e;
  }
  function svgIn(container, w, h, label) {
    container.innerHTML = "";
    const s = S("svg", { width: w, height: h, viewBox: `0 0 ${w} ${h}`, role: "img", "aria-label": label || "" });
    container.appendChild(s);
    return s;
  }
  const minus = "\u2212";
  const num = (v, d = 2) => v == null || Number.isNaN(v) ? "—" : (v < 0 ? minus : "") + Math.abs(v).toFixed(d);
  const signed = (v, d = 2) => v == null ? "—" : (v > 0 ? "+" : v < 0 ? minus : "") + Math.abs(v).toFixed(d);
  const pct = (v, d = 0) => (v * 100).toFixed(d) + "%";
  const ci = (lo, hi, d = 2) => `${num(lo, d)} to ${num(hi, d)}`;
  const pval = p => p == null ? "—" : p < 0.001 ? "< 0.001" : p.toFixed(p < 0.01 ? 3 : 2);
  const money = v => "$" + v.toFixed(2);
  const int = v => Math.round(v).toLocaleString("en-US");

  function lin(d0, d1, r0, r1) {
    const f = v => r0 + (v - d0) / (d1 - d0) * (r1 - r0);
    f.invert = p => d0 + (p - r0) / (r1 - r0) * (d1 - d0);
    return f;
  }
  function stepFor(span, n) {
    const raw = span / n, mag = 10 ** Math.floor(Math.log10(raw)), e = raw / mag;
    return (e >= 7.5 ? 10 : e >= 3.5 ? 5 : e >= 1.5 ? 2 : 1) * mag;
  }
  function nice(lo, hi, n = 5) {
    const st = stepFor(hi - lo, n);
    return [Math.floor(lo / st) * st, Math.ceil(hi / st) * st];
  }
  function ticks(lo, hi, n = 5) {
    const st = stepFor(hi - lo, n), out = [];
    for (let v = Math.ceil(lo / st - 1e-9) * st; v <= hi + st * 1e-9; v += st) out.push(+v.toFixed(10));
    return out;
  }
  const ease = t => t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;
  const tokens = {};
  function tween(key, dur, step, done) {
    const tok = (tokens[key] = (tokens[key] || 0) + 1);
    if (REDUCED || dur <= 0) { step(1); done && done(); return; }
    const t0 = performance.now();
    const f = now => {
      if (tokens[key] !== tok) return;
      const t = Math.min(1, (now - t0) / dur);
      step(ease(t));
      if (t < 1) requestAnimationFrame(f); else done && done();
    };
    requestAnimationFrame(f);
  }
  const mix = (a, b, t) => a + (b - a) * t;

  const measureCtx = document.createElement("canvas").getContext("2d");
  function textW(s, size = 11.5, weight = 400) {
    measureCtx.font = `${weight} ${size}px Geist, system-ui, sans-serif`;
    return measureCtx.measureText(s).width;
  }
  function fit(s, w, size = 11.5, weight = 400) {
    if (textW(s, size, weight) <= w) return s;
    let lo = 0, hi = s.length;
    while (lo < hi) { const m = (lo + hi + 1) >> 1; textW(s.slice(0, m) + "…", size, weight) <= w ? lo = m : hi = m - 1; }
    return s.slice(0, lo).trimEnd() + "…";
  }

  function axisX(svg, x, y0, y1, vals, fmtTick, opts = {}) {
    const g = S("g", {}, svg);
    for (const v of vals) {
      S("line", { x1: x(v), x2: x(v), y1: y0, y2: y1, class: v === 0 && opts.zero !== false ? "zero-line" : "grid-line" }, g);
      if (opts.top !== false) S("text", { x: x(v), y: y0 - 8, "text-anchor": "middle", class: "tick", text: fmtTick(v) }, g);
      if (opts.bottom) S("text", { x: x(v), y: y1 + 16, "text-anchor": "middle", class: "tick", text: fmtTick(v) }, g);
    }
    return g;
  }
  function axisY(svg, y, x0, x1, vals, fmtTick, opts = {}) {
    const g = S("g", {}, svg);
    for (const v of vals) {
      S("line", { x1: x0, x2: x1, y1: y(v), y2: y(v), class: v === 0 && opts.zero !== false ? "zero-line" : "grid-line" }, g);
      S("text", { x: x0 - 8, y: y(v) + 4, "text-anchor": "end", class: "tick", text: fmtTick(v) }, g);
    }
    return g;
  }

  function marker(parent, shape, x, y, r, fill, attrs = {}) {
    const ring = "var(--card)";
    let e;
    if (shape === "square") e = S("rect", { x: x - r * .9, y: y - r * .9, width: r * 1.8, height: r * 1.8, rx: 1.5 }, parent);
    else if (shape === "diamond") e = S("path", { d: `M${x} ${y - r * 1.25}L${x + r * 1.25} ${y}L${x} ${y + r * 1.25}L${x - r * 1.25} ${y}Z` }, parent);
    else e = S("circle", { cx: x, cy: y, r }, parent);
    e.setAttribute("style", `fill:${fill};stroke:${ring};stroke-width:2;paint-order:stroke`);
    for (const k in attrs) e.setAttribute(k, attrs[k]);
    return e;
  }
  function legendSwatch(kind, color) {
    if (kind === "line") return `<svg viewBox="0 0 14 14"><line x1="0" y1="7" x2="14" y2="7" style="stroke:${color};stroke-width:2.5;stroke-linecap:round"/></svg>`;
    if (kind === "ring") return `<svg viewBox="0 0 14 14"><circle cx="7" cy="7" r="4" style="fill:var(--card);stroke:${color};stroke-width:2"/></svg>`;
    if (kind === "square") return `<svg viewBox="0 0 14 14"><rect x="2.5" y="2.5" width="9" height="9" rx="1.5" style="fill:${color}"/></svg>`;
    if (kind === "diamond") return `<svg viewBox="0 0 14 14"><path d="M7 1.5L12.5 7L7 12.5L1.5 7Z" style="fill:${color}"/></svg>`;
    if (kind === "tick") return `<svg viewBox="0 0 14 14"><line x1="1" y1="7" x2="13" y2="7" style="stroke:${color};stroke-width:2"/></svg>`;
    return `<svg viewBox="0 0 14 14"><circle cx="7" cy="7" r="4.5" style="fill:${color}"/></svg>`;
  }
  function legend(id, items) {
    $(id).innerHTML = items.map(([kind, color, label]) => `<span>${legendSwatch(kind, color)}${label}</span>`).join("");
  }

  /* Greedy label placement: try a few spots around each point, keep the first that does not collide. */
  function placeLabels(items, bounds) {
    const boxes = [];
    const hit = b => b.x < bounds.x0 || b.x + b.w > bounds.x1 || b.y < bounds.y0 || b.y + b.h > bounds.y1 ||
      boxes.some(o => b.x < o.x + o.w && b.x + b.w > o.x && b.y < o.y + o.h && b.y + b.h > o.y);
    for (const it of items) for (const o of (it.obstacles || [])) boxes.push(o);
    const out = [];
    for (const it of items) {
      const w = textW(it.text, it.size || 11.5, it.weight || 500) + 2, h = 14, g = (it.r || 5) + 5;
      const cands = [
        { x: it.x + g, y: it.y - h / 2, a: "start" }, { x: it.x - g - w, y: it.y - h / 2, a: "end" },
        { x: it.x - w / 2, y: it.y - g - h, a: "middle" }, { x: it.x - w / 2, y: it.y + g, a: "middle" },
        { x: it.x + g, y: it.y - h - 4, a: "start" }, { x: it.x + g, y: it.y + 4, a: "start" },
        { x: it.x - g - w, y: it.y - h - 4, a: "end" }, { x: it.x - g - w, y: it.y + 4, a: "end" },
      ];
      const c = cands.find(c => !hit({ x: c.x, y: c.y, w, h }));
      if (!c) continue;
      boxes.push({ x: c.x, y: c.y, w, h });
      out.push({ ...it, lx: c.a === "start" ? c.x : c.a === "end" ? c.x + w : c.x + w / 2, ly: c.y + h - 3.5, anchor: c.a });
    }
    return out;
  }

  /* ------------------------------------------------------------------ tooltip */
  const tip = $("#tooltip");
  function showTip(html, x, y) {
    tip.innerHTML = html; tip.hidden = false;
    const w = tip.offsetWidth, h = tip.offsetHeight;
    const left = x + w + 34 > innerWidth ? x - w - 28 : x;
    const top = y + h + 34 > innerHeight ? y - h - 28 : y;
    tip.style.left = left + "px"; tip.style.top = top + "px";
  }
  const hideTip = () => { tip.hidden = true; };
  function bindTip(node, html, onClick) {
    node.addEventListener("mousemove", e => showTip(typeof html === "function" ? html() : html, e.clientX, e.clientY));
    node.addEventListener("mouseleave", hideTip);
    node.addEventListener("focus", () => { const r = node.getBoundingClientRect(); showTip(typeof html === "function" ? html() : html, r.right, r.top); });
    node.addEventListener("blur", hideTip);
    if (onClick) {
      node.addEventListener("click", onClick);
      node.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onClick(e); } });
    }
  }
  const tipRow = (k, v) => `<div class="r"><span>${k}</span><b>${v}</b></div>`;

  /* ------------------------------------------------------------------ data */
  const ARMS = D.arms.map(a => a.arm);
  const ARM = Object.fromEntries(D.arms.map(a => [a.arm, a]));
  const byArm = rows => Object.fromEntries(rows.map(r => [r.arm, r]));
  const EFF = Object.fromEntries(Object.entries(D.effects).map(([m, rows]) => [m, byArm(rows)]));
  const MAIN = D.main_method;
  const mainRank = Object.fromEntries([...D.effects[MAIN]].sort((a, b) => b.est - a.est).map((r, i) => [r.arm, i + 1]));
  const SHR = { main: byArm(D.shrinkage.main), paper: byArm(D.shrinkage.paper) };
  const LT = byArm(D.longterm.effects);
  const BUDGETS = ["0.50", "1.08", "2.00", "5.00"];
  const MODEL_STYLE = {
    "DR-learner": { color: "var(--s1)", shape: "circle", label: "DR-learner (planned)" },
    "T-learner": { color: "var(--s2)", shape: "square", label: "T-learner" },
    "Causal forest": { color: "var(--s3)", shape: "diamond", label: "Causal forest" },
  };
  const SCENARIOS = { high: "High-cost bound", low: "Low-cost bound", table_s6: "Paper's redeemed cost" };
  const WINDOWS = {
    weeks_5_8: { label: "Weeks 5–8", key: "after", se: "after_se", p: "after_p", bh: "after_bh" },
    weeks_5_14: { label: "Weeks 5–14", key: "after_long", se: "after_long_se", p: "after_long_p", bh: "after_long_bh" },
  };

  const state = {
    method: MAIN, test: "bh", sort: "effect", analysis: "main", cost: "high", budget: 1,
    window: "weeks_5_8", hte: { comparison: "Any programme", model: "DR-learner" }, selected: null, tables: {},
  };
  const sigOf = (r, test = state.test) => (test === "bh" ? r.bh : test === "holm" ? r.holm : r.p) < ALPHA;

  /* ------------------------------------------------------------------ segmented controls */
  function seg(id, options, get, set) {
    const box = $(id);
    box.innerHTML = `<span class="thumb"></span>` + options.map(([v, label, tag]) =>
      `<button role="radio" data-v="${v}">${label}${tag ? `<span class="tag">${tag}</span>` : ""}</button>`).join("");
    const thumb = $(".thumb", box);
    const sync = () => {
      for (const b of $$("button", box)) b.setAttribute("aria-checked", String(b.dataset.v === String(get())));
      const on = $(`button[aria-checked="true"]`, box);
      if (on) { thumb.style.left = on.offsetLeft + "px"; thumb.style.width = on.offsetWidth + "px"; }
    };
    box.addEventListener("click", e => { const b = e.target.closest("button"); if (b) { set(b.dataset.v); sync(); } });
    box.addEventListener("keydown", e => {
      if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return;
      const bs = $$("button", box), i = bs.findIndex(b => b.getAttribute("aria-checked") === "true");
      const n = bs[(i + (e.key === "ArrowRight" ? 1 : -1) + bs.length) % bs.length];
      n.focus(); set(n.dataset.v); sync();
    });
    syncers.push(sync);
    sync();
  }
  const syncers = [];

  /* ------------------------------------------------------------------ table views */
  const tables = {};
  function tableHTML({ head, rows }) {
    return `<div class="table-wrap"><table><thead><tr>${head.map(h => `<th>${h}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
  }
  function maybeTable(key, container) {
    if (!state.tables[key]) return false;
    container.innerHTML = tableHTML(tables[key]());
    return true;
  }
  document.addEventListener("click", e => {
    const b = e.target.closest(".table-toggle");
    if (!b) return;
    const k = b.dataset.chart;
    state.tables[k] = !state.tables[k];
    b.setAttribute("aria-pressed", String(state.tables[k]));
    b.textContent = state.tables[k] ? "Chart" : "Table";
    renderAll(false);
  });

  /* ================================================================== HERO */
  function renderHero() {
    const ms = D.method_summary[MAIN], w = D.winners.main, pm = D.policy.summary.main, lt = D.longterm.summary.weeks_5_8;
    $("#hero-lede").innerHTML =
      `A gym chain randomly assigned <strong>${int(D.meta.participants)} members</strong> in ${D.meta.cohorts} cohorts to one of ` +
      `<strong>${D.meta.arms - 1} four-week programmes</strong> or a placebo control. This reanalysis asks which programmes truly work, ` +
      `whether the winner is as good as it looks, whether targeting helps, and whether anything lasts.`;
    const kpis = [
      { accent: "var(--s1)", label: "Programmes that raised visits", value: `<span class="cu" data-to="${ms.significant_bh}">0</span><small>of ${D.meta.arms - 1}</small>`,
        detail: `pass false-discovery control (BH) · ${ms.significant_raw} with p &lt; 0.05 · ${ms.significant_holm} pass Holm · none negative` },
      { accent: "var(--s2)", label: "Winner's lift, corrected", value: `<span class="cu" data-to="${w.winner_raw_lift * 100}" data-suffix="%">0</span><span class="arrow">→</span><span class="cu" data-to="${w.winner_shrunk_lift * 100}" data-suffix="%">0</span>`,
        detail: `${w.winner}: ${signed(w.winner_raw)} → ${signed(w.winner_shrunk)} visits/week after shrinkage` },
      { accent: "var(--s3)", label: "Personalised vs best single programme", value: `<span class="cu" data-to="${pm.estimate}" data-d="2" data-sign="1">0</span><small>visits/wk</small>`,
        detail: `95% CI ${signed(pm.ci_95[0])} to ${signed(pm.ci_95[1])} · no gain claimed` },
      { accent: "var(--ink-2)", label: "Share of the effect that lasts", value: `<span class="cu" data-to="${lt.share_of_average_effect_lasting * 100}" data-suffix="%">0</span>`,
        detail: `average programme ${num(lt.mean_effect_during, 3)} during → ${num(lt.mean_effect_after, 3)} in weeks 5–8; upper 95% limit ${pct(lt.mean_effect_after_95[1] / lt.mean_effect_during)} of the in-programme effect` },
    ];
    $("#kpis").innerHTML = kpis.map(k => `<div class="kpi" style="--accent:${k.accent}"><div class="label">${k.label}</div><div class="value">${k.value}</div><div class="detail">${k.detail}</div></div>`).join("");
    for (const el of $$(".cu", $("#kpis"))) {
      const to = +el.dataset.to, d = +(el.dataset.d || 0), suf = el.dataset.suffix || "", sg = el.dataset.sign;
      const f = v => (sg ? signed(v, d) : num(v, d)) + suf;
      el.textContent = f(0);
      setTimeout(() => tween("cu" + Math.random(), 1400, t => { el.textContent = f(to * t); }, () => { el.textContent = f(to); }), 250);
    }
  }

  /* Ambient field: a dot lattice that brightens around the pointer. Decorative only. */
  function heroField() {
    const cv = $("#hero-field"), ctx = cv.getContext("2d");
    let W, H, dpr, mx = -999, my = -999, ink = "#fff", acc = "#338ced";
    const readColors = () => { const cs = getComputedStyle(document.documentElement); ink = cs.getPropertyValue("--ink-3").trim(); acc = cs.getPropertyValue("--s1").trim(); };
    const size = () => { dpr = Math.min(2, devicePixelRatio || 1); W = cv.clientWidth; H = cv.clientHeight; cv.width = W * dpr; cv.height = H * dpr; ctx.setTransform(dpr, 0, 0, dpr, 0, 0); };
    const draw = () => {
      ctx.clearRect(0, 0, W, H);
      const gap = 26;
      for (let y = gap / 2; y < H; y += gap) for (let x = gap / 2; x < W; x += gap) {
        const d = Math.hypot(x - mx, y - my), k = Math.max(0, 1 - d / 220);
        ctx.globalAlpha = 0.16 + k * 0.7;
        ctx.fillStyle = k > 0.05 ? acc : ink;
        ctx.beginPath(); ctx.arc(x, y, 0.9 + k * 1.4, 0, Math.PI * 2); ctx.fill();
      }
      ctx.globalAlpha = 1;
    };
    readColors(); size(); draw();
    addEventListener("resize", () => { size(); draw(); });
    if (!REDUCED) {
      let raf = 0;
      $(".hero").addEventListener("mousemove", e => {
        const r = cv.getBoundingClientRect(); mx = e.clientX - r.left; my = e.clientY - r.top;
        cancelAnimationFrame(raf); raf = requestAnimationFrame(draw);
      });
      $(".hero").addEventListener("mouseleave", () => { mx = my = -999; draw(); });
    }
    return () => { readColors(); draw(); };
  }

  /* Hero chart: every programme's estimate, sliding between raw and shrunk. */
  const hero = { mode: "raw", t: 0, auto: !REDUCED, nodes: null };
  function renderHeroChart() {
    const box = $("#hero-chart"), rows = [...D.shrinkage.main].sort((a, b) => a.raw_rank - b.raw_rank), w = D.winners.main;
    const W = box.clientWidth, rowH = 6.2, top = 22, bottom = 40, H = top + rows.length * rowH + bottom;
    const svg = svgIn(box, W, H, "Raw and shrunk estimates for all 53 programmes");
    const [lo, hi] = nice(Math.min(0, ...rows.map(r => r.raw)), Math.max(...rows.map(r => r.raw)), 4);
    const x = lin(lo, hi, 14, W - 70);
    axisX(svg, x, top - 4, H - bottom + 4, ticks(lo, hi, 4), v => num(v, 1), { top: false, bottom: true });
    S("line", { x1: x(w.mean_effect_mu), x2: x(w.mean_effect_mu), y1: top - 8, y2: H - bottom + 4, "stroke-width": 1.5, style: "stroke:var(--ink-3)" }, svg);
    S("text", { x: x(w.mean_effect_mu), y: top - 12, "text-anchor": "middle", class: "ref-lbl", text: `average μ ${num(w.mean_effect_mu)}` }, svg);
    S("text", { x: (x(lo) + x(hi)) / 2, y: H - 2, "text-anchor": "middle", class: "axis-title", text: "Extra visits per week vs control" }, svg);
    const nodes = rows.map((r, i) => {
      const cy = top + i * rowH + rowH / 2, isTop = i === 0;
      const trail = S("line", { y1: cy, y2: cy, "stroke-width": 2, "stroke-linecap": "round", style: `stroke:${isTop ? "var(--s2)" : "var(--s1)"}`, opacity: .28 }, svg);
      const dot = S("circle", { cy, r: isTop ? 4.5 : 2.6, style: `fill:${isTop ? "var(--s2)" : "var(--s1)"}${isTop ? ";stroke:var(--card);stroke-width:2;paint-order:stroke" : ""}` }, svg);
      return { r, trail, dot, cy, isTop };
    });
    const lbl = S("text", { class: "lbl-strong", y: nodes[0].cy + 4 }, svg);
    const place = t => {
      for (const n of nodes) {
        const v = mix(n.r.raw, n.r.shrunk, t);
        n.dot.setAttribute("cx", x(v)); n.trail.setAttribute("x1", x(n.r.raw)); n.trail.setAttribute("x2", x(v));
        if (n.isTop) { lbl.setAttribute("x", x(v) + 9); lbl.textContent = signed(v); }
      }
      const spread = rows.map(r => mix(r.raw, r.shrunk, t));
      $("#hv-sub").innerHTML = `${t < .5 ? "Raw" : "After shrinkage"}: ${signed(Math.min(...spread))} to ${signed(Math.max(...spread))} · <span style="color:var(--s2)">●</span> ${rows[0].arm}`;
    };
    hero.place = place;
    place(hero.t);
  }
  function heroGo(mode) {
    hero.mode = mode;
    const from = hero.t, to = mode === "raw" ? 0 : 1;
    tween("hero", 1300, t => { hero.t = mix(from, to, t); hero.place && hero.place(hero.t); });
    syncers.forEach(f => f());
  }

  /* ================================================================== 01 EFFECTS */
  let forestPrev = null;
  const forestDomain = (() => {
    let lo = 0, hi = 0;
    for (const m in D.methods) for (const r of D.effects[m]) { lo = Math.min(lo, r.lo); hi = Math.max(hi, r.hi); }
    return nice(lo, hi, 6);
  })();

  function renderForest(animate) {
    const box = $("#forest");
    const sigN = D.effects[state.method].filter(r => sigOf(r)).length, total = D.effects[state.method].length;
    const testName = { bh: "Passes BH", holm: "Passes Holm", raw: "p < 0.05" }[state.test];
    legend("#forest-legend", [["dot", "var(--s1)", `${testName} (${sigN})`], ["ring", "var(--muted-mark)", `Not significant (${total - sigN})`]]);
    if (maybeTable("forest", box)) { forestPrev = null; return; }
    const rows = [...D.effects[state.method]];
    if (state.sort === "effect") rows.sort((a, b) => b.est - a.est); else rows.sort((a, b) => a.arm.localeCompare(b.arm));
    const W = box.clientWidth, rowH = 16, top = 30, bottom = 40;
    const labelW = Math.min(300, Math.max(150, W * 0.4));
    const H = top + rows.length * rowH + bottom;
    const svg = svgIn(box, W, H, `Estimated effect and 95% interval for ${rows.length} programmes`);
    const x = lin(forestDomain[0], forestDomain[1], labelW + 14, W - 16);
    const tv = ticks(forestDomain[0], forestDomain[1], 6);
    axisX(svg, x, top - 6, H - bottom + 6, tv, v => signed(v, 1).replace("+0.0", "0").replace(minus + "0.0", "0"), { bottom: true });
    S("text", { x: (x(forestDomain[0]) + x(forestDomain[1])) / 2, y: H - 6, "text-anchor": "middle", class: "axis-title", text: "Extra visits per week vs placebo control" }, svg);

    const target = {};
    rows.forEach((r, i) => { target[r.arm] = { y: top + i * rowH + rowH / 2, est: r.est, lo: r.lo, hi: r.hi }; });
    const nodes = [];
    for (const r of rows) {
      const g = S("g", { class: "row" + (state.selected === r.arm ? " selected" : ""), tabindex: 0, role: "button", "aria-label": `${r.arm}: ${signed(r.est)} visits per week` }, svg);
      const bg = S("rect", { x: 0, width: W, height: rowH, rx: 4, class: "row-bg" }, g);
      const sig = sigOf(r);
      const color = sig ? "var(--s1)" : "var(--muted-mark)";
      const isSel = state.selected === r.arm;
      const label = S("text", { x: labelW, "text-anchor": "end", class: isSel ? "lbl-strong" : "lbl", text: fit(r.arm, labelW - 4, 11.5, isSel ? 600 : 400) }, g);
      const wh = S("line", { "stroke-width": 2, "stroke-linecap": "round", style: `stroke:${color}` }, g);
      const dot = S("circle", { r: 4.5, style: sig ? `fill:${color};stroke:var(--card);stroke-width:2;paint-order:stroke` : `fill:var(--card);stroke:${color};stroke-width:2` }, g);
      bindTip(g, () => {
        const rk = [...D.effects[state.method]].sort((a, b) => b.est - a.est).findIndex(q => q.arm === r.arm) + 1;
        return `<div class="t">${r.arm}</div>${tipRow("Estimate", signed(r.est, 3))}${tipRow("95% CI", ci(r.lo, r.hi, 3))}${tipRow("Rank", `${rk} of ${rows.length}`)}${tipRow("p", pval(r.p))}${tipRow("BH-adjusted p", pval(r.bh))}${tipRow("Holm-adjusted p", pval(r.holm))}${tipRow("People in arm", int(ARM[r.arm].n))}<div class="hint">Click to spotlight</div>`;
      }, () => selectArm(r.arm));
      nodes.push({ arm: r.arm, bg, label, wh, dot });
    }
    // Direct label on the top estimate only.
    const topArm = rows.reduce((a, b) => (b.est > a.est ? b : a));
    const topLbl = S("text", { class: "lbl-strong", text: signed(topArm.est) }, svg);

    const place = t => {
      for (const n of nodes) {
        const p = forestPrev && forestPrev[n.arm] ? forestPrev[n.arm] : target[n.arm], q = target[n.arm];
        const y = mix(p.y, q.y, t), est = mix(p.est, q.est, t), lo = mix(p.lo, q.lo, t), hi = mix(p.hi, q.hi, t);
        n.bg.setAttribute("y", y - rowH / 2);
        n.label.setAttribute("y", y + 4);
        n.wh.setAttribute("x1", x(lo)); n.wh.setAttribute("x2", x(hi)); n.wh.setAttribute("y1", y); n.wh.setAttribute("y2", y);
        n.dot.setAttribute("cx", x(est)); n.dot.setAttribute("cy", y);
        if (n.arm === topArm.arm) { topLbl.setAttribute("x", x(hi) + 7); topLbl.setAttribute("y", y + 4); }
      }
    };
    if (animate && forestPrev) tween("forest", 750, place); else place(1);
    forestPrev = target;
  }
  tables.forest = () => {
    const rows = [...D.effects[state.method]].sort((a, b) => b.est - a.est);
    return { head: ["Programme", "Estimate", "95% CI", "p", "BH p", "Holm p", "People"],
      rows: rows.map(r => [r.arm, signed(r.est, 3), ci(r.lo, r.hi, 3), pval(r.p), pval(r.bh), pval(r.holm), int(ARM[r.arm].n)]) };
  };

  function renderMethodStats() {
    const m = D.method_summary[state.method];
    $("#method-stats").innerHTML = `
      <div class="stat-title"><h3>${D.methods[state.method]}</h3>${state.method === MAIN ? `<span class="pill main">main estimator</span>` : `<span class="pill">sensitivity</span>`}</div>
      <div class="stat-grid">
        <div class="stat"><div class="k">p &lt; 0.05</div><div class="v">${m.significant_raw}<small> / 53</small></div></div>
        <div class="stat"><div class="k">Pass BH (FDR 5%)</div><div class="v">${m.significant_bh}<small> / 53</small></div></div>
        <div class="stat"><div class="k">Pass Holm (FWER 5%)</div><div class="v">${m.significant_holm}<small> / 53</small></div></div>
        <div class="stat"><div class="k">Median standard error</div><div class="v">${num(m.median_se, 3)}</div></div>
      </div>
      <p class="toparm">Top programme: <b>${m.top_arm}</b> at ${signed(m.top_estimate)} · correlation with the paper's estimates <b>${num(m.correlation_with_paper)}</b></p>`;
  }

  function renderVariance() {
    const box = $("#variance");
    const vr = D.variance_reduction;
    const items = [["CUPED (recent visits)", "cuped"], ["Regression (7 covariates)", "regression"]];
    $("#variance-foot").innerHTML = `Equivalent to running the experiment with <strong>${num(1 / (1 - vr.median.cuped), 1)}×</strong> and <strong>${num(1 / (1 - vr.median.regression), 1)}×</strong> as many people.`;
    const W = box.clientWidth, rowH = 34, labelW = 150, H = items.length * rowH + 26;
    const svg = svgIn(box, W, H, "Variance reduction");
    const x = lin(0, 1, labelW, W - 44);
    axisX(svg, x, 4, H - 22, [0, .25, .5, .75, 1], v => pct(v), { top: false, bottom: true, zero: false });
    items.forEach(([label, k], i) => {
      const y = 8 + i * rowH + 10, v = vr.median[k], [lo, hi] = vr.range[k];
      S("text", { x: labelW - 10, y: y + 4, "text-anchor": "end", class: "lbl", text: label }, svg);
      const bar = S("rect", { x: x(0), y: y - 6, height: 12, width: 0, rx: 4, style: "fill:var(--s1)" }, svg);
      S("line", { x1: x(lo), x2: x(hi), y1: y, y2: y, "stroke-width": 1.5, style: "stroke:var(--ink)", opacity: .55 }, svg);
      S("line", { x1: x(lo), x2: x(lo), y1: y - 4, y2: y + 4, "stroke-width": 1.5, style: "stroke:var(--ink)", opacity: .55 }, svg);
      S("line", { x1: x(hi), x2: x(hi), y1: y - 4, y2: y + 4, "stroke-width": 1.5, style: "stroke:var(--ink)", opacity: .55 }, svg);
      const t = S("text", { x: x(hi) + 6, y: y + 4, class: "lbl-strong", text: pct(v) }, svg);
      const hitR = S("rect", { x: labelW, y: y - 12, width: W - labelW, height: 24, class: "hit" }, svg);
      bindTip(hitR, `<div class="t">${label}</div>${tipRow("Median variance removed", pct(v, 1))}${tipRow("Range across arms", `${pct(lo)}–${pct(hi)}`)}`);
      tween("var" + k, 900, tt => bar.setAttribute("width", Math.max(0, x(v * tt) - x(0))));
      void t;
    });
  }

  function renderReplication() {
    const m = D.meta;
    $("#replication-card").innerHTML = `
      <h3>Replicated before extending</h3>
      <p class="note">Phase 1: the authors' regression, rerun from their public data</p>
      <div class="rank">
        <div class="row2"><span>Correlation with the 53 published estimates</span><b>${m.replication_correlation.toFixed(5)}</b></div>
        <div class="row2"><span>Largest gap, visits/week</span><b>${num(m.replication_largest_gap, 4)}</b></div>
        <div class="row2"><span>Arms significant, as in the paper</span><b>${pct(m.paper_share_significant)}</b></div>
        <div class="row2"><span>People who got a different arm than intended</span><b>${int(m.received_arm_differs)}</b></div>
      </div>`;
  }

  function renderWeightsCallout() {
    const paperTop = D.meta.paper_top_arm, lw = D.method_summary.regression_length_weights;
    $("#weights-callout").innerHTML = `
      <h3>Weighting changes the winner</h3>
      <p>The paper's winner, <b>${paperTop}</b>, ranks <b>#${mainRank[paperTop]}</b> in our people-weighted main analysis. With the paper's cohort weights, the top arm becomes <b>${lw.top_arm}</b>.</p>
      <p>Both are valid averages over different people. A top rank that moves with such choices is weak evidence on its own, which is what chapter 02 is about.</p>`;
  }

  /* ================================================================== 02 WINNERS */
  let slopePrev = null;
  const slopeDomain = (() => {
    let lo = 0, hi = 0;
    for (const a of ["main", "paper"]) for (const r of D.shrinkage[a]) { lo = Math.min(lo, r.raw, r.shrunk); hi = Math.max(hi, r.raw, r.shrunk); }
    return nice(lo, hi, 5);
  })();

  function renderSlope(mode) {   // mode: "replay" | "switch" | false
    const box = $("#slope");
    const w = D.winners[state.analysis];
    legend("#slope-legend", [["line", "var(--s2)", "Raw top five"], ["line", "var(--muted-mark)", "Other programmes"], ["tick", "var(--ink-3)", `Average programme (μ = ${num(w.mean_effect_mu)})`]]);
    $("#slope-foot").innerHTML = state.analysis === "main"
      ? `<strong>${w.winner}</strong> falls from ${signed(w.winner_raw)} (${pct(w.winner_raw_lift)} lift) to ${signed(w.winner_shrunk)} (${pct(w.winner_shrunk_lift)}), 95% interval ${ci(...w.winner_shrunk_95)}. It stays first, with a <strong>${pct(w.chance_winner_is_truly_best)}</strong> chance of truly being the best.`
      : `With the paper's estimates, <strong>${w.winner}</strong> falls from ${pct(w.winner_raw_lift)} to ${pct(w.winner_shrunk_lift)} lift, and first place passes to <strong>${w.winner_after_shrinkage}</strong>, though the top arms are nearly tied.`;
    if (maybeTable("slope", box)) { slopePrev = null; return; }
    const rows = D.shrinkage[state.analysis];
    const top5 = new Set([...rows].sort((a, b) => a.raw_rank - b.raw_rank).slice(0, 5).map(r => r.arm));
    const W = box.clientWidth, H = 440, top = 34, bottom = 18;
    const labelArea = Math.min(240, W * 0.42);
    const xL = 54, xR = W - labelArea - 10;
    const svg = svgIn(box, W, H, "Raw and shrunken estimates for every programme");
    const y = lin(slopeDomain[0], slopeDomain[1], H - bottom, top);
    axisY(svg, y, xL - 8, xR, ticks(slopeDomain[0], slopeDomain[1], 5), v => num(v, 1));
    S("text", { x: xL, y: 14, "text-anchor": "middle", class: "axis-title", text: "Raw" }, svg);
    S("text", { x: xR, y: 14, "text-anchor": "middle", class: "axis-title", text: "Shrunk" }, svg);
    S("line", { x1: xL, x2: xR, y1: y(w.mean_effect_mu), y2: y(w.mean_effect_mu), "stroke-width": 1.5, style: "stroke:var(--ink-3)" }, svg);

    const order = [...rows].sort((a, b) => (top5.has(a.arm) || a.arm === state.selected) - (top5.has(b.arm) || b.arm === state.selected));
    const nodes = [];
    for (const r of order) {
      const hl = top5.has(r.arm), sel = r.arm === state.selected;
      const color = sel ? "var(--ink)" : hl ? "var(--s2)" : "var(--muted-mark)";
      const g = S("g", { class: "slope-row", tabindex: hl || sel ? 0 : -1 }, svg);
      const line = S("line", { x1: xL, x2: xR, "stroke-width": hl || sel ? 2 : 1.2, "stroke-linecap": "round", style: `stroke:${color}`, opacity: hl || sel ? 1 : .55 }, g);
      const d1 = S("circle", { cx: xL, r: hl || sel ? 4 : 2.5, style: `fill:${color}` }, g);
      const d2 = S("circle", { cx: xR, r: hl || sel ? 4.5 : 2.5, style: `fill:${color};stroke:var(--card);stroke-width:2;paint-order:stroke` }, g);
      const hitL = S("line", { x1: xL, x2: xR, "stroke-width": 10, class: "hit", style: "stroke:transparent;cursor:pointer" }, g);
      bindTip(g, `<div class="t">${r.arm}</div>${tipRow("Raw estimate", signed(r.raw, 3))}${tipRow("After shrinkage", signed(r.shrunk, 3))}${tipRow("95% interval", ci(r.lo, r.hi, 3))}${tipRow("Rank raw → shrunk", `${r.raw_rank} → ${r.shrunk_rank}`)}${tipRow("Chance truly best", pct(r.p_best, 1))}${tipRow("Standard error", num(r.raw_se, 3))}<div class="hint">Click to spotlight</div>`, () => selectArm(r.arm));
      nodes.push({ r, line, d1, d2, hitL, hl: hl || sel });
    }
    // Right-hand labels for the top five and the spotlighted arm, spread so they never overlap.
    const labeled = rows.filter(r => top5.has(r.arm) || r.arm === state.selected).sort((a, b) => b.shrunk - a.shrunk);
    let lastY = -Infinity;
    const lbls = labeled.map(r => {
      let ly = Math.max(y(r.shrunk) + 4, lastY + 15); lastY = ly;
      const t = S("text", { x: xR + 12, y: ly, class: r.arm === state.selected ? "lbl-strong" : "lbl", text: `${r.shrunk_rank}. ${fit(r.arm, labelArea - 60, 11.5)} ${signed(r.shrunk)}` }, svg);
      return { r, t, ly };
    });

    const prev = slopePrev, target = Object.fromEntries(rows.map(r => [r.arm, { raw: r.raw, shrunk: r.shrunk }]));
    const place = t => {
      for (const n of nodes) {
        let a, b;
        if (mode === "replay") { a = n.r.raw; b = mix(n.r.raw, n.r.shrunk, t); }
        else if (mode === "switch" && prev && prev[n.r.arm]) { a = mix(prev[n.r.arm].raw, n.r.raw, t); b = mix(prev[n.r.arm].shrunk, n.r.shrunk, t); }
        else { a = n.r.raw; b = n.r.shrunk; }
        n.line.setAttribute("y1", y(a)); n.line.setAttribute("y2", y(b));
        n.hitL.setAttribute("y1", y(a)); n.hitL.setAttribute("y2", y(b));
        n.d1.setAttribute("cy", y(a)); n.d2.setAttribute("cy", y(b));
      }
      for (const l of lbls) l.t.setAttribute("opacity", mode === "replay" ? Math.max(0, (t - .6) / .4) : 1);
    };
    if (mode) tween("slope", mode === "replay" ? 1600 : 800, place); else place(1);
    slopePrev = target;
  }
  tables.slope = () => ({ head: ["Programme", "Raw", "Shrunk", "95% interval", "Rank raw → shrunk", "Chance best"],
    rows: [...D.shrinkage[state.analysis]].sort((a, b) => a.shrunk_rank - b.shrunk_rank).map(r => [r.arm, signed(r.raw, 3), signed(r.shrunk, 3), ci(r.lo, r.hi, 3), `${r.raw_rank} → ${r.shrunk_rank}`, pct(r.p_best, 1)]) });

  const SPLIT_OVER = { raw: D.splits.map(s => s[1] - s[3]), shrunk: D.splits.map(s => s[2] - s[3]) };
  function renderHist() {
    const box = $("#hist"), ss = D.split_summary;
    legend("#hist-legend", [["square", "var(--s2)", `Raw winner · mean ${signed(ss.overstatement_raw.mean, 3)}`], ["square", "var(--s1)", `After shrinkage · mean ${signed(ss.overstatement_shrunk.mean, 3)}`]]);
    if (maybeTable("hist", box)) return;
    const all = [...SPLIT_OVER.raw, ...SPLIT_OVER.shrunk];
    const bw = 0.025, lo = Math.floor(Math.min(...all) / bw) * bw, hi = Math.ceil(Math.max(...all) / bw) * bw;
    const nb = Math.round((hi - lo) / bw);
    const bins = k => { const c = new Array(nb).fill(0); for (const v of SPLIT_OVER[k]) c[Math.min(nb - 1, Math.floor((v - lo) / bw + 1e-9))]++; return c; };
    const B = { raw: bins("raw"), shrunk: bins("shrunk") };
    const maxC = Math.max(...B.raw, ...B.shrunk);
    const W = box.clientWidth, panelH = 92, gap = 26, top = 10, left = 12, right = 12;
    const H = top + panelH * 2 + gap + 34;
    const svg = svgIn(box, W, H, "Distribution of overstatement across 1,000 splits");
    const x = lin(lo, hi, left, W - right);
    [["raw", "var(--s2)", 0, "Raw winner"], ["shrunk", "var(--s1)", 1, "After shrinkage"]].forEach(([k, color, i, name]) => {
      const y0 = top + i * (panelH + gap), y = lin(0, maxC, y0 + panelH, y0 + 8);
      S("line", { x1: left, x2: W - right, y1: y0 + panelH, y2: y0 + panelH, class: "axis-line" }, svg);
      B[k].forEach((c, j) => {
        if (!c) return;
        const x0 = x(lo + j * bw), x1 = x(lo + (j + 1) * bw);
        const r = S("rect", { x: x0 + 1, width: Math.max(1, x1 - x0 - 2), y: y(c), height: y0 + panelH - y(c), rx: 2, style: `fill:${color}`, opacity: .9 }, svg);
        const h = S("rect", { x: x0, width: x1 - x0, y: y0, height: panelH, class: "hit" }, svg);
        bindTip(h, `<div class="t">${name}</div>${tipRow("Overstatement", `${signed(lo + j * bw, 3)} to ${signed(lo + (j + 1) * bw, 3)}`)}${tipRow("Splits", `${c} of ${ss.splits}`)}`);
        void r;
      });
      const m = k === "raw" ? ss.overstatement_raw.mean : ss.overstatement_shrunk.mean;
      S("line", { x1: x(m), x2: x(m), y1: y0 + 2, y2: y0 + panelH, "stroke-width": 1.5, style: "stroke:var(--ink)" }, svg);
      S("text", { x: x(m) + 5, y: y0 + 12, class: "lbl-strong", text: `mean ${signed(m, 3)}` }, svg);
    });
    S("line", { x1: x(0), x2: x(0), y1: top, y2: top + panelH * 2 + gap, class: "zero-line" }, svg);
    S("text", { x: x(0) - 5, y: top + panelH + gap - 8, "text-anchor": "end", class: "ref-lbl", text: "no bias" }, svg);
    for (const v of ticks(lo, hi, 6)) S("text", { x: x(v), y: H - 16, "text-anchor": "middle", class: "tick", text: signed(v, 1) }, svg);
    S("text", { x: (left + W - right) / 2, y: H - 1, "text-anchor": "middle", class: "axis-title", text: "First-half estimate minus second-half estimate (visits/week)" }, svg);
  }
  tables.hist = () => {
    const ss = D.split_summary;
    return { head: ["Measure", "Raw winner", "After shrinkage"], rows: [
      ["Mean overstatement", signed(ss.overstatement_raw.mean, 3), signed(ss.overstatement_shrunk.mean, 3)],
      ["10th percentile", signed(ss.overstatement_raw.p10, 3), signed(ss.overstatement_shrunk.p10, 3)],
      ["90th percentile", signed(ss.overstatement_raw.p90, 3), signed(ss.overstatement_shrunk.p90, 3)],
      ["95% interval covers second half", pct(ss.coverage_winner.raw, 1), pct(ss.coverage_winner.shrunk, 1)],
      ["Splits", ss.splits, ss.splits]] };
  };

  function drawSplit(i) {
    const [winner, raw, shrunk, check, rank] = D.splits[i];
    const ss = D.split_summary;
    $("#draw-body").innerHTML = `
      <p class="winner">Split <b>#${i + 1}</b>: half A crowns <b>${winner}</b></p>
      <div class="draw-flow">
        <div class="step flash"><div class="k">Half A estimate</div><div class="v">${signed(raw, 3)}</div><div class="s">picked as best of 53</div></div>
        <div class="arrow">→</div>
        <div class="step flash"><div class="k">Shrunk estimate</div><div class="v">${signed(shrunk, 3)}</div><div class="s">from half A only</div></div>
        <div class="arrow">→</div>
        <div class="step flash"><div class="k">Half B measures</div><div class="v">${signed(check, 3)}</div><div class="s">rank #${rank} of 53 on half B</div></div>
      </div>
      <p class="verdict">Raw was off by <b>${signed(raw - check, 3)}</b>, shrunk by <b>${signed(shrunk - check, 3)}</b>. Across all ${int(ss.splits)} splits: raw ${signed(ss.overstatement_raw.mean, 3)} on average (${pct(ss.overstatement_relative_to_second_half)} of the second-half value), shrunk ${signed(ss.overstatement_shrunk.mean, 3)}; absolute bias falls ${pct(ss.reduction_in_absolute_bias)}.</p>`;
  }

  /* ================================================================== 03 HTE */
  const COMPARISONS = [...new Set(D.hte.tests.map(t => t.comparison))];
  const MODELS = Object.keys(MODEL_STYLE);
  function renderCalib() {
    const box = $("#calib");
    legend("#calib-legend", MODELS.map(m => [MODEL_STYLE[m].shape === "circle" ? "dot" : MODEL_STYLE[m].shape, MODEL_STYLE[m].color, MODEL_STYLE[m].label]));
    if (maybeTable("calib", box)) return;
    const rowH = 19, groupGap = 14, top = 50, bottom = 36;
    const W = box.clientWidth, labelW = Math.min(190, W * 0.36);
    const H = top + COMPARISONS.length * (MODELS.length * rowH + groupGap) - groupGap + bottom;
    const svg = svgIn(box, W, H, "Calibration slope with 95% interval for each comparison and model");
    let lo = 0, hi = 1;
    for (const t of D.hte.tests) { lo = Math.min(lo, t.slope - 1.96 * t.slope_se); hi = Math.max(hi, t.slope + 1.96 * t.slope_se); }
    // Causal-forest intervals are very wide; clip the axis and mark clipped ends with an arrow.
    lo = Math.max(-1.5, lo); hi = Math.min(2.5, hi);
    [lo, hi] = nice(lo, hi, 6);
    const x = lin(lo, hi, labelW + 14, W - 18);
    axisX(svg, x, top - 6, H - bottom + 4, ticks(lo, hi, 6), v => num(v, 1), { bottom: true });
    S("line", { x1: x(1), x2: x(1), y1: top - 6, y2: H - bottom + 4, "stroke-width": 1.5, style: "stroke:var(--ink-3)" }, svg);
    S("text", { x: x(0) - 6, y: top - 30, "text-anchor": "end", class: "ref-lbl", text: "no signal ← 0" }, svg);
    S("text", { x: x(1) + 6, y: top - 30, "text-anchor": "start", class: "ref-lbl", text: "1 → fully real" }, svg);
    S("text", { x: (x(lo) + x(hi)) / 2, y: H - 4, "text-anchor": "middle", class: "axis-title", text: "Calibration slope (best linear predictor)" }, svg);
    let yy = top;
    for (const c of COMPARISONS) {
      const gTop = yy;
      for (const m of MODELS) {
        const t = D.hte.tests.find(q => q.comparison === c && q.model === m);
        const cy = yy + rowH / 2, st = MODEL_STYLE[m];
        const sel = state.hte.comparison === c && state.hte.model === m;
        const g = S("g", { class: "row" + (sel ? " selected" : ""), tabindex: 0, role: "button", "aria-label": `${c}, ${m}: slope ${num(t.slope)}` }, svg);
        S("rect", { x: labelW - 4, y: yy, width: W - labelW + 4, height: rowH, rx: 4, class: "row-bg" }, g);
        const a0 = t.slope - 1.96 * t.slope_se, a1 = t.slope + 1.96 * t.slope_se;
        S("line", { x1: x(Math.max(lo, a0)), x2: x(Math.min(hi, a1)), y1: cy, y2: cy, "stroke-width": 2, "stroke-linecap": "round", style: `stroke:${st.color}` }, g);
        if (a0 < lo) S("path", { d: `M${x(lo) + 5} ${cy - 4}L${x(lo) - 1} ${cy}L${x(lo) + 5} ${cy + 4}`, fill: "none", "stroke-width": 2, style: `stroke:${st.color}` }, g);
        if (a1 > hi) S("path", { d: `M${x(hi) - 5} ${cy - 4}L${x(hi) + 1} ${cy}L${x(hi) - 5} ${cy + 4}`, fill: "none", "stroke-width": 2, style: `stroke:${st.color}` }, g);
        marker(g, st.shape, x(t.slope), cy, 4.5, st.color);
        bindTip(g, `<div class="t">${c} · ${m}</div>${tipRow("Slope", `${num(t.slope)} (SE ${num(t.slope_se)})`)}${tipRow("95% CI", ci(t.slope - 1.96 * t.slope_se, t.slope + 1.96 * t.slope_se))}${tipRow("p (slope > 0)", pval(t.p))}${tipRow("Holm-adjusted p", pval(t.p_holm))}${tipRow("Detected", t.detected ? "yes" : "no")}${tipRow("Evaluation people", int(t.n))}<div class="hint">Click for effects by fifth</div>`,
          () => { state.hte = { comparison: c, model: m }; renderCalib(); renderGates(); });
        yy += rowH;
      }
      S("text", { x: labelW - 12, y: (gTop + yy) / 2 + 4, "text-anchor": "end", class: state.hte.comparison === c ? "lbl-strong" : "lbl", text: fit(c, labelW - 16, 11.5) }, svg);
      yy += groupGap;
    }
  }
  tables.calib = () => ({ head: ["Comparison", "Model", "Slope", "SE", "p", "Holm p", "Detected", "People"],
    rows: D.hte.tests.map(t => [t.comparison, t.model, num(t.slope), num(t.slope_se), pval(t.p), pval(t.p_holm), t.detected ? "yes" : "no", int(t.n)]) });

  function renderGates() {
    const box = $("#gates"), { comparison: c, model: m } = state.hte, st = MODEL_STYLE[m];
    const rows = D.hte.gates.filter(g => g.comparison === c && g.model === m).sort((a, b) => a.group - b.group);
    const t = D.hte.tests.find(q => q.comparison === c && q.model === m);
    $("#gates-title").textContent = `${c} · ${m}`;
    $("#gates-foot").innerHTML = `Top minus bottom fifth: <strong>${signed(t.tmb, 3)}</strong> (SE ${num(t.tmb_se, 3)}, p = ${pval(t.tmb_p)}). Average effect ${signed(t.ate, 3)}. Heterogeneity detected: <strong>${t.detected ? "yes" : "no"}</strong>.`;
    legend("#gates-legend", [["square", st.color, "Measured effect (line: 95% CI)"], ["tick", "var(--ink)", "Model's prediction"], ["line", "var(--ink-3)", `Average effect ${signed(t.ate)}`]]);
    if (maybeTable("gates", box)) return;
    const W = box.clientWidth, H = 310, top = 14, bottom = 46, left = 52, right = 14;
    const svg = svgIn(box, W, H, `Effect by predicted-benefit fifth, ${c}, ${m}`);
    let lo = 0, hi = 0;
    for (const r of rows) { lo = Math.min(lo, r.est - 1.96 * r.se, r.pred); hi = Math.max(hi, r.est + 1.96 * r.se, r.pred); }
    [lo, hi] = nice(lo, hi, 5);
    const y = lin(lo, hi, H - bottom, top);
    axisY(svg, y, left, W - right, ticks(lo, hi, 5), v => num(v, 1));
    const band = (W - left - right) / rows.length, bw = Math.min(46, band * 0.5);
    S("line", { x1: left, x2: W - right, y1: y(t.ate), y2: y(t.ate), "stroke-width": 1.5, style: "stroke:var(--ink-3)" }, svg);
    rows.forEach((r, i) => {
      const cx = left + band * (i + .5);
      const y0 = y(0), y1 = y(r.est);
      const bar = S("path", { style: `fill:${st.color}`, opacity: .9 }, svg);
      const drawBar = k => {
        const yv = mix(y0, y1, k), up = yv < y0, h = Math.abs(yv - y0), rr = Math.min(4, h);
        bar.setAttribute("d", up
          ? `M${cx - bw / 2} ${y0}V${yv + rr}Q${cx - bw / 2} ${yv} ${cx - bw / 2 + rr} ${yv}H${cx + bw / 2 - rr}Q${cx + bw / 2} ${yv} ${cx + bw / 2} ${yv + rr}V${y0}Z`
          : `M${cx - bw / 2} ${y0}V${yv - rr}Q${cx - bw / 2} ${yv} ${cx - bw / 2 + rr} ${yv}H${cx + bw / 2 - rr}Q${cx + bw / 2} ${yv} ${cx + bw / 2} ${yv - rr}V${y0}Z`);
      };
      tween("gate" + i, 700 + i * 60, drawBar);
      S("line", { x1: cx, x2: cx, y1: y(r.est - 1.96 * r.se), y2: y(r.est + 1.96 * r.se), "stroke-width": 1.5, style: "stroke:var(--ink)", opacity: .7 }, svg);
      S("line", { x1: cx - bw / 2 - 5, x2: cx + bw / 2 + 5, y1: y(r.pred), y2: y(r.pred), "stroke-width": 2.5, "stroke-linecap": "round", style: "stroke:var(--ink)" }, svg);
      S("text", { x: cx, y: H - bottom + 18, "text-anchor": "middle", class: "lbl", text: ["Lowest", "2nd", "3rd", "4th", "Highest"][i] }, svg);
      const h = S("rect", { x: cx - band / 2, y: top, width: band, height: H - bottom - top, class: "hit" }, svg);
      bindTip(h, `<div class="t">Predicted-benefit fifth ${r.group}</div>${tipRow("Measured effect", signed(r.est, 3))}${tipRow("95% CI", ci(r.est - 1.96 * r.se, r.est + 1.96 * r.se, 3))}${tipRow("Model predicted", signed(r.pred, 3))}${tipRow("People", int(r.n))}`);
    });
    S("text", { x: (left + W - right) / 2, y: H - 8, "text-anchor": "middle", class: "axis-title", text: "Fifth of people, ranked by the model's predicted benefit" }, svg);
  }
  tables.gates = () => {
    const { comparison: c, model: m } = state.hte;
    return { head: ["Fifth", "Measured", "95% CI", "Predicted", "People"],
      rows: D.hte.gates.filter(g => g.comparison === c && g.model === m).sort((a, b) => a.group - b.group).map(r => [r.group, signed(r.est, 3), ci(r.est - 1.96 * r.se, r.est + 1.96 * r.se, 3), signed(r.pred, 3), int(r.n)]) };
  };

  /* ================================================================== 04 POLICY */
  const best = D.policy.summary.best_single_arm;
  function policyRows() {
    // "Best single arm" duplicates its Everyone row; the post hoc fallback row duplicates the arm it assigns.
    return D.policy.values.filter(r => r.scenario === state.cost && r.policy !== "Best single arm" && !r.policy.includes("fallback")).map(r => {
      let kind, label, budget = null;
      if (r.policy === "Control for everyone") { kind = "bench"; label = "Control for everyone"; }
      else if (r.policy === "Random arm") { kind = "bench"; label = "Random programme"; }
      else if (r.policy === "Personalised") { kind = "pers"; label = "Personalised"; }
      else if (r.policy.startsWith("Personalised within")) { kind = "persB"; budget = r.policy.split("$")[1]; label = "$" + budget; }
      else if (r.policy.startsWith("One arm within")) { kind = "oneB"; budget = r.policy.split("$")[1]; label = "$" + budget; }
      else { kind = "single"; label = r.policy.replace("Everyone: ", "") + (r.policy.endsWith(best) ? " (best single)" : ""); }
      return { ...r, kind, label, budget };
    });
  }
  const KIND = { bench: "var(--ink-3)", pers: "var(--s1)", persB: "var(--s1)", single: "var(--s2)", oneB: "var(--s2)" };

  function renderFrontier() {
    const box = $("#frontier");
    legend("#frontier-legend", [["dot", "var(--s1)", "Personalised (line: within a budget)"], ["dot", "var(--s2)", "One programme for everyone (line: for a random share)"], ["ring", "var(--ink-3)", "Benchmarks"]]);
    if (maybeTable("frontier", box)) return;
    const rows = policyRows();
    const W = box.clientWidth, H = 470, top = 20, bottom = 46, left = 56, right = 20;
    const svg = svgIn(box, W, H, "Gain in visits per week against spend per person for each policy");
    const maxS = Math.max(...rows.map(r => r.spend)) * 1.08;
    const sx = v => left + Math.sqrt(Math.max(0, v)) / Math.sqrt(maxS) * (W - left - right);
    let lo = 0, hi = 0;
    for (const r of rows) { lo = Math.min(lo, r.gain_lo ?? r.gain); hi = Math.max(hi, r.gain_hi ?? r.gain); }
    [lo, hi] = nice(lo, hi, 5);
    const y = lin(lo, hi, H - bottom, top);
    axisY(svg, y, left, W - right, ticks(lo, hi, 5), v => num(v, 1));
    for (const v of [0, 0.5, 1, 2, 5, 10, 15].filter(v => v <= maxS)) {
      S("line", { x1: sx(v), x2: sx(v), y1: top, y2: H - bottom, class: "grid-line" }, svg);
      S("text", { x: sx(v), y: H - bottom + 16, "text-anchor": "middle", class: "tick", text: "$" + v }, svg);
    }
    S("text", { x: (left + W - right) / 2, y: H - 8, "text-anchor": "middle", class: "axis-title", text: "Spend per person over four weeks (square-root scale)" }, svg);
    S("text", { x: 14, y: (top + H - bottom) / 2, transform: `rotate(-90 14 ${(top + H - bottom) / 2})`, "text-anchor": "middle", class: "axis-title", text: "Extra visits per week vs control" }, svg);

    for (const k of ["persB", "oneB"]) {
      const pts = rows.filter(r => r.kind === k).sort((a, b) => a.spend - b.spend);
      S("path", { d: pts.map((r, i) => `${i ? "L" : "M"}${sx(r.spend)} ${y(r.gain)}`).join(""), fill: "none", "stroke-width": 2, "stroke-linejoin": "round", style: `stroke:${KIND[k]}`, opacity: .45 }, svg);
    }
    const items = [];
    for (const r of rows) {
      const cx = sx(r.spend), cy = y(r.gain), color = KIND[r.kind];
      const g = S("g", { class: "pt", tabindex: 0, role: "img", "aria-label": `${r.policy}: gain ${signed(r.gain)}, spend ${money(r.spend)}` }, svg);
      if (r.gain_lo != null && r.kind !== "bench" || r.policy === "Random arm")
        S("line", { x1: cx, x2: cx, y1: y(r.gain_lo), y2: y(r.gain_hi), "stroke-width": 1.5, style: `stroke:${color}`, opacity: .55 }, g);
      if (r.kind === "bench") S("circle", { cx, cy, r: 5, style: `fill:var(--card);stroke:${color};stroke-width:2` }, g);
      else marker(g, "circle", cx, cy, r.kind.endsWith("B") ? 4 : 5.5, color);
      S("circle", { cx, cy, r: 13, class: "hit" }, g);
      bindTip(g, `<div class="t">${r.policy}</div>${tipRow("Gain vs control", `${signed(r.gain, 3)}`)}${r.policy !== "Control for everyone" ? tipRow("95% CI", ci(r.gain_lo, r.gain_hi, 3)) + tipRow("vs best single", `${signed(r.vs_best, 3)} (${ci(r.vs_best_lo, r.vs_best_hi, 2)})`) : ""}${tipRow("Spend / person", money(r.spend))}${r.per_dollar != null ? tipRow("Extra visits per $", `${num(r.per_dollar)} (${ci(r.per_dollar_lo, r.per_dollar_hi)})`) : ""}`);
      // Budget points are labelled only at the budget the slider below selects.
      const atBudget = r.budget === BUDGETS[state.budget];
      if (atBudget) S("circle", { cx, cy, r: 9, fill: "none", "stroke-width": 1.5, style: `stroke:${color}` }, g);
      if (!r.kind.endsWith("B") || atBudget)
        items.push({ x: cx, y: cy, text: r.kind.endsWith("B") ? `${r.kind === "persB" ? "Personalised" : "One programme"} · $${r.budget}` : r.label, r: 7, prio: r.kind.endsWith("B") ? 1 : 0 });
    }
    items.sort((a, b) => a.prio - b.prio);
    items[0].obstacles = rows.map(r => ({ x: sx(r.spend) - 6, y: y(r.gain) - 6, w: 12, h: 12 }));
    for (const l of placeLabels(items, { x0: left, x1: W - right, y0: top, y1: H - bottom }))
      S("text", { x: l.lx, y: l.ly, "text-anchor": l.anchor, class: "lbl-strong", text: l.text, style: l.prio ? "font-weight:500" : "" }, svg);
  }
  tables.frontier = () => ({ head: ["Policy", "Gain vs control", "95% CI", "Spend", "Visits per $"],
    rows: policyRows().sort((a, b) => a.spend - b.spend).map(r => [r.policy, signed(r.gain, 3), r.gain_lo != null ? ci(r.gain_lo, r.gain_hi, 3) : "—", money(r.spend), r.per_dollar != null ? `${num(r.per_dollar)} (${ci(r.per_dollar_lo, r.per_dollar_hi)})` : "—"]) });

  function renderVersus() {
    const m = D.policy.summary.main, fb = D.policy.summary.fallback;
    const W = 300, H = 44;
    const lo = Math.min(m.ci_95[0], m.ipw_ci_95[0]) - 0.02, hi = Math.max(m.ci_95[1], m.ipw_ci_95[1]) + 0.02;
    $("#versus-card").innerHTML = `
      <div class="versus">
        <h3>Personalised minus best single programme</h3>
        <p class="note" style="margin:0">Planned test · ${best} for everyone is the benchmark</p>
        <div class="big">${signed(m.estimate)}</div>
        <div class="ci">visits/week · 95% CI ${signed(m.ci_95[0])} to ${signed(m.ci_95[1])}</div>
        <div id="versus-svg" style="margin-top:12px"></div>
        <span class="verdict-chip">No evidence of a gain: the interval includes zero</span>
        <p>Inverse-probability weighting agrees: ${signed(m.ipw_estimate)} (${signed(m.ipw_ci_95[0])} to ${signed(m.ipw_ci_95[1])}).</p>
        <p>Post hoc check: the effect models never beat a constant in cross-validation. Falling back to a constant makes the rule give everyone ${fb.assigned}: ${signed(fb.minus_best_single.estimate)} (${signed(fb.minus_best_single.ci_95[0])} to ${signed(fb.minus_best_single.ci_95[1])}). No evidence either way that targeting helps.</p>
      </div>`;
    const box = $("#versus-svg"), w = box.clientWidth || W;
    const svg = svgIn(box, w, H + 16, "Interval for personalised minus best single");
    const x = lin(lo, hi, 8, w - 8);
    S("line", { x1: x(0), x2: x(0), y1: 2, y2: H + 4, class: "zero-line" }, svg);
    S("text", { x: x(0) + 4, y: H + 14, class: "ref-lbl", text: "0" }, svg);
    [["Doubly robust", m.estimate, m.ci_95, "var(--s1)", 16], ["IPW", m.ipw_estimate, m.ipw_ci_95, "var(--ink-3)", 42]].forEach(([n, e, c, col, yy]) => {
      S("line", { x1: x(c[0]), x2: x(c[1]), y1: yy, y2: yy, "stroke-width": 2, "stroke-linecap": "round", style: `stroke:${col}` }, svg);
      marker(svg, "circle", x(e), yy, 4.5, col);
      S("text", { x: x(c[0]), y: yy - 6, class: "ref-lbl", text: n }, svg);
    });
  }

  function renderPerDollar() {
    const box = $("#perdollar");
    if (maybeTable("perdollar", box)) return;
    const rows = D.policy.values.filter(r => r.scenario === state.cost && r.policy.startsWith("Everyone: ")).sort((a, b) => b.per_dollar - a.per_dollar);
    const W = box.clientWidth, rowH = 40, labelW = Math.min(150, W * 0.42), top = 6, H = top + rows.length * rowH + 28;
    const svg = svgIn(box, W, H, "Extra visits per dollar for each single programme");
    let lo = 0, hi = 0;
    for (const r of rows) { lo = Math.min(lo, r.per_dollar_lo); hi = Math.max(hi, r.per_dollar_hi); }
    [lo, hi] = nice(lo, hi, 4);
    const x = lin(lo, hi, labelW + 8, W - 40);
    axisX(svg, x, top, H - 26, ticks(lo, hi, 4), v => num(v, 1), { top: false, bottom: true });
    rows.forEach((r, i) => {
      const cy = top + i * rowH + rowH / 2, name = r.policy.replace("Everyone: ", "");
      S("text", { x: labelW, y: cy - 2, "text-anchor": "end", class: "lbl", text: fit(name, labelW - 4) }, svg);
      S("text", { x: labelW, y: cy + 11, "text-anchor": "end", class: "ref-lbl", text: money(r.spend) + " / person" }, svg);
      const bar = S("rect", { x: x(0), y: cy - 7, height: 14, width: 0, rx: 4, style: "fill:var(--s1)", opacity: name === "Loss-Framed Micro-Incentives" ? 1 : .55 }, svg);
      tween("pd" + i, 800 + i * 80, t => bar.setAttribute("width", Math.max(0, x(r.per_dollar * t) - x(0))));
      S("line", { x1: x(r.per_dollar_lo), x2: x(r.per_dollar_hi), y1: cy, y2: cy, "stroke-width": 1.5, style: "stroke:var(--ink)", opacity: .6 }, svg);
      S("text", { x: x(r.per_dollar_hi) + 6, y: cy + 4, class: "lbl-strong", text: num(r.per_dollar) }, svg);
      const h = S("rect", { x: 0, y: cy - rowH / 2, width: W, height: rowH, class: "hit" }, svg);
      bindTip(h, `<div class="t">Everyone: ${name}</div>${tipRow("Extra visits per $", num(r.per_dollar, 3))}${tipRow("95% CI", ci(r.per_dollar_lo, r.per_dollar_hi, 3))}${tipRow("Gain vs control", `${signed(r.gain, 3)} (${ci(r.gain_lo, r.gain_hi)})`)}${tipRow("Spend / person", money(r.spend))}`);
    });
  }
  tables.perdollar = () => ({ head: ["Everyone gets", "Visits per $", "95% CI", "Spend"],
    rows: D.policy.values.filter(r => r.scenario === state.cost && r.policy.startsWith("Everyone: ")).sort((a, b) => b.per_dollar - a.per_dollar).map(r => [r.policy.replace("Everyone: ", ""), num(r.per_dollar, 3), ci(r.per_dollar_lo, r.per_dollar_hi, 3), money(r.spend)]) });

  function renderBudget() {
    const b = BUDGETS[state.budget];
    $("#budget-ticks").innerHTML = BUDGETS.map((v, i) => `<span class="${i === state.budget ? "on" : ""}">$${v}</span>`).join("");
    const rows = D.policy.values.filter(r => r.scenario === "high");
    const pers = rows.find(r => r.policy === `Personalised within $${b}`), one = rows.find(r => r.policy === `One arm within $${b}`);
    const diff = D.policy.summary.same_budget[b], rule = D.policy.summary.budget_rules[b];
    $("#budget-text").innerHTML = `The one-arm rule gives <b>${rule.one_arm}</b> to <b>${pct(rule.one_arm_share)}</b> of people at random. Difference: <b>${signed(diff.estimate, 3)}</b> (95% CI ${ci(diff.ci_95[0], diff.ci_95[1], 3)}), ${diff.ci_95[0] > 0 ? "a significant gain" : "not distinguishable"}.${b === "1.08" ? " $1.08 is the planned main budget." : ""}`;
    const box = $("#budget-chart"), W = box.clientWidth, rowH = 30, labelW = 150, H = rowH * 3 + 30;
    const svg = svgIn(box, W, H, "Gain of each strategy at the chosen budget");
    const all = [pers.gain_lo, pers.gain_hi, one.gain_lo, one.gain_hi, ...diff.ci_95];
    const [lo, hi] = nice(Math.min(0, ...rows.filter(r => r.policy.includes("within")).flatMap(r => [r.gain_lo]), ...Object.values(D.policy.summary.same_budget).map(d => d.ci_95[0]), ...all), Math.max(...rows.filter(r => r.policy.includes("within")).map(r => r.gain_hi), ...all), 5);
    const x = lin(lo, hi, labelW + 8, W - 16);
    axisX(svg, x, 4, H - 24, ticks(lo, hi, 5), v => signed(v, 1).replace("+0.0", "0"), { top: false, bottom: true });
    [["Personalised", pers.gain, pers.gain_lo, pers.gain_hi, "var(--s1)", `spend ${money(pers.spend)}`], ["One programme, random share", one.gain, one.gain_lo, one.gain_hi, "var(--s2)", `spend ${money(one.spend)}`], ["Difference", diff.estimate, diff.ci_95[0], diff.ci_95[1], "var(--ink)", "personalised − one"]].forEach(([n, e, l, h, col, sub], i) => {
      const cy = 10 + i * rowH + 6;
      S("text", { x: labelW, y: cy, "text-anchor": "end", class: i === 2 ? "lbl-strong" : "lbl", text: n }, svg);
      S("text", { x: labelW, y: cy + 11, "text-anchor": "end", class: "ref-lbl", text: sub }, svg);
      const ln = S("line", { y1: cy + 2, y2: cy + 2, "stroke-width": 2.5, "stroke-linecap": "round", style: `stroke:${col}` }, svg);
      const mk = marker(svg, "circle", 0, cy + 2, 5, col);
      const prev = renderBudget.prev && renderBudget.prev[i];
      tween("bud" + i, 500, t => {
        const L = prev ? mix(prev[1], l, t) : l, Hh = prev ? mix(prev[2], h, t) : h, E = prev ? mix(prev[0], e, t) : e;
        ln.setAttribute("x1", x(L)); ln.setAttribute("x2", x(Hh)); mk.setAttribute("cx", x(E));
      });
    });
    renderBudget.prev = [[pers.gain, pers.gain_lo, pers.gain_hi], [one.gain, one.gain_lo, one.gain_hi], [diff.estimate, ...diff.ci_95]];
  }

  /* ================================================================== 05 LASTING */
  function renderScatter() {
    const box = $("#scatter"), wd = WINDOWS[state.window], s = D.longterm.summary[state.window];
    const rows = D.longterm.effects;
    const sigN = rows.filter(r => r[wd.p] < ALPHA).length;
    legend("#scatter-legend", [["dot", "var(--s1)", `p ≥ 0.05 after (${rows.length - sigN})`], ["dot", "var(--s2)", `p < 0.05 after, uncorrected (${sigN})`]]);
    if (maybeTable("scatter", box)) return;
    const W = box.clientWidth, H = 480, top = 18, bottom = 46, left = 56, right = 18;
    const svg = svgIn(box, W, H, `Effect during the programme against effect in ${wd.label}`);
    let xlo = 0, xhi = 0, ylo = 0, yhi = 0;
    for (const r of rows) { xlo = Math.min(xlo, r.during); xhi = Math.max(xhi, r.during); for (const k of ["after", "after_long"]) { ylo = Math.min(ylo, r[k]); yhi = Math.max(yhi, r[k]); } }
    [xlo, xhi] = nice(xlo, xhi, 6); [ylo, yhi] = nice(ylo, yhi, 5);
    const x = lin(xlo, xhi, left, W - right), y = lin(ylo, yhi, H - bottom, top);
    axisY(svg, y, left, W - right, ticks(ylo, yhi, 5), v => signed(v, 2).replace("+0.00", "0"));
    for (const v of ticks(xlo, xhi, 6)) {
      S("line", { x1: x(v), x2: x(v), y1: top, y2: H - bottom, class: v === 0 ? "zero-line" : "grid-line" }, svg);
      S("text", { x: x(v), y: H - bottom + 16, "text-anchor": "middle", class: "tick", text: num(v, 2) }, svg);
    }
    const dHi = Math.min(xhi, yhi);
    S("line", { x1: x(Math.max(xlo, ylo)), y1: y(Math.max(xlo, ylo)), x2: x(dHi), y2: y(dHi), "stroke-width": 1.5, style: "stroke:var(--ink-3)" }, svg);
    S("text", { x: x(dHi) + 6, y: y(dHi) + 12, class: "ref-lbl", text: "fully lasts" }, svg);
    S("text", { x: left + 6, y: y(0) + 14, class: "ref-lbl", text: "nothing lasts" }, svg);
    S("text", { x: (left + W - right) / 2, y: H - 8, "text-anchor": "middle", class: "axis-title", text: "During the programme, weeks 1–4 (extra visits/week)" }, svg);
    S("text", { x: 14, y: (top + H - bottom) / 2, transform: `rotate(-90 14 ${(top + H - bottom) / 2})`, "text-anchor": "middle", class: "axis-title", text: `After, ${wd.label.toLowerCase()} (extra visits/week)` }, svg);

    const pts = rows.map(r => ({ r, cx: x(r.during), cy: y(r[wd.key]), sig: r[wd.p] < ALPHA }));
    const g = S("g", {}, svg);
    const prev = renderScatter.prev;
    const circles = pts.map(p => {
      const sel = p.r.arm === state.selected;
      const c = marker(g, "circle", p.cx, prev && prev[p.r.arm] != null ? prev[p.r.arm] : p.cy, sel ? 6.5 : 4.5, sel ? "var(--ink)" : p.sig ? "var(--s2)" : "var(--s1)");
      if (state.selected && !sel) c.setAttribute("opacity", .45);
      return c;
    });
    tween("scatter", 700, t => circles.forEach((c, i) => {
      const p = pts[i], from = prev && prev[p.r.arm] != null ? prev[p.r.arm] : p.cy;
      c.setAttribute("cy", mix(from, p.cy, t));
    }));
    renderScatter.prev = Object.fromEntries(pts.map(p => [p.r.arm, p.cy]));

    // Selective direct labels: lasting leads, the in-period winner, the spotlighted arm.
    const want = new Set([s.winner_raw_after != null ? D.winners.main.winner : null, ...pts.filter(p => p.sig).map(p => p.r.arm), state.selected].filter(Boolean));
    const want2 = pts.filter(p => want.has(p.r.arm)).map(p => ({ x: p.cx, y: p.cy, r: 6, text: p.r.arm, weight: 600 }));
    if (want2.length) want2[0].obstacles = pts.map(q => ({ x: q.cx - 5, y: q.cy - 5, w: 10, h: 10 }));
    const lab = placeLabels(want2, { x0: left, x1: W - right, y0: top, y1: H - bottom });
    for (const l of lab) S("text", { x: l.lx, y: l.ly, "text-anchor": l.anchor, class: "lbl-strong", text: l.text }, svg);

    // Nearest-point hover over the whole plot.
    const hit = S("rect", { x: left, y: top, width: W - left - right, height: H - top - bottom, class: "hit", tabindex: 0, "aria-label": "Scatter of programmes; use the table view for values" }, svg);
    const ring = S("circle", { r: 9, fill: "none", "stroke-width": 2, style: "stroke:var(--ink)", opacity: 0 }, svg);
    let near = null;
    const html = p => `<div class="t">${p.r.arm}</div>${tipRow("During, weeks 1–4", signed(p.r.during, 3))}${tipRow(wd.label, signed(p.r[wd.key], 3))}${tipRow("95% CI after", ci(p.r[wd.key] - 1.96 * p.r[wd.se], p.r[wd.key] + 1.96 * p.r[wd.se], 3))}${tipRow("p after", pval(p.r[wd.p]))}${tipRow("BH-adjusted p after", pval(p.r[wd.bh]))}<div class="hint">Click to spotlight</div>`;
    hit.addEventListener("mousemove", e => {
      const r = svg.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
      near = pts.reduce((a, p) => { const d = Math.hypot(p.cx - mx, p.cy - my); return d < a.d ? { p, d } : a; }, { p: null, d: 28 }).p;
      if (near) { ring.setAttribute("cx", near.cx); ring.setAttribute("cy", near.cy); ring.setAttribute("opacity", .8); hit.style.cursor = "pointer"; showTip(html(near), e.clientX, e.clientY); }
      else { ring.setAttribute("opacity", 0); hit.style.cursor = "default"; hideTip(); }
    });
    hit.addEventListener("mouseleave", () => { ring.setAttribute("opacity", 0); hideTip(); });
    hit.addEventListener("click", () => near && selectArm(near.r.arm));
  }
  tables.scatter = () => {
    const wd = WINDOWS[state.window];
    return { head: ["Programme", "During", wd.label, "95% CI after", "p after", "BH p after"],
      rows: [...D.longterm.effects].sort((a, b) => b[wd.key] - a[wd.key]).map(r => [r.arm, signed(r.during, 3), signed(r[wd.key], 3), ci(r[wd.key] - 1.96 * r[wd.se], r[wd.key] + 1.96 * r[wd.se], 3), pval(r[wd.p]), pval(r[wd.bh])]) };
  };

  function renderDecay() {
    const box = $("#decay"), S8 = D.longterm.summary.weeks_5_8, S14 = D.longterm.summary.weeks_5_14;
    const bars = [
      ["Weeks 1–4", S8.mean_effect_during, null, "var(--s1)", "during"],
      ["Weeks 5–8", S8.mean_effect_after, S8.mean_effect_after_95, "var(--s2)", "weeks_5_8"],
      ["Weeks 5–14", S14.mean_effect_after, S14.mean_effect_after_95, "var(--s2)", "weeks_5_14"],
    ];
    const W = box.clientWidth, H = 210, top = 22, bottom = 30, left = 40, right = 10;
    const svg = svgIn(box, W, H, "Average programme effect during and after");
    const [lo, hi] = nice(Math.min(0, ...bars.filter(b => b[2]).map(b => b[2][0])), Math.max(...bars.map(b => b[1])), 4);
    const y = lin(lo, hi, H - bottom, top);
    axisY(svg, y, left, W - right, ticks(lo, hi, 4), v => num(v, 2));
    const band = (W - left - right) / 3, bw = Math.min(54, band * .5);
    bars.forEach(([name, v, c, col, key], i) => {
      const cx = left + band * (i + .5), on = key === "during" || key === state.window;
      const bar = S("rect", { x: cx - bw / 2, width: bw, rx: 4, style: `fill:${col}`, opacity: on ? 1 : .4 }, svg);
      tween("decay" + i, 900, t => { const yv = y(v * t), y0 = y(0); bar.setAttribute("y", Math.min(yv, y0)); bar.setAttribute("height", Math.max(1, Math.abs(y0 - yv))); });
      if (c) S("line", { x1: cx, x2: cx, y1: y(c[0]), y2: y(c[1]), "stroke-width": 1.5, style: "stroke:var(--ink)", opacity: .7 }, svg);
      S("text", { x: cx, y: (c ? y(c[1]) : y(v)) - 7, "text-anchor": "middle", class: "lbl-strong", text: num(v, 3) }, svg);
      S("text", { x: cx, y: H - bottom + 17, "text-anchor": "middle", class: "lbl", text: name }, svg);
      const h = S("rect", { x: cx - band / 2, y: top, width: band, height: H - top - bottom, class: "hit" }, svg);
      bindTip(h, `<div class="t">${name}</div>${tipRow("Mean effect", num(v, 3))}${c ? tipRow("95% CI", ci(c[0], c[1], 3)) : ""}`);
    });
  }

  function renderRank() {
    const s = D.longterm.summary[state.window], cnt = D.longterm.summary.counts[state.window === "weeks_5_8" ? "weeks 5-8" : "weeks 5-14"];
    $("#rank-card").innerHTML = `<div class="rank">
      <h3>Does the winner stay the winner?</h3>
      <p class="note">Same people in both periods, so their noise is shared</p>
      <div class="row2"><span>Rank correlation, during vs after</span><b>${num(s.spearman_raw)}</b></div>
      <div class="row2"><span>Expected from shared noise alone</span><b>${num(s.noise_only_spearman_mean)}</b></div>
      <div class="row2"><span>Noise-only runs at least as high</span><b>${pct(s.share_noise_only_at_least_observed)}</b></div>
      <div class="row2"><span>${D.winners.main.winner} afterwards</span><b>${signed(s.winner_raw_after, 3)} <small style="font-size:12px;color:var(--ink-3)">rank ${s.winner_raw_after_rank}</small></b></div>
      <div class="row2"><span>Arms passing BH / Holm afterwards</span><b>${cnt.pass_bh} / ${cnt.pass_holm}</b></div>
    </div>`;
    $("#lasting-sub").innerHTML = `During the four weeks the average programme added <strong>${num(s.mean_effect_during, 3)}</strong> visits a week. In ${WINDOWS[state.window].label.toLowerCase()} it added <strong>${num(s.mean_effect_after, 3)}</strong> (95% CI ${ci(...s.mean_effect_after_95, 3)}). ${cnt.p_below_alpha} of 53 programmes had p &lt; 0.05 afterwards and none survive correction for 53 tests.`;
  }

  /* ================================================================== TEXT */
  function renderText() {
    const ms = D.method_summary[MAIN], ss = D.split_summary, w = D.winners.main;
    $("#effects-sub").innerHTML = `Each programme is compared with the placebo group within its recruitment cohort, then averaged over cohorts by their number of people. Under the main estimator, <strong>${ms.significant_raw} of 53</strong> raise visits at p &lt; 0.05 and <strong>${ms.significant_bh}</strong> survive false-discovery control. The control group averages ${num(D.meta.control_mean)} visits a week. Switch estimators to see the ranking move.`;
    $("#winners-sub").innerHTML = `Pick the top of 53 noisy estimates and you also pick the luckiest noise. Empirical-Bayes shrinkage pulls each estimate towards the average programme by an amount set by its noise. Held-out data back the correction: across ${int(ss.splits)} half-splits the raw winner overstated by <strong>${signed(ss.overstatement_raw.mean, 3)}</strong> visits on average, and after shrinkage the error was <strong>${signed(ss.overstatement_shrunk.mean, 3)}</strong>. The model puts the full-sample overstatement at ${num(w.simulated_overstatement, 2)}.`;
    const ns = D.hte.tests.filter(t => t.model === "DR-learner" && t.comparison !== "Any programme").map(t => t.n);
    const pooled = D.hte.tests.find(t => t.comparison === "Any programme" && t.model === "DR-learner");
    $("#hte-sub").innerHTML = `A DR-learner was trained on the locked training half and tested on the evaluation half. No planned test detects heterogeneity (pooled p = ${pval(pooled.p)}). Each single-arm comparison has ${int(Math.min(...ns))}–${int(Math.max(...ns))} people in the evaluation half, enough to detect only differences of about <strong>${num(D.meta.detectable_gap_one_arm)}</strong> visits between halves of an arm. Across ${D.hte.repeated.splits} fresh splits, ${pct(D.hte.repeated.arm_share_detected_after_holm)} of ${D.hte.repeated.arm_tests} single-arm tests detected it.`;
    $("#policy-sub").innerHTML = `Policies were learned on the training half and valued on the evaluation half with doubly robust estimates, using control and the four programmes chosen on training. Personalising did not beat giving everyone <strong>${best}</strong>. What separated the options was price.`;
    const ev = D.policy.values.filter(r => r.scenario === "high");
    const lf = ev.find(r => r.policy === "Everyone: Loss-Framed Micro-Incentives"), hb = ev.find(r => r.policy === `Everyone: ${best}`);
    const pm = D.policy.summary.main, lt = D.longterm.summary.weeks_5_8;
    $("#takeaways-list").innerHTML = [
      ["Discount the winner", `Plan for about <b>${pct(w.winner_shrunk_lift)}</b> lift from ${w.winner}, not the <b>${pct(w.winner_raw_lift)}</b> its raw estimate suggests. Shrink, or re-test on fresh data, whenever you launch the best of many.`],
      ["Choose on cost among near-ties", `Loss-Framed Micro-Incentives buys <b>${num(lf.per_dollar)}</b> extra visits per dollar (${ci(lf.per_dollar_lo, lf.per_dollar_hi)}) against <b>${num(hb.per_dollar)}</b> for ${best}.`],
      ["Don't personalise yet", `Personalised minus best single: <b>${signed(pm.estimate)}</b> visits/week (95% CI ${signed(pm.ci_95[0])} to ${signed(pm.ci_95[1])}). Far larger arms are needed to find who benefits more.`],
      ["Treat the lift as temporary", `The average effect falls from <b>${num(lt.mean_effect_during, 3)}</b> to <b>${num(lt.mean_effect_after, 3)}</b> visits a week once rewards stop. Budget for ongoing incentives or test habit-building designs.`],
    ].map(([h, p]) => `<li class="reveal"><h4>${h}</h4><p>${p}</p></li>`).join("");
  }

  /* ================================================================== SPOTLIGHT */
  function selectArm(arm) {
    state.selected = state.selected === arm && $("#drawer").classList.contains("open") ? null : arm;
    renderDrawer();
    renderForest(false); renderSlope(false); renderScatter();
  }
  function dotBar(est, lo, hi, dom) {
    const w = 380, h = 22, x = lin(dom[0], dom[1], 6, w - 6);
    return `<svg class="dbar" viewBox="0 0 ${w} ${h}" width="100%" height="${h}" aria-hidden="true">
      <line x1="${x(0)}" x2="${x(0)}" y1="2" y2="${h - 2}" class="zero-line"/>
      <line x1="${x(lo)}" x2="${x(hi)}" y1="${h / 2}" y2="${h / 2}" stroke-width="2" stroke-linecap="round" style="stroke:var(--s1)"/>
      <circle cx="${x(est)}" cy="${h / 2}" r="4.5" style="fill:var(--s1);stroke:var(--card);stroke-width:2;paint-order:stroke"/></svg>`;
  }
  function syncUrl() {
    const u = new URL(location.href);
    if (state.selected) u.searchParams.set("arm", state.selected); else u.searchParams.delete("arm");
    history.replaceState(null, "", u);
  }
  function renderDrawer() {
    syncUrl();
    const dr = $("#drawer");
    if (!state.selected) { dr.classList.remove("open"); dr.setAttribute("aria-hidden", "true"); return; }
    const a = state.selected, info = ARM[a], e = EFF[MAIN][a], sh = SHR.main[a], lt = LT[a];
    const badge = (ok, t) => `<span class="badge ${ok ? "yes" : "no"}">${t}</span>`;
    const pay = info.pay_high != null ? (info.pay_low === info.pay_high ? `${money(info.pay_high)} per visit` : `${money(info.pay_low)}–${money(info.pay_high)} per visit`) + (info.pay_extra_week ? ` + ${money(info.pay_extra_week)}/week` : "") : "not listed";
    $("#drawer-body").innerHTML = `
      <div class="eyebrow2">Programme spotlight</div>
      <h3 id="drawer-title">${a}</h3>
      <div class="meta">${int(info.n)} people · effective ${int(info.n_eff)} under the paper's weights · rank #${mainRank[a]} of 53</div>
      <div class="badges">${badge(e.bh < ALPHA, "Passes BH")}${badge(e.holm < ALPHA, "Passes Holm")}${badge(sh.shrunk_rank <= 5, "Top 5 after shrinkage")}${badge(lt.after_p < ALPHA, "p < 0.05 in weeks 5–8")}</div>
      <div class="dsec"><h4>During the programme</h4>
        ${Object.keys(D.methods).map(m => `<div class="drow"><span>${D.methods[m]}${m === MAIN ? " ·  main" : ""}</span><span><b>${signed(EFF[m][a].est, 3)}</b><span class="ci">${ci(EFF[m][a].lo, EFF[m][a].hi)}</span></span></div>`).join("")}
        ${dotBar(e.est, e.lo, e.hi, forestDomain)}
      </div>
      <div class="dsec"><h4>Winner's curse correction</h4>
        <div class="drow"><span>Raw → shrunk</span><b>${signed(sh.raw, 3)} → ${signed(sh.shrunk, 3)}</b></div>
        <div class="drow"><span>95% interval after shrinkage</span><b>${ci(sh.lo, sh.hi, 3)}</b></div>
        <div class="drow"><span>Rank raw → shrunk</span><b>${sh.raw_rank} → ${sh.shrunk_rank}</b></div>
        <div class="drow"><span>Chance it is truly the best</span><b>${pct(sh.p_best, 1)}</b></div>
      </div>
      <div class="dsec"><h4>After the incentives stop</h4>
        <div class="drow"><span>Weeks 5–8</span><span><b>${signed(lt.after, 3)}</b><span class="ci">p ${pval(lt.after_p)} · BH ${pval(lt.after_bh)}</span></span></div>
        <div class="drow"><span>Weeks 5–14</span><span><b>${signed(lt.after_long, 3)}</b><span class="ci">p ${pval(lt.after_long_p)} · BH ${pval(lt.after_long_bh)}</span></span></div>
      </div>
      <div class="dsec"><h4>Cost</h4>
        <div class="drow"><span>Payment</span><b>${pay}</b></div>
        ${info.pay_note ? `<p class="note">${info.pay_note}</p>` : ""}
      </div>`;
    dr.classList.add("open"); dr.setAttribute("aria-hidden", "false");
  }
  $("#drawer-close").addEventListener("click", () => { state.selected = null; renderDrawer(); renderForest(false); renderSlope(false); renderScatter(); });

  /* Search combobox */
  function setupSearch() {
    const input = $("#search"), list = $("#search-list"), box = input.closest(".search");
    let items = [], active = 0;
    const open = q => {
      const s = q.trim().toLowerCase();
      items = ARMS.filter(a => !s || a.toLowerCase().includes(s)).sort((a, b) => mainRank[a] - mainRank[b]).slice(0, 12);
      active = 0;
      list.innerHTML = items.map((a, i) => `<li role="option" id="opt${i}" aria-selected="${i === active}" data-arm="${a}">${a}<span>${signed(EFF[MAIN][a].est)}</span></li>`).join("") || `<li aria-disabled="true">No match</li>`;
      list.hidden = false; box.setAttribute("aria-expanded", "true");
    };
    const close = () => { list.hidden = true; box.setAttribute("aria-expanded", "false"); };
    const choose = a => { if (!a) return; input.value = ""; close(); input.blur(); state.selected = null; selectArm(a); };
    input.addEventListener("focus", () => open(input.value));
    input.addEventListener("input", () => open(input.value));
    input.addEventListener("blur", () => setTimeout(close, 150));
    input.addEventListener("keydown", e => {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault(); active = (active + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length;
        $$("li", list).forEach((li, i) => li.setAttribute("aria-selected", String(i === active)));
        input.setAttribute("aria-activedescendant", "opt" + active);
        $$("li", list)[active]?.scrollIntoView({ block: "nearest" });
      } else if (e.key === "Enter") { e.preventDefault(); choose(items[active]); }
      else if (e.key === "Escape") { close(); input.blur(); }
    });
    list.addEventListener("mousedown", e => { const li = e.target.closest("li[data-arm]"); if (li) { e.preventDefault(); choose(li.dataset.arm); } });
    document.addEventListener("keydown", e => {
      if (e.key === "/" && document.activeElement !== input && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); input.focus(); }
      if (e.key === "Escape" && state.selected) { state.selected = null; renderDrawer(); renderForest(false); renderSlope(false); renderScatter(); }
    });
  }

  /* ================================================================== WIRING */
  function renderAll(animate) {
    renderHeroChart();
    renderForest(animate); renderMethodStats(); renderVariance(); renderWeightsCallout(); renderReplication();
    renderSlope(false); renderHist();
    renderCalib(); renderGates();
    renderFrontier(); renderVersus(); renderPerDollar(); renderBudget();
    renderScatter(); renderDecay(); renderRank();
  }

  function init() {
    renderHero();
    const refreshField = heroField();
    seg("#hero-seg", [["raw", "Raw"], ["shrunk", "Shrunk"]], () => hero.mode, v => { hero.auto = false; heroGo(v); });
    renderHeroChart();
    if (STILL) { hero.t = 1; hero.mode = "shrunk"; hero.place(1); syncers.forEach(f => f()); }
    if (hero.auto) setInterval(() => { if (hero.auto && !document.hidden) heroGo(hero.mode === "raw" ? "shrunk" : "raw"); }, 3600);
    renderText();

    seg("#method-seg", Object.entries(D.methods).map(([k, v]) => [k, v, k === MAIN ? "main" : ""]), () => state.method, v => { state.method = v; renderForest(true); renderMethodStats(); });
    seg("#test-seg", [["bh", "BH"], ["holm", "Holm"], ["raw", "Uncorrected"]], () => state.test, v => { state.test = v; renderForest(false); });
    seg("#sort-seg", [["effect", "By effect"], ["name", "A–Z"]], () => state.sort, v => { state.sort = v; renderForest(true); });
    seg("#analysis-seg", [["main", "Our estimates"], ["paper", "Paper's estimates"]], () => state.analysis, v => { state.analysis = v; renderSlope("switch"); });
    seg("#cost-seg", Object.entries(SCENARIOS), () => state.cost, v => { state.cost = v; renderFrontier(); renderPerDollar(); });
    seg("#window-seg", Object.entries(WINDOWS).map(([k, v]) => [k, v.label]), () => state.window, v => { state.window = v; renderScatter(); renderDecay(); renderRank(); });
    $("#replay-shrink").addEventListener("click", () => renderSlope("replay"));
    $("#draw-btn").addEventListener("click", () => drawSplit(Math.floor(Math.random() * D.splits.length)));
    $("#budget").addEventListener("input", e => { state.budget = +e.target.value; renderBudget(); renderFrontier(); });
    drawSplit(0);
    setupSearch();

    $("#theme").addEventListener("click", () => {
      const cur = document.documentElement.dataset.theme === "light" ? "light" : "dark";
      const next = cur === "light" ? "dark" : "light";
      document.documentElement.dataset.theme = next;
      try { localStorage.setItem("truelift-theme", next); } catch (e) { /* private mode */ }
      refreshField();
    });

    renderAll(false);

    // Deep link: ?arm=<programme name> opens its spotlight.
    const linked = new URLSearchParams(location.search).get("arm");
    if (linked && ARM[linked]) selectArm(linked);

    // Play the shrinkage once when the chapter first scrolls into view.
    let played = false;
    if (!STILL) new IntersectionObserver(es => es.forEach(en => { if (en.isIntersecting && !played) { played = true; renderSlope("replay"); } }), { threshold: .35 }).observe($("#slope"));

    // Reveal on scroll.
    const io = new IntersectionObserver(es => es.forEach(en => { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } }), { rootMargin: "0px 0px -8% 0px" });
    $$(".reveal").forEach(el => io.observe(el));

    // Active nav link + nav border.
    const links = $$(".nav-links a");
    const so = new IntersectionObserver(es => es.forEach(en => {
      if (en.isIntersecting) links.forEach(l => l.classList.toggle("active", l.dataset.section === en.target.id));
    }), { rootMargin: "-45% 0px -50% 0px" });
    $$(".chapter[id]").forEach(s => so.observe(s));
    addEventListener("scroll", () => $("#nav").classList.toggle("scrolled", scrollY > 10), { passive: true });

    // Responsive re-render.
    let lastW = innerWidth, rt = 0;
    addEventListener("resize", () => { clearTimeout(rt); rt = setTimeout(() => { if (innerWidth !== lastW) { lastW = innerWidth; forestPrev = null; renderAll(false); syncers.forEach(f => f()); } }, 150); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { forestPrev = null; renderAll(false); syncers.forEach(f => f()); });
  }

  init();
})();
