"""A palette taken from an image, for themes with `palette = "wallpaper"`.

ImageMagick (in the base) reduces the image to a few colours; the scheme, background
and accent come from those, and every text colour is pushed until it reads against
the background (WCAG contrast: text 7:1, dim text 4.5:1, accent and status colours 3:1).
"""

import colorsys
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path


def _hex(rgb):
    return "#" + "".join(f"{round(max(0, min(1, c)) * 255):02x}" for c in rgb)


def _rgb(hexcolor):
    return tuple(int(hexcolor[i:i + 2], 16) / 255 for i in (1, 3, 5))


def luminance(rgb):
    def lin(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (lin(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a, b):
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def hls(h, l, s):
    return colorsys.hls_to_rgb(h % 1, max(0, min(1, l)), max(0, min(1, s)))


def readable(h, l, s, bg, ratio, dark):
    """The colour (h, l, s), made lighter on a dark background (darker on a light one)
    until it reaches RATIO against BG."""
    step = 0.02 if dark else -0.02
    for _ in range(60):
        c = hls(h, l, s)
        if contrast(c, bg) >= ratio or not 0 <= l <= 1:
            return c
        l += step
    return hls(h, 1 if dark else 0, s)


def mix(a, b, t):
    return tuple(x * (1 - t) + y * t for x, y in zip(a, b))


def histogram(path, colours=12):
    """[(share, rgb)] of the image's main colours, most common first; [] without ImageMagick."""
    tool = shutil.which("magick") or shutil.which("convert")
    if not tool:
        return []
    cmd = [tool, "-define", "jpeg:size=320x320", f"{path}[0]", "-scale", "160x160",
           "-colors", str(colours), "-depth", "8", "-format", "%c", "histogram:info:-"]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    found = []
    for line in out.splitlines():
        m = re.search(r"^\s*(\d+):.*?#([0-9A-Fa-f]{6})", line)
        if m:
            found.append((int(m.group(1)), _rgb("#" + m.group(2))))
    total = sum(n for n, _ in found) or 1
    return sorted(((n / total, rgb) for n, rgb in found), key=lambda x: -x[0])


def _palette_cache_file(path):
    try:
        resolved = Path(path).resolve()
        st = resolved.stat()
    except OSError:
        return None
    cache_home = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    key = hashlib.sha256(f"v1:{resolved}:{st.st_mtime_ns}:{st.st_size}".encode()).hexdigest()[:16]
    return cache_home / "skuld" / "palettes" / f"{key}.json"


def from_image(path):
    """(scheme, colors, terminal) for the image, or None when it cannot be read."""
    cached = _palette_cache_file(path)
    if cached and cached.is_file():
        try:
            data = json.loads(cached.read_text())
            if (isinstance(data, list) and len(data) == 3
                    and data[0] in ("dark", "light")
                    and isinstance(data[1], dict) and isinstance(data[2], dict)):
                return data[0], data[1], data[2]
        except (OSError, ValueError):
            pass
    hist = histogram(path)
    if not hist:
        return None
    avg = sum(share * luminance(rgb) for share, rgb in hist)
    dark = avg < 0.45
    scheme = "dark" if dark else "light"

    # background: the most common colour's hue, quiet and very dark (or very light)
    h0, _l0, s0 = colorsys.rgb_to_hls(*hist[0][1])
    bg = hls(h0, 0.11, min(s0, 0.30)) if dark else hls(h0, 0.94, min(s0, 0.22))

    # accent: the most colourful of the common colours
    def score(item):
        share, rgb = item
        _h, l, s = colorsys.rgb_to_hls(*rgb)
        return s * (share ** 0.5) * (1 - abs(l - 0.5))
    lively = [x for x in hist if colorsys.rgb_to_hls(*x[1])[2] > 0.25]
    if lively:
        ha, _la, sa = colorsys.rgb_to_hls(*max(lively, key=score)[1])
        sa = max(sa, 0.55)
    else:
        ha, sa = h0, 0.45
    accent = readable(ha, 0.62 if dark else 0.42, sa, bg, 3.0, dark)

    def shade(dl):
        _h, l, s = colorsys.rgb_to_hls(*bg)
        return hls(h0, l + (dl if dark else -dl), s)

    text = readable(h0, 0.86 if dark else 0.20, 0.12, bg, 7.0, dark)
    bright = readable(h0, 0.95 if dark else 0.08, 0.10, bg, 10.0, dark)
    dim = readable(h0, 0.68 if dark else 0.36, 0.10, bg, 4.5, dark)
    faint = mix(dim, bg, 0.35)
    status = {name: readable(hue, 0.65 if dark else 0.40, 0.60, bg, 3.0, dark)
              for name, hue in (("warn", 38 / 360), ("error", 355 / 360), ("ok", 120 / 360))}
    on_accent = max((bg, bright, hls(0, 0.05, 0), hls(0, 0.97, 0)), key=lambda c: contrast(c, accent))
    border = shade(0.14)
    colors = {
        "bg": bg, "bg_alt": shade(0.05), "view": shade(-0.03), "border": border,
        "text": text, "text_dim": dim, "text_faint": faint, "text_bright": bright,
        "accent": accent, "on_accent": on_accent, **status, "track": shade(0.09),
        "shadow": hls(h0, 0.04, 0.2) if dark else border, "frame": accent,
        "frame_inactive": border, "desk": bright, "desktop": bg,
    }

    ansi = []
    for bright_row in (False, True):
        ansi.append(shade(0.08) if not bright_row else border)
        for hue in (0, 120, 50, 215, 300, 185):
            l = (0.62 if dark else 0.42) + (0.08 if bright_row else 0) * (1 if dark else -1)
            c = readable(hue / 360, l, 0.55, bg, 3.0, dark)
            ansi.append(mix(c, accent, 0.15))
        ansi.append(dim if not bright_row else bright)
    terminal = {
        "background": _hex(bg), "foreground": _hex(text), "cursor": _hex(accent),
        "selection_background": _hex(border), "selection_foreground": _hex(bright),
        "palette": [_hex(c) for c in ansi],
    }
    result = (scheme, {k: _hex(v) for k, v in colors.items()}, terminal)
    if cached:
        try:
            cached.parent.mkdir(parents=True, exist_ok=True)
            tmp = cached.with_name(f".{cached.name}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps(list(result)))
            tmp.replace(cached)
        except OSError:
            pass
    return result
