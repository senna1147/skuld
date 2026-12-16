"""Omarchy-style animated terminal screensaver for Skuld.

Runs inside a borderless fullscreen Ghostty window (class `dev.skuld.screensaver`),
cycling through smooth 60 FPS truecolor animations colored by the active Skuld theme.
Exits immediately on any key press, mouse movement, or `skuld screensaver stop`.

Users may override the displayed art by placing plain text at ~/.config/skuld/screensaver.txt.
"""
import argparse
import json
import math
import os
import random
import select
import shutil
import signal
import subprocess
import sys
import termios
import time
import tty
from pathlib import Path

from skuld_cli.core import STATE, THEME_OUT, USER, fuzzel, info, procs, spawn

PID_FILE = STATE / "screensaver.pid"
USER_ART = USER / "screensaver.txt"
WIN_CLASS = "dev.skuld.screensaver"

EFFECTS = ("beams", "rain", "waves", "decrypt", "pour", "orbit")

# Default SKULD wordmark (pure centered wordmark, no duplicate icon; '~' renders as accent bar).
DEFAULT_ART = """\
███████╗  ██╗  ██╗  ██╗   ██╗  ██╗       ██████╗
██╔════╝  ██║ ██╔╝  ██║   ██║  ██║       ██╔══██╗
███████╗  █████╔╝   ██║   ██║  ██║       ██║  ██║
╚════██║  ██╔═██╗   ██║   ██║  ██║       ██║  ██║
███████║  ██║  ██╗  ╚██████╔╝  ███████╗  ██████╔╝
╚══════╝  ╚═╝  ╚═╝   ╚═════╝   ╚══════╝  ╚═════╝
                  ~~~~~~~~~~~~~"""

RAIN_GLYPHS = "░▒▓◈◇❖╱╲│─·:+*"
CIPHER_GLYPHS = "▓▒░◈◇❖╬┼≡≈∆∇∑λΩ#%@"


def _hex_rgb(color, fallback=(236, 234, 228)):
    if not isinstance(color, str) or not color.startswith("#") or len(color) < 7:
        return fallback
    try:
        return (int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16))
    except ValueError:
        return fallback


def _lerp(c1, c2, t):
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _fg(rgb):
    return f"\x1b[38;2;{rgb[0]};{rgb[1]};{rgb[2]}m"


def _load_palette():
    pal = {
        "bg": (14, 14, 15),
        "text": (212, 212, 212),
        "bright": (236, 234, 228),
        "dim": (110, 108, 104),
        "faint": (56, 56, 64),
        "accent": (230, 142, 13),
        "ok": (127, 166, 80),
        "warn": (229, 192, 123),
    }
    try:
        data = json.loads(THEME_OUT.read_text())
        c = data.get("colors") or {}
        pal["bg"] = _hex_rgb(c.get("bg"), pal["bg"])
        pal["text"] = _hex_rgb(c.get("text"), pal["text"])
        pal["bright"] = _hex_rgb(c.get("text_bright"), pal["bright"])
        pal["dim"] = _hex_rgb(c.get("text_dim"), pal["dim"])
        pal["faint"] = _hex_rgb(c.get("border"), pal["faint"])
        pal["accent"] = _hex_rgb(c.get("accent"), pal["accent"])
        pal["ok"] = _hex_rgb(c.get("ok"), pal["ok"])
        pal["warn"] = _hex_rgb(c.get("warn"), pal["warn"])
    except (OSError, ValueError):
        pass
    return pal


def _load_art():
    if USER_ART.is_file():
        raw = USER_ART.read_text(errors="replace").rstrip("\n")
        if raw.strip():
            lines = raw.splitlines()
            return lines, False
    return DEFAULT_ART.splitlines(), True


