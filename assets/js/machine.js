/* Blueprints: the drawings of the site, on graph paper.
 *
 * Each subject has its own kind of drawing: gears, orbits, a circuit, a floor plan, an exploded
 * view, a keyboard. One angle moves them, and it only changes while the pointer moves.
 *
 *   new Skuld.Stage(sheet)                  the live one: a tiling window manager on the sheet
 *   <canvas data-blueprint="orbits">        a still drawing
 *   <canvas data-row="nord">                a row of wheels in a theme's colours
 */
(function () {
  "use strict";

  const TAU = Math.PI * 2, PHONE = 640, CELL = 12;

  /* ── colours ───────────────────────────────────────────────────────────── */

  const hex = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const mix = (a, b, p) => { const x = hex(a), y = hex(b); return "#" + x.map((v, i) => Math.round(v + (y[i] - v) * p).toString(16).padStart(2, "0")).join(""); };
  // a sheet: ground, line, the parts that stand out, fine grid, strong grid
  const sheet = (g, l, d) => ({ g, l, d, fine: mix(g, l, 0.075), bold: mix(g, l, 0.17) });

  const HOUSES = {
    light: {
      shape: "minimal", faint: "#c2cbca", red: "#f6cfd3", cyan: "#c4ecea", blend: "multiply",
      edge: "#182825", on: "#182825", mark: ["#182825", "#f2f4f5", "#8fa5a1"],
      a: sheet("#fbfcfc", "#182825", "#182825"), b: sheet("#dde5e4", "#182825", "#182825"), c: sheet("#182825", "#c5d3d0", "#f2f4f5"),
    },
    dark: {
      shape: "minimal", faint: "#36444b", red: "#4a2c35", cyan: "#1f4347", blend: "screen",
      edge: "#5d6d73", on: "#dfe6e8", mark: ["#dfe6e8", "#161d21", "#7f9197"],
      a: sheet("#161d21", "#b9c5c9", "#eef3f4"), b: sheet("#2a363c", "#c3ced2", "#eef3f4"), c: sheet("#b4c0c4", "#161d21", "#161d21"),
    },
  };
  const house = () => HOUSES[document.documentElement.dataset.mode] || HOUSES.light;

  function fromTheme(t) {
    return {
      shape: t.shape, edge: mix(t.view, t.text, 0.45), on: t.accent,
      mark: [t.accent, t.on_accent, t.on_accent],
      a: sheet(t.view, t.text, t.accent), b: sheet(t.bg_alt, t.text, t.warn), c: sheet(t.ok, t.on_accent, t.on_accent),
    };
  }

  const SHAPES = {
    minimal: { gap: 8, radius: 3, line: 1.5, shadow: 0 },
    modern: { gap: 14, radius: 14, line: 1.5, shadow: 0 },
    retro: { gap: 16, radius: 0, line: 3, shadow: 5 },
  };

  /* ── drawing instruments ───────────────────────────────────────────────── */

  let c;                                                         // the context being drawn on
  const line = (x1, y1, x2, y2, w = 1) => { c.lineWidth = w; c.beginPath(); c.moveTo(x1, y1); c.lineTo(x2, y2); c.stroke(); };
  const arc = (x, y, r, a = 0, b = TAU, w = 1) => { c.lineWidth = w; c.beginPath(); c.arc(x, y, r, a, b); c.stroke(); };
  const dots = (pattern, draw) => { c.setLineDash(pattern); draw(); c.setLineDash([]); };
  const node = (x, y, r = 4) => { c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); };
  const eye = (x, y, r = 8) => { arc(x, y, r); node(x, y, r * 0.35); };
  const at = (x, y, r, a) => [x + r * Math.cos(a), y + r * Math.sin(a)];
  const turned = (x, y, a, draw) => { c.save(); c.translate(x, y); c.rotate(a); draw(); c.restore(); };

  function ticks(x, y, r0, r1, n, a = 0, b = TAU, every = 0) {
    c.lineWidth = 1; c.beginPath();
    for (let i = 0; i <= n; i++) {
      const t = a + ((b - a) * i) / n, q = every && i % every === 0 ? r0 - (r1 - r0) * 0.7 : r0;
      c.moveTo(...at(x, y, q, t)); c.lineTo(...at(x, y, r1, t));
    }
    c.stroke();
  }

  function wheel(x, y, r, a, spokes) {
    arc(x, y, r, 0, TAU, 2); arc(x, y, r * 0.9);
    turned(x, y, a, () => { for (let i = 0; i < spokes; i++) { const t = (TAU * i) / spokes; line(...at(0, 0, r * 0.16, t), ...at(0, 0, r * 0.9, t), 1.6); } });
    arc(x, y, r * 0.16, 0, TAU, 1.6); node(x, y, Math.max(2.5, r * 0.06));
  }

  // dense rays, with two opposite quarters ruled as well
  function fan(x, y, r, a) {
    arc(x, y, r, 0, TAU, 2); arc(x, y, r * 0.93);
    turned(x, y, a, () => {
      ticks(0, 0, r * 0.12, r * 0.86, 56);
      for (const q of [0, Math.PI]) for (let k = 0.3; k < 0.9; k += 0.11) arc(0, 0, r * k, q, q + Math.PI / 2);
    });
    node(x, y, Math.max(2.5, r * 0.07));
  }

  function gear(x, y, r, n, a, spokes) {
    const m = (2 * r) / n, out = r + m * 0.85, root = r - m, s = TAU / n;
    c.lineWidth = 2; c.beginPath();
    for (let i = 0; i < n; i++) {
      const t = a + i * s;
      c.lineTo(...at(x, y, root, t - s * 0.3)); c.lineTo(...at(x, y, out, t - s * 0.13));
      c.lineTo(...at(x, y, out, t + s * 0.13)); c.lineTo(...at(x, y, root, t + s * 0.3));
    }
    c.closePath(); c.stroke();
    dots([2, 5], () => arc(x, y, r));                            // the pitch circle
    arc(x, y, r * 0.74); arc(x, y, r * 0.2, 0, TAU, 1.6); node(x, y, Math.max(2.5, r * 0.05));
    turned(x, y, a, () => { for (let i = 0; i < spokes; i++) { const t = (TAU * i) / spokes; line(...at(0, 0, r * 0.2, t - 0.16), ...at(0, 0, r * 0.74, t - 0.05)); line(...at(0, 0, r * 0.2, t + 0.16), ...at(0, 0, r * 0.74, t + 0.05)); } });
  }

  const text = (t, x, y, align = "left", size = 13) => { c.font = `500 ${size}px "IBM Plex Mono", monospace`; c.textAlign = align; c.textBaseline = "middle"; c.fillText(t, x, y); };
  const path = (pts, w = 1.6, close = false) => { c.lineWidth = w; c.beginPath(); pts.forEach((p, i) => (i ? c.lineTo(...p) : c.moveTo(...p))); if (close) c.closePath(); c.stroke(); };

  /* ── the drawings. Each is made around 0,0; `a` is the angle, `o` its options ─ */

  const DRAW = {
    // behind the first screen: one scale, with a small wheel carried around it
    scale: { w: 360, h: 360, draw(a) {
      dots([14, 4, 2, 4], () => { line(-220, 0, 230, 0); line(0, -200, 0, 240); });
      arc(0, 0, 168, -Math.PI, Math.PI / 2, 1.6); arc(0, 0, 148, -Math.PI, Math.PI / 2, 1.6); ticks(0, 0, 148, 168, 54, -Math.PI, Math.PI / 2);
      arc(0, 0, 108); const p = at(0, 0, 108, a - 2.2); line(0, 0, ...p, 1.6); wheel(...p, 28, a * 4.7, 4); arc(0, 0, 18, 0, TAU, 1.6); node(0, 0, 4);
    } },

    gears: { w: 400, h: 270, draw(a) {
      const G = [64, 8, 104, 36], g = [46.2, 16], way = 3.5, ga = a * 0.8, e = at(G[0], G[1], G[2] + g[0], way);
      dots([14, 4, 2, 4], () => { line(-200, 8, 200, 8); line(64, -135, 64, 150); });
      gear(...G, ga, 6); gear(...e, g[0], g[1], way + Math.PI + Math.PI / g[1] - ((ga - way) * G[3]) / g[1], 4);
    } },

    // three orbits for the three shapes, one body for each theme
    orbits: { w: 470, h: 300, draw(a, o) {
      const tilt = -0.28, R = [74, 138, 206], flat = 0.56;
      turned(0, 0, tilt, () => {
        dots([14, 4, 2, 4], () => line(-235, 0, 235, 0));
        R.forEach((r, k) => { c.lineWidth = 1.5; c.beginPath(); c.ellipse(0, 0, r, r * flat, 0, 0, TAU); c.stroke(); });
        dots([4, 6], () => { c.lineWidth = 1; c.beginPath(); c.ellipse(-32, 0, 106, 106 * flat, 0, 0, TAU); c.stroke(); });
        R.forEach((r, k) => {
          const here = o.bodies ? o.bodies[k] : [], n = here.length || 6;
          for (let i = 0; i < n; i++) {
            const t = (TAU * i) / n + k * 0.5 + (a * 22) / Math.pow(r, 0.9), x = r * Math.cos(t), y = r * flat * Math.sin(t), body = here[i];
            if (k === 2 && !i) line(0, 0, x, y);
            if (body) { c.save(); c.fillStyle = body; node(x, y, 8); c.restore(); arc(x, y, 8, 0, TAU, 1.5); } else if (i % 2) node(x, y, 4); else { c.save(); c.fillStyle = o.ground || "transparent"; node(x, y, 5); c.restore(); arc(x, y, 5, 0, TAU, 1.5); }
          }
        });
      });
      arc(0, 0, 20, 0, TAU, 1.6); node(0, 0, 9);
    } },

    // one line with a switch for each plugin: the two that start closed are closed
    circuit: { w: 470, h: 250, draw(a, o) {
      const n = o.n || 8, rows = n > 9 ? 2 : 1, per = Math.ceil(n / rows), step = 440 / per;
      for (let r = 0; r < rows; r++) {
        const y = rows === 1 ? -50 : -86 + r * 116; const here = Math.min(per, n - r * per);
        line(-232, y, -220 + step * here, y, 2);
        for (let i = 0; i < here; i++) {
          const x = -220 + step * (i + 0.5), on = o.on ? o.on.includes(r * per + i) : i === 1 || i === 4, lift = on ? 0 : 0.55 + (i % 3 ? 0 : 0.12 * Math.sin(a * 2 + i));
          node(x, y, 3); line(x, y, x, y + 18, 1.5); arc(x, y + 21, 3, 0, TAU, 1.5);
          turned(x, y + 45, Math.PI + lift, () => line(0, 0, 0, 22, 2)); arc(x, y + 48, 3, 0, TAU, 1.5); line(x, y + 51, x, y + 62, 1.5);
          if (on) { c.fillRect(x - 11, y + 62, 22, 16); } else { c.lineWidth = 1.5; c.strokeRect(x - 11, y + 62, 22, 16); }
        }
        if (r) path([[-232, y - 116], [-232, y]], 2);
      }
      if (rows === 1) { path([[-220 + step * 1.5, 28], [-220 + step * 1.5, 62], [-90, 62]], 1.5); path([[-90, 62], [-84, 52], [-74, 72], [-64, 52], [-54, 72], [-48, 62], [20, 62]], 1.5); line(20, 48, 20, 76, 2); line(28, 48, 28, 76, 2); path([[28, 62], [-220 + step * 4.5, 62], [-220 + step * 4.5, 28]], 1.5); node(-12, 62, 3); line(-12, 62, -12, 92, 1.5); for (const [k, v] of [[14, 92], [9, 98], [4, 104]]) line(-12 - k, v, -12 + k, v, 1.6); }
    } },

    // a floor plan. On the install page the rooms are the partitions of a shared disk
    plan: { w: 440, h: 270, draw(a, o) {
      const x0 = -190, x1 = 190, y0 = -100, y1 = 92, swing = 0.75 + 0.35 * Math.sin(a * 1.6);
      c.lineWidth = 1.5; c.strokeRect(x0, y0, x1 - x0, y1 - y0); c.lineWidth = 3; c.strokeRect(x0 + 6, y0 + 6, x1 - x0 - 12, y1 - y0 - 12);
      const walls = [[-120, y0 + 6, -120, -30], [-120, 10, -120, y1 - 6], [10, y0 + 6, 10, 18], [10, 58, 10, y1 - 6], [10, -22, 70, -22], [110, -22, x1 - 6, -22]];
      walls.forEach((w) => line(...w, 3));
      for (const [x, y, r, t] of [[-120, -30, 40, 0], [10, 18, 40, Math.PI / 2], [70, -22, 40, 0]]) { const s = t ? Math.PI - swing * 0.9 : swing; line(x, y, ...at(x, y, r, s), 1.6); dots([2, 4], () => arc(x, y, r, Math.min(Math.PI / 2, s), Math.max(Math.PI / 2, s))); }
      line(x0, 122, x1, 122); for (const x of [x0, -120, 10, x1]) { line(x, 115, x, 129, 1.6); line(x - 4, 126, x + 4, 118, 1.6); }
      if (o.rooms) { text(o.rooms[0], -155, -4, "center"); text(o.rooms[1], -55, -4, "center"); text(o.rooms[2], 100, -62, "center"); text(o.rooms[3], 100, 40, "center"); }
      else { c.lineWidth = 1; for (let k = 0; k < 8; k++) line(118 + k * 8, 46, 118 + k * 8, y1 - 8); line(118, 46, 182, 46); arc(-55, 0, 26); arc(-55, 0, 3); }
    } },

    // an exploded view: the sheets come apart a little as they move
    exploded: { w: 440, h: 300, draw(a, o) {
      const gap = 74 + 10 * Math.sin(a * 1.4), iso = (x, y, z) => [(x - y) * 0.87 + (o.names ? -112 : 0), (x + y) * 0.42 - z];
      const plate = (z, d) => {
        const q = 92, face = [iso(-q, -q, z), iso(q, -q, z), iso(q, q, z), iso(-q, q, z)];
        c.save(); c.fillStyle = o.ground; c.beginPath(); [face[0], face[1], iso(q, -q, z - 7), iso(q, q, z - 7), iso(-q, q, z - 7), face[3]].forEach((v) => c.lineTo(...v)); c.fill(); c.restore();
        path(face, 2, true); path([iso(-q, q, z), iso(-q, q, z - 7), iso(q, q, z - 7), iso(q, -q, z - 7), iso(q, -q, z)], 1.4); line(...iso(q, q, z), ...iso(q, q, z - 7), 1.4); d(z);
      };
      const tile = (z, x, y, w, h, full) => { const p = [iso(x, y, z), iso(x + w, y, z), iso(x + w, y + h, z), iso(x, y + h, z)]; if (full) { c.beginPath(); p.forEach((v) => c.lineTo(...v)); c.fill(); } path(p, 1.4, true); };
      dots([5, 5], () => { for (const [x, y] of [[-92, -92], [92, -92], [92, 92], [-92, 92]]) line(...iso(x, y, gap + 24), ...iso(x, y, -gap - 24)); });
      plate(-gap, (z) => { for (const [x, y] of [[-76, -76], [4, -76], [-76, 4], [4, 4]]) tile(z, x, y, 72, 72); });
      plate(0, (z) => tile(z, 4, -76, 72, 72, true));
      plate(gap, (z) => { tile(z, -76, -76, 72, 152); tile(z, 4, -76, 72, 72, true); tile(z, 4, 4, 72, 72); });
      if (o.names) o.names.forEach((n, i) => { const z = (1 - i) * gap, p = iso(92, -92, z); line(p[0] + 6, p[1], 70, p[1]); node(p[0] + 6, p[1], 3); text(n, 78, p[1]); });
    } },

    keyboard: { w: 520, h: 200, draw() {
      const u = 33, rows = [[1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2], [1.5, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1.5], [1.75, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2.25], [2.25, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2.75], [1.25, 1.25, 1.25, 6.25, 1.25, 1.25, 1.25, 1.25]];
      c.lineWidth = 1.5; rows.forEach((r, j) => { let x = (-15 * u) / 2; r.forEach((w, i) => { c.beginPath(); c.roundRect(x + 2, j * u - 82, w * u - 4, u - 4, 4); if (j === 4 && i === 1) c.fill(); c.stroke(); x += w * u; }); });
      c.lineWidth = 2; c.beginPath(); c.roundRect((-15 * u) / 2 - 10, -94, 15 * u + 20, 5 * u + 22, 8); c.stroke();
    } },
  };

  /* Draw one of them, centred in a box and as large as it fits. */
  function blueprint(ctx, name, x, y, w, h, a, ink, strong, o = {}) {
    const d = DRAW[name], s = Math.min(o.max || 1.5, (w * 0.94) / (d.w + (o.names ? 100 : 0)), (h * 0.94) / d.h);
    c = ctx; c.save(); c.translate(x + w / 2, y + h / 2); c.scale(s, s); c.strokeStyle = ink; c.fillStyle = strong; c.lineCap = "round"; c.lineJoin = "round"; d.draw(a, o); c.restore();
  }

  function grid(ctx, s, x, y, w, h) {
    ctx.fillStyle = s.g; ctx.fillRect(x, y, w, h);
    for (const [step, size, colour] of [[CELL, 1, s.fine], [CELL * 5, 2, s.bold]]) {
      ctx.fillStyle = colour;
      for (let i = Math.ceil(x / step) * step; i < x + w; i += step) ctx.fillRect(i, y, size, h);
      for (let j = Math.ceil(y / step) * step; j < y + h; j += step) ctx.fillRect(x, j, w, size);
    }
  }

  const LIMB = new Path2D("M388 80L202 80C146 80 122 104 122 160L122 210C122 264 146 286 202 286L206 286L242 226L202 226C186 226 180 220 180 204L180 160C180 144 186 138 202 138L352 138Z");
  function mark(ctx, x, y, w, h, [ground, ink, slash]) {
    const s = Math.min((h * 0.74) / 352, (w * 0.74) / 268);
    ctx.fillStyle = ground; ctx.fillRect(x, y, w, h);
    ctx.save(); ctx.translate(x + w / 2, y + h / 2); ctx.scale(s, s); ctx.fillStyle = ink;
    for (let i = 0; i < 2; i++) { ctx.rotate(Math.PI * i); ctx.translate(-256, -256); ctx.fill(LIMB); ctx.translate(256, 256); }
    ctx.fillStyle = slash; ctx.beginPath(); ctx.moveTo(-10, 40); ctx.lineTo(-38, 40); ctx.lineTo(10, -40); ctx.lineTo(38, -40); ctx.fill();
    ctx.restore();
  }

  const ease = (t) => 1 - Math.pow(1 - t, 3);
  const clamp = (t) => Math.max(0, Math.min(1, t));
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  // what each new window shows, and on which of the three papers
  const KINDS = [["orbits", "a"], ["gears", "b"], ["plan", "a"], ["circuit", "c"], ["exploded", "a"]];
  const kind = (n) => KINDS[(n - 1) % KINDS.length];

  /* ── the live sheet ────────────────────────────────────────────────────── */

  class Stage {
    constructor(root) {
      this.root = root; this.cv = root.querySelector("canvas"); this.room = root.querySelector("[data-room]"); this.c = this.cv.getContext("2d");
      this.pal = this.old = house(); this.shape = "minimal";
      this.fresh = 3; this.angle = 0.35; this.speed = 0; this.sweep = -1e9;
      const l = (i) => ({ panel: i }), s = (dir, ratio, a, b) => ({ dir, ratio, kids: [a, b] });
      const start = () => {
        this.tree = root.clientWidth >= PHONE
          ? s("x", 0.27, l(0), s("x", 0.42, l(1), s("x", 0.5, s("y", 0.5, l(4), l(2)), l(5))))
          : s("y", 0.42, l(0), s("x", 0.5, l(1), s("y", 0.5, l(4), l(2))));
        this.focused = this.leaves()[1];
      };
      start(); this.size(); this.settle(true);
      let w = root.clientWidth, h = root.clientHeight;
      new ResizeObserver(() => {
        const was = w; if (root.clientWidth === w && root.clientHeight === h) return;
        w = root.clientWidth;
        if (!this.used && (w >= PHONE) !== (was >= PHONE)) start();
        this.size(); h = root.clientHeight; this.settle(true); this.draw(performance.now());
      }).observe(root);
      document.addEventListener("skuld:mode", () => {
        const own = Object.values(HOUSES), now = house();
        if (own.includes(this.old)) this.old = now; if (own.includes(this.pal)) this.pal = now;
        this.run();
      });
      this.draw(performance.now());
    }

    /* The windows sit on whole squares of the paper; their room takes what the first screen leaves. */
    size() {
      const w = this.root.clientWidth, wide = w >= PHONE, m = CELL * 5;
      const bar = this.room.nextElementSibling.offsetHeight, top = this.room.getBoundingClientRect().top + scrollY;
      const first = Math.floor(Math.min(innerHeight - top - bar, 640) / m);
      this.rows = wide ? Math.max(5, first) : 7;
      this.room.style.height = this.rows * m + "px";
      this.w = w; this.h = this.root.clientHeight - bar; this.y = this.room.offsetTop; this.rh = this.rows * m;
      this.dpr = Math.min(2, devicePixelRatio || 1);
      this.cv.style.height = this.h + "px";
      this.cv.width = Math.round(w * this.dpr); this.cv.height = Math.round(this.h * this.dpr);
    }

    leaves(n = this.tree, out = []) { if (n.kids) n.kids.forEach((k) => this.leaves(k, out)); else out.push(n); return out; }

    place(n, x, y, w, h) {
      n.to = [x, y, w, h];
      if (!n.kids) return;
      const r = n.ratio;
      if (n.dir === "x") { this.place(n.kids[0], x, y, w * r, h); this.place(n.kids[1], x + w * r, y, w * (1 - r), h); }
      else { this.place(n.kids[0], x, y, w, h * r); this.place(n.kids[1], x, y + h * r, w, h * (1 - r)); }
    }

    settle(now) {
      const t = performance.now();
      if (!now) this.used = true;
      this.leaves().forEach((l) => { l.from = l.to ? this.box(l, t) : null; });
      this.place(this.tree, 0, this.y, this.w, this.rh);
      this.leaves().forEach((l) => {
        const [x, y, w, h] = l.to;
        if (!l.from) l.from = [x + w / 2, y + h / 2, 0, 0];
        if (now || calm.matches) l.from = l.to;
      });
      this.moved = t; this.run();
    }

    box(l, t) { const p = ease(clamp((t - this.moved) / 380)); return l.to.map((v, i) => l.from[i] + (v - l.from[i]) * p); }

    /* Pointer travel turns the machine, and it runs down by itself. */
    push(by) { if (!calm.matches) { this.speed = Math.max(-4, Math.min(4, this.speed + by)); this.run(); } }

    run() {
      if (this.raf) return;
      this.tick = performance.now();
      const step = (t) => {
        const dt = Math.min(0.04, Math.max(0, (t - this.tick) / 1000)); this.tick = t;
        this.angle += this.speed * dt; this.speed *= Math.exp(-dt / 0.45); if (Math.abs(this.speed) < 0.01) this.speed = 0;
        this.draw(t);
        this.raf = this.speed || t - this.moved < 420 || t - this.sweep < 760 ? requestAnimationFrame(step) : 0;
      };
      this.raf = requestAnimationFrame(step);
    }

    draw(t) {
      const { c: x, dpr } = this, p = clamp((t - this.sweep) / 700);
      x.setTransform(dpr, 0, 0, dpr, 0, 0); x.clearRect(0, 0, this.w, this.h);
      if (p >= 1) { this.paint(this.pal, t); return; }
      const edge = this.w * ease(p);                             // a new theme comes in from the left
      for (const [pal, from, to] of [[this.old, edge, this.w], [this.pal, 0, edge]]) {
        x.save(); x.beginPath(); x.rect(from, 0, to - from, this.h); x.clip(); this.paint(pal, t); x.restore();
      }
    }

    paint(pal, t) {
      const x = this.c, sh = SHAPES[this.shape], k = this.w < PHONE ? 0.7 : 1, gap = sh.gap * k, own = house();
      // in pencil, beside the text: a little out of register, more so while it moves
      if (this.w >= 1024) {
        const size = Math.min(this.y * 1.16, 460), X = this.w - Math.max(size + 24, (this.w - 1240) / 2 + size * 0.86), slip = 0.5 + Math.min(2, Math.abs(this.speed) * 0.8);
        const pencil = (ink, dx) => blueprint(x, "scale", X + dx, 20, size, size, this.angle, ink, ink);
        x.save(); x.globalCompositeOperation = own.blend; pencil(own.red, -slip); pencil(own.cyan, slip); x.restore(); pencil(own.faint, 0);
      }

      for (const l of this.leaves()) {
        const b = this.box(l, t), X = b[0] + gap / 2, Y = b[1] + gap / 2, w = b[2] - gap, h = b[3] - gap;
        if (w < 2 || h < 2) continue;
        const r = Math.min(sh.radius * k, w / 2, h / 2), on = l === this.focused;
        if (sh.shadow) { x.fillStyle = pal.edge; x.fillRect(X + sh.shadow, Y + sh.shadow, w, h); }
        x.save(); x.beginPath(); x.roundRect(X, Y, w, h, r); x.clip();
        if (!l.panel) mark(x, X, Y, w, h, pal.mark);
        else { const [name, paper] = kind(l.panel), q = pal[paper]; grid(x, q, X, Y, w, h); blueprint(x, name, X, Y, w, h, this.angle, q.l, q.d, { ground: q.g }); }
        x.restore();
        const lw = on ? Math.max(3, sh.line) : sh.line;
        x.strokeStyle = on ? pal.on : pal.edge; x.lineWidth = lw;
        x.beginPath(); x.roundRect(X + lw / 2, Y + lw / 2, w - lw, h - lw, Math.max(0, r - lw / 2)); x.stroke();
      }
    }

    setTheme(theme) { this.old = this.pal; this.pal = theme ? fromTheme(theme) : house(); this.shape = this.pal.shape; this.sweep = calm.matches ? -1e9 : performance.now(); this.run(); }
    setShape(shape) { this.shape = shape; this.run(); }

    at(ev) {
      const b = this.cv.getBoundingClientRect(), x = ev.clientX - b.left, y = ev.clientY - b.top;
      return this.leaves().find(({ to: [X, Y, w, h] }) => x >= X && y >= Y && x < X + w && y < Y + h);
    }

    focus(leaf) { if (leaf !== this.focused) { this.focused = leaf; this.run(); } }

    open(leaf = this.focused) {
      const [, , w, h] = leaf.to;
      if (Math.max(w, h) < CELL * 10) return false;
      const kept = { panel: leaf.panel, from: leaf.from, to: leaf.to }, added = { panel: this.fresh++ };
      delete leaf.panel;
      Object.assign(leaf, { dir: w >= h ? "x" : "y", ratio: 0.5, kids: [kept, added] });
      this.focused = added; this.push(1.6); this.settle(); return true;
    }

    close(leaf = this.focused) {
      const up = (n) => (n.kids ? (n.kids.includes(leaf) ? n : up(n.kids[0]) || up(n.kids[1])) : null), p = up(this.tree);
      if (!p) return false;
      const rest = p.kids[p.kids[0] === leaf ? 1 : 0];
      delete p.kids; delete p.dir; delete p.ratio;
      Object.assign(p, rest);
      this.focused = this.leaves(p)[0]; this.push(-1.6); this.settle(); return true;
    }
  }

  /* ── still details ─────────────────────────────────────────────────────── */

  function still(cv) {
    const w = cv.clientWidth, h = cv.clientHeight, dpr = Math.min(2, devicePixelRatio || 1);
    if (!w || !h) return;
    cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr);
    const x = cv.getContext("2d"); x.scale(dpr, dpr);
    if (cv.dataset.row) {
      const t = (window.SKULD_THEMES || []).find((v) => v.id === cv.dataset.row), r = h * 0.36, step = h * 0.98;
      if (!t) return;
      grid(x, sheet(t.bg_alt, t.text, t.text), 0, 0, w, h); c = x;
      const inks = [t.accent, t.text, t.ok, t.warn, t.error, t.text_dim], n = Math.ceil(w / step);
      for (let i = 0; i < n; i++) {
        const X = step * (i + 0.5), ink = inks[i % inks.length]; x.strokeStyle = x.fillStyle = ink;
        if (i % 3 === 0) { x.beginPath(); x.arc(X, h / 2, r, 0, TAU); x.fill(); } else if (i % 3 === 1) wheel(X, h / 2, r, 0.4, 6); else fan(X, h / 2, r, 0);
      }
      return;
    }
    const own = house(), name = cv.dataset.blueprint, themes = window.SKULD_THEMES || [];
    const o = { max: 1.35, ground: getComputedStyle(document.body).backgroundColor };
    if (name === "orbits") o.bodies = ["minimal", "modern", "retro"].map((v) => themes.filter((t) => t.shape === v).map((t) => t.accent));
    if (name === "circuit") { o.n = 15; o.on = [0, 13]; }
    if (cv.dataset.names) o[name === "plan" ? "rooms" : "names"] = cv.dataset.names.split("|");
    const ink = mix(own.faint, own.a.l, 0.5), go = (v, dx) => blueprint(x, name, dx, 0, w, h, 0.35, v, v, dx ? { ...o, bodies: null, ground: "transparent" } : o);
    x.save(); x.globalCompositeOperation = own.blend; go(own.red, -0.8); go(own.cyan, 0.8); x.restore();
    go(ink, 0);
  }

  const stills = () => document.querySelectorAll("canvas[data-blueprint], canvas[data-row]");
  function strips() {
    const ro = new ResizeObserver((list) => list.forEach((e) => still(e.target)));
    stills().forEach((v) => ro.observe(v));
    document.addEventListener("skuld:mode", () => document.querySelectorAll("canvas[data-blueprint]").forEach(still));
  }

  window.Skuld = { Stage, strips };
})();
