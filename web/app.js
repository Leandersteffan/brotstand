/* Brotstand: browser replay.
 * Plain JavaScript, no framework. Everything shown in the scene comes from the
 * trace records in artifacts/replay.json and artifacts/rise_day.json:
 *   open  {day, morning_price, fell_yesterday, loaves}
 *   hour  {day, hour, price, changed, old_price, arrivals[{id,color,urgent}],
 *          bought[], waited[], left[{id,reason}], waiting_now[], loaves, revenue_so_far}
 *   close {day, left[{id,reason}], discarded, revenue}
 */
(() => {
  "use strict";

  // ------------------------------------------------------------------ constants
  const NS = "http://www.w3.org/2000/svg";
  const LIMITS = { blue: 3, red: 5 };
  const COLOR_NAME = { blue: "Blue", red: "Red" };
  const FIG_COLOR = { blue: "#4c6fa3", red: "#c0554a" };
  const FIG_DARK = { blue: "#38557f", red: "#94403a" };
  const SKIN = ["#f1d3b3", "#e2b48c", "#c98f64", "#f4dcc4", "#a86f4c"];
  const HAIR = ["#4a382b", "#2f2620", "#8a5a33", "#b98b52", "#6b6158"];
  const PLAYER_LABEL = {
    untrained: "Untrained", always_3: "Always 3", drop_at_noon: "Drop at noon",
    first_learner: "First try", learned: "Learned", searched: "Search",
  };
  const HELDOUT_LABEL = {
    searched: "Search", learned: "Learned", first_learner: "First try", always_3: "Always 3", always_4: "Always 4",
    "4_then_3_at_hour_4": "Drop at noon", always_5: "Always 5",
  };
  const TOTAL_LOAVES = 12;
  const HOURS = 8;

  // scene geometry (viewBox 1000 x 560)
  const COUNTER = { x: 482, y: 462 };       // where the front customer stands
  const QUEUE_GAP = 54;
  const ENTRY_X = 1070;
  const EXIT_LEFT = [{ x: 420, y: 522 }, { x: -70, y: 526 }];
  const EXIT_Y = 530;
  const WAIT_AREA = { x0: 664, dx: 50, perRow: 6, rows: [398, 376] };
  const WALK_SPEED = 210;                   // px per simulated second

  // ------------------------------------------------------------------ helpers
  const $ = (id) => document.getElementById(id);
  function el(tag, attrs, parent) {
    const e = document.createElementNS(NS, tag);
    if (attrs) for (const k in attrs) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  const euro = (n) => `${n} €`;
  const fmt1 = (n) => n.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  const fmt2 = (n) => n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const fmtInt = (n) => n.toLocaleString("en-US");
  const lerp = (a, b, t) => a + (b - a) * t;
  const ease = (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);
  function mixHex(a, b, t) {
    const pa = parseInt(a.slice(1), 16), pb = parseInt(b.slice(1), 16);
    const ch = (s) => Math.round(lerp((pa >> s) & 255, (pb >> s) & 255, t));
    return "#" + ((1 << 24) | (ch(16) << 16) | (ch(8) << 8) | ch(0)).toString(16).slice(1);
  }
  const who = (info) => `${COLOR_NAME[info.color]} (up to ${euro(LIMITS[info.color])})`;

  // ------------------------------------------------------------------ simulated clock
  // All motion runs on one clock that only advances while playing, scaled by speed.
  const clock = { t: 0, playing: false, speed: 1, timers: [], tweens: [] };
  let epoch = 0; // bumped on every reset; stale directors simply never resume

  function sleep(ms) {
    return new Promise((res) => clock.timers.push({ at: clock.t + ms, res }));
  }
  function tween(ms, fn) {
    return new Promise((res) => clock.tweens.push({ start: clock.t, dur: ms, fn, res }));
  }

  // ------------------------------------------------------------------ scene
  const svg = $("scene");
  const L = {};
  const skyStops = [];
  let sun, signGroup, signPrice, signOld, loafEls = [], figLayer, fxLayer;

  // loaves: back row 0..5, front row 6..11; sold nearest-to-customer first
  const SELL_ORDER = [11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1, 0];
  function loafPos(i) {
    return i < 6 ? { x: 148 + i * 45, y: 282 } : { x: 170 + (i - 6) * 45, y: 296 };
  }

  function buildScene() {
    const defs = el("defs", null, svg);
    const sky = el("linearGradient", { id: "sky", x1: 0, y1: 0, x2: 0, y2: 1 }, defs);
    skyStops.push(el("stop", { offset: "0", "stop-color": "#f4e3c4" }, sky));
    skyStops.push(el("stop", { offset: "1", "stop-color": "#f8eedc" }, sky));
    const pave = el("pattern", { id: "pave", width: 60, height: 26, patternUnits: "userSpaceOnUse" }, defs);
    el("rect", { width: 60, height: 26, fill: "#e9ddc7" }, pave);
    el("path", { d: "M0 25.5H60M30 0V13M0 13H60M0 0V13", stroke: "#dccdb3", "stroke-width": 1, fill: "none" }, pave);
    const stripe = el("pattern", { id: "awning", width: 50, height: 60, patternUnits: "userSpaceOnUse" }, defs);
    el("rect", { width: 25, height: 60, fill: "#f4e6c9" }, stripe);
    el("rect", { x: 25, width: 25, height: 60, fill: "#c4673f" }, stripe);
    const grain = el("pattern", { id: "planks", width: 330, height: 22, patternUnits: "userSpaceOnUse" }, defs);
    el("rect", { width: 330, height: 22, fill: "#a8703f" }, grain);
    el("path", { d: "M0 21.5H330", stroke: "#8c5a30", "stroke-width": 1.4 }, grain);
    el("path", { d: "M40 7q40 3 90 0M180 14q50 -3 110 1", stroke: "#b98250", "stroke-width": 1, fill: "none" }, grain);

    // sky and sun
    el("rect", { x: 0, y: 0, width: 1000, height: 370, fill: "url(#sky)" }, svg);
    sun = el("circle", { cx: 150, cy: 140, r: 26, fill: "#f7d58c", opacity: 0.85 }, svg);

    // far houses
    const houses = el("g", { opacity: 0.95 }, svg);
    const H = [
      [0, 150, 150, "#e8d9bf"], [150, 120, 120, "#eadfcc"], [270, 160, 175, "#e3d0b2"],
      [430, 120, 140, "#ece2cf"], [550, 170, 110, "#e6d6bb"], [720, 130, 160, "#ebdfc8"], [850, 150, 130, "#e4d3b6"],
    ];
    for (const [x, w, top, c] of H) {
      el("rect", { x, y: top, width: w, height: 370 - top, fill: c }, houses);
      el("path", { d: `M${x - 4} ${top}L${x + w / 2} ${top - 34}L${x + w + 4} ${top}Z`, fill: mixHex(c, "#b57a5a", 0.35) }, houses);
      for (let wx = x + 18; wx < x + w - 30; wx += 40) {
        for (let wy = top + 22; wy < 320; wy += 56) {
          el("rect", { x: wx, y: wy, width: 22, height: 30, rx: 3, fill: mixHex(c, "#9e8a6e", 0.35) }, houses);
          el("path", { d: `M${wx + 11} ${wy}V${wy + 30}M${wx} ${wy + 14}H${wx + 22}`, stroke: c, "stroke-width": 2 }, houses);
        }
      }
    }
    // ground
    el("rect", { x: 0, y: 360, width: 1000, height: 200, fill: "url(#pave)" }, svg);
    el("rect", { x: 0, y: 358, width: 1000, height: 6, fill: "#d8c7a8" }, svg);

    // tree, lamp, bench near the waiting area
    const deco = el("g", null, svg);
    el("rect", { x: 958, y: 250, width: 12, height: 120, fill: "#8a6444", rx: 3 }, deco);
    for (const [cx, cy, r, c] of [[964, 230, 46, "#9fb08a"], [935, 250, 30, "#a9b994"], [990, 250, 32, "#94a780"], [962, 196, 30, "#adbd98"]])
      el("circle", { cx, cy, r, fill: c, opacity: 0.95 }, deco);
    el("rect", { x: 624, y: 200, width: 6, height: 168, fill: "#5d564c" }, deco);
    el("path", { d: "M616 200h22l-4 -26h-14z", fill: "#5d564c" }, deco);
    el("circle", { cx: 627, cy: 190, r: 6, fill: "#f7dc9a" }, deco);
    el("rect", { x: 700, y: 346, width: 120, height: 8, rx: 3, fill: "#9a7350" }, deco);
    el("rect", { x: 700, y: 332, width: 120, height: 6, rx: 3, fill: "#9a7350" }, deco);
    el("rect", { x: 708, y: 354, width: 6, height: 14, fill: "#6e5136" }, deco);
    el("rect", { x: 806, y: 354, width: 6, height: 14, fill: "#6e5136" }, deco);
    el("text", { x: 760, y: 426, "text-anchor": "middle", class: "chalk", fill: "#b3a283", "font-size": 13, "font-family": "Georgia, serif", "font-style": "italic" }, deco).textContent = "waiting here";

    // the stand
    const st = el("g", null, svg);
    el("ellipse", { cx: 265, cy: 436, rx: 200, ry: 12, fill: "rgba(80,55,30,.13)" }, st);
    el("rect", { x: 106, y: 128, width: 11, height: 300, fill: "#8c5a30", rx: 2 }, st);
    el("rect", { x: 413, y: 128, width: 11, height: 300, fill: "#8c5a30", rx: 2 }, st);
    // back shelf with a basket behind the counter
    el("rect", { x: 118, y: 226, width: 294, height: 7, fill: "#8c5a30" }, st);
    el("path", { d: "M330 226q0 -26 34 -26q34 0 34 26z", fill: "#c9a46b" }, st);
    el("path", { d: "M338 212h52M334 220h60", stroke: "#a88550", "stroke-width": 2 }, st);
    el("ellipse", { cx: 150, cy: 219, rx: 16, ry: 8, fill: "#d2a06a" }, st);
    el("ellipse", { cx: 180, cy: 220, rx: 13, ry: 7, fill: "#c4894f" }, st);
    // awning
    el("rect", { x: 86, y: 92, width: 358, height: 12, rx: 3, fill: "#7d4f2a" }, st);
    el("rect", { x: 92, y: 104, width: 346, height: 40, fill: "url(#awning)" }, st);
    for (let x = 92; x < 438; x += 25) {
      el("path", { d: `M${x} 143.5a12.5 12.5 0 0 0 25 0z`, fill: ((x - 92) / 25) % 2 ? "#c4673f" : "#f4e6c9" }, st);
    }
    el("path", { d: "M92 144H438", stroke: "rgba(80,50,30,.15)", "stroke-width": 1 }, st);
    // counter
    el("rect", { x: 100, y: 304, width: 330, height: 126, fill: "url(#planks)" }, st);
    el("rect", { x: 90, y: 298, width: 350, height: 10, rx: 3, fill: "#7d4f2a" }, st);
    el("rect", { x: 186, y: 336, width: 158, height: 52, rx: 6, fill: "#f4e8d1", stroke: "#7d4f2a", "stroke-width": 3 }, st);
    el("text", { x: 265, y: 360, "text-anchor": "middle", "font-family": "Georgia, serif", "font-size": 17, fill: "#7d4f2a", "font-style": "italic" }, st).textContent = "Fresh bread";
    el("text", { x: 265, y: 378, "text-anchor": "middle", "font-family": "Georgia, serif", "font-size": 11, fill: "#a07a55" }, st).textContent = "12 each morning";
    // the board with the loaves
    el("rect", { x: 128, y: 290, width: 290, height: 8, rx: 3, fill: "#d4a874" }, st);
    loafEls = [];
    const loafLayer = el("g", null, st);
    for (let i = 0; i < TOTAL_LOAVES; i++) {
      const p = loafPos(i);
      const g = el("g", { transform: `translate(${p.x} ${p.y})` }, loafLayer);
      drawLoaf(g, 1);
      loafEls.push({ g, base: p, sold: false });
    }
    // hanging price sign
    signGroup = el("g", { transform: "translate(265 104)" }, st);
    el("path", { d: "M-40 0L-40 36M40 0L40 36", stroke: "#6b5a48", "stroke-width": 2, "stroke-dasharray": "4 3" }, signGroup);
    el("rect", { x: -60, y: 36, width: 120, height: 66, rx: 7, fill: "#33433a", stroke: "#8c5a30", "stroke-width": 5 }, signGroup);
    signPrice = el("text", { x: 0, y: 80, "text-anchor": "middle", "font-family": "Georgia, serif", "font-size": 32, fill: "#f6f1e4" }, signGroup);
    el("text", { x: 0, y: 95, "text-anchor": "middle", "font-family": "Georgia, serif", "font-size": 10, fill: "#cfc8b8", "letter-spacing": 1 }, signGroup).textContent = "PER LOAF";
    signOld = el("text", { x: 0, y: 54, "text-anchor": "middle", "font-family": "Georgia, serif", "font-size": 12, fill: "#e9b9a0", opacity: 0 }, signGroup);
    signPrice.textContent = "–";

    figLayer = el("g", null, svg);
    fxLayer = el("g", null, svg);
  }

  function drawLoaf(g, s) {
    el("ellipse", { cx: 0, cy: 3, rx: 20 * s, ry: 5 * s, fill: "rgba(90,50,20,.18)" }, g);
    el("ellipse", { cx: 0, cy: 0, rx: 20 * s, ry: 10 * s, fill: "#c98648" }, g);
    el("ellipse", { cx: -1 * s, cy: -3 * s, rx: 16 * s, ry: 6 * s, fill: "#dca266" }, g);
    el("path", { d: `M${-9 * s} ${-6 * s}l${5 * s} ${6 * s}M${-1 * s} ${-7 * s}l${5 * s} ${6 * s}M${7 * s} ${-6 * s}l${5 * s} ${6 * s}`, stroke: "#a3652f", "stroke-width": 1.6 * s, "stroke-linecap": "round" }, g);
  }

  function setSign(price, old) {
    signPrice.textContent = price == null ? "–" : euro(price);
    signOld.textContent = old == null ? "" : `was ${euro(old)}`;
    signOld.setAttribute("opacity", old == null ? 0 : 0.9);
  }

  async function swingSign(newPrice, oldPrice) {
    let flipped = false;
    await tween(1300, (p) => {
      const a = Math.sin(p * Math.PI * 4) * 9 * (1 - p);
      signGroup.setAttribute("transform", `translate(265 104) rotate(${a.toFixed(2)})`);
      if (!flipped && p > 0.18) { flipped = true; setSign(newPrice, oldPrice); }
    });
    signGroup.setAttribute("transform", "translate(265 104)");
  }

  function showLoaves(n) {
    const goneCount = TOTAL_LOAVES - n;
    SELL_ORDER.forEach((idx, k) => {
      const L = loafEls[idx];
      L.sold = k < goneCount;
      L.g.setAttribute("transform", `translate(${L.base.x} ${L.base.y})`);
      L.g.setAttribute("opacity", L.sold ? 0 : 1);
    });
  }
  function nextLoaf() {
    for (const idx of SELL_ORDER) if (!loafEls[idx].sold) return loafEls[idx];
    return null;
  }

  // sky by time of day (hour 0 morning … 8 evening)
  const SKY = [
    [0, "#f3dfbd", "#f9efdc"], [3, "#e5ecea", "#f6f1e3"], [6, "#eedfc6", "#f7ecd8"], [8.5, "#efc9a2", "#f5dfc0"],
  ];
  let skyNow = 0;
  function setSky(h) {
    skyNow = h;
    let i = 0;
    while (i < SKY.length - 2 && h > SKY[i + 1][0]) i++;
    const [h0, a0, b0] = SKY[i], [h1, a1, b1] = SKY[i + 1];
    const t = Math.max(0, Math.min(1, (h - h0) / (h1 - h0)));
    skyStops[0].setAttribute("stop-color", mixHex(a0, a1, t));
    skyStops[1].setAttribute("stop-color", mixHex(b0, b1, t));
    const f = Math.max(0, Math.min(1, h / 8.5));
    sun.setAttribute("cx", (90 + f * 820).toFixed(1));
    sun.setAttribute("cy", (150 - Math.sin(Math.PI * (0.12 + f * 0.76)) * 105).toFixed(1));
    sun.setAttribute("fill", mixHex("#f7d58c", "#f0a66e", Math.max(0, f - 0.6) / 0.4));
  }
  function skyTo(h, ms = 900) {
    const from = skyNow;
    return tween(ms, (p) => setSky(lerp(from, h, ease(p))));
  }

  // ------------------------------------------------------------------ figures
  const figs = new Set();
  class Figure {
    constructor(info, x, y) {
      this.id = info.id;
      this.info = info;
      this.x = x; this.y = y; this.dx = 0;
      this.path = []; this.phase = 0; this.moving = null; this.res = null;
      const g = (this.g = el("g", null, figLayer));
      drawFigure(g, info, this);
      figs.add(this);
      this.render();
    }
    goTo(points, speed = WALK_SPEED) {
      if (this.res) { const r = this.res; this.res = null; r(); }
      this.path = (Array.isArray(points) ? points : [points]).map((p) => ({ x: p.x, y: p.y }));
      this.speed = speed;
      this.moving = new Promise((res) => (this.res = res));
      return this.moving;
    }
    arrived() { return this.path.length ? this.moving : Promise.resolve(); }
    leave(points) {
      this.leaving = true;
      return this.goTo(points).then(() => this.destroy());
    }
    target() { return this.path.length ? this.path[this.path.length - 1] : { x: this.x, y: this.y }; }
    update(dt) {
      if (!this.path.length) { this.phase *= 0.8; return; }
      let step = (this.speed * dt) / 1000;
      while (step > 0 && this.path.length) {
        const p = this.path[0];
        const ddx = p.x - this.x, ddy = p.y - this.y, d = Math.hypot(ddx, ddy);
        if (d <= step) { this.x = p.x; this.y = p.y; step -= d; this.path.shift(); }
        else { this.x += (ddx / d) * step; this.y += (ddy / d) * step; step = 0; }
      }
      this.phase += dt * 0.012;
      if (!this.path.length && this.res) { const r = this.res; this.res = null; r(); }
    }
    render() {
      const walking = this.path.length > 0;
      const bob = walking ? -Math.abs(Math.sin(this.phase)) * 3 : 0;
      const s = 1.08 + Math.max(0, Math.min(1, (this.y - 370) / 95)) * 0.22;
      this.g.setAttribute("transform", `translate(${(this.x + this.dx).toFixed(1)} ${this.y.toFixed(1)}) scale(${s.toFixed(3)})`);
      this.bodyG.setAttribute("transform", `translate(0 ${bob.toFixed(2)})`);
      const sw = walking ? Math.sin(this.phase) * 6 : 0;
      this.legL.setAttribute("x2", (-6 + sw).toFixed(1));
      this.legR.setAttribute("x2", (6 - sw).toFixed(1));
    }
    say(text, ms = 1100) {
      const w = Math.max(26, text.length * 6.6 + 14);
      this.bubbleRect.setAttribute("x", -w / 2);
      this.bubbleRect.setAttribute("width", w);
      this.bubbleText.textContent = text;
      this.bubble.setAttribute("opacity", 1);
      const tok = (this.sayTok = (this.sayTok || 0) + 1);
      sleep(ms).then(() => { if (this.sayTok === tok) this.bubble.setAttribute("opacity", 0); });
    }
    carry() { this.loaf.setAttribute("opacity", 1); }
    shake() {
      return tween(420, (p) => { this.dx = Math.sin(p * Math.PI * 6) * 3 * (1 - p); }).then(() => (this.dx = 0));
    }
    destroy() { figs.delete(this); this.g.remove(); }
  }

  function drawFigure(g, info, fig) {
    const n = info.id * 7 + (info.color === "red" ? 3 : 0);
    const skin = SKIN[n % SKIN.length], hair = HAIR[(n >> 1) % HAIR.length];
    el("ellipse", { cx: 0, cy: 0, rx: 14, ry: 4, fill: "rgba(70,45,20,.17)" }, g);
    const body = el("g", null, g);
    const legL = el("line", { x1: -5, y1: -22, x2: -6, y2: -1, stroke: "#4a3f35", "stroke-width": 5.5, "stroke-linecap": "round" }, body);
    const legR = el("line", { x1: 5, y1: -22, x2: 6, y2: -1, stroke: "#4a3f35", "stroke-width": 5.5, "stroke-linecap": "round" }, body);
    el("rect", { x: -13, y: -54, width: 26, height: 36, rx: 11, fill: FIG_COLOR[info.color] }, body);
    el("path", { d: "M-13 -38q-5 8 -3 16M13 -38q5 8 3 16", stroke: FIG_DARK[info.color], "stroke-width": 5, "stroke-linecap": "round", fill: "none" }, body);
    el("rect", { x: -10, y: -45, width: 20, height: 14, rx: 3, fill: "#fffaf0" }, body);
    el("text", { x: 0, y: -34.5, "text-anchor": "middle", "font-size": 10.5, "font-weight": 700, "font-family": "Segoe UI, Arial, sans-serif", fill: "#3a3129" }, body).textContent = `≤${LIMITS[info.color]}`;
    el("circle", { cx: 0, cy: -64, r: 10, fill: skin }, body);
    el("path", { d: "M-10 -65a10 10 0 0 1 20 0q-4 -5 -10 -4q-6 -1 -10 4z", fill: hair }, body);
    // type badge: urgent "!" or waiting "…"
    const bx = 14, by = -76;
    el("circle", { cx: bx, cy: by, r: 7.5, fill: "#fffaf0", stroke: "#6e6253", "stroke-width": 1.2 }, body);
    el("text", { x: bx, y: info.urgent ? by + 4 : by + 2, "text-anchor": "middle", "font-size": info.urgent ? 12 : 12, "font-weight": 700, "font-family": "Segoe UI, Arial, sans-serif", fill: info.urgent ? "#a2442f" : "#3f5683" }, body).textContent = info.urgent ? "!" : "…";
    if (fig) {
      const loaf = el("g", { transform: "translate(15 -30) rotate(-20) scale(.55)", opacity: 0 }, body);
      drawLoaf(loaf, 1);
      const bubble = el("g", { opacity: 0, transform: "translate(0 -98)" }, body);
      const rect = el("rect", { x: -20, y: -12, width: 40, height: 20, rx: 9, fill: "#fffaf0", stroke: "#cbbca4" }, bubble);
      const text = el("text", { x: 0, y: 2.5, "text-anchor": "middle", "font-size": 11, "font-family": "Segoe UI, Arial, sans-serif", fill: "#3a3129" }, bubble);
      Object.assign(fig, { bodyG: body, legL, legR, loaf, bubble, bubbleRect: rect, bubbleText: text });
    }
  }

  function clearFigures() { for (const f of [...figs]) f.destroy(); }

  // ------------------------------------------------------------------ frame loop
  let last = performance.now();
  function frame(now) {
    const realDt = Math.min(100, now - last);
    last = now;
    if (clock.playing) {
      const dt = realDt * clock.speed;
      clock.t += dt;
      for (const f of figs) f.update(dt);
      const tw = clock.tweens;
      clock.tweens = [];
      for (const w of tw) {
        const p = Math.min(1, (clock.t - w.start) / w.dur);
        w.fn(p);
        if (p >= 1) w.res(); else clock.tweens.push(w);
      }
      const due = clock.timers.filter((x) => x.at <= clock.t);
      if (due.length) {
        clock.timers = clock.timers.filter((x) => x.at > clock.t);
        due.forEach((x) => x.res());
      }
    }
    for (const f of figs) f.render();
    sortFigures();
    requestAnimationFrame(frame);
  }
  function sortFigures() {
    const kids = [...figLayer.children];
    const list = [...figs].sort((a, b) => a.y - b.y);
    let same = kids.length === list.length;
    if (same) for (let i = 0; i < kids.length; i++) if (kids[i] !== list[i].g) { same = false; break; }
    if (!same) for (const f of list) figLayer.appendChild(f.g);
  }

  // ------------------------------------------------------------------ data & ui state
  let replay = null, rise = null, report = null;
  const ui = {
    mode: "week",          // "week" | "rise"
    player: "learned",
    day: 0,
    state: "idle",         // idle | playing | paused | ended
    records: [],
  };
  const st = { price: null, loaves: TOTAL_LOAVES, revenue: 0, waitOrder: [], info: new Map(), byId: new Map(), fell: null, hour: null };

  // ------------------------------------------------------------------ status, caption, hours
  function setStat(id, text) {
    const e = $(id);
    if (e.textContent !== text) {
      e.textContent = text;
      e.classList.remove("flash"); void e.offsetWidth; e.classList.add("flash");
    }
  }
  function renderStatus() {
    setStat("sHour", st.hour == null ? "before opening" : `${st.hour + 1} of ${HOURS}`);
    setStat("sPrice", st.price == null ? "–" : euro(st.price));
    setStat("sLoaves", `${st.loaves} of ${TOTAL_LOAVES}`);
    setStat("sRevenue", euro(st.revenue));
    setStat("sFell", st.fell == null ? "–" : st.fell ? "yes" : "no");
  }
  function caption(tag, text) {
    const c = $("caption");
    c.textContent = "";
    if (tag) {
      const s = document.createElement("span");
      s.className = "tag " + tag;
      s.textContent = { bought: "bought", waited: "waited", left: "left", sign: "sign changed", info: "stand" }[tag] || tag;
      c.appendChild(s);
    }
    c.appendChild(document.createTextNode(text));
  }
  const hint = (t) => ($("hint").textContent = t || "");

  function buildHours() {
    const ol = $("hours");
    ol.textContent = "";
    for (let h = 0; h < HOURS; h++) {
      const li = document.createElement("li");
      li.textContent = `${h + 1}`;
      li.title = `Hour ${h + 1}`;
      ol.appendChild(li);
    }
  }
  function markHour(h, rec) {
    const lis = $("hours").children;
    for (let i = 0; i < lis.length; i++) {
      lis[i].classList.toggle("now", i === h);
      if (i < h) lis[i].classList.add("done");
    }
    if (rec) {
      const li = lis[h];
      li.textContent = `${h + 1} · ${euro(rec.price)}`;
      if (rec.changed) {
        const s = document.createElement("span");
        s.className = "chg";
        s.textContent = rec.price < rec.old_price ? "↓" : "↑";
        li.appendChild(s);
      }
    }
  }
  function resetHours() {
    buildHours();
  }

  // ------------------------------------------------------------------ figure placement
  function queueSlot(k, n) {
    const gap = n > 8 ? Math.max(38, 470 / n) : QUEUE_GAP;
    return { x: COUNTER.x + k * gap, y: COUNTER.y + (k % 2) * 3 };
  }
  function waitSlot(k) {
    const row = Math.floor(k / WAIT_AREA.perRow) % WAIT_AREA.rows.length;
    const col = k % WAIT_AREA.perRow;
    const extra = Math.floor(k / (WAIT_AREA.perRow * WAIT_AREA.rows.length));
    return { x: WAIT_AREA.x0 + col * WAIT_AREA.dx + (row ? 25 : 0) + extra * 12, y: WAIT_AREA.rows[row] - extra * 6 };
  }
  function layoutWaiting() {
    st.waitOrder.forEach((id, k) => {
      const f = st.byId.get(id);
      if (!f) return;
      const s = waitSlot(k), t = f.target();
      if (Math.abs(t.x - s.x) > 1 || Math.abs(t.y - s.y) > 1) f.goTo(s, WALK_SPEED * 0.6);
    });
  }
  function layoutQueue(list) {
    list.forEach((f, k) => {
      const s = queueSlot(k, list.length), t = f.target();
      if (Math.abs(t.x - s.x) > 1 || Math.abs(t.y - s.y) > 1) f.goTo(s);
    });
  }
  function exitRight(f) {
    const pts = [{ x: Math.max(f.x, 520) + 20, y: EXIT_Y }, { x: ENTRY_X + 20, y: EXIT_Y + 2 }];
    f.leave(pts);
    st.byId.delete(f.id);
  }
  function exitLeft(f) {
    f.leave(EXIT_LEFT);
    st.byId.delete(f.id);
  }

  // ------------------------------------------------------------------ actions (each mirrors one trace fact)
  async function doBuy(f, fromWaiting) {
    const price = st.price;
    f.say("One, please!", 900);
    await sleep(320);
    const loaf = nextLoaf();
    caption("bought", fromWaiting
      ? `${who(f.info)} comes back from the side and buys a loaf for ${euro(price)}.`
      : `${who(f.info)} buys a loaf for ${euro(price)}.`);
    if (loaf) {
      loaf.sold = true;
      const from = loaf.base, to = { x: f.x + 12, y: f.y - 40 };
      await tween(480, (p) => {
        const e = ease(p);
        const x = lerp(from.x, to.x, e), y = lerp(from.y, to.y, e) - Math.sin(p * Math.PI) * 40;
        loaf.g.setAttribute("transform", `translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${lerp(1, 0.6, e).toFixed(3)})`);
        loaf.g.setAttribute("opacity", p > 0.85 ? (1 - (p - 0.85) / 0.15).toFixed(2) : 1);
      });
    }
    f.carry();
    st.loaves -= 1;
    st.revenue += price;
    coin(`+${euro(price)}`);
    renderStatus();
    await sleep(380);
    exitLeft(f);
  }

  function coin(text) {
    const t = el("text", { x: 452, y: 290, "text-anchor": "middle", "font-family": "Georgia, serif", "font-size": 20, "font-weight": 700, fill: "#8a6a1f" }, fxLayer);
    t.textContent = text;
    tween(1100, (p) => {
      t.setAttribute("y", (290 - p * 42).toFixed(1));
      t.setAttribute("opacity", (1 - p * p).toFixed(2));
    }).then(() => t.remove());
  }

  async function doWait(f) {
    f.say("too expensive", 1300);
    caption("waited", `${who(f.info)} finds ${euro(st.price)} too expensive and waits at the side.`);
    await sleep(420);
    st.waitOrder.push(f.id);
    st.byId.set(f.id, f);
    layoutWaiting();
    await sleep(200);
  }

  async function doLeave(f, reason) {
    if (reason === "sold_out") {
      f.say("sold out", 1200);
      caption("left", `${who(f.info)} leaves. There is no bread left.`);
    } else {
      f.say("too expensive!", 1200);
      caption("left", `${who(f.info)} is in a hurry and leaves. ${euro(st.price)} is too expensive.`);
    }
    await f.shake();
    exitRight(f);
    await sleep(300);
  }

  async function runQueue(items) {
    // items: [{fig, act}] in the order the trace processes them
    layoutQueue(items.map((x) => x.fig));
    for (let i = 0; i < items.length; i++) {
      const { fig, act } = items[i];
      await fig.arrived();
      await sleep(260);
      await act(fig);
      layoutQueue(items.slice(i + 1).map((x) => x.fig));
    }
  }

  function takeFromWaiting(id) {
    st.waitOrder = st.waitOrder.filter((x) => x !== id);
    return st.byId.get(id);
  }

  // ------------------------------------------------------------------ record handlers
  async function doOpen(r) {
    st.price = r.morning_price; st.loaves = r.loaves; st.revenue = 0; st.fell = r.fell_yesterday; st.hour = null;
    setSign(st.price, null);
    showLoaves(st.loaves);
    renderStatus();
    caption("info", `Day ${r.day + 1} begins. Morning price ${euro(r.morning_price)}, ${r.loaves} loaves on the board. ` +
      (r.fell_yesterday ? "The price fell yesterday." : "The price did not fall yesterday."));
    await sleep(1500);
  }

  async function doHour(r, ep) {
    st.hour = r.hour;
    markHour(r.hour, null);
    renderStatus();
    skyTo(r.hour + 0.5);
    const arrIds = new Set(r.arrivals.map((a) => a.id));
    for (const a of r.arrivals) st.info.set(a.id, a);
    const boughtSet = new Set(r.bought);
    const waitedSet = new Set(r.waited);
    const leftReason = new Map(r.left.map((x) => [x.id, x.reason]));
    let hadEvent = false;

    // 1. the one sign change, at the start of the hour
    if (r.changed) {
      hadEvent = true;
      const down = r.price < r.old_price;
      caption("sign", `${euro(r.old_price)} → ${euro(r.price)}. ` + (down ? "The price falls." : "The price rises."));
      st.price = r.price;
      await swingSign(r.price, r.old_price);
      renderStatus();
      if (ep !== epoch) return;
      await sleep(350);
      // a rise sends every waiter away
      const riseGone = r.left.filter((x) => x.reason === "price_rise").map((x) => x.id);
      if (riseGone.length) {
        caption("left", riseGone.length === 1
          ? "The price rose. The person who was waiting at the side leaves."
          : `The price rose. ${riseGone.length} waiting customers give up and leave.`);
        for (const id of riseGone) {
          const f = takeFromWaiting(id);
          if (f) { f.say("never mind", 1000); exitRight(f); }
        }
        layoutWaiting();
        await sleep(1300);
      }
    } else {
      st.price = r.price;
    }

    // 2. waiters who come back and buy before this hour's arrivals (after a drop, or two-loaf rule)
    const earlyWaiters = r.bought.filter((id) => !arrIds.has(id));
    if (earlyWaiters.length) {
      hadEvent = true;
      caption("bought", r.changed && r.price < r.old_price
        ? `The price fell. ${earlyWaiters.length === 1 ? "One waiting customer comes" : earlyWaiters.length + " waiting customers come"} back to the board.`
        : "Only a few loaves remain. Waiting customers buy after all.");
      const items = [];
      for (const id of earlyWaiters) {
        let f = takeFromWaiting(id);
        if (!f) f = ensureWaiterFigure(id);
        if (f) items.push({ fig: f, act: (g) => doBuy(g, true) });
      }
      layoutWaiting();
      await sleep(500);
      await runQueue(items);
    }
    if (ep !== epoch) return;

    // 3. this hour's arrivals, in arrival order
    if (r.arrivals.length) {
      hadEvent = true;
      const items = r.arrivals.map((a, i) => {
        const f = new Figure(a, ENTRY_X + i * 46, COUNTER.y + 2);
        let act;
        if (waitedSet.has(a.id)) act = (g) => doWait(g);
        else if (boughtSet.has(a.id)) act = (g) => doBuy(g, false);
        else act = (g) => doLeave(g, leftReason.get(a.id));
        return { fig: f, act };
      });
      await runQueue(items);
    }
    if (ep !== epoch) return;

    // 4. arrivals of this hour who first waited and then bought (two-loaf rule after sales)
    const lateWaiters = r.bought.filter((id) => arrIds.has(id) && waitedSet.has(id));
    if (lateWaiters.length) {
      caption("bought", "Only two loaves remain. Waiting customers buy after all.");
      const items = lateWaiters.map((id) => takeFromWaiting(id)).filter(Boolean).map((f) => ({ fig: f, act: (g) => doBuy(g, true) }));
      layoutWaiting();
      await sleep(400);
      await runQueue(items);
    }
    if (ep !== epoch) return;

    if (!hadEvent) caption("info", `Hour ${r.hour + 1}: nobody comes by.`);

    // 5. the record is the truth: reconcile counters and the waiting area
    reconcile(r);
    markHour(r.hour, r);
    renderStatus();
    await sleep(hadEvent ? 700 : 1300);
  }

  function ensureWaiterFigure(id) {
    const info = st.info.get(id);
    if (!info) return null;
    const f = new Figure(info, waitSlot(st.waitOrder.length).x, waitSlot(st.waitOrder.length).y);
    st.byId.set(id, f);
    return f;
  }

  function reconcile(r) {
    if (st.loaves !== r.loaves || st.revenue !== r.revenue_so_far) {
      console.warn("Scene differs from the recording; using the recording", { hour: r.hour, scene: [st.loaves, st.revenue], trace: [r.loaves, r.revenue_so_far] });
      st.loaves = r.loaves;
      st.revenue = r.revenue_so_far;
      showLoaves(st.loaves);
    }
    const want = r.waiting_now.slice();
    const same = want.length === st.waitOrder.length && want.every((id, i) => id === st.waitOrder[i]);
    if (!same) {
      console.warn("Waiting area differs from the recording; using the recording", { hour: r.hour, scene: st.waitOrder, trace: want });
      for (const id of st.waitOrder) if (!want.includes(id)) { const f = st.byId.get(id); if (f) exitRight(f); }
      st.waitOrder = want;
      for (const id of want) if (!st.byId.get(id)) ensureWaiterFigure(id);
    }
    layoutWaiting();
  }

  async function doClose(r, ep) {
    st.hour = null;
    markHour(HOURS, null);
    skyTo(8.5, 1200);
    const closing = r.left.filter((x) => x.reason === "closing").map((x) => x.id);
    if (closing.length) {
      caption("left", closing.length === 1
        ? "Closing time. The last waiting customer goes home without bread."
        : `Closing time. ${closing.length} waiting customers go home without bread.`);
      for (const id of closing) {
        const f = takeFromWaiting(id);
        if (f) { f.say("too bad", 900); exitRight(f); }
      }
      await sleep(1500);
    }
    if (ep !== epoch) return;
    if (r.discarded > 0) {
      caption("info", `Closing time. ${r.discarded} ${r.discarded === 1 ? "loaf remains" : "loaves remain"} and ${r.discarded === 1 ? "is" : "are"} thrown away.`);
      const rest = loafEls.filter((l) => !l.sold);
      await tween(1100, (p) => rest.forEach((l) => l.g.setAttribute("opacity", (1 - p).toFixed(2))));
      rest.forEach((l) => (l.sold = true));
    } else {
      caption("info", "Closing time. Every loaf is sold.");
    }
    st.loaves = 0;
    st.revenue = r.revenue;
    renderStatus();
    $("sHour").textContent = "closed";
    await sleep(1600);
    if (ep !== epoch) return;
    caption("info", `Day ${r.day + 1} is over. Day revenue: ${euro(r.revenue)}.`);
  }

  // ------------------------------------------------------------------ director
  async function direct(records, ep) {
    for (const r of records) {
      if (ep !== epoch) return;
      if (r.event === "open") await doOpen(r, ep);
      else if (r.event === "hour") await doHour(r, ep);
      else if (r.event === "close") await doClose(r, ep);
    }
    if (ep !== epoch) return;
    ui.state = "ended";
    clock.playing = false;
    if (ui.mode === "week" && ui.day < 6) hint("Continue with the next day, or choose another player.");
    else if (ui.mode === "rise") hint("When the price rises, everyone who was waiting leaves.");
    else hint("That was the last day of the week.");
    syncButtons();
  }

  function resetScene() {
    epoch++;
    clock.timers = [];
    clock.tweens = [];
    clock.playing = false;
    clearFigures();
    fxLayer.textContent = "";
    st.waitOrder = [];
    st.byId = new Map();
    st.info = new Map();
    signGroup.setAttribute("transform", "translate(265 104)");
  }

  function prepare(records) {
    resetScene();
    ui.records = records || [];
    ui.state = "idle";
    resetHours();
    setSky(0);
    const open = ui.records.find((r) => r.event === "open");
    st.price = open ? open.morning_price : null;
    st.loaves = open ? open.loaves : TOTAL_LOAVES;
    st.revenue = 0;
    st.fell = open ? open.fell_yesterday : null;
    st.hour = null;
    setSign(st.price, null);
    showLoaves(st.loaves);
    renderStatus();
    if (open) {
      caption("info", `Day ${open.day + 1}: the stand is ready, and the sign shows ${euro(open.morning_price)}.`);
      hint("Press Play to watch the day.");
    }
    syncButtons();
  }

  function start() {
    if (!ui.records.length) return;
    ui.state = "playing";
    clock.playing = true;
    hint("");
    direct(ui.records, epoch);
    syncButtons();
  }

  // ------------------------------------------------------------------ controls
  function recordsForDay(player, day) {
    const p = replay && replay.players && replay.players[player];
    return p ? p.trace.filter((r) => r.day === day) : [];
  }

  function selectWeek(player, day) {
    ui.mode = "week";
    ui.player = player;
    ui.day = day;
    $("sMode").textContent = `${PLAYER_LABEL[player] || player} · Day ${day + 1}`;
    renderDays();
    prepare(recordsForDay(player, day));
    renderWeekInfo();
  }

  function selectRise() {
    if (!rise) return;
    ui.mode = "rise";
    $("sMode").textContent = "Price rise";
    renderDays();
    prepare(rise.trace || []);
    const open = (rise.trace || []).find((r) => r.event === "open");
    const ch = (rise.trace || []).find((r) => r.event === "hour" && r.changed);
    $("weekinfo").textContent = open && ch
      ? `Demo day: opens at ${euro(open.morning_price)}, changes in hour ${ch.hour + 1} to ${euro(ch.price)}.`
      : "Demo day with a price rise.";
    start();
  }

  function renderDays() {
    const box = $("days");
    box.textContent = "";
    const p = replay && replay.players && replay.players[ui.player];
    for (let d = 0; d < 7; d++) {
      const b = document.createElement("button");
      b.type = "button";
      const rev = p && p.day_revenues ? p.day_revenues[d] : null;
      b.innerHTML = `<span>Day ${d + 1}</span><small>${rev == null ? "&nbsp;" : euro(rev)}</small>`;
      b.setAttribute("aria-pressed", ui.mode === "week" && d === ui.day ? "true" : "false");
      b.setAttribute("aria-label", `Day ${d + 1}${rev == null ? "" : `, revenue ${rev} €`}`);
      b.disabled = !p;
      b.addEventListener("click", () => {
        const was = ui.state === "playing";
        selectWeek(ui.player, d);
        if (was) start();
      });
      box.appendChild(b);
    }
    for (const b of $("players").querySelectorAll("button")) {
      b.setAttribute("aria-pressed", ui.mode === "week" && b.dataset.player === ui.player ? "true" : "false");
    }
    $("btnRise").setAttribute("aria-pressed", ui.mode === "rise" ? "true" : "false");
  }

  function renderWeekInfo() {
    if (!replay) return;
    const p = replay.players[ui.player];
    $("weekinfo").textContent = `Test week (seed ${replay.week_seed}) · Week revenue ${PLAYER_LABEL[ui.player]}: ${p ? euro(p.week_revenue) : "–"}`;
  }

  function syncButtons() {
    const b = $("btnPlay");
    const has = ui.records.length > 0;
    b.disabled = !has;
    let label = "▶ Play";
    if (ui.state === "playing") label = "❚❚ Pause";
    else if (ui.state === "paused") label = "▶ Resume";
    else if (ui.state === "ended") label = ui.mode === "week" && ui.day < 6 ? "▶ Next day" : "↺ Again";
    b.textContent = label;
    b.setAttribute("aria-label", label.replace(/^[^A-Za-z]+/, ""));
    $("btnRestart").disabled = !has;
  }

  function onPlay() {
    if (ui.state === "idle") start();
    else if (ui.state === "playing") { ui.state = "paused"; clock.playing = false; hint("Paused."); }
    else if (ui.state === "paused") { ui.state = "playing"; clock.playing = true; hint(""); }
    else if (ui.state === "ended") {
      if (ui.mode === "week" && ui.day < 6) { selectWeek(ui.player, ui.day + 1); start(); }
      else { onRestart(); }
    }
    syncButtons();
  }
  function onRestart() {
    if (ui.mode === "rise") { selectRise(); return; }
    selectWeek(ui.player, ui.day);
    start();
  }

  function wireControls() {
    for (const b of $("players").querySelectorAll("button")) {
      b.addEventListener("click", () => {
        const was = ui.state === "playing";
        selectWeek(b.dataset.player, ui.mode === "week" ? ui.day : 0);
        if (was) start();
      });
    }
    $("btnPlay").addEventListener("click", onPlay);
    $("btnRestart").addEventListener("click", onRestart);
    $("btnRise").addEventListener("click", selectRise);
    $("speed").addEventListener("change", (e) => (clock.speed = parseFloat(e.target.value) || 1));
    document.addEventListener("keydown", (e) => {
      if (e.code === "Space" && !/^(BUTTON|SELECT|INPUT)$/.test(document.activeElement.tagName)) {
        e.preventDefault();
        if (!$("btnPlay").disabled) onPlay();
      }
    });
  }

  // ------------------------------------------------------------------ charts
  const tip = $("tip");
  function showTip(evt, html) {
    tip.innerHTML = html;
    tip.hidden = false;
    const x = Math.min(window.innerWidth - tip.offsetWidth - 8, evt.clientX + 14);
    tip.style.left = `${Math.max(8, x)}px`;
    tip.style.top = `${evt.clientY - tip.offsetHeight - 12}px`;
  }
  const hideTip = () => (tip.hidden = true);

  function niceTicks(lo, hi, count) {
    const span = hi - lo;
    const raw = span / count;
    const mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => span / s <= count) || mag * 10;
    const out = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(v);
    return out;
  }

  function drawCurve() {
    const box = $("curve");
    box.textContent = "";
    const pts = report && Array.isArray(report.learning_curve) ? report.learning_curve : null;
    if (!pts || !pts.length) {
      box.innerHTML = '<p class="empty">No learning curve found (artifacts/replay.json or report.json is missing).</p>';
      return;
    }
    const W = 380, H = 240, m = { l: 38, r: 44, t: 26, b: 38 };
    const xs = pts.map((p) => p.weeks_end), ys = pts.map((p) => p.mean_daily_revenue);
    const others = Array.isArray(report.other_curves) ? report.other_curves : [];
    const allY = ys.concat(...others.map((c) => c.map((p) => p.mean_daily_revenue)));
    const xMax = Math.max(...xs);
    const yLo = Math.floor(Math.min(...allY) / 5) * 5, yHi = Math.ceil(Math.max(...allY) / 5) * 5;
    const X = (v) => m.l + (v / xMax) * (W - m.l - m.r);
    const Y = (v) => H - m.b - ((v - yLo) / (yHi - yLo || 1)) * (H - m.t - m.b);
    const s = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": `Learning curve: from ${fmt1(ys[0])} € to ${fmt1(ys[ys.length - 1])} € per day over ${fmtInt(xMax)} training weeks.` }, box);
    for (const t of niceTicks(yLo, yHi, 4)) {
      el("line", { x1: m.l, x2: W - m.r, y1: Y(t), y2: Y(t), stroke: "#ece2d0", "stroke-width": 1 }, s);
      el("text", { x: m.l - 6, y: Y(t) + 4, "text-anchor": "end", "font-size": 11, fill: "#6e6253" }, s).textContent = `${t}`;
    }
    el("text", { x: 4, y: 10, "text-anchor": "start", "font-size": 10.5, fill: "#9a8d7b" }, s).textContent = "€ per day";
    el("line", { x1: m.l, x2: W - m.r, y1: H - m.b, y2: H - m.b, stroke: "#cbbca4" }, s);
    for (const t of niceTicks(0, xMax, 3)) {
      el("text", { x: X(t), y: H - m.b + 16, "text-anchor": "middle", "font-size": 11, fill: "#6e6253" }, s).textContent = t >= 1000 ? `${fmtInt(t / 1000)}k` : `${t}`;
    }
    el("text", { x: (m.l + W - m.r) / 2, y: H - 4, "text-anchor": "middle", "font-size": 11, fill: "#9a8d7b" }, s).textContent = (report && report.curve_axis) || "Training weeks";
    const line = (c) => c.map((p, i) => `${i ? "L" : "M"}${X(p.weeks_end).toFixed(1)} ${Y(p.mean_daily_revenue).toFixed(1)}`).join("");
    for (const c of others) el("path", { d: line(c), fill: "none", stroke: "#dcc3ab", "stroke-width": 1.3 }, s);
    const d = line(pts);
    el("path", { d, fill: "none", stroke: "#b8562f", "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, s);
    const lastP = pts[pts.length - 1];
    el("circle", { cx: X(lastP.weeks_end), cy: Y(lastP.mean_daily_revenue), r: 4, fill: "#b8562f", stroke: "#fbf7ef", "stroke-width": 2 }, s);
    el("text", { x: X(lastP.weeks_end) + 7, y: Y(lastP.mean_daily_revenue) + 4, "font-size": 11, fill: "#3a3129", "font-weight": 600 }, s).textContent = fmt1(lastP.mean_daily_revenue);

    const cross = el("line", { y1: m.t, y2: H - m.b, stroke: "#9a8d7b", "stroke-dasharray": "3 3", opacity: 0 }, s);
    const dot = el("circle", { r: 5, fill: "#b8562f", stroke: "#fbf7ef", "stroke-width": 2, opacity: 0 }, s);
    const hit = el("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent" }, s);
    hit.addEventListener("pointermove", (evt) => {
      const r = s.getBoundingClientRect();
      const vx = ((evt.clientX - r.left) / r.width) * W;
      let best = 0;
      pts.forEach((p, i) => { if (Math.abs(X(p.weeks_end) - vx) < Math.abs(X(pts[best].weeks_end) - vx)) best = i; });
      const p = pts[best];
      const from = best ? pts[best - 1].weeks_end + 1 : 1;
      cross.setAttribute("x1", X(p.weeks_end)); cross.setAttribute("x2", X(p.weeks_end)); cross.setAttribute("opacity", 1);
      dot.setAttribute("cx", X(p.weeks_end)); dot.setAttribute("cy", Y(p.mean_daily_revenue)); dot.setAttribute("opacity", 1);
      const axis = (report && report.curve_axis) || "Weeks";
      showTip(evt, `${axis} ${fmtInt(from)} to ${fmtInt(p.weeks_end)}<br><b>${fmt2(p.mean_daily_revenue)} €</b> per day`);
    });
    hit.addEventListener("pointerleave", () => { cross.setAttribute("opacity", 0); dot.setAttribute("opacity", 0); hideTip(); });

    if (report && report.learning_curve_note) {
      $("curveNote").textContent = report.learning_curve_note;
    } else {
      const blk = pts.length > 1 ? pts[1].weeks_end - pts[0].weeks_end : pts[0].weeks_end;
      $("curveNote").textContent = `Mean per block of ${fmtInt(blk)} weeks, ${fmtInt(xMax)} training weeks in total. ` +
        "The training values include exploration moves (random trial decisions).";
    }
  }

  function drawScores() {
    const box = $("scores");
    const h = report && report.heldout_mean_daily_revenue;
    if (!box || !h) {
      if (box) box.hidden = true;
      return;
    }
    const items = [
      ["learned", "Learned", "learned"],
      ["first_learner", "First try", ""],
      ["searched", "Search", "searched"],
    ].filter(([k]) => h[k] != null);
    box.innerHTML = items.map(([k, label, cls]) =>
      `<div class="score ${cls}"><span>${label}</span><b>${fmt2(h[k])} €</b><small>per day on held-out weeks</small></div>`
    ).join("");
    box.hidden = items.length === 0;
  }

  function drawHeldout() {
    const box = $("heldout");
    box.textContent = "";
    const h = report && report.heldout_mean_daily_revenue;
    if (!h) {
      box.innerHTML = '<p class="empty">No test results found (artifacts/replay.json or report.json is missing).</p>';
      return;
    }
    const rows = Object.entries(h).map(([k, v]) => ({ k, v, label: HELDOUT_LABEL[k] || k })).sort((a, b) => b.v - a.v);
    const W = 380, rowH = 34, m = { l: 112, r: 58, t: 6, b: 8 };
    const H = m.t + m.b + rows.length * rowH;
    const max = Math.max(...rows.map((r) => r.v));
    const X = (v) => m.l + (v / max) * (W - m.l - m.r);
    const s = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
      "aria-label": "Mean revenue per day on test weeks: " + rows.map((r) => `${r.label} ${fmt1(r.v)} €`).join(", ") }, box);
    el("line", { x1: m.l, x2: m.l, y1: m.t, y2: H - m.b, stroke: "#cbbca4" }, s);
    rows.forEach((r, i) => {
      const y = m.t + i * rowH + 7, bh = 20;
      const emphasis = r.k === "searched" || r.k === "learned";
      const fill = r.k === "searched" ? "#b8562f" : r.k === "learned" ? "#8a6232" : "#b4a690";
      el("text", { x: m.l - 10, y: y + 14, "text-anchor": "end", "font-size": 12.5, fill: "#3a3129", "font-weight": emphasis ? 700 : 400 }, s).textContent = r.label;
      const w = Math.max(2, X(r.v) - m.l);
      el("path", { d: `M${m.l} ${y}h${w - 4}a4 4 0 0 1 4 4v${bh - 8}a4 4 0 0 1 -4 4h${-(w - 4)}z`, fill }, s);
      el("text", { x: m.l + w + 7, y: y + 14, "font-size": 12, fill: "#3a3129", "font-weight": emphasis ? 700 : 400 }, s).textContent = `${fmt1(r.v)} €`;
      const hit = el("rect", { x: 0, y: y - 6, width: W, height: rowH, fill: "transparent" }, s);
      hit.addEventListener("pointermove", (evt) => showTip(evt, `${r.label}: <b>${fmt2(r.v)} €</b> per day`));
      hit.addEventListener("pointerleave", hideTip);
    });
    const n = report.eval_weeks, seeds = report.eval_seeds;
    $("heldoutNote").textContent =
      `Mean over ${n ? fmtInt(n) : "the"} test weeks` +
      (seeds && seeds.length === 2 ? ` (seeds ${seeds[0]} to ${seeds[1]})` : "") +
      ", which never appeared in training. Drop at noon: 4 €, then 3 € from hour 5.";
  }

  // ------------------------------------------------------------------ loading
  async function getJSON(path) {
    try {
      const r = await fetch(path, { cache: "no-store" });
      if (!r.ok) return null;
      return await r.json();
    } catch (e) {
      return null;
    }
  }

  function message(html) {
    const m = $("message");
    m.innerHTML = html;
    m.hidden = !html;
  }

  function drawLegendFigures() {
    for (const s of document.querySelectorAll("svg.mini[data-color]")) {
      const g = el("g", null, s);
      drawFigure(g, { id: s.dataset.color === "blue" ? 2 : 1, color: s.dataset.color, urgent: true }, null);
    }
  }

  async function init() {
    buildScene();
    buildHours();
    setSky(0);
    drawLegendFigures();
    wireControls();
    requestAnimationFrame(frame);

    const [rp, rs] = await Promise.all([getJSON("../artifacts/replay.json"), getJSON("../artifacts/rise_day.json")]);
    replay = rp && rp.players ? rp : null;
    rise = rs && Array.isArray(rs.trace) ? rs : null;
    report = (replay && replay.report) || (await getJSON("../artifacts/report.json"));

    const msgs = [];
    if (location.protocol === "file:") {
      msgs.push("This page was opened as a file. The browser cannot load the recordings that way. " +
        "Start <code>py -3 serve.py</code> in the project folder and open <code>http://127.0.0.1:8765/web/</code>.");
    } else {
      if (!replay) msgs.push("<b>The file <code>artifacts/replay.json</code> is missing.</b> Without it there is no week to play. " +
        "Run the publish command first (the command is in <code>TRAIN.txt</code>) and then reload the page.");
      if (!rise) msgs.push("<b>The file <code>artifacts/rise_day.json</code> is missing.</b> The Price rise button is therefore disabled.");
    }
    message(msgs.map((m) => `<p style="margin:4px 0">${m}</p>`).join(""));

    for (const b of $("players").querySelectorAll("button")) b.disabled = !(replay && replay.players[b.dataset.player]);
    $("btnRise").disabled = !rise;

    drawCurve();
    drawHeldout();
    drawScores();

    if (replay) {
      const first = replay.players.learned ? "learned" : replay.players.searched ? "searched" : Object.keys(replay.players)[0];
      selectWeek(first, 0);
    } else {
      renderDays();
      prepare([]);
      $("sMode").textContent = "–";
      caption("info", rise
        ? "No week loaded. Price rise shows the demo day."
        : "No recording loaded. The stand stays closed today.");
      hint("");
    }
  }

  init();
})();
