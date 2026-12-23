import argparse
import configparser
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

HOME = Path.home()


def xdg(var, default):
    return Path(os.environ.get(var) or HOME / default)


CONFIG = Path(os.environ["SKULD_CONFIG_DIR"]) if os.environ.get("SKULD_CONFIG_DIR") else xdg("XDG_CONFIG_HOME", ".config")
DATA = xdg("XDG_DATA_HOME", ".local/share")
STATE = Path(os.environ["SKULD_STATE_DIR"]) if os.environ.get("SKULD_STATE_DIR") else xdg("XDG_STATE_HOME", ".local/state") / "skuld"


def project_root():
    """The project checkout: $SKULD_PATH, else the repo this script lives in."""
    if os.environ.get("SKULD_PATH"):
        return Path(os.environ["SKULD_PATH"])
    here = Path(os.path.realpath(__file__)).parent.parent.parent
    return here if (here / "default").is_dir() else DATA / "skuld"


ROOT = project_root()                 # project layer: defaults, built-in plugins and themes
USER = CONFIG / "skuld"               # user layer: choices, own plugins and themes, hooks
PACKAGED = not os.access(ROOT, os.W_OK)   # installed by pacman (/usr/share/skuld), not a checkout
# plugins cloned from a URL or from the registry: next to the checkout, or in the user's
# data directory when the project layer belongs to the package manager
VENDOR = DATA / "skuld" / "vendor" if PACKAGED else ROOT / "vendor"
PLUGIN_DIRS = (USER / "plugins", ROOT / "plugins", VENDOR)
THEME_DIRS = (USER / "themes", ROOT / "themes")
REGISTRY = ROOT / "registry" / "registry.json"
MIGRATIONS = ROOT / "migrations"
ENABLED = USER / "plugins.txt"
ARTCRAFT = ROOT / "install" / "artcraft.apps"   # catalogue of optional ArtCraft apps
APPS = ROOT / "install" / "apps.apps"           # recommended apps, by category (the menu)
AGENT_SKILLS = ROOT / "agents" / "claude" / "skills"
CACHE = xdg("XDG_CACHE_HOME", ".cache") / "skuld"


def base_file(app, name):
    """A base config file: the user's ~/.config/<app>/<name> if present, else the project default."""
    for candidate in (CONFIG / app / name, ROOT / "default" / app / name):
        if candidate.is_file():
            return candidate
    return None
WAYBAR_OUT = STATE / "waybar"
HYPR_OUT = STATE / "hypr" / "plugins.lua"
LINKS = STATE / "links.json"
BIN = HOME / ".local" / "bin"
HYPR_CONF = CONFIG / "hypr" / "hyprland.lua"

THEME_FILE = USER / "theme"
THEME_OUT = STATE / "theme.json"
HYPR_THEME_OUT = STATE / "hypr" / "theme.lua"
MOTION_CSS_OUT = STATE / "motion.css"
HYPRLOCK_OUT = STATE / "hypr" / "hyprlock.conf"
STARSHIP_OUT = STATE / "starship.toml"
BTOP_OUT = STATE / "btop" / "skuld.theme"
LUCIOLE_OUT = STATE / "luciole" / "colors.toml"
FASTFETCH_SVG_OUT = STATE / "fastfetch" / "logo.svg"
FASTFETCH_LOGO_OUT = STATE / "fastfetch" / "logo.png"
FASTFETCH_ASCII_OUT = STATE / "fastfetch" / "logo.txt"
WALLPAPER = STATE / "wallpaper.png"
WALLPAPERS = STATE / "wallpapers.json"
USER_WALLPAPERS = USER / "wallpapers"
def user_dir(key, default):
    """A folder of xdg-user-dirs (PICTURES may be called Imagens, Bilder...), else ~/<default>."""
    try:
        for line in (xdg("XDG_CONFIG_HOME", ".config") / "user-dirs.dirs").read_text().splitlines():
            if line.startswith(f"XDG_{key}_DIR="):
                value = line.split("=", 1)[1].strip().strip('"').replace("$HOME", str(HOME))
                if value and value.rstrip("/") != str(HOME):
                    return Path(value)
    except OSError:
        pass
    return HOME / default


PICTURES_WALLPAPERS = user_dir("PICTURES", "Pictures") / "wallpapers"
WALLPAPER_FOLDERS = USER / "wallpaper-folders"   # more folders, one per line: skuld wallpaper folder


def wallpaper_folders():
    try:
        lines = WALLPAPER_FOLDERS.read_text().splitlines()
    except OSError:
        return []
    return [Path(os.path.expanduser(l.strip())) for l in lines if l.strip() and not l.startswith("#")]


