/* Page behaviour: the phone menu, stage controls, copy buttons, the screenshot quilt, theme filters. */
(function () {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const themes = window.SKULD_THEMES || [];
  const press = (group, hit) => group.forEach((b) => b.setAttribute("aria-pressed", String(b === hit)));

  /* ── the menu on phones ────────────────────────────────────────────────── */

  // skuld.css shows the button under 640px and opens the panel when aria-expanded is true
  function menu() {
    const head = $(".site-head"), btn = $(".menu-btn", head), panel = $(".menu", head);
    const isOpen = () => btn.getAttribute("aria-expanded") === "true";
    const set = (open) => btn.setAttribute("aria-expanded", String(open));

    btn.addEventListener("click", () => set(!isOpen()));
    panel.addEventListener("click", (ev) => { if (ev.target.closest("a")) set(false); });
    document.addEventListener("pointerdown", (ev) => { if (!panel.contains(ev.target) && !btn.contains(ev.target)) set(false); });
    document.addEventListener("keydown", (ev) => { if (ev.key === "Escape" && isOpen()) { set(false); btn.focus(); } });
    // Tab went on into the page: the panel would cover the focused link
    head.addEventListener("focusout", (ev) => { if (ev.relatedTarget && !head.contains(ev.relatedTarget)) set(false); });
    matchMedia("(min-width: 640px)").addEventListener("change", () => set(false));
  }

  /* ── the stage: themes, shapes, windows ────────────────────────────────── */

  function stage() {
    const root = $("[data-stage]");
    if (!root || !window.Skuld) return;
    const picker = $("[data-stage-themes]", root), cmd = $("[data-stage-cmd]", root);
    const shapes = $$("[data-stage-shape]", root);

    picker.append(...themes.map((t) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "chip"; b.dataset.theme = t.id; b.title = t.id;
      b.setAttribute("aria-pressed", "false"); b.setAttribute("aria-label", t.id);
      const i = document.createElement("i");
      i.style.background = `linear-gradient(135deg, ${t.bg} 50%, ${t.accent} 50%)`;
      b.append(i); return b;
    }));
    const chips = $$(".chip", picker);
    const wm = new window.Skuld.Stage(root);        // after the chips: it measures the bar

    let theme = null;
    const say = () => {
      const own = theme && wm.shape === theme.shape;
      cmd.textContent = !theme ? `skuld theme shape ${wm.shape}`
        : `skuld theme set ${theme.id}` + (own ? "" : ` --shape ${wm.shape}`);
      press(shapes, shapes.find((b) => b.dataset.stageShape === wm.shape));
    };

    picker.addEventListener("click", (ev) => {
      const b = ev.target.closest(".chip");
      if (!b) return;
      theme = themes.find((t) => t.id === b.dataset.theme);
      root.style.setProperty("--pick", theme.accent); wm.setTheme(theme); press(chips, b); say();
    });
    shapes.forEach((b) => b.addEventListener("click", () => { wm.setShape(b.dataset.stageShape); say(); }));
    $("[data-stage-open]", root).addEventListener("click", () => wm.open());
    $("[data-stage-close]", root).addEventListener("click", () => wm.close());
    let last = null;
    root.addEventListener("pointermove", (ev) => {
      if (ev.pointerType !== "mouse") return;
      if (last) wm.push((ev.clientX - last[0] + (ev.clientY - last[1]) * 0.5) * 0.004);
      last = [ev.clientX, ev.clientY];
      const leaf = wm.at(ev); if (leaf) wm.focus(leaf);
    });
    root.addEventListener("pointerleave", () => { last = null; });
    wm.room.addEventListener("click", (ev) => { const leaf = wm.at(ev); if (leaf) { wm.focus(leaf); wm.open(leaf); } });
    say();
  }

  /* ── copy ──────────────────────────────────────────────────────────────── */

  async function copy(text) {
    try { await navigator.clipboard.writeText(text); return true; } catch (_) { /* file:// or denied */ }
    const t = document.createElement("textarea");
    t.value = text; t.style.cssText = "position:fixed;opacity:0";
    document.body.append(t); t.select();
    let ok = false; try { ok = document.execCommand("copy"); } catch (_) { /* leave it */ }
    t.remove(); return ok;
  }

  function copies() {
    $$(".prose pre").forEach((pre) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "copy"; b.textContent = "Copy"; b.dataset.copyText = pre.innerText.trim();
      const box = document.createElement("div"); box.className = "pre";
      pre.replaceWith(box); box.append(pre, b);
    });
    document.addEventListener("click", async (ev) => {
      const b = ev.target.closest("[data-copy-text],[data-copy-from]");
      if (!b) return;
      const text = b.dataset.copyText || $(b.dataset.copyFrom).textContent;
      const label = b.dataset.label || (b.dataset.label = b.textContent);
      b.textContent = (await copy(text)) ? "Copied" : "Select it by hand";
      clearTimeout(b._t); b._t = setTimeout(() => { b.textContent = label; }, 1600);
    });
  }

  /* ── code and tables that scroll sideways: reachable with Tab ──────────── */

  function scrollers() {
    const ro = new ResizeObserver((list) => list.forEach(({ target: el }) => {
      const label = el.matches("pre") ? "Code, scrolls sideways" : "Table, scrolls sideways";
      const on = el.scrollWidth > el.clientWidth;
      Object.entries({ tabindex: "0", role: "group", "aria-label": label })
        .forEach(([k, v]) => (on ? el.setAttribute(k, v) : el.removeAttribute(k)));
    }));
    $$("pre, .table-wrap").forEach((el) => ro.observe(el));
  }

  /* ── screenshots: the one you pick takes the large tile ────────────────── */

  function quilt() {
    const root = $("[data-quilt]");
    if (!root) return;
    const tiles = $$("button", root), name = $("[data-shot-name]"), cmd = $("[data-shot-cmd]");
    root.addEventListener("click", (ev) => {
      const b = ev.target.closest("button");
      if (!b) return;
      const main = tiles.find((t) => t.classList.contains("main"));
      if (b === main) { open(b.dataset.full, "_blank", "noopener"); return; }
      const slot = b.style.order;
      b.style.order = main.style.order; main.style.order = slot;
      main.classList.remove("main"); b.classList.add("main");
      const a = $("img", main), z = $("img", b), sizes = a.sizes;
      a.sizes = z.sizes; z.sizes = sizes;
      press(tiles, b);
      name.textContent = b.dataset.name; cmd.textContent = b.dataset.cmd;
    });
  }

  /* ── theme gallery ─────────────────────────────────────────────────────── */

  function gallery() {
    const buttons = $$("[data-filter]"), cards = $$("[data-theme-card]"), count = $("[data-count]");
    buttons.forEach((b) => b.addEventListener("click", () => {
      const f = b.dataset.filter; let n = 0;
      cards.forEach((c) => {
        const show = f === "all" || c.dataset.scheme === f || c.dataset.shape === f;
        c.hidden = !show; n += show;
      });
      press(buttons, b);
      count.textContent = n === 1 ? "1 theme" : n + " themes";
    }));
  }

  menu(); copies(); scrollers(); quilt(); gallery();
  if (window.Skuld) window.Skuld.strips();
  stage();
})();
