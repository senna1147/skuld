#!/usr/bin/env python3
"""Regenerate the theme cards in site/themes.html and site/assets/js/themes-data.js
from themes/*/theme.toml.

Both the gallery and the live website theme engine stay in exact sync with the
distribution's real palettes.

    python3 site/tools/gen_theme_cards.py          # rewrite cards + palette data
    python3 site/tools/gen_theme_cards.py --check  # exit 1 if either is stale
"""

from __future__ import annotations

import html
import json
import re
import sys
import tomllib
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "site" / "themes.html"
DATA_JS = ROOT / "site" / "assets" / "js" / "themes-data.js"
THEMES = ROOT / "themes"

START = "<!-- cards:start -->"
END = "<!-- cards:end -->"


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def fold(text: str) -> str:
    """Lowercase and drop accents, so "Rosé Pine" matches "rose-pine"."""
    text = unicodedata.normalize("NFKD", text)
    return re.sub(r"[^a-z0-9]", "", text.encode("ascii", "ignore").decode().lower())


def tagline(description: str, name: str) -> str:
    """Drop the leading theme name: "Matte Black, pure obsidian" -> "Pure obsidian"."""
    if "," in description:
        head, rest = description.split(",", 1)
        normalized_name = fold(name)
        if normalized_name and normalized_name in fold(head):
            description = rest.strip()
    return description[:1].upper() + description[1:] if description else description


def resolve_shape(name: str, theme: dict) -> str:
    base = theme.get("base")
    if base in ("minimal", "modern", "retro"):
        return base
    if name in ("minimal", "modern", "retro"):
        return name
    return "minimal"


def load_themes() -> list[tuple[str, dict]]:
    items: list[tuple[str, dict]] = []
    for path in sorted(THEMES.glob("*/theme.toml")):
        name = path.parent.name
        with path.open("rb") as handle:
            theme = tomllib.load(handle)
        if theme.get("palette") == "wallpaper" or "colors" not in theme:
            continue
        items.append((name, theme))
    if not items:
        raise SystemExit("no static themes found in themes/")
    return items


def card(name: str, theme: dict) -> str:
    colors = theme["colors"]
    scheme = theme.get("scheme", "dark")
    shape = resolve_shape(name, theme)
    bg = colors["bg"]
    bg_alt = colors["bg_alt"]
    view = colors.get("view") or bg
    text = colors["text"]
    dim = colors.get("text_dim") or text
    accent = colors["accent"]
    on_accent = colors.get("on_accent") or bg
    line = colors.get("border") or accent

    style = (
        f"--p-bg:{esc(bg)};--p-bg2:{esc(bg_alt)};--p-view:{esc(view)};"
        f"--p-text:{esc(text)};--p-dim:{esc(dim)};--p-accent:{esc(accent)};"
        f"--p-on-accent:{esc(on_accent)};--p-line:{esc(line)}"
    )

    return f'''        <article class="tcard" id="theme-{esc(name)}" data-theme-card="{esc(name)}" data-scheme="{esc(scheme)}" data-shape="{esc(shape)}" style="{style}">
          <div class="tcard-shot" style="background-image:url('assets/img/themes/{esc(name)}.webp')">
            <div class="tbar" aria-hidden="true"><span class="tmenu">skuld</span><span class="tws on">1</span><span class="tws">2</span><span class="tws">3</span><span class="tclock">18:02</span></div>
            <div class="twin" aria-hidden="true">
              <div class="ttitle"><span>ghostty</span><span>{esc(shape)}</span></div>
              <div class="tbody"><span><b>~</b> ❯ skuld theme set {esc(name)}</span><span class="dim">applied · {esc(scheme)} · {esc(shape)}</span><span><b>~</b> ❯ <i class="caret"></i></span></div>
            </div>
          </div>
          <canvas data-row="{esc(name)}" aria-hidden="true"></canvas>
          <div class="tcard-meta">
            <h3>{esc(name)}</h3>
            <div class="tcard-foot">
              <span>{esc(shape)}, {esc(scheme)}</span>
              <button class="copy" type="button" data-copy-text="skuld theme set {esc(name)}" aria-label="Copy the command for {esc(name)}">Copy command</button>
            </div>
          </div>
        </article>'''


def build_cards(items: list[tuple[str, dict]]) -> str:
    return "\n".join(card(name, theme) for name, theme in items)


def build_js(items: list[tuple[str, dict]]) -> str:
    payload = []
    for name, theme in items:
        c = theme["colors"]
        scheme = theme.get("scheme", "dark")
        shape = resolve_shape(name, theme)
        payload.append(
            {
                "id": name,
                "description": tagline(theme.get("description", ""), name),
                "scheme": scheme,
                "shape": shape,
                "bg": c["bg"],
                "bg_alt": c["bg_alt"],
                "view": c.get("view") or c["bg"],
                "border": c.get("border") or c["bg_alt"],
                "text": c["text"],
                "text_dim": c.get("text_dim") or c["text"],
                "text_faint": c.get("text_faint") or c.get("text_dim") or c["text"],
                "text_bright": c.get("text_bright") or c["text"],
                "accent": c["accent"],
                "on_accent": c.get("on_accent") or c["bg"],
                "ok": c.get("ok") or c["accent"],
                "warn": c.get("warn") or c["accent"],
                "error": c.get("error") or c["accent"],
                "thumb": f"assets/img/themes/{name}.webp",
            }
        )
    encoded = json.dumps(payload, indent=2, ensure_ascii=False)
    return (
        "// Generated from themes/<name>/theme.toml by site/tools/gen_theme_cards.py.\n"
        f"window.SKULD_THEMES = {encoded};\n"
    )


def main() -> int:
    check = "--check" in sys.argv[1:]
    items = load_themes()
    js_content = build_js(items)

    page = PAGE.read_text(encoding="utf-8")
    if START not in page or END not in page:
        raise SystemExit(f"markers not found in {PAGE}")

    head, rest = page.split(START, 1)
    _, tail = rest.split(END, 1)
    updated_page = f"{head}{START}\n{build_cards(items)}\n{END}{tail}"

    current_js = DATA_JS.read_text(encoding="utf-8") if DATA_JS.exists() else ""

    if check:
        stale = []
        if updated_page != page:
            stale.append(str(PAGE.relative_to(ROOT)))
        if js_content != current_js:
            stale.append(str(DATA_JS.relative_to(ROOT)))
        if stale:
            print("stale generated files: " + ", ".join(stale) + " — run site/tools/gen_theme_cards.py")
            return 1
        print(f"theme cards and palette data are up to date ({len(items)} themes)")
        return 0

    changed = False
    if updated_page != page:
        PAGE.write_text(updated_page, encoding="utf-8")
        changed = True
    if js_content != current_js:
        DATA_JS.parent.mkdir(parents=True, exist_ok=True)
        DATA_JS.write_text(js_content, encoding="utf-8")
        changed = True

    if changed:
        print(f"updated {PAGE.relative_to(ROOT)} and {DATA_JS.relative_to(ROOT)} ({len(items)} themes)")
    else:
        print("theme cards and palette data are already up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