def images_in(folder, depth=3):
    """Image files in FOLDER and its subfolders (DEPTH levels), sorted by path."""
    found = []
    if depth < 0 or not folder.is_dir():
        return found
    try:
        entries = sorted(folder.iterdir())
    except OSError:
        return found
    for p in entries:
        if p.name.startswith("."):
            continue
        if p.is_file() and p.suffix.lower() in IMAGES:
            found.append(p)
        elif p.is_dir():
            found.extend(images_in(p, depth - 1))
    return found
THUMB_CACHE = CACHE / "thumbs"
SWATCH_CACHE = CACHE / "swatches"
FUZZEL_OUT = STATE / "fuzzel" / "fuzzel.ini"
SWAYNC_OUT = STATE / "swaync" / "style.css"
IMAGES = (".png", ".jpg", ".jpeg", ".webp", ".gif")

SLOTS = ("left", "center", "right")
NAME_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")


class Problem(Exception):
    pass


def warn(msg):
    print(f"skuld: warning: {msg}", file=sys.stderr)


def info(msg):
    print(f"skuld: {msg}")


# ── JSONC ─────────────────────────────────────────────────────────────────────

def parse_jsonc(text, origin):
    """JSON with // and /* */ comments and trailing commas, as waybar accepts it."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif c == ",":
            j = i + 1
            while j < n and text[j].isspace():
                j += 1
            if j < n and text[j] in "}]" :
                i += 1          # trailing comma
            else:
                out.append(c)
                i += 1
        else:
            out.append(c)
            i += 1
    try:
        return json.loads("".join(out))
    except json.JSONDecodeError as e:
        raise Problem(f"{origin}: invalid JSON ({e})")


# ── plugins ───────────────────────────────────────────────────────────────────

def deep_merge(base, over):
    out = dict(base)
    for key, value in over.items():
        out[key] = deep_merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out


def mix_hex(a, b, ratio):
    """Blend two #RRGGBB colours (ratio 0.0 = a, 1.0 = b)."""
    pa = tuple(int(a[i:i + 2], 16) for i in (1, 3, 5))
    pb = tuple(int(b[i:i + 2], 16) for i in (1, 3, 5))
    return "#" + "".join(f"{round(ca + (cb - ca) * ratio):02x}" for ca, cb in zip(pa, pb))


def procs(name):
    """{pid: argv} of the processes with this name."""
    found = {}
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            args = (proc / "cmdline").read_bytes().split(b"\0")
        except OSError:
            continue
        if args and os.path.basename(args[0]) == name.encode():
            found[int(proc.name)] = [a.decode(errors="replace") for a in args]
    return found


def spawn(cmd):
    subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def quiet(cmd, **kw):
    try:
        return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, **kw)
    except (OSError, subprocess.SubprocessError):
        return None


def fuzzel(prompt, placeholder, options, extra_args=None):
    lines = []
    for item in options:
        if isinstance(item, tuple):
            label, icon = item
            lines.append(f"{label}\0icon\x1f{icon}" if icon else label)
        else:
            lines.append(item)
    cmd = ["fuzzel", "--config", str(FUZZEL_OUT), "--dmenu", "--prompt", prompt,
           "--placeholder", placeholder, "--match-mode=fzf", "--minimal-lines"]
    if extra_args:
        cmd.extend(extra_args)
    r = subprocess.run(cmd, input="\n".join(lines), capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


# ── generation ────────────────────────────────────────────────────────────────

def run_hook(event):
    """Run the user's ~/.config/skuld/hooks/<event> and <event>.d/*. A failing hook never stops skuld."""
    hooks = [USER / "hooks" / event]
    extra = USER / "hooks" / f"{event}.d"
    if extra.is_dir():
        hooks += sorted(extra.iterdir())
    for hook in hooks:
        if hook.is_file() and os.access(hook, os.X_OK) and hook.suffix != ".sample":
            try:
                if subprocess.run([str(hook)], env={**os.environ, "SKULD_PATH": str(ROOT)}).returncode != 0:
                    warn(f"hook {hook} failed")
            except OSError as e:
                warn(f"hook {hook}: {e}")


def cmd_hook(args):
    run_hook(args.event)


def version():
    try:
        number = (ROOT / "version").read_text().strip()
    except OSError:
        number = "unknown"
    r = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                       capture_output=True, text=True)
    return f"{number} ({r.stdout.strip()})" if r.returncode == 0 and r.stdout.strip() else number


def cmd_version(args):
    print(version())


def in_terminal(*command):
    """Run a skuld subcommand in a new terminal that stays open until Enter is pressed."""
    if not shutil.which("ghostty"):
        raise Problem("ghostty is not installed: run it in a terminal: skuld " + " ".join(command))
    me = shlex.quote(str(ROOT / "bin" / "skuld"))
    script = f"{me} {' '.join(shlex.quote(c) for c in command)}; printf '\\nPress Enter to close. '; read _"
    subprocess.Popen(["ghostty", "--class=dev.skuld.menu", "-e", "sh", "-c", script], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


