import fcntl
import random
from skuld_cli.core import *

COLOR_KEYS = ("bg", "bg_alt", "view", "border", "text", "text_dim", "text_faint", "text_bright",
              "accent", "on_accent", "warn", "error", "ok", "track")

# The shape of the desktop, as opposed to its palette: the files and theme.toml tables a
# shape owns. A shape is a theme that carries its own hypr.lua (modern, minimal, retro);
# ~/.config/skuld/shape puts one under any palette.
SHAPE_TABLES = ("ghostty", "fuzzel", "hyprlock", "motion")
SHAPE_FILE = USER / "shape"


def is_shape_file(name):
    return name in ("hypr.lua", "swaync.css", "gtk.css") or (name.startswith("waybar") and name.endswith(".css"))


class Theme:
    """A theme may declare `base = "other"`: it inherits the base theme's theme.toml and files
    (hypr.lua, waybar.css...) and only redefines what changes, usually the palette."""

    def __init__(self, name, _seen=(), shape=None, palette=True):
        self.name = name
        self.dir = next((d / name for d in THEME_DIRS if (d / name / "theme.toml").is_file()), None)
        if self.dir is None:
            raise Problem(f"theme '{name}' not found in {' or '.join(str(d) for d in THEME_DIRS)}")
        manifest = self.dir / "theme.toml"
        try:
            own = tomllib.loads(manifest.read_text())
        except tomllib.TOMLDecodeError as e:
            raise Problem(f"{manifest}: invalid TOML ({e})")
        self.base = None
        if own.get("base"):
            if own["base"] in _seen + (name,):
                raise Problem(f"{manifest}: circular inheritance in 'base'")
            self.base = Theme(own["base"], _seen + (name,))
        inherited = {k: v for k, v in (self.base.meta if self.base else {}).items()
                     if k not in ("description", "wallpapers", "base")}
        self.meta = deep_merge(inherited, own)
        self.description = self.meta.get("description", "")
        self.scheme = self.meta.get("scheme", "dark")
        self.colors = dict(self.meta.get("colors", {}))
        # palette = "wallpaper": colours, scheme and terminal come from the theme's current
        # wallpaper; the [colors] and [terminal] in theme.toml are the fallback.
        self.generated = own.get("palette") == "wallpaper"
        self.source = None
        if self.generated and palette:
            from skuld_cli.palette import from_image
            self.source = self.palette_image()
            made = from_image(self.source) if self.source else None
            if made:
                self.scheme, self.colors, generated_terminal = made
                self.meta["terminal"] = {**self.meta.get("terminal", {}), **generated_terminal}
        # optional colours, derived when the theme does not define them
        c = self.colors
        if all(k in c for k in COLOR_KEYS):
            c.setdefault("shadow", c["border"])                  # hard shadow of boxes and windows
            c.setdefault("frame", c["bg"])                       # frame of the active window
            c.setdefault("frame_inactive", c["text_faint"])
            c.setdefault("desk", c["view"] if self.scheme == "light" else c["text_bright"])  # text over the wallpaper
            c.setdefault("desktop", c["bg_alt"])                 # background colour behind the wallpaper
        missing = [k for k in COLOR_KEYS if k not in self.colors]
        if missing:
            raise Problem(f"{manifest}: missing colours in [colors]: {', '.join(missing)}")
        for key, value in self.colors.items():
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(value)):
                raise Problem(f"{manifest}: colour '{key}' must be #RRGGBB")
        self.terminal = dict(self.meta.get("terminal", {}))
        # Another shape under this palette: its files, its tables and its terminal opacity.
        self.shape = None
        if shape and shape != self.family():
            self.shape = Theme(shape)
            if not self.shape.is_shape():
                raise Problem(f"'{shape}' is not a shape: {', '.join(shapes())}")
            for table in SHAPE_TABLES:
                if table in self.shape.meta:
                    self.meta[table] = self.shape.meta[table]
                else:
                    self.meta.pop(table, None)
            if "opacity" in self.shape.terminal:
                self.terminal["opacity"] = self.shape.terminal["opacity"]

    def palette_image(self):
        """The wallpaper the palette is taken from: the one chosen for this theme, else its first."""
        chosen = wallpaper_state().get(self.name)
        if chosen and Path(chosen).is_file():
            return Path(chosen)
        walls = self.wallpapers()
        return walls[0] if walls else None

    def is_shape(self):
        """A theme that carries its own hypr.lua defines a shape."""
        return (self.dir / "hypr.lua").is_file()

    def family(self):
        """The shape this theme has on its own: the first theme up its base chain with a hypr.lua."""
        t = self
        while t and not t.is_shape():
            t = t.base
        return t.name if t else None

    def shape_name(self):
        return self.shape.name if self.shape else self.family()

    def file(self, name):
        if self.shape and is_shape_file(name):
            return self.shape.file(name)
        f = self.dir / name
        if f.is_file():
            return f
        return self.base.file(name) if self.base else None

    def wallpapers(self):
        found, seen = [], set()
        # user additions for this theme come first (~/.config/skuld/wallpapers/<theme>/)
        user_dir = USER_WALLPAPERS / self.name
        if user_dir.is_dir():
            for p in sorted(user_dir.iterdir()):
                if p.is_file() and p.suffix.lower() in IMAGES:
                    key = p.resolve()
                    if key not in seen:
                        seen.add(key)
                        found.append(p)
        src = Path(os.path.expanduser(self.meta.get("wallpapers", "wallpapers")))
        src = src if src.is_absolute() else self.dir / src
        own = [src] if src.is_file() else images_in(src)
        if self.generated:
            # a palette from the wallpaper fits any image: everything in ~/.config/skuld/wallpapers
            # (`skuld wallpaper get` downloads for every theme), the Pictures wallpapers folder
            # and every folder added with `skuld wallpaper folder` join the rotation
            for folder in (USER_WALLPAPERS, PICTURES_WALLPAPERS, *wallpaper_folders()):
                own += images_in(folder)
        for p in own:
            key = p.resolve()
            if key not in seen:
                seen.add(key)
                found.append(p)
        return found or (self.base.wallpapers() if self.base else [])


def themes():
    names = set()
    for base in THEME_DIRS:
        if base.is_dir():
            names.update(p.name for p in base.iterdir() if (p / "theme.toml").is_file())
    return sorted(names)


def shapes():
    return [n for n in themes() if Theme(n).is_shape()]


def current_shape():
    """The shape chosen in ~/.config/skuld/shape, or None to use each theme's own."""
    try:
        name = SHAPE_FILE.read_text().strip()
    except OSError:
        return None
    return name if name in shapes() else None


def current_theme(palette=True):
    names = themes()
    if not names:
        return None
    try:
        name = THEME_FILE.read_text().strip()
    except OSError:
        name = ""
    if name and name not in names:
        # say so instead of silently showing another theme: usually two Skuld copies, the
        # chosen theme only in the newer one (`skuld doctor` names both)
        warn(f"theme '{name}' is not in {ROOT}/themes: showing '{names[0]}' (see `skuld doctor`)")
    return Theme(name if name in names else names[0], shape=current_shape(), palette=palette)


def rgb(color):
    return ",".join(str(int(color[i:i + 2], 16)) for i in (1, 3, 5))