def _parse_art(lines, has_accent_markers):
    """Return (width, height, cells) where each cell is (col, row, char, is_accent)."""
    height = len(lines)
    width = max((len(line) for line in lines), default=0)
    cells = []
    for r, line in enumerate(lines):
        for c, ch in enumerate(line):
            if ch == " ":
                continue
            if has_accent_markers and ch == "@":
                cells.append((c, r, "█", True))
            elif has_accent_markers and ch == "~":
                cells.append((c, r, "▀", True))
            else:
                cells.append((c, r, ch, False))
    return width, height, cells


def _cursor_pos():
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or not shutil.which("hyprctl"):
        return None
    try:
        r = subprocess.run(["hyprctl", "cursorpos"], capture_output=True, text=True, timeout=0.15)
        if r.returncode == 0 and "," in r.stdout:
            xs, ys = r.stdout.strip().split(",", 1)
            return (int(xs.strip()), int(ys.strip()))
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def _media_playing():
    if not shutil.which("playerctl"):
        return False
    try:
        r = subprocess.run(["playerctl", "-a", "status"], capture_output=True, text=True, timeout=0.5)
        return any(line.strip().lower() == "playing" for line in r.stdout.splitlines())
    except (OSError, subprocess.SubprocessError):
        return False


def _ease_out_cubic(t):
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    u = 1.0 - t
    return 1.0 - u * u * u


