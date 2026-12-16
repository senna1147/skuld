"""`skuld wallpaper get`: download wallpapers from Wallhaven that match the theme.

Only SFW images (purity=100), from the top list, at least 1920x1080. With a fixed
palette, the search is filtered by the Wallhaven colour nearest to the theme's accent,
so a red theme gets red wallpapers; the wallpaper theme takes any colour, since its
palette follows the image. Files go to ~/.config/skuld/wallpapers/<theme>/, which joins
that theme's rotation (SUPER+W), with sources.txt listing each image's Wallhaven page.
"""

import colorsys
import json
import urllib.parse
import urllib.request

from skuld_cli.core import USER_WALLPAPERS, Problem, info, warn

API = "https://wallhaven.cc/api/v1/search"
CATEGORIES = {"anime": "010", "general": "100", "people": "001"}
# The only values Wallhaven's colour filter accepts (https://wallhaven.cc/help/api).
COLOURS = ("660000", "990000", "cc0000", "cc3333", "ea4c88", "993399", "663399", "333399",
           "0066cc", "0099cc", "66cccc", "77cc33", "669900", "336600", "666600", "999900",
           "cccc33", "ffff00", "ffcc33", "ff9900", "ff6600", "cc6633", "996633", "663300",
           "000000", "999999", "cccccc", "ffffff", "424153")
NEUTRAL = {"000000", "999999", "cccccc", "ffffff", "424153"}
MAX_BYTES = 15 * 1024 * 1024
TOP_RANGES = ("1d", "3d", "1w", "1M", "3M", "6M", "1y")


def _hls(hexcolor):
    h = hexcolor.lstrip("#")
    return colorsys.rgb_to_hls(*(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)))


def nearest_colour(hexcolor):
    """The Wallhaven colour closest to #RRGGBB by hue first (a red accent gets red, not
    pink), then lightness; neutrals only for a grey accent."""
    h, l, s = _hls(hexcolor)
    grey = s < 0.12
    pool = [c for c in COLOURS if (c in NEUTRAL) == grey]

    def dist(c):
        ch, cl, cs = _hls(c)
        dh = min(abs(h - ch), 1 - abs(h - ch)) * 2      # hue is a circle
        return (dh * 3) ** 2 + (l - cl) ** 2 + ((s - cs) * 0.5) ** 2
    return min(pool, key=dist)


def fetch(url, limit=None):
    req = urllib.request.Request(url, headers={"User-Agent": "skuld (wallpaper get)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = r.read(limit + 1 if limit else -1)
    if limit and len(data) > limit:
        raise Problem("too big")
    return data


def get_wallpapers(theme, category="anime", count=8, colour="auto", top="1y"):
    if category not in CATEGORIES:
        raise Problem(f"category must be one of {', '.join(CATEGORIES)}")
    if top not in TOP_RANGES:
        raise Problem(f"--top must be one of {', '.join(TOP_RANGES)}")
    if not 1 <= count <= 24:
        raise Problem("--count must be from 1 to 24")
    if colour == "auto":
        colour = None if theme.generated else nearest_colour(theme.colors["accent"])
    elif colour == "none":
        colour = None
    else:
        colour = colour.lstrip("#").lower()
        if colour not in COLOURS:
            raise Problem(f"Wallhaven only filters by these colours: {', '.join(COLOURS)}")
    params = {"categories": CATEGORIES[category], "purity": "100", "sorting": "toplist",
              "topRange": top, "atleast": "1920x1080", "ratios": "16x9,16x10"}
    if colour:
        params["colors"] = colour
    info(f"searching Wallhaven: {category}, top of {top}"
         + (f", colour #{colour} (nearest to {theme.name}'s accent)" if colour else ", any colour"))
    try:
        results = json.loads(fetch(API + "?" + urllib.parse.urlencode(params)))["data"]
    except Problem:
        raise
    except Exception as e:
        raise Problem(f"Wallhaven did not answer ({e})")
    if not results:
        raise Problem("nothing found: try --top 1M, another category or --color none")

    folder = USER_WALLPAPERS / theme.name
    folder.mkdir(parents=True, exist_ok=True)
    sources = folder / "sources.txt"
    known = sources.read_text() if sources.is_file() else ""
    saved = []
    for item in results:
        if len(saved) >= count:
            break
        url, page = item.get("path", ""), item.get("short_url", "")
        name = url.rsplit("/", 1)[-1]
        if not url.startswith("https://w.wallhaven.cc/") or not name:
            continue
        target = folder / name
        if target.exists():
            continue
        if item.get("file_size", 0) > MAX_BYTES:
            continue
        try:
            data = fetch(url, MAX_BYTES)
        except Exception as e:
            warn(f"{page}: not downloaded ({e})")
            continue
        target.write_bytes(data)
        if page not in known:
            with sources.open("a") as f:
                f.write(f"{name}  {item.get('resolution', '')}  {page}\n")
        saved.append(target)
        info(f"saved {target.name} ({item.get('resolution', '?')}, {page})")
    if not saved:
        info(f"no new images: the top results are already in {folder}")
    else:
        info(f"{len(saved)} new in {folder}: SUPER+W cycles them, SUPER+SHIFT+W shows them")
    return saved