def mix_hex(a, b, ratio):
    """Blend two #RRGGBB colours (ratio 0.0 = a, 1.0 = b)."""
    pa = tuple(int(a[i:i + 2], 16) for i in (1, 3, 5))
    pb = tuple(int(b[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(ca + (cb - ca) * ratio):02x}" for ca, cb in zip(pa, pb))


def hypr_rgba(color, alpha="ff"):
    return f"rgba({color[1:]}{alpha})"


def hyprlock_conf(t):
    """Generate hyprlock configuration styled with the active theme's palette."""
    c = t.colors
    hl = t.meta.get("hyprlock") or {}
    dark = t.scheme != "light"
    rounding = hl.get("rounding", 10)
    blur_passes = hl.get("blur_passes", 3)
    blur_size = hl.get("blur_size", 6)
    brightness = hl.get("brightness", 0.70 if dark else 0.85)
    outline = hl.get("outline_thickness", 2)
    font_mono = hl.get("font_family", "IBM Plex Mono")
    font_time = hl.get("time_font_family", "Inter Light")
    date_color = hypr_rgba(c["desk"] if not dark else c["text_dim"], "ee")
    time_color = hypr_rgba(c["desk"], "ff")
    outer = hypr_rgba(c["accent"], "dd")
    inner = hypr_rgba(c["bg"], "e6")
    font_col = hypr_rgba(c["text"], "ff")
    check_col = hypr_rgba(c["ok"], "ff")
    fail_col = hypr_rgba(c["error"], "ff")
    placeholder_hex = c["text_faint"][1:]
    return (
        f"# GENERATED by skuld: theme '{t.name}'. Do not edit: run `skuld apply`.\n"
        "general {\n"
        "    hide_cursor = true\n"
        "    grace = 2\n"
        "}\n"
        "background {\n"
        "    monitor =\n"
        f"    path = {WALLPAPER}\n"
        f"    color = {hypr_rgba(c['desktop'])}\n"
        f"    blur_passes = {blur_passes}\n"
        f"    blur_size = {blur_size}\n"
        f"    brightness = {brightness}\n"
        "}\n"
        "label {\n"
        "    monitor =\n"
        '    text = cmd[update:60000] date +"%A %d %B" | tr a-z A-Z | sed \'s/./& /g\'\n'
        f"    color = {date_color}\n"
        "    font_size = 13\n"
        f"    font_family = {font_mono}\n"
        "    position = 0, 230\n"
        "    halign = center\n"
        "    valign = center\n"
        "}\n"
        "label {\n"
        "    monitor =\n"
        "    text = $TIME\n"
        f"    color = {time_color}\n"
        "    font_size = 120\n"
        f"    font_family = {font_time}\n"
        "    position = 0, 110\n"
        "    halign = center\n"
        "    valign = center\n"
        "}\n"
        "input-field {\n"
        "    monitor =\n"
        "    size = 280, 46\n"
        f"    outline_thickness = {outline}\n"
        f"    rounding = {rounding}\n"
        f"    outer_color = {outer}\n"
        f"    inner_color = {inner}\n"
        f"    font_color = {font_col}\n"
        f"    check_color = {check_col}\n"
        f"    fail_color = {fail_col}\n"
        f'    placeholder_text = <span foreground="##{placeholder_hex}">password</span>\n'
        "    fade_on_empty = false\n"
        "    dots_size = 0.22\n"
        "    position = 0, -60\n"
        "    halign = center\n"
        "    valign = center\n"
        "}\n"
    )


def starship_conf(t):
    """Merge the base starship.toml with the active theme's [palettes.skuld]."""
    c = t.colors
    src = CONFIG / "starship.toml"
    if not src.is_file():
        src = ROOT / "default" / "starship" / "starship.toml"
    base = src.read_text() if src.is_file() else 'palette = "skuld"\n'
    # strip any fallback or previously generated [palettes.skuld] section
    base = re.sub(r"(?ms)^(?:#[^\n]*palette[^\n]*\n)?\[palettes\.skuld\].*?(?=^\[|\Z)", "", base)
    marker = "# GENERATED by skuld: palette"
    palette_lines = [
        f"\n{marker} of theme '{t.name}'.",
        "[palettes.skuld]",
        *(f'{k} = "{v}"' for k, v in c.items()),
        "",
    ]
    return base.rstrip() + "\n" + "\n".join(palette_lines)


def btop_theme(t):
    """Generate a btop++ theme from the active Skuld palette."""
    c = t.colors
    term = t.terminal
    pal = term.get("palette") or []
    bg = term.get("background", c["bg"])
    fg = term.get("foreground", c["text"])
    cyan = pal[6] if len(pal) > 6 else c["accent"]
    blue = pal[4] if len(pal) > 4 else c["accent"]
    magenta = pal[5] if len(pal) > 5 else c["accent"]
    entries = {
        "main_bg": bg,
        "main_fg": fg,
        "title": c["text_bright"],
        "hi_fg": c["accent"],
        "selected_bg": c["accent"],
        "selected_fg": c["on_accent"],
        "inactive_fg": c["text_faint"],
        "graph_text": c["text_dim"],
        "meter_bg": c["track"],
        "proc_misc": cyan,
        "cpu_box": c["border"],
        "mem_box": c["border"],
        "net_box": c["border"],
        "proc_box": c["border"],
        "div_line": c["border"],
        "temp_start": c["ok"],
        "temp_mid": c["warn"],
        "temp_end": c["error"],
        "cpu_start": c["ok"],
        "cpu_mid": c["warn"],
        "cpu_end": c["error"],
        "free_start": c["ok"],
        "free_mid": cyan,
        "free_end": blue,
        "cached_start": blue,
        "cached_mid": cyan,
        "cached_end": magenta,
        "available_start": c["ok"],
        "available_mid": c["warn"],
        "available_end": c["error"],
        "used_start": c["warn"],
        "used_mid": c["accent"],
        "used_end": c["error"],
        "download_start": blue,
        "download_mid": cyan,
        "download_end": c["ok"],
        "upload_start": magenta,
        "upload_mid": c["accent"],
        "upload_end": c["warn"],
        "process_start": c["ok"],
        "process_mid": c["warn"],
        "process_end": c["error"],
    }
    return (
        f"# GENERATED by skuld: theme '{t.name}'. Do not edit: run `skuld apply`.\n"
        + "".join(f'theme[{k}]="{v}"\n' for k, v in entries.items())
    )


def luciole_colors(t):
    """Generate Luciole's colors.toml palette from the active Skuld theme."""
    c = t.colors
    entries = {
        "primary": c["accent"],
        "on_primary": c["on_accent"],
        "primary_container": mix_hex(c["bg_alt"], c["accent"], 0.22),
        "on_primary_container": c["text_bright"],
        "secondary": c["text_dim"],
        "on_secondary": c["bg"],
        "secondary_container": c["track"],
        "on_secondary_container": c["text"],
        "tertiary": c["ok"],
        "on_tertiary": c["on_accent"],
        "tertiary_container": mix_hex(c["bg_alt"], c["ok"], 0.22),
        "on_tertiary_container": c["text_bright"],
        "error": c["error"],
        "on_error": c["on_accent"],
        "error_container": mix_hex(c["bg_alt"], c["error"], 0.22),
        "on_error_container": c["text_bright"],
        "surface": c["view"],
        "surface_container_low": c["bg"],
        "surface_container": c["bg_alt"],
        "surface_container_high": mix_hex(c["bg_alt"], c["track"], 0.5),
        "surface_container_highest": c["track"],
        "on_surface": c["text"],
        "on_surface_variant": c["text_dim"],
        "outline_variant": c["border"],
        "hover": c["accent"],
        "on_hover": c["on_accent"],
        "shadow": c["shadow"],
        "scrim": c["shadow"],
    }
    return (
        f"# GENERATED by skuld: theme '{t.name}'. Do not edit: run `skuld apply`.\n"
        "[colors]\n"
        + "".join(f'{k} = "{v}"\n' for k, v in entries.items())
    )


# How a shape moves: [motion] in its theme.toml. Values not given keep these defaults,
# which are the animations default/hypr/skuld.lua sets on its own.
MOTION_DEFAULTS = {"speed": 1.0, "spring": True, "windows": "popin 92%",
                   "workspaces": "slidefade 12%", "ui_ms": 150}
# Bar and notification parts that declare a CSS transition; [motion] ui_ms sets its length.
MOTION_SELECTORS = ("#custom-skuld-menu, #workspaces button, #tray, #custom-tray-toggle, "
                    "#idle_inhibitor, #custom-skuld-update, #custom-notif, #bluetooth, #network, #pulseaudio")


def motion(t):
    m = dict(MOTION_DEFAULTS)
    m.update(t.meta.get("motion") or {})
    where = f"theme '{t.name}' [motion]"
    if not isinstance(m["speed"], (int, float)) or not 0.1 <= m["speed"] <= 5:
        raise Problem(f"{where}: speed must be a number from 0.1 to 5")
    if not isinstance(m["spring"], bool):
        raise Problem(f"{where}: spring must be true or false")
    if not isinstance(m["ui_ms"], int) or not 0 <= m["ui_ms"] <= 2000:
        raise Problem(f"{where}: ui_ms must be a whole number of milliseconds, 0 to 2000")
    for key in ("windows", "workspaces"):
        if not isinstance(m[key], str) or not re.fullmatch(r"[a-z]+( -?[0-9]+%?)?", m[key]):
            raise Problem(f"{where}: {key} must be a Hyprland style such as \"popin 92%\"")
    return m


def motion_lua(t):
    """Hyprland animations from the shape's [motion]; theme.lua runs after the defaults."""
    m = motion(t)
    def speed(base):
        return round(max(0.1, base * m["speed"]), 2)
    win = 'spring = "easy"' if m["spring"] else 'bezier = "smooth"'
    rows = [
        ("windowsIn", 4, win, m["windows"]), ("windowsOut", 2, 'bezier = "quick"', m["windows"]),
        ("windows", 4, win, None), ("border", 6, 'bezier = "smooth"', None),
        ("fade", 3, 'bezier = "quick"', None), ("layers", 3, 'bezier = "quick"', "fade"),
        ("workspaces", 3, 'bezier = "smooth"', m["workspaces"]),
    ]
    out = [f"-- motion of shape '{t.shape_name()}'"]
    for leaf, base, curve, style in rows:
        extra = f", style = {json.dumps(style)}" if style else ""
        out.append(f'hl.animation({{ leaf = "{leaf}", enabled = true, speed = {speed(base)}, {curve}{extra} }})')
    return "\n".join(out) + "\n"


def motion_css(t):
    m = motion(t)
    return (f"/* GENERATED by skuld: motion of shape '{t.shape_name()}'. */\n"
            f"{MOTION_SELECTORS} {{ transition-duration: {m['ui_ms']}ms; }}\n"
            f".notification {{ transition-duration: {m['ui_ms']}ms; }}\n")


def fastfetch_logo_svg(t):
    """Theme-reactive 512x512 HD Skuld Monolith S SVG (G2 squircle fold + bold accent blade)."""
    c = t.colors
    accent = c["accent"]
    light = t.scheme == "light"
    if light:
        hi = mix_hex(c.get("text_bright", c["text"]), "#ffffff", 0.14)
        mid = c.get("text_bright", c["text"])
        lo = c["text"]
        rim_op = "0.18"
        glow_op1, glow_op2 = "0.30", "0.08"
    else:
        hi = mix_hex(c.get("text_bright", c["text"]), "#ffffff", 0.20)
        mid = c.get("text_bright", c["text"])
        lo = c.get("text_dim", c["text"])
        rim_op = "0.42"
        glow_op1, glow_op2 = "0.52", "0.16"

    bounce = mix_hex(lo, accent, 0.28)
    acc_hot = mix_hex(accent, "#ffffff", 0.42)
    acc_deep = mix_hex(accent, "#000000", 0.22)
    limb = (
        "M 388 80 L 202 80 C 146 80 122 104 122 160 L 122 210 "
        "C 122 264 146 286 202 286 L 206 286 L 242 226 L 202 226 "
        "C 186 226 180 220 180 204 L 180 160 C 180 144 186 138 202 138 "
        "L 352 138 Z"
    )
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="80 56 352 400" width="512" height="512">\n'
        '  <defs>\n'
        '    <linearGradient id="skU" x1="15%" y1="6%" x2="88%" y2="92%">\n'
        f'      <stop offset="0%" stop-color="{hi}"/>\n'
        f'      <stop offset="62%" stop-color="{mid}"/>\n'
        f'      <stop offset="100%" stop-color="{bounce}"/>\n'
        '    </linearGradient>\n'
        '    <linearGradient id="skL" x1="85%" y1="94%" x2="12%" y2="8%">\n'
        f'      <stop offset="0%" stop-color="{hi}"/>\n'
        f'      <stop offset="62%" stop-color="{mid}"/>\n'
        f'      <stop offset="100%" stop-color="{bounce}"/>\n'
        '    </linearGradient>\n'
        '    <linearGradient id="skAcc" x1="15%" y1="0%" x2="85%" y2="100%">\n'
        f'      <stop offset="0%" stop-color="{acc_hot}"/>\n'
        f'      <stop offset="42%" stop-color="{accent}"/>\n'
        f'      <stop offset="100%" stop-color="{acc_deep}"/>\n'
        '    </linearGradient>\n'
        '    <radialGradient id="skGlow" cx="50%" cy="50%" r="50%">\n'
        f'      <stop offset="0%" stop-color="{accent}" stop-opacity="{glow_op1}"/>\n'
        f'      <stop offset="48%" stop-color="{accent}" stop-opacity="{glow_op2}"/>\n'
        f'      <stop offset="100%" stop-color="{accent}" stop-opacity="0"/>\n'
        '    </radialGradient>\n'
        f'    <clipPath id="skCU"><path d="{limb}"/></clipPath>\n'
        f'    <clipPath id="skCL"><path d="{limb}" transform="rotate(180 256 256)"/></clipPath>\n'
        '  </defs>\n'
        '  <ellipse cx="256" cy="256" rx="112" ry="96" fill="url(#skGlow)"/>\n'
        f'  <path d="{limb}" fill="url(#skU)"/>\n'
        f'  <path d="{limb}" fill="none" stroke="#ffffff" stroke-width="2.5" stroke-opacity="{rim_op}" clip-path="url(#skCU)"/>\n'
        f'  <path d="{limb}" fill="url(#skL)" transform="rotate(180 256 256)"/>\n'
        f'  <path d="{limb}" fill="none" stroke="#ffffff" stroke-width="2.5" stroke-opacity="{rim_op}" transform="rotate(180 256 256)" clip-path="url(#skCL)"/>\n'
        '  <polygon points="266,216 294,216 246,296 218,296" fill="url(#skAcc)"/>\n'
        '  <polygon points="266,216 274,216 226,296 218,296" fill="#ffffff" opacity="0.45"/>\n'
        '</svg>\n'
    )


def fastfetch_logo_ascii(t):
    """Theme-reactive 24-bit TrueColor Monolith S ASCII art for fastfetch (file-raw)."""
    c = t.colors
    accent = c["accent"]
    light = t.scheme == "light"
    bg = c["bg"]
    if light:
        hi = mix_hex(c.get("text_bright", c["text"]), "#ffffff", 0.12)
        mid = c.get("text_bright", c["text"])
        bounce = mix_hex(c["text"], accent, 0.34)
        hot = mix_hex(accent, "#ffffff", 0.25)
    else:
        hi = mix_hex(c.get("text_bright", c["text"]), "#ffffff", 0.16)
        mid = mix_hex(c.get("text_bright", c["text"]), c.get("text_dim", c["text"]), 0.42)
        bounce = mix_hex(mid, accent, 0.36)
        hot = mix_hex(accent, "#ffffff", 0.44)
    mote = mix_hex(bg, accent, 0.52)

    def fg(hx):
        hx = hx.lstrip("#")
        return f"\x1b[38;2;{int(hx[0:2], 16)};{int(hx[2:4], 16)};{int(hx[4:6], 16)}m"

    cmap = {"H": fg(hi), "M": fg(mid), "B": fg(bounce), "A": fg(accent), "G": fg(hot), ".": fg(mote)}
    flip = {"▄": "▀", "▀": "▄", "█": "█", "·": "·", " ": " "}
    top_g = [
        "     ▄▄███████████████████▀ ",
        "   ▄█████████████████████▀  ",
        "  █████▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀▀    ",
        "  ████                      ",
        "  ████              ·       ",
        "  █████▄▄▄▄▄  ▄██           ",
        "   ▀███████  ███  ▄▄▄▄▄     ",
    ]
    top_c = [
        "     HHHHHHHHHHHHHHHHHHHHHH ",
        "   HHHHHHHHHHHHHHHHHHHHHHH  ",
        "  HHHHHMMMMMMMMMMMMMMMMM    ",
        "  MMMM                      ",
        "  MMMM              .       ",
        "  MMMMMBBBBB  GAA           ",
        "   BMMMMBBB  GAA  BBBBB     ",
    ]
    full_g = top_g + ["".join(flip[ch] for ch in reversed(top_g[6 - r])) for r in range(7)]
    full_c = top_c + ["".join(reversed(top_c[6 - r])) for r in range(7)]
    for r in (7, 8):
        rc = list(full_c[r])
        idxs = [i for i, ch in enumerate(rc) if ch in ("G", "A")]
        for j, idx in enumerate(idxs):
            rc[idx] = "G" if j == 0 else "A"
        full_c[r] = "".join(rc)

    lines = []
    for r in range(len(full_g)):
        out, cur = [], None
        for ch, tag in zip(full_g[r], full_c[r]):
            if ch == " ":
                out.append(" ")
                continue
            code = cmap.get(tag, cmap["M"])
            if code != cur:
                out.append(code)
                cur = code
            out.append(ch)
        out.append("\x1b[0m")
        lines.append("".join(out))
    return "\n".join(lines) + "\n"


def render_fastfetch_logo(force=False):
    """Render STATE/fastfetch/logo.svg into a crisp 512x512 HD PNG for fastfetch."""
    if not FASTFETCH_SVG_OUT.is_file():
        return
    if not force and FASTFETCH_LOGO_OUT.is_file():
        return
    FASTFETCH_LOGO_OUT.parent.mkdir(parents=True, exist_ok=True)
    tmp = FASTFETCH_LOGO_OUT.with_suffix(".tmp.png")
    try:
        if shutil.which("rsvg-convert"):
            subprocess.run(["rsvg-convert", "-w", "512", "-h", "512", str(FASTFETCH_SVG_OUT), "-o", str(tmp)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif shutil.which("magick"):
            subprocess.run(["magick", "-background", "none", str(FASTFETCH_SVG_OUT), "-resize", "512x512", str(tmp)],
                           check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            return
        os.replace(tmp, FASTFETCH_LOGO_OUT)
    except (OSError, subprocess.SubprocessError):
        tmp.unlink(missing_ok=True)


def theme_files(t):
    """Files generated from the theme: {path: content}."""
    c, files = t.colors, {}
    files[THEME_OUT] = json.dumps({"name": t.name, "scheme": t.scheme, "colors": c,
                                   "terminal": t.terminal, "shape": t.shape_name(),
                                   "palette_from": str(t.source) if t.source else None}, indent=2) + "\n"
    files[STATE / "colors.css"] = (
        f"/* GENERATED by skuld: palette of theme '{t.name}'. */\n"
        + "".join(f"@define-color {k} {v};\n" for k, v in c.items()))

    # the theme's hypr.lua reads the palette via `skuld.rgba("frame")`, `skuld.rgb("desktop")`
    hypr = t.file("hypr.lua")
    files[HYPR_THEME_OUT] = (
        f"-- GENERATED by skuld: theme '{t.name}'.\n"
        f"skuld = {{ name = {json.dumps(t.name)}, scheme = {json.dumps(t.scheme)}, colors = {{\n"
        + "".join(f"    {k} = {json.dumps(v[1:])},\n" for k, v in c.items())
        + "} }\n"
        'function skuld.rgba(name, alpha) return "rgba(" .. skuld.colors[name] .. (alpha or "ff") .. ")" end\n'
        'function skuld.rgb(name) return "rgb(" .. skuld.colors[name] .. ")" end\n'
        + (f"dofile({json.dumps(str(hypr))})\n" if hypr else "")
        + motion_lua(t))
    files[MOTION_CSS_OUT] = motion_css(t)

    files[HYPRLOCK_OUT] = hyprlock_conf(t)
    files[STARSHIP_OUT] = starship_conf(t)
    files[BTOP_OUT] = btop_theme(t)
    files[LUCIOLE_OUT] = luciole_colors(t)
    files[FASTFETCH_SVG_OUT] = fastfetch_logo_svg(t)
    files[FASTFETCH_ASCII_OUT] = fastfetch_logo_ascii(t)

    term = t.terminal
    lines = [f"# GENERATED by skuld: theme '{t.name}'. Do not edit: run `skuld apply`."]
    for key, option in (("background", "background"), ("foreground", "foreground"),
                        ("cursor", "cursor-color"), ("selection_background", "selection-background"),
                        ("selection_foreground", "selection-foreground"), ("opacity", "background-opacity")):
        if key in term:
            lines.append(f"{option} = {term[key]}")
    lines += [f"palette = {i}={color}" for i, color in enumerate(term.get("palette", []))]
    lines += [f"{k} = {str(v).lower() if isinstance(v, bool) else v}"
              for k, v in (t.meta.get("ghostty") or {}).items()]
    files[STATE / "ghostty" / "theme"] = "\n".join(lines) + "\n"
    # the whole terminal config: project default + theme. ~/.config/ghostty/config includes this.
    default = base_file("ghostty", "skuld.conf")
    files[STATE / "ghostty" / "config"] = ((default.read_text() if default else "")
                                           + "\n".join(lines) + "\n")

    ini = configparser.ConfigParser(interpolation=None, strict=False)
    ini.optionxform = str
    base = base_file("fuzzel", "fuzzel.ini")
    if base:
        ini.read_string(base.read_text())
    hexa = lambda color, alpha="ff": color[1:] + alpha
    palette = {"background": hexa(c["bg"], "f5"), "text": hexa(c["text"]), "prompt": hexa(c["accent"]),
               "placeholder": hexa(c["text_faint"]), "input": hexa(c["text_bright"]),
               "match": hexa(c["accent"]), "counter": hexa(c["text_dim"]), "selection": hexa(c["bg_alt"]),
               "selection-text": hexa(c["text_bright"]), "selection-match": hexa(c["accent"]),
               "border": hexa(c["border"])}
    gtk_meta = t.meta.get("gtk") or {}
    icon_theme = gtk_meta.get("icons", "Papirus-Dark" if t.scheme != "light" else "Papirus-Light")
    for section, values in [("main", {"icon-theme": icon_theme}), ("colors", palette), *(t.meta.get("fuzzel") or {}).items()]:
        if not ini.has_section(section):
            ini.add_section(section)
        for key, value in values.items():
            ini.set(section, key, str(value))
    out = [f"# GENERATED by skuld from {base} and theme '{t.name}'."]
    for section in ini.sections():
        out.append(f"\n[{section}]")
        out += [f"{k}={v}" for k, v in ini.items(section)]
    files[FUZZEL_OUT] = "\n".join(out) + "\n"

    swaync = [STATE / "colors.css", base_file("swaync", "base.css"), t.file("swaync.css"), MOTION_CSS_OUT]
    files[SWAYNC_OUT] = ("/* GENERATED by skuld. */\n"
                         + "".join(f'@import "{p}";\n' for p in swaync if p))

    # libadwaita / adw-gtk3 named colours, imported by ~/.config/gtk-{3,4}.0/gtk.css
    gtk = {"window_bg_color": c["bg"], "window_fg_color": c["text"], "view_bg_color": c["view"],
           "view_fg_color": c["text"], "headerbar_bg_color": c["bg_alt"], "headerbar_fg_color": c["text"],
           "headerbar_backdrop_color": c["bg"], "headerbar_border_color": c["border"],
           "sidebar_bg_color": c["bg_alt"], "sidebar_fg_color": c["text"],
           "sidebar_backdrop_color": c["bg"], "card_bg_color": c["view"], "card_fg_color": c["text"],
           "popover_bg_color": c["view"], "popover_fg_color": c["text"],
           "dialog_bg_color": c["bg"], "dialog_fg_color": c["text"],
           "accent_color": c["accent"], "accent_bg_color": c["accent"], "accent_fg_color": c["on_accent"],
           "destructive_color": c["error"], "destructive_bg_color": c["error"],
           "destructive_fg_color": c["on_accent"], "success_color": c["ok"], "warning_color": c["warn"],
           "error_color": c["error"], "borders": c["border"]}
    files[STATE / "gtk" / "colors.css"] = (
        f"/* GENERATED by skuld: theme '{t.name}'. */\n"
        + "".join(f"@define-color {k} {v};\n" for k, v in gtk.items())
        + (t.file("gtk.css").read_text() if t.file("gtk.css") else ""))
    return files


def kde_scheme(t):
    """KDE/Qt colour scheme (Dolphin etc.) in the .colors format."""
    c = t.colors

    def group(bg, alt, fg=None):
        return {"BackgroundNormal": rgb(bg), "BackgroundAlternate": rgb(alt),
                "ForegroundNormal": rgb(fg or c["text"]), "ForegroundInactive": rgb(c["text_dim"]),
                "ForegroundActive": rgb(c["accent"]), "ForegroundLink": rgb(c["accent"]),
                "ForegroundVisited": rgb(c["text_dim"]), "ForegroundNegative": rgb(c["error"]),
                "ForegroundNeutral": rgb(c["warn"]), "ForegroundPositive": rgb(c["ok"]),
                "DecorationFocus": rgb(c["accent"]), "DecorationHover": rgb(c["accent"])}

    groups = {"Colors:Window": group(c["bg"], c["bg_alt"]), "Colors:View": group(c["view"], c["bg"]),
              "Colors:Button": group(c["bg_alt"], c["bg"]), "Colors:Tooltip": group(c["bg"], c["bg_alt"]),
              "Colors:Header": group(c["bg_alt"], c["bg"]),
              "Colors:Complementary": group(c["bg_alt"], c["bg"]),
              "Colors:Selection": group(c["accent"], c["accent"], c["on_accent"])}
    groups["Colors:Selection"]["ForegroundInactive"] = rgb(c["on_accent"])
    groups["WM"] = {"activeBackground": rgb(c["bg_alt"]), "activeForeground": rgb(c["text"]),
                    "inactiveBackground": rgb(c["bg"]), "inactiveForeground": rgb(c["text_dim"])}
    name = f"Skuld-{t.name}"
    groups["General"] = {"ColorScheme": name, "Name": name}
    groups["KDE"] = {"contrast": "4"}
    return name, "".join(f"[{g}]\n" + "".join(f"{k}={v}\n" for k, v in vals.items()) + "\n"
                          for g, vals in groups.items())


# ── thumbnails & swatches ─────────────────────────────────────────────────────

def thumbnail_for(path, size="320x180"):
    """Return a cached PNG thumbnail for an image (supports PNG/JPG/WebP/GIF)."""
    if not shutil.which("magick"):
        return None
    p = Path(path).resolve()
    try:
        st = p.stat()
    except OSError:
        return None
    key = hashlib.sha256(f"{p}:{st.st_mtime_ns}:{st.st_size}:{size}".encode()).hexdigest()[:16]
    out = THUMB_CACHE / f"{key}.png"
    if out.is_file():
        return out
    THUMB_CACHE.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.png")
    r = quiet(["magick", f"{p}[0]", "-thumbnail", f"{size}^", "-gravity", "center",
               "-extent", size, "-strip", str(tmp)])
    if r and r.returncode == 0 and tmp.is_file():
        tmp.replace(out)
        return out
    tmp.unlink(missing_ok=True)
    return None


def swatch_for(t):
    """Generate a small 4-stripe palette swatch icon for the theme menu."""
    if not shutil.which("magick"):
        return None
    c = t.colors
    stripes = (c["bg"], c["bg_alt"], c["accent"], c["text"], c["border"])
    digest = hashlib.sha256(":".join(stripes).encode()).hexdigest()[:12]
    out = SWATCH_CACHE / f"{t.name}-{digest}.png"
    if out.is_file():
        return out
    SWATCH_CACHE.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.png")
    cmd = [
        "magick", "-size", "48x48", f"xc:{c['border']}",
        "-fill", c["bg"], "-draw", "rectangle 2,2 12,45",
        "-fill", c["bg_alt"], "-draw", "rectangle 13,2 23,45",
        "-fill", c["accent"], "-draw", "rectangle 24,2 34,45",
        "-fill", c["text"], "-draw", "rectangle 35,2 45,45",
        str(tmp),
    ]
    r = quiet(cmd)
    if r and r.returncode == 0 and tmp.is_file():
        tmp.replace(out)
        return out
    tmp.unlink(missing_ok=True)
    return None


# ── wallpapers ────────────────────────────────────────────────────────────────

WALLPAPER_CACHE = CACHE / "wallpapers"
WALLPAPER_PENDING = STATE / "wallpaper.pending"
WALLPAPER_STATE_LOCK = STATE / "wallpaper.state.lock"
WALLPAPER_SHOW_LOCK = STATE / "wallpaper.show.lock"
WALLPAPER_APPLY_LOCK = STATE / "wallpaper.apply.lock"
WALLPAPER_SETTLE_DELAY = 0.4


def _write_atomic(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(text)
    tmp.replace(path)


def _symlink_atomic(link, target):
    link.parent.mkdir(parents=True, exist_ok=True)
    tmp = link.with_name(f".{link.name}.{os.getpid()}.tmp")
    tmp.unlink(missing_ok=True)
    tmp.symlink_to(target)
    tmp.replace(link)


class _FileLock:
    def __init__(self, path):
        self.path = path
        self.fd = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        fcntl.flock(self.fd, fcntl.LOCK_EX)
        return self.fd

    def __exit__(self, *_):
        _unlock(self.fd)
        self.fd = None


def _file_lock(path):
    return _FileLock(path)


def _try_lock(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return fd
    except BlockingIOError:
        os.close(fd)
        return None


def _unlock(fd):
    if fd is None:
        return
    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass
    os.close(fd)


def _read_pending():
    try:
        data = json.loads(WALLPAPER_PENDING.read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _record_wallpaper(path, remember=None, transition=True):
    """Record the chosen wallpaper under state lock and return the new pending entry."""
    target = Path(path).resolve()
    with _file_lock(WALLPAPER_STATE_LOCK):
        if remember:
            state = wallpaper_state()
            state[remember] = str(target)
            _write_atomic(WALLPAPERS, json.dumps(state, indent=2) + "\n")
        prev = _read_pending()
        entry = {
            "seq": int(prev.get("seq", 0)) + 1,
            "path": str(target),
            "theme": remember,
            "transition": bool(transition),
        }
        _write_atomic(WALLPAPER_PENDING, json.dumps(entry) + "\n")
        return entry


def step_wallpaper(theme, action):
    """Atomically pick the next/prev/random wallpaper for THEME and record it."""
    walls = theme.wallpapers()
    if not walls:
        raise Problem(f"theme '{theme.name}' has no wallpapers")
    resolved = [w.resolve() for w in walls]
    with _file_lock(WALLPAPER_STATE_LOCK):
        now = theme_wallpaper(theme)
        if action == "random":
            pool = [w for w in walls if not now or w.resolve() != now.resolve()] or walls
            choice = random.choice(pool)
        else:
            i = resolved.index(now.resolve()) if now and now.resolve() in resolved else -1
            choice = walls[(i + (1 if action == "next" else -1)) % len(walls)]
        target = choice.resolve()
        state = wallpaper_state()
        state[theme.name] = str(target)
        _write_atomic(WALLPAPERS, json.dumps(state, indent=2) + "\n")
        prev = _read_pending()
        entry = {
            "seq": int(prev.get("seq", 0)) + 1,
            "path": str(target),
            "theme": theme.name,
            "transition": True,
        }
        _write_atomic(WALLPAPER_PENDING, json.dumps(entry) + "\n")
    return target, entry


def wallpaper_state():
    try:
        return json.loads(WALLPAPERS.read_text())
    except (OSError, ValueError):
        return {}


def theme_wallpaper(t):
    """The wallpaper chosen for the theme, or its first one."""
    chosen = wallpaper_state().get(t.name)
    if chosen and Path(chosen).is_file():
        return Path(chosen)
    walls = t.wallpapers()
    return walls[0] if walls else None


def all_wallpapers(active_theme=None):
    """Return [(path, group_label)] across the active theme, user folders and every installed theme."""
    items, seen = [], set()

    def add(p, label):
        try:
            key = p.resolve()
        except OSError:
            return
        if key not in seen and p.is_file() and p.suffix.lower() in IMAGES:
            seen.add(key)
            items.append((p, label))

    if active_theme:
        for w in active_theme.wallpapers():
            add(w, active_theme.name)

    for folder, label in ((USER_WALLPAPERS, "personal"), (PICTURES_WALLPAPERS, "Pictures"),
                          *((f, f.name) for f in wallpaper_folders())):
        for p in images_in(folder):
            add(p, label if p.parent == folder else p.parent.name)

    for name in themes():
        if active_theme and name == active_theme.name:
            continue
        try:
            t = Theme(name)
        except Problem:
            continue
        for w in t.wallpapers():
            add(w, name)

    return items


def wallpaper_backend():
    """Prefer awww or swww (smooth transitions + GIF/WebP), falling back to swaybg."""
    for name in ("awww", "swww"):
        if shutil.which(name) and shutil.which(f"{name}-daemon"):
            return name
    if shutil.which("swaybg"):
        return "swaybg"
    return None


def ensure_wallpaper_daemon(backend):
    daemon = f"{backend}-daemon"
    if not procs(daemon):
        spawn([daemon])
        for _ in range(30):
            r = quiet([backend, "query"])
            if r and r.returncode == 0:
                return True
            time.sleep(0.05)
    return True


def cursor_transition_pos():
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") and shutil.which("hyprctl"):
        try:
            r = subprocess.run(["hyprctl", "cursorpos"], capture_output=True, text=True, timeout=2)
            parts = [p.strip() for p in r.stdout.strip().split(",")]
            if r.returncode == 0 and len(parts) == 2 and all(p.isdigit() for p in parts):
                return f"{parts[0]},{parts[1]}"
        except (OSError, subprocess.SubprocessError):
            pass
    return "0.5,0.5"


def displayed_wallpaper(backend):
    """The resolved image path currently shown on all outputs by awww/swww, or None."""
    try:
        r = subprocess.run([backend, "query"], capture_output=True, text=True, timeout=2)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    shown = set()
    for line in r.stdout.splitlines():
        if not line.strip():
            continue
        m = re.search(r"currently displaying:\s*image:\s*(.+?)\s*$", line)
        if not m:
            return None
        try:
            shown.add(Path(m.group(1)).resolve())
        except OSError:
            return None
    return next(iter(shown)) if len(shown) == 1 else None


def prepare_lock_wallpaper(path):
    """Point STATE/wallpaper.png at a lock-screen-ready PNG (cached, 4K cap, fast compression)."""
    target = Path(path).resolve()
    if target.suffix.lower() == ".png" or not shutil.which("magick"):
        if WALLPAPER.is_symlink() and os.readlink(WALLPAPER) == str(target):
            return WALLPAPER
        _symlink_atomic(WALLPAPER, target)
        return WALLPAPER
    try:
        st = target.stat()
    except OSError:
        return WALLPAPER
    key = hashlib.sha256(f"v1:4k:{target}:{st.st_mtime_ns}:{st.st_size}".encode()).hexdigest()[:16]
    cached = WALLPAPER_CACHE / f"{key}.png"
    if not cached.is_file():
        WALLPAPER_CACHE.mkdir(parents=True, exist_ok=True)
        tmp = cached.with_name(f".{cached.name}.{os.getpid()}.tmp.png")
        r = quiet([
            "magick",
            "-define", "jpeg:size=3840x2160",
            f"{target}[0]",
            "-resize", "3840x2160>",
            "-strip",
            "-define", "png:compression-level=1",
            "-define", "png:compression-filter=0",
            str(tmp),
        ])
        if r and r.returncode == 0 and tmp.is_file():
            tmp.replace(cached)
        else:
            tmp.unlink(missing_ok=True)
            _symlink_atomic(WALLPAPER, target)
            return WALLPAPER
    if WALLPAPER.is_symlink() and os.readlink(WALLPAPER) == str(cached):
        return WALLPAPER
    _symlink_atomic(WALLPAPER, cached)
    return WALLPAPER


def _display_image(target, transition=True):
    """Put TARGET on screen now via awww/swww (skipping if already shown) or swaybg."""
    target = Path(target).resolve()
    backend = wallpaper_backend()
    if backend in ("awww", "swww"):
        for pid in procs("swaybg"):
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        ensure_wallpaper_daemon(backend)
        if displayed_wallpaper(backend) == target:
            return True
        cmd = [backend, "img", str(target),
               "--transition-type", "grow" if transition else "none",
               "--transition-duration", "0.6", "--transition-fps", "60",
               "--transition-pos", cursor_transition_pos()]
        r = quiet(cmd)
        if r and r.returncode == 0:
            return True
    if not shutil.which("swaybg"):
        return False
    old = procs("swaybg")
    before = os.readlink(WALLPAPER) if WALLPAPER.is_symlink() else None
    prepare_lock_wallpaper(target)
    after = os.readlink(WALLPAPER) if WALLPAPER.is_symlink() else None
    if before and before == after and old:
        return True
    spawn(["swaybg", "-i", str(WALLPAPER), "-m", "fill"])
    time.sleep(0.4)
    for pid in old:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
    return True


def _drain_show():
    """Display the latest pending wallpaper; if another process is already showing, return at once."""
    fd = _try_lock(WALLPAPER_SHOW_LOCK)
    if fd is None:
        return
    try:
        while True:
            entry = _read_pending()
            if not entry.get("path"):
                return
            seq = entry.get("seq", 0)
            _display_image(Path(entry["path"]), transition=entry.get("transition", True))
            with _file_lock(WALLPAPER_STATE_LOCK):
                latest = _read_pending()
                if latest.get("seq", 0) == seq:
                    _unlock(fd)
                    fd = None
                    return
    finally:
        _unlock(fd)


def wallpaper_settle(debounce=WALLPAPER_SETTLE_DELAY):
    """Debounced post-switch work: cache the lock-screen PNG and, for wallpaper themes, re-apply.
    Only one instance runs at a time; newer switches reset the timer so only the last settles."""
    from skuld_cli.apply import apply, in_session      # deferred: apply imports this module
    fd = _try_lock(WALLPAPER_APPLY_LOCK)
    if fd is None:
        return
    try:
        while True:
            entry = _read_pending()
            seq = entry.get("seq", 0)
            if not entry.get("path"):
                return
            if debounce > 0:
                time.sleep(debounce)
            latest = _read_pending()
            if latest.get("seq", 0) != seq:
                continue
            target = Path(entry["path"])
            theme_name = entry.get("theme")
            if target.is_file():
                prepare_lock_wallpaper(target)
            latest = _read_pending()
            if latest.get("seq", 0) != seq:
                continue
            if theme_name:
                now = current_theme(palette=False)
                if now and now.name == theme_name and now.generated:
                    with _file_lock(WALLPAPER_SHOW_LOCK):
                        pass
                    if _read_pending().get("seq", 0) != seq:
                        continue
                    apply(reload=in_session(), silent=True)
            with _file_lock(WALLPAPER_STATE_LOCK):
                latest = _read_pending()
                if latest.get("seq", 0) == seq:
                    _unlock(fd)
                    fd = None
                    return
    finally:
        _unlock(fd)


def _spawn_wallpaper_settle():
    fd = _try_lock(WALLPAPER_APPLY_LOCK)
    if fd is None:
        return
    _unlock(fd)
    pkg_root = str(Path(__file__).resolve().parent.parent)
    code = ("import sys; sys.path.insert(0, sys.argv[1]); "
            "from skuld_cli.themes import wallpaper_settle; wallpaper_settle()")
    spawn([sys.executable, "-c", code, pkg_root])


def _apply_pending_wallpaper():
    from skuld_cli.apply import in_session      # deferred: apply imports this module
    if in_session():
        _drain_show()
        _spawn_wallpaper_settle()
    else:
        wallpaper_settle(debounce=0)


def show_wallpaper(path, remember=None, transition=True):
    """Show the wallpaper immediately; lock-screen PNG caching and wallpaper-theme apply settle
    after rapid switches stop."""
    from skuld_cli.apply import in_session      # deferred: apply imports this module
    target = Path(path).resolve()
    if remember:
        _record_wallpaper(target, remember=remember, transition=transition)
        _apply_pending_wallpaper()
        return
    prepare_lock_wallpaper(target)
    if in_session():
        _display_image(target, transition=transition)


def link_btop_theme():
    """Expose the generated btop theme in ~/.config/btop/themes/skuld.theme when safe."""
    if not (shutil.which("btop") or (CONFIG / "btop").is_dir()):
        return
    dest = CONFIG / "btop" / "themes" / "skuld.theme"
    target = str(BTOP_OUT)
    if dest.is_symlink():
        if os.readlink(dest) == target:
            return
        if str(STATE) in os.readlink(dest):
            dest.unlink()
        else:
            return
    elif dest.exists():
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.symlink_to(target)


def link_luciole_theme():
    """Expose the generated Luciole palette in ~/.config/luciole/colors.toml when safe.

    Replaces a Skuld-managed symlink atomically so Luciole's directory watcher sees a change
    in ~/.config/luciole/ and reloads open windows live."""
    if not (shutil.which("luciole") or (CONFIG / "luciole").is_dir()):
        return
    dest = CONFIG / "luciole" / "colors.toml"
    target = str(LUCIOLE_OUT)
    if dest.is_symlink():
        if os.readlink(dest) != target and str(STATE) not in os.readlink(dest):
            return
    elif dest.exists():
        return
    _symlink_atomic(dest, target)


def theme_live(t):
    """Theme effects outside the generated files: wallpaper, GTK, Qt, btop, Luciole, terminal, notifications."""
    from skuld_cli.apply import in_session, start_swaync   # deferred: apply imports this module
    wall = theme_wallpaper(t)
    if wall:
        show_wallpaper(wall)
    link_btop_theme()
    link_luciole_theme()
    dark = t.scheme != "light"
    gtk = t.meta.get("gtk") or {}
    if shutil.which("gsettings"):
        g = ["gsettings", "set", "org.gnome.desktop.interface"]
        quiet(g + ["color-scheme", "prefer-dark" if dark else "prefer-light"])
        quiet(g + ["gtk-theme", gtk.get("theme", "adw-gtk3-dark" if dark else "adw-gtk3")])
        quiet(g + ["icon-theme", gtk.get("icons", "Papirus-Dark" if dark else "Papirus-Light")])
    name, scheme = kde_scheme(t)
    target = DATA / "color-schemes" / f"{name}.colors"
    if not target.is_file() or target.read_text() != scheme:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(scheme)
        other = "BreezeDark" if dark else "BreezeLight"      # forces a reload of the same name
        quiet(["plasma-apply-colorscheme", other])
    quiet(["plasma-apply-colorscheme", name])
    quiet(["kwriteconfig6", "--file", "kdeglobals", "--group", "Icons", "--key", "Theme",
           gtk.get("icons", "Papirus-Dark" if dark else "Papirus-Light")])
    if in_session():
        for pid in procs("ghostty"):
            os.kill(pid, signal.SIGUSR2)          # Ghostty reloads its config
        start_swaync()


def set_theme(name):
    from skuld_cli.apply import apply            # deferred: apply imports this module
    if name not in themes():
        raise Problem(f"theme '{name}' does not exist. Available: {', '.join(themes()) or 'none'}")
    THEME_FILE.parent.mkdir(parents=True, exist_ok=True)
    THEME_FILE.write_text(name + "\n")
    apply()
    run_hook("theme-set")
    quiet(["notify-send", "-a", "skuld", "-t", "1800", f"Theme: {name}"])


def set_shape(name):
    """NAME is a shape, or "auto" for the shape each theme comes with."""
    from skuld_cli.apply import apply            # deferred: apply imports this module
    if name == "auto":
        SHAPE_FILE.unlink(missing_ok=True)
    elif name in shapes():
        SHAPE_FILE.parent.mkdir(parents=True, exist_ok=True)
        SHAPE_FILE.write_text(name + "\n")
    else:
        raise Problem(f"'{name}' is not a shape. Available: {', '.join(shapes())}, or auto")
    apply()
    run_hook("theme-set")
    quiet(["notify-send", "-a", "skuld", "-t", "1800", f"Shape: {name}"])


def shape_menu(now):
    fixed = current_shape()
    own = Theme(now.name).family() if now else None
    labels = {f"auto  ·  the shape each theme comes with ({own or 'none'} for {now.name if now else '-'})": "auto"}
    for n in shapes():
        labels[f"{n}  ·  {Theme(n).description}"] = n
    choice = fuzzel("shape  ", fixed or "auto", list(labels))
    if choice in labels:
        set_shape(labels[choice])


THEME_ACTIONS = ("list", "current", "set", "next", "menu", "shape")


def cmd_theme(args):
    names, now = themes(), current_theme()
    if args.action not in THEME_ACTIONS:
        # `skuld theme nord` is `skuld theme set nord`
        if args.action in names and not args.name:
            args.name, args.action = args.action, "set"
        else:
            hint = " (a shape: skuld theme shape " + args.action + ")" if args.action in shapes() else ""
            raise Problem(f"unknown theme command or theme '{args.action}'{hint}. "
                          f"Commands: {', '.join(THEME_ACTIONS)}; themes: {', '.join(names)}")
    if args.action == "list":
        width = max((len(n) for n in names), default=0)
        for name in names:
            t = Theme(name)
            tag = "light" if t.scheme == "light" else "dark "
            print(f"{'●' if now and name == now.name else '○'} {name:<{width}}  [{tag}]  {t.description}")
    elif args.action == "current":
        print(now.name if now else "")
    elif args.action == "shape":
        if args.name == "menu":
            shape_menu(now)
        elif args.name:
            set_shape(args.name)
        else:
            fixed = current_shape()
            for n in shapes():
                mark = "●" if now and n == now.shape_name() else "○"
                print(f"{mark} {n:<10}  {Theme(n).description}")
            print(f"\nshape: {fixed or 'auto'} (skuld theme shape <name>|auto)")
    elif args.action == "set":
        if not args.name:
            raise Problem("usage: skuld theme set <name> [--shape <shape>|auto]")
        if getattr(args, "shape", None):
            target = args.shape
            if target != "auto" and target not in shapes():
                raise Problem(f"'{target}' is not a shape. Available: {', '.join(shapes())}, or auto")
            if target == "auto":
                SHAPE_FILE.unlink(missing_ok=True)
            else:
                SHAPE_FILE.parent.mkdir(parents=True, exist_ok=True)
                SHAPE_FILE.write_text(target + "\n")
        set_theme(args.name)
    elif args.action == "next":
        if names:
            set_theme(names[(names.index(now.name) + 1) % len(names)])
    elif args.action == "menu":
        labels, entries = {}, []
        shape_label = f"◇ shape: {current_shape() or 'auto'} ({now.shape_name() if now else '-'})  ·  change…"
        entries.append((shape_label, None))
        for n in names:
            t = Theme(n)
            label = f"{n}  ·  {t.description}"
            labels[label] = n
            entries.append((label, swatch_for(t)))
        choice = fuzzel("theme  ", now.name if now else "", entries)
        if choice == shape_label:
            shape_menu(now)
        elif choice in labels:
            set_theme(labels[choice])


def fuzzel_wallpaper_menu(theme, now, show_all=False):
    items = all_wallpapers(theme) if show_all else [(w, theme.name) for w in theme.wallpapers()]
    if not items:
        raise Problem(f"theme '{theme.name}' has no wallpapers")
    labels, entries = {}, []
    for w, group in items:
        label = f"{w.stem}  ·  {group}" if show_all else w.stem
        if label in labels:
            label = f"{label} ({w.parent.name})"
        labels[label] = w
        entries.append((label, thumbnail_for(w, "96x96")))
    choice = fuzzel("wallpaper  ", now.stem if now else "", entries)
    if choice in labels:
        show_wallpaper(labels[choice], remember=theme.name)


def cmd_wallpaper_folder(args):
    """skuld wallpaper folder [<dir>] [--remove]: list, add or remove extra wallpaper folders."""
    folders = wallpaper_folders()
    if not args.name:
        for f in (PICTURES_WALLPAPERS, *folders):
            tag = "(Pictures)" if f == PICTURES_WALLPAPERS else ""
            state = f"{len(images_in(f))} images" if f.is_dir() else "missing"
            print(f"{f}  {state} {tag}".rstrip())
        print("\nadd one: skuld wallpaper folder <dir>   remove: skuld wallpaper folder <dir> --remove")
        return
    target = Path(os.path.expanduser(args.name)).resolve()
    if args.remove:
        kept = [f for f in folders if f.resolve() != target]
        if len(kept) == len(folders):
            raise Problem(f"{target} is not in the list")
        info(f"removed {target}")
    else:
        if not target.is_dir():
            raise Problem(f"{target} is not a folder")
        if any(f.resolve() == target for f in folders) or target == PICTURES_WALLPAPERS.resolve():
            info(f"{target} is already used ({len(images_in(target))} images)")
            return
        kept = folders + [target]
        info(f"added {target}: {len(images_in(target))} images (subfolders included)")
    WALLPAPER_FOLDERS.parent.mkdir(parents=True, exist_ok=True)
    WALLPAPER_FOLDERS.write_text("".join(f"{f}\n" for f in kept))


def cmd_wallpaper(args):
    if args.action == "folder":
        return cmd_wallpaper_folder(args)
    if args.action == "get":
        from skuld_cli.wallget import get_wallpapers
        theme = current_theme()
        if not theme:
            raise Problem("no theme installed")
        get_wallpapers(theme, args.name or "anime", args.count, args.color, args.top)
        return
    theme = current_theme(palette=False)
    if not theme:
        raise Problem("no theme installed")
    if args.action == "set":
        if not args.name or not Path(args.name).expanduser().is_file():
            raise Problem("usage: skuld wallpaper set <image file>")
        show_wallpaper(Path(args.name).expanduser(), remember=theme.name)
        return
    if args.action == "menu":
        now = theme_wallpaper(theme)
        show_all = getattr(args, "all", False)
        use_fuzzel = getattr(args, "fuzzel", False)
        if not use_fuzzel:
            try:
                from skuld_cli.wallpaper_picker import run_picker
                if run_picker(theme, now, show_all=show_all):
                    return
            except Exception as e:
                warn(f"visual wallpaper picker unavailable ({e}), falling back to fuzzel")
        fuzzel_wallpaper_menu(theme, now, show_all=show_all)
        return
    if args.action == "list":
        walls, now = theme.wallpapers(), theme_wallpaper(theme)
        if not walls:
            raise Problem(f"theme '{theme.name}' has no wallpapers")
        for w in walls:
            print(f"{'●' if now and w.resolve() == now.resolve() else '○'} {w}")
        return
    step_wallpaper(theme, args.action)
    _apply_pending_wallpaper()