def _render_effect_frame(effect, frame_t, duration, cols, rows, art_w, art_h, cells, pal, state):
    """Compute a single synchronized-output ANSI frame."""
    ox = max(0, (cols - art_w) // 2)
    oy = max(0, (rows - art_h) // 2)
    progress = min(1.0, frame_t / max(0.01, duration))

    bg = pal["bg"]
    bright = pal["bright"]
    text = pal["text"]
    dim = pal["dim"]
    faint = pal["faint"]
    accent = pal["accent"]
    ok = pal["ok"]
    warn = pal["warn"]

    buf = [f"\x1b[?2026h\x1b[48;2;{bg[0]};{bg[1]};{bg[2]}m\x1b[H\x1b[2J"]
    put = buf.append

    def draw(x, y, ch, color):
        ix, iy = int(round(x)), int(round(y))
        if 0 <= ix < cols and 0 <= iy < rows:
            put(f"\x1b[{iy + 1};{ix + 1}H{_fg(color)}{ch}")

    # Subtle ambient background stars/ink motes
    for sx, sy, phase in state["motes"]:
        tw = 0.5 + 0.5 * math.sin(frame_t * 1.4 + phase)
        if tw > 0.45:
            draw(sx % cols, sy % rows, "·", _lerp(bg, faint, tw * 0.85))

    if effect == "beams":
        # Horizontal & vertical glowing beams sweep through and illuminate glyphs
        sweep_x = -8 + (cols + 16) * _ease_out_cubic(min(1.0, progress / 0.58))
        sweep_y = -4 + (rows + 8) * _ease_out_cubic(min(1.0, max(0.0, (progress - 0.14) / 0.55)))
        if progress < 0.65:
            for r in range(rows):
                if 0 <= int(sweep_x) < cols:
                    draw(sweep_x, r, "│", _lerp(bg, accent, 0.35))
            for c in range(0, cols, 2):
                if 0 <= int(sweep_y) < rows:
                    draw(c, sweep_y, "─", _lerp(bg, accent, 0.28))
        for c, r, ch, is_acc in cells:
            x, y = ox + c, oy + r
            hit_x = sweep_x - x
            hit_y = sweep_y - y
            if hit_x < 0 and hit_y < 0:
                continue
            heat = max(0.0, 1.0 - max(0.0, hit_x) / 14.0) if hit_x >= 0 else 0.0
            heat = max(heat, max(0.0, 1.0 - max(0.0, hit_y) / 7.0) if hit_y >= 0 else 0.0)
            base = accent if is_acc else _lerp(bright, text, r / max(1, art_h - 1))
            col = _lerp(base, accent if not is_acc else bright, min(1.0, heat * 0.9))
            draw(x, y, ch, col)

    elif effect == "rain":
        # Ink-rain drops lock into each cell with an accent flash
        for idx, (c, r, ch, is_acc) in enumerate(cells):
            delay, speed = state["seeds"][idx]
            local_t = (progress - delay * 0.42) / max(0.18, 0.45 * speed)
            if local_t <= 0.0:
                continue
            tx, ty = ox + c, oy + r
            if local_t < 1.0:
                y = _ease_out_cubic(local_t) * (ty + 4) - 4
                glyph = RAIN_GLYPHS[(idx + int(frame_t * 14)) % len(RAIN_GLYPHS)]
                draw(tx, y, glyph, _lerp(dim, accent, local_t))
                if y - 1 >= 0:
                    draw(tx, y - 1, "·", _lerp(bg, dim, 0.55))
            else:
                settle = min(1.0, (local_t - 1.0) * 3.5)
                base = accent if is_acc else _lerp(bright, text, r / max(1, art_h - 1))
                col = _lerp(accent if not is_acc else bright, base, settle)
                draw(tx, ty, ch, col)

    elif effect == "waves":
        # Continuous diagonal chromatic waves rippling across Skuld
        fade_in = _ease_out_cubic(min(1.0, progress / 0.16))
        for c, r, ch, is_acc in cells:
            x, y = ox + c, oy + r
            w1 = 0.5 + 0.5 * math.sin(c * 0.22 + r * 0.45 - frame_t * 3.6)
            w2 = 0.5 + 0.5 * math.cos(c * 0.14 - r * 0.35 + frame_t * 2.2)
            dy = round(math.sin(c * 0.25 - frame_t * 3.2) * (0.45 if progress < 0.85 else 0.0))
            if is_acc:
                col = _lerp(accent, bright, w1 * 0.45)
            else:
                mid = _lerp(text, ok, w2 * 0.35)
                col = _lerp(mid, accent, max(0.0, (w1 - 0.55) / 0.45) * 0.85)
            draw(x, y + dy, ch, _lerp(bg, col, fade_in))

    elif effect == "decrypt":
        # Column-by-column cipher resolution with bright accent scan cursor
        for idx, (c, r, ch, is_acc) in enumerate(cells):
            tx, ty = ox + c, oy + r
            thresh = (c / max(1, art_w)) * 0.58 + state["seeds"][idx][0] * 0.14
            if progress < thresh - 0.16:
                continue
            if progress < thresh:
                g = CIPHER_GLYPHS[(idx * 7 + int(frame_t * 22)) % len(CIPHER_GLYPHS)]
                hot = max(0.0, 1.0 - (thresh - progress) / 0.16)
                draw(tx, ty, g, _lerp(dim, accent, hot))
            else:
                cool = min(1.0, (progress - thresh) / 0.18)
                base = accent if is_acc else _lerp(bright, text, r / max(1, art_h - 1))
                draw(tx, ty, ch, _lerp(accent if not is_acc else bright, base, cool))

    elif effect == "pour":
        # Alternating top/bottom column ink pour with cubic ease-out
        for idx, (c, r, ch, is_acc) in enumerate(cells):
            tx, ty = ox + c, oy + r
            col_delay = (c / max(1, art_w)) * 0.42 + (r / max(1, art_h)) * 0.08
            local_t = (progress - col_delay) / 0.32
            if local_t <= 0.0:
                continue
            start_y = -2 if (c % 2 == 0) else rows + 1
            e = _ease_out_cubic(min(1.0, local_t))
            y = start_y + (ty - start_y) * e
            base = accent if is_acc else _lerp(bright, text, r / max(1, art_h - 1))
            col = _lerp(accent, base, e) if not is_acc else _lerp(warn, accent, e)
            draw(tx, y, ch, col)

    else:  # "orbit"
        # Orbital spiral converge into center with gentle breathing blink hold
        cx, cy = cols * 0.5, rows * 0.5
        blink = 1.0 if (progress > 0.72 and 0.84 < progress < 0.88) else 0.0
        for idx, (c, r, ch, is_acc) in enumerate(cells):
            tx, ty = ox + c, oy + r
            delay, radius_scale = state["seeds"][idx]
            local_t = (progress - delay * 0.22) / 0.48
            if local_t <= 0.0:
                continue
            e = _ease_out_cubic(min(1.0, local_t))
            angle = (1.0 - e) * (3.6 + delay * 2.5) + math.atan2(ty - cy, tx - cx)
            rad = (1.0 - e) * (min(cols * 0.42, rows * 0.85) * (0.55 + 0.5 * radius_scale))
            x = tx + math.cos(angle) * rad
            y = ty + math.sin(angle) * rad * 0.52
            if is_acc and blink:
                draw(tx, ty, ch, _lerp(accent, bright, 0.7))
                continue
            base = accent if is_acc else _lerp(bright, text, r / max(1, art_h - 1))
            col = _lerp(dim if not is_acc else warn, base, e)
            draw(x, y, ch, col)

    # Subtle bottom-center status hint (ultra-low contrast)
    hint = f"skuld · {effect}"
    hx = max(0, (cols - len(hint)) // 2)
    hy = rows - 2
    if hy > oy + art_h + 1:
        put(f"\x1b[{hy + 1};{hx + 1}H{_fg(faint)}{hint}")

    put("\x1b[0m\x1b[?2026l")
    return "".join(buf)


def run_inline(effect=None, max_frames=None, watch_mouse=True):
    """Run the animated screensaver loop inside the current terminal."""
    pal = _load_palette()
    lines, has_markers = _load_art()
    art_w, art_h, cells = _parse_art(lines, has_markers)
    if not cells:
        return 0

    stop = False
    def _sig(_s, _f):
        nonlocal stop
        stop = True

    signal.signal(signal.SIGTERM, _sig)
    signal.signal(signal.SIGINT, _sig)

    rng = random.Random(42 if max_frames else None)
    order = [effect] if effect else list(EFFECTS)
    if not effect and not max_frames:
        rng.shuffle(order)

    is_tty = sys.stdin.isatty() and sys.stdout.isatty() and not max_frames
    old_tty = None
    if is_tty:
        try:
            old_tty = termios.tcgetattr(sys.stdin.fileno())
            tty.setcbreak(sys.stdin.fileno())
        except termios.error:
            old_tty = None

    PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not max_frames:
        try:
            PID_FILE.write_text(f"{os.getpid()}\n")
        except OSError:
            pass

    init_cursor = _cursor_pos() if (watch_mouse and not max_frames) else None
    launch_time = time.monotonic()
    last_cursor_check = launch_time

    out = sys.stdout
    try:
        if not max_frames:
            out.write("\x1b[?1049h\x1b[?25l")
            out.flush()

        eff_idx = 0
        frame_count = 0
        effect_duration = 7.5
        fps = 30.0
        dt = 1.0 / fps

        while not stop:
            cur_eff = order[eff_idx % len(order)]
            eff_idx += 1
            size = shutil.get_terminal_size((100, 32))
            cols, rows = max(40, size.columns), max(14, size.lines)
            state = {
                "seeds": [(rng.random(), 0.7 + rng.random() * 0.6) for _ in cells],
                "motes": [(rng.randrange(cols), rng.randrange(rows), rng.random() * 6.28) for _ in range(28)],
            }
            t0 = time.monotonic()
            while not stop:
                now = time.monotonic()
                elapsed = (frame_count * dt) if max_frames else (now - t0)
                if elapsed >= effect_duration and not max_frames:
                    break

                size = shutil.get_terminal_size((100, 32))
                cols, rows = max(40, size.columns), max(14, size.lines)
                frame = _render_effect_frame(cur_eff, elapsed, effect_duration, cols, rows, art_w, art_h, cells, pal, state)
                out.write(frame)
                out.flush()
                frame_count += 1

                if max_frames and frame_count >= max_frames:
                    return 0

                # Keypress dismissal
                if is_tty:
                    rlist, _, _ = select.select([sys.stdin], [], [], dt)
                    if rlist:
                        try:
                            os.read(sys.stdin.fileno(), 64)
                        except OSError:
                            pass
                        stop = True
                        break
                else:
                    time.sleep(dt)

                # Mouse movement dismissal (after 0.9s launch grace window)
                if init_cursor and (now - launch_time) > 0.9 and (now - last_cursor_check) > 0.12:
                    last_cursor_check = now
                    pos = _cursor_pos()
                    if pos and (abs(pos[0] - init_cursor[0]) + abs(pos[1] - init_cursor[1])) > 14:
                        stop = True
                        break
    finally:
        if not max_frames:
            out.write("\x1b[0m\x1b[?25h\x1b[?1049l")
            out.flush()
        if old_tty is not None:
            try:
                termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, old_tty)
            except termios.error:
                pass
        if not max_frames and PID_FILE.is_file():
            try:
                if PID_FILE.read_text().strip() == str(os.getpid()):
                    PID_FILE.unlink(missing_ok=True)
            except OSError:
                pass
    return 0


def stop_screensaver():
    """Stop any running Skuld screensaver window or process."""
    stopped = False
    if PID_FILE.is_file():
        try:
            pid = int(PID_FILE.read_text().strip())
            os.kill(pid, signal.SIGTERM)
            stopped = True
        except (ValueError, ProcessLookupError, OSError):
            pass
        PID_FILE.unlink(missing_ok=True)
    for pid, cmd in procs("ghostty").items():
        if any(WIN_CLASS in arg for arg in cmd):
            try:
                os.kill(pid, signal.SIGTERM)
                stopped = True
            except OSError:
                pass
    return stopped


def is_running():
    for _pid, cmd in procs("ghostty").items():
        if any(WIN_CLASS in arg for arg in cmd):
            return True
    if PID_FILE.is_file():
        try:
            os.kill(int(PID_FILE.read_text().strip()), 0)
            return True
        except (ValueError, OSError):
            PID_FILE.unlink(missing_ok=True)
    return False


def launch_screensaver(effect=None, idle=False):
    """Launch the animated screensaver inside a fullscreen borderless Ghostty window."""
    if is_running():
        return 0
    if idle:
        if procs("hyprlock") or _media_playing():
            return 0
    skuld_bin = shutil.which("skuld") or str(Path(__file__).resolve().parent.parent / "skuld")
    runner = [skuld_bin, "screensaver", "start", "--run"]
    if effect:
        runner += ["--effect", effect]
    if shutil.which("ghostty") and os.environ.get("WAYLAND_DISPLAY"):
        spawn([
            "ghostty",
            f"--class={WIN_CLASS}",
            "--window-decoration=false",
            "--fullscreen=true",
            "--cursor-opacity=0",
            "--background-opacity=1",
            "--font-size=16",
            "--confirm-close-surface=false",
            "-e", *runner,
        ])
        return 0
    return run_inline(effect=effect, watch_mouse=False)


def cmd_screensaver(args):
    action = getattr(args, "action", "start") or "start"
    effect = getattr(args, "effect", None)

    if action == "list":
        for name in EFFECTS:
            print(name)
        return 0
    if action == "stop":
        stop_screensaver()
        return 0
    if action == "menu":
        items = [("Random  ·  cycle all effects", "media-playlist-shuffle", None)] + [
            (f"{e}  ·  animated effect", "preferences-desktop-screensaver", e) for e in EFFECTS
        ]
        choice = fuzzel("screensaver  ", "Choose an effect...", [(l, i) for l, i, _ in items])
        if not choice:
            return 0
        chosen = dict((l, e) for l, _, e in items).get(choice)
        return launch_screensaver(effect=chosen)
    if getattr(args, "run", False) or getattr(args, "inline", False):
        return run_inline(
            effect=effect,
            max_frames=getattr(args, "frames", None),
            watch_mouse=not getattr(args, "inline", False),
        )
    return launch_screensaver(effect=effect, idle=getattr(args, "idle", False))
