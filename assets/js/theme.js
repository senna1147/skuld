/* Light and dark mode: every [data-mode-toggle] button on the page.
 *
 * The script in <head> has already put the mode on <html data-mode>. Until a button is used
 * the page follows the system; after that the choice is kept in localStorage. Each change
 * fires "skuld:mode" on document. "Theme" is kept for the Skuld desktop themes.
 */
(function () {
  "use strict";

  const root = document.documentElement, KEY = "skuld-mode";
  if (!root.dataset.mode) return;                 // no light-dark() here: the page stays light

  const system = matchMedia("(prefers-color-scheme: dark)");
  const saved = () => {
    try { const v = localStorage.getItem(KEY); return v === "light" || v === "dark" ? v : null; } catch (_) { return null; }
  };
  let pick = saved();

  function show() {
    const mode = pick || (system.matches ? "dark" : "light"), changed = mode !== root.dataset.mode;
    root.dataset.mode = document.querySelector('meta[name="color-scheme"]').content = mode;
    document.querySelectorAll('meta[name="theme-color"]').forEach((m, i) => { m.media = (mode === "dark") === (i === 1) ? "all" : "not all"; });
    document.querySelectorAll("[data-mode-toggle]").forEach((b) => b.setAttribute("aria-label", `Switch to ${mode === "dark" ? "light" : "dark"} mode`));
    if (changed) document.dispatchEvent(new CustomEvent("skuld:mode", { detail: { mode } }));
  }

  document.addEventListener("click", (ev) => {
    if (!ev.target.closest("[data-mode-toggle]")) return;
    pick = root.dataset.mode === "dark" ? "light" : "dark";
    try { localStorage.setItem(KEY, pick); } catch (_) { /* kept for this page only */ }
    show();
  });
  system.addEventListener("change", show);
  // chosen in another tab, or on another page before coming back to this one
  addEventListener("storage", (ev) => { if (ev.key === KEY || ev.key === null) { pick = saved(); show(); } });
  addEventListener("pageshow", (ev) => { if (ev.persisted) { pick = saved() || pick; show(); } });

  show();
})();
