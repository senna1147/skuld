#!/usr/bin/env bash
# Smoke test: run the CLI against this checkout in a throwaway home. Touches nothing outside
# a temp dir and never talks to a running desktop. Usage: test/smoke.sh
set -euo pipefail
root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
home=$(mktemp -d)
trap 'rm -rf "$home"' EXIT
mkdir -p "$home/.config/skuld" "$home/.config/hypr"
cp "$root/config/hypr/hyprland.lua" "$home/.config/hypr/"
printf 'weather\nclipboard\n' > "$home/.config/skuld/plugins.txt"

skuld() {
    env -u WAYLAND_DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE \
        HOME="$home" SKULD_PATH="$root" XDG_CONFIG_HOME="$home/.config" \
        XDG_STATE_HOME="$home/.local/state" XDG_DATA_HOME="$home/.local/share" \
        XDG_CACHE_HOME="$home/.cache" "${SKULD_BIN:-$root/bin/skuld}" "$@"
}

python3 -m py_compile "$root/bin/skuld"
find "$root" -name '*.sh' -not -path '*/vendor/*' -not -path '*/iso/out/*' -not -path '*/pkg/out/*' -print0 | xargs -0 -n1 bash -n
bash -n "$root/iso/profile/airootfs/usr/local/bin/skuld-install"
bash -n "$root/pkg/skuld-system/files/skuld-snapshot"
bash -n "$root/pkg/skuld-system/files/grub-single-entry"
bash -n "$root/pkg/skuld-keyring/skuld-keyring.install"
bash -n "$root/pkg/skuld-system/skuld-system.install"
skuld version
for theme in $(skuld theme list | awk '{print $2}'); do
    echo "$theme" > "$home/.config/skuld/theme"
    skuld apply --no-reload > /dev/null
    skuld doctor > /dev/null || { echo "doctor failed for theme $theme"; skuld doctor; exit 1; }
    python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$home/.local/state/skuld/theme.json"
    python3 -c 'import sys,tomllib; d=tomllib.loads(open(sys.argv[1]).read()); assert "colors" in d and "primary" in d["colors"] and "surface" in d["colors"]' "$home/.local/state/skuld/luciole/colors.toml"
    # every generated bar config must be valid JSON once the header comment is dropped
    for f in "$home"/.local/state/skuld/waybar/*.jsonc; do tail -n +2 "$f" | python3 -c 'import json,sys; json.load(sys.stdin)'; done
done
# HD topbar/emblem PNG and truecolor ASCII fastfetch logo generated from active theme
[ -s "$home/.local/state/skuld/fastfetch/logo.svg" ] || { echo "fastfetch logo.svg missing"; exit 1; }
[ -s "$home/.local/state/skuld/fastfetch/logo.txt" ] || { echo "fastfetch logo.txt missing"; exit 1; }
if command -v rsvg-convert > /dev/null || command -v magick > /dev/null; then
    [ -s "$home/.local/state/skuld/fastfetch/logo.png" ] || { echo "fastfetch logo.png missing"; exit 1; }
    python3 -c 'import sys; b=open(sys.argv[1],"rb").read(8); assert b==b"\x89PNG\r\n\x1a\n", b' "$home/.local/state/skuld/fastfetch/logo.png"
fi
# animated screensaver: every effect renders cleanly in headless mode
[ "$(skuld screensaver list | wc -l)" -ge 6 ] || { echo "screensaver list missing effects"; exit 1; }
for eff in $(skuld screensaver list); do
    out=$(skuld screensaver start --inline --effect "$eff" --frames 2)
    [ -n "$out" ] || { echo "screensaver effect $eff produced no output"; exit 1; }
done
# every shape under one palette, then back to the shape each theme comes with
echo nord > "$home/.config/skuld/theme"
for shape in $(skuld theme shape | awk '/^[●○]/ {print $2}'); do
    skuld theme shape "$shape" > /dev/null
    python3 -c 'import json,sys; assert json.load(open(sys.argv[1]))["shape"] == sys.argv[2]' \
        "$home/.local/state/skuld/theme.json" "$shape" || { echo "shape $shape not applied"; exit 1; }
    skuld doctor > /dev/null || { echo "doctor failed for shape $shape"; skuld doctor; exit 1; }
done
skuld theme shape auto > /dev/null
# rapid wallpaper switching (Super+W bursts): locking, debounce, 4K PNG cache, no re-send
echo wallpaper > "$home/.config/skuld/theme"
mkdir -p "$home/.config/skuld/wallpapers/wallpaper"
if command -v magick > /dev/null; then
    magick -size 320x180 xc:'#1e3a8a' "$home/.config/skuld/wallpapers/wallpaper/01-blue.jpg"
    magick -size 320x180 xc:'#7f1d1d' "$home/.config/skuld/wallpapers/wallpaper/02-red.jpg"
    magick -size 320x180 xc:'#14532d' "$home/.config/skuld/wallpapers/wallpaper/03-green.jpg"
    magick -size 320x180 xc:'#581c87' "$home/.config/skuld/wallpapers/wallpaper/04-purple.jpg"
    magick -size 4200x2400 xc:'#78350f' "$home/.config/skuld/wallpapers/wallpaper/05-amber.jpg"
else
    python3 - "$home/.config/skuld/wallpapers/wallpaper" << 'PY'
import base64, sys
from pathlib import Path
# minimal valid 1x1 PNG
png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=")
d = Path(sys.argv[1])
for name in ("01-blue.png", "02-red.png", "03-green.png", "04-purple.png", "05-amber.png"):
    (d / name).write_bytes(png)
PY
fi
skuld apply --no-reload > /dev/null
# fire 4 concurrent `wallpaper next` switches (01 -> 05) and ensure none are dropped or corrupted
for _ in 1 2 3 4; do
    skuld wallpaper next &
done
wait
python3 - "$home" << 'PY'
import json, os, sys
from pathlib import Path

home = Path(sys.argv[1])
state = home / ".local/state/skuld"
walls = json.loads((state / "wallpapers.json").read_text())
pending = json.loads((state / "wallpaper.pending").read_text())
theme = json.loads((state / "theme.json").read_text())
chosen = Path(walls["wallpaper"]).resolve()
expected = sorted((home / ".config/skuld/wallpapers/wallpaper").iterdir())[4].resolve()
assert chosen == expected, f"expected {expected}, got {chosen}"
assert pending["seq"] == 4, f"expected seq 4, got {pending}"
assert Path(theme["palette_from"]).resolve() == chosen, f"theme palette out of sync: {theme['palette_from']} vs {chosen}"
lock_png = state / "wallpaper.png"
assert lock_png.is_symlink() and lock_png.resolve().is_file(), "wallpaper.png symlink missing"
PY
if command -v magick > /dev/null; then
    read -r w h < <(magick identify -format '%w %h\n' "$home/.local/state/skuld/wallpaper.png")
    [ "$w" -le 3840 ] && [ "$h" -le 2160 ] || { echo "lock PNG exceeded 4K: ${w}x${h}"; exit 1; }
fi
skuld doctor > /dev/null || { echo "doctor failed after rapid wallpaper switches"; skuld doctor; exit 1; }
# debounce consolidates rapid switches into a single apply, and _display_image skips already-shown image
(
    export HOME="$home" SKULD_PATH="$root" XDG_CONFIG_HOME="$home/.config" \
        XDG_STATE_HOME="$home/.local/state" XDG_DATA_HOME="$home/.local/share" \
        XDG_CACHE_HOME="$home/.cache"
    unset WAYLAND_DISPLAY HYPRLAND_INSTANCE_SIGNATURE
    mkdir -p "$home/fakebin"
    cat > "$home/fakebin/awww" << 'FAKE'
#!/usr/bin/env bash
state_file="${FAKE_AWWW_STATE:?}"
log_file="${FAKE_AWWW_LOG:?}"
case "${1:-}" in
    query)
        [ -f "$state_file" ] && echo ": TEST-1: 1920x1080, scale: 1, currently displaying: image: $(cat "$state_file")"
        ;;
    img)
        printf '%s\n' "$2" >> "$log_file"
        printf '%s' "$2" > "$state_file"
        ;;
esac
FAKE
    printf '#!/usr/bin/env bash\nexit 0\n' > "$home/fakebin/awww-daemon"
    chmod +x "$home/fakebin/awww" "$home/fakebin/awww-daemon"
    PATH="$home/fakebin:$PATH" FAKE_AWWW_STATE="$home/awww.cur" FAKE_AWWW_LOG="$home/awww.log" \
    python3 - "$root/bin" "$home" << 'PY'
import sys, threading, time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
home = Path(sys.argv[2])
import skuld_cli.themes as themes
import skuld_cli.apply as apply_mod

# avoid touching any live session processes during test
themes.procs = lambda _name: {99999: ["awww-daemon"]} if _name == "awww-daemon" else {}

imgs = sorted((home / ".config/skuld/wallpapers/wallpaper").iterdir())
assert len(imgs) >= 4
# 1) _display_image sends once, then skips when already displayed
assert themes._display_image(imgs[0], transition=False)
assert themes._display_image(imgs[0], transition=False)
log = (home / "awww.log").read_text().splitlines()
assert len(log) == 1 and Path(log[0]).resolve() == imgs[0].resolve(), f"unexpected awww log: {log}"

# 2) wallpaper_settle debounces rapid updates so apply runs once for the final image
calls = []
orig_apply = apply_mod.apply
def fake_apply(*args, **kwargs):
    calls.append(themes.wallpaper_state().get("wallpaper"))
    return orig_apply(reload=False, silent=True)
apply_mod.apply = fake_apply

themes._record_wallpaper(imgs[1], remember="wallpaper")
t = threading.Thread(target=themes.wallpaper_settle, kwargs={"debounce": 0.15})
t.start()
time.sleep(0.05)
themes._record_wallpaper(imgs[2], remember="wallpaper")
time.sleep(0.05)
themes._record_wallpaper(imgs[3], remember="wallpaper")
t.join(timeout=10)
assert not t.is_alive(), "wallpaper_settle timed out"
assert len(calls) == 1 and Path(calls[0]).resolve() == imgs[3].resolve(), f"expected 1 debounced apply on {imgs[3]}, got {calls}"
PY
)
rm -rf "$home/.config/skuld/wallpapers/wallpaper" "$home/fakebin" "$home/awww.cur" "$home/awww.log"
echo nord > "$home/.config/skuld/theme"
skuld apply --no-reload > /dev/null
for plugin in $(skuld plugin list | awk '{print $2}'); do
    grep -qx "$plugin" "$home/.config/skuld/plugins.txt" || skuld plugin add "$plugin" --no-reload < /dev/null > /dev/null
done
# every generated bar config must remain valid JSON with all built-in plugins enabled
for f in "$home"/.local/state/skuld/waybar/*.jsonc; do tail -n +2 "$f" | python3 -c 'import json,sys; json.load(sys.stdin)'; done
# doctor must report no structural problems (only missing optional host packages are tolerated)
skuld doctor > "$home/doctor.all.out" 2>&1 || true
if grep '^✗ ' "$home/doctor.all.out" | grep -qv ': missing packages '; then
    echo "doctor failed with every plugin enabled"; cat "$home/doctor.all.out"; exit 1
fi
if command -v Hyprland > /dev/null; then
    mkdir -p "$home/run" && chmod 700 "$home/run"
    HOME="$home" SKULD_PATH="$root" XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-$home/run}" \
        Hyprland --verify-config -c "$home/.config/hypr/hyprland.lua" 2>&1 | grep -q 'config ok' \
        || { echo "Hyprland rejected config with all built-in plugins enabled"; exit 1; }
fi
# disable plugins whose optional packages are absent on this host so strict doctor checks stay meaningful
for plugin in $(grep '^✗ plugin ' "$home/doctor.all.out" | sed -n "s/^✗ plugin '\([^']*\)': missing packages .*/\1/p"); do
    skuld plugin remove "$plugin" --no-reload > /dev/null
done
skuld doctor > /dev/null || { echo "doctor failed after pruning host-missing optional plugins"; skuld doctor; exit 1; }
# doctor finds an undefined name without running it (the bug that once broke login)
rm -rf "$home/broken" && mkdir -p "$home/broken" && cp -r "$root/bin" "$home/broken/"
printf '\ndef _probe():\n    return in_session()\n' >> "$home/broken/bin/skuld_cli/themes.py"
if SKULD_BIN="$home/broken/bin/skuld" skuld doctor > "$home/doctor.out" 2>&1; then echo "doctor missed an undefined name"; exit 1; fi
grep -q "'in_session', which is not defined" "$home/doctor.out"
# a failing login step is logged, and doctor reports it
( export HOME="$home" SKULD_PATH="$root" XDG_CONFIG_HOME="$home/.config" XDG_STATE_HOME="$home/.local/state" \
    XDG_DATA_HOME="$home/.local/share" XDG_CACHE_HOME="$home/.cache"
  python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); from skuld_cli.apply import logged; logged("probe", lambda: 1 / 0)' "$root/bin" )
grep -q 'ZeroDivisionError' "$home/.local/state/skuld/session.log"
if skuld doctor > /dev/null 2>&1; then echo "doctor ignored a failed login step"; exit 1; fi
rm -f "$home/.local/state/skuld/session.log"
# personal.conf is the last Ghostty include, and an older config has its settings moved there
tail -n1 "$root/config/ghostty/config" | grep -qx 'config-file = ?personal.conf'
gt=$home/.config/ghostty
mkdir -p "$gt"
printf '%s\n' 'config-file = ?~/.local/state/skuld/ghostty/config' 'font-size = 20' > "$gt/config"
for _ in 1 2; do
    HOME="$home" XDG_CONFIG_HOME="$home/.config" bash -euo pipefail "$root/migrations/1797405821.sh" > /dev/null
    [ "$(cat "$gt/personal.conf")" = 'font-size = 20' ]
    [ "$(tail -n1 "$gt/config")" = 'config-file = ?personal.conf' ]
    ! grep -q '^font-size' "$gt/config"
done
skuld migrate --seed
[ -z "$(skuld migrate --pending)" ]
# update indicator: git checkout behind/synced/ahead and pacman version comparison (all offline)
(
    git init -q --bare "$home/upstream.git"
    git init -q -b main "$home/checkout"
    git -C "$home/checkout" config user.name test
    git -C "$home/checkout" config user.email test@example.com
    echo "0.2.0" > "$home/checkout/version"
    git -C "$home/checkout" add version && git -C "$home/checkout" commit -q --no-verify -m init
    git -C "$home/checkout" remote add origin "$home/upstream.git"
    git -C "$home/checkout" push -q --no-verify -u origin main
    git -C "$home/upstream.git" symbolic-ref HEAD refs/heads/main

    check_update() {
        env -u WAYLAND_DISPLAY -u HYPRLAND_INSTANCE_SIGNATURE \
            HOME="$home" SKULD_PATH="$home/checkout" XDG_CONFIG_HOME="$home/.config" \
            XDG_STATE_HOME="$home/.local/state" XDG_DATA_HOME="$home/.local/share" \
            XDG_CACHE_HOME="$home/.cache" "${SKULD_BIN:-$root/bin/skuld}" update --check
    }

    # 1) up to date -> empty JSON
    out=$(check_update)
    python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d["text"]=="" and d["class"]=="empty", d' "$out"

    # 2) upstream advances -> available JSON
    git clone -q "$home/upstream.git" "$home/other"
    git -C "$home/other" config user.name test
    git -C "$home/other" config user.email test@example.com
    echo "0.3.0" > "$home/other/version"
    git -C "$home/other" add version && git -C "$home/other" commit -q --no-verify -m bump
    git -C "$home/other" push -q --no-verify origin main
    rm -f "$home/.cache/skuld/update-check.json"
    out=$(check_update)
    python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d["text"] and d["class"]=="available" and "skuld update" in d["tooltip"], d' "$out"

    # 3) local checkout ahead of upstream -> no false positive
    git -C "$home/checkout" pull -q --ff-only
    echo "0.3.1" > "$home/checkout/version"
    git -C "$home/checkout" add version && git -C "$home/checkout" commit -q --no-verify -m local
    rm -f "$home/.cache/skuld/update-check.json"
    out=$(check_update)
    python3 -c 'import json,sys; d=json.loads(sys.argv[1]); assert d["text"]=="" and d["class"]=="empty", d' "$out"

    # 4) package version comparison
    python3 - "$root/bin" << 'PY'
import sys
sys.path.insert(0, sys.argv[1])
from skuld_cli.system import _vercmp, update_waybar_payload
assert _vercmp("0.3.0.r50-1", "0.2.0.r35-1") > 0
assert _vercmp("0.3.0.r50-1", "0.3.0.r50-1") == 0
assert _vercmp("0.2.0.r49-1", "0.3.0.r50-1") < 0
p = update_waybar_payload({"available": True, "current": "0.2.0.r35-1", "latest": "0.3.0.r50-1"})
assert p["class"] == "available" and "0.3.0.r50-1" in p["tooltip"]
PY
)
rm -rf "$home/upstream.git" "$home/checkout" "$home/other" "$home/.cache/skuld/update-check.json"
if command -v Hyprland > /dev/null; then
    mkdir -p "$home/run" && chmod 700 "$home/run"
    HOME="$home" SKULD_PATH="$root" XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-$home/run}" \
        Hyprland --verify-config -c "$home/.config/hypr/hyprland.lua" 2>&1 | grep -q 'config ok' \
        || { echo "Hyprland rejected the default config"; exit 1; }
fi
# optional apps and agents: the catalogue parses, and `agents` writes the skuld skill
# (and nothing ArtCraft-related when no app is installed) without touching the real home
[ "$(skuld artcraft list | wc -l)" -ge 10 ]
if skuld artcraft add no-such-app 2> /dev/null; then echo "artcraft accepted an unknown app"; exit 1; fi
# the recommended-apps catalogue: every category is there and every advertised app parses
skuld apps list | grep -q '^Creative:' || { echo "apps list has no Creative category"; exit 1; }
for app in ArtCraft Launcher 'Claude Code' Codex ChatGPT OpenCode Antigravity Discord Docker Spotify Brave \
    'Visual Studio Code' Blender; do
    skuld apps list | grep -qF "$app" || { echo "apps list is missing: $app"; exit 1; }
done
if skuld apps add no-such-app 2> /dev/null; then echo "apps accepted an unknown app"; exit 1; fi
env -u CLAUDE_CONFIG_DIR PATH="/usr/bin:/bin" HOME="$home" SKULD_PATH="$root" "$root/bin/skuld" agents > /dev/null
[ -f "$home/.claude/skills/skuld/SKILL.md" ]

# Codex and Muse are set up when installed; the apps that need a working folder get one, an
# entry from an older Skuld without it is repaired, and the user's own entries are kept
agents_home=$home/agents-home
mkdir -p "$agents_home/bin" "$agents_home/.codex" "$agents_home/.config/muse"
for tool in anicraft-cli photocraft-cli muse codex; do
    printf '#!/usr/bin/env bash\nprintf "%%s\\n" "$*" >> "$HOME/%s.log"\n' "$tool" > "$agents_home/bin/$tool"
    chmod +x "$agents_home/bin/$tool"
done
printf '{"theme": "x", "mcpServers": {"anicraft": {"type": "stdio", "command": "anicraft-cli", "args": ["mcp"]}, "photocraft": {"command": "mine"}}}' \
    > "$agents_home/.claude.json"
printf '[mcp_servers.photocraft]\ncommand = "mine"\n' > "$agents_home/.codex/config.toml"
env -u CLAUDE_CONFIG_DIR -u CODEX_HOME -u XDG_CONFIG_HOME -u SKULD_CONFIG_DIR PATH="$agents_home/bin:/usr/bin:/bin" \
    HOME="$agents_home" SKULD_PATH="$root" "$root/bin/skuld" agents > /dev/null
python3 - "$agents_home" << 'PY'
import json, sys
from pathlib import Path

home = Path(sys.argv[1])
folder = home / "Documents/ArtCraft/Agents/AniCraft"
args = ["mcp", "--automation-read-root", str(folder), "--automation-write-root", str(folder)]
assert folder.is_dir()
claude = json.loads((home / ".claude.json").read_text())
assert claude["theme"] == "x" and claude["mcpServers"]["anicraft"]["args"] == args, claude
assert claude["mcpServers"]["photocraft"] == {"command": "mine"}, claude
muse = json.loads((home / ".config/muse/settings.json").read_text())
assert muse["mcpServers"]["anicraft"]["args"] == args and muse["schema_version"] == 1, muse
codex = (home / "codex.log").read_text().splitlines()
assert f"mcp add anicraft -- anicraft-cli {' '.join(args)}" in codex, codex
assert not any(line.startswith("mcp add photocraft") for line in codex), codex
assert (home / ".agents/skills/skuld/SKILL.md").is_file()
PY

# notifications start through the user unit (one daemon, not two), and directly without it;
# `update --system` upgrades packages before the checkout, a plain update leaves them alone
python3 - "$root" << 'PY'
import argparse, subprocess, sys
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1] + "/bin")
from skuld_cli import apply, system

def start(running, unit_works):
    calls = []
    apply.shutil = SimpleNamespace(which=lambda name: name)
    apply.procs = lambda name: {1: [name]} if running else {}
    apply.spawn = lambda cmd: calls.append(cmd)
    def quiet(cmd, **kw):
        calls.append(cmd)
        return SimpleNamespace(returncode=0 if unit_works else 4)
    apply.quiet = quiet
    apply.start_swaync()
    return calls

unit = ["systemctl", "--user", "start", "swaync.service"]
assert unit in start(False, True) and ["swaync"] not in start(False, True)
assert ["swaync"] in start(False, False)
assert start(True, True) == [["swaync-client", "-rs"]]

def update(flag):
    calls = []
    system.shutil = SimpleNamespace(which=lambda name: name if name in ("pacman", "yay") else None)
    system.subprocess = SimpleNamespace(DEVNULL=subprocess.DEVNULL, SubprocessError=subprocess.SubprocessError,
        run=lambda cmd, **kw: calls.append([c for c in cmd if c != "sudo"]) or SimpleNamespace(returncode=0))
    system.package_installed = lambda name: False
    system.refresh_update_indicator = lambda: None
    system.version = lambda: "test"
    system.ROOT = checkout
    system.cmd_update(argparse.Namespace(check=False, terminal=False, system=flag))
    return calls

import tempfile, pathlib
with tempfile.TemporaryDirectory() as tmp:
    checkout = pathlib.Path(tmp)
    (checkout / ".git").mkdir()
    full, plain = update(True), update(False)
pull = ["git", "-C", tmp, "pull", "--ff-only"]
assert full.index(["pacman", "-Syu"]) < full.index(["yay", "-Sua"]) < full.index(pull), full
assert pull in plain and ["pacman", "-Syu"] not in plain, plain
PY

# the terminal tools accept their generated themes
state=$home/.local/state/skuld
for f in lazygit/theme.yml delta/theme.gitconfig fzf/fzfrc tmux/theme.conf; do
    [ -s "$state/$f" ] || { echo "missing tool theme: $f"; exit 1; }
done
git config --file "$state/delta/theme.gitconfig" delta.plus-style > /dev/null
if [ -x /usr/bin/delta ]; then      # through the seeded git config, as a user sees it
    git init -q "$home/diff-repo"
    printf 'a\n' > "$home/diff-repo/x"
    git -C "$home/diff-repo" add x
    printf 'b\n' > "$home/diff-repo/x"
    HOME="$home" GIT_CONFIG_GLOBAL="$root/config/git/config" PAGER=cat LESS=FRX \
        script -qec "git -C '$home/diff-repo' diff" /dev/null < /dev/null > "$home/diff.out"
    grep -q '48;2;' "$home/diff.out" || { echo "git diff does not use the theme's colours"; cat "$home/diff.out"; exit 1; }
fi
if command -v fzf > /dev/null; then
    [ "$(echo a | env -u FZF_DEFAULT_OPTS FZF_DEFAULT_OPTS_FILE="$state/fzf/fzfrc" fzf -f a)" = a ] \
        || { echo "fzf rejected its theme"; exit 1; }
fi
if command -v tmux > /dev/null; then
    TMUX='' tmux -S "$home/tmux.sock" -f /dev/null new-session -d 'sleep 20' \; source-file "$state/tmux/theme.conf" \
        || { echo "tmux rejected its theme"; exit 1; }
    tmux -S "$home/tmux.sock" show -g status-style | grep -q '#' || { echo "tmux ignored its theme"; exit 1; }
    tmux -S "$home/tmux.sock" kill-server
fi

# the ai plugin: the menu lists only installed agents, and each opens in its own window
ai_home=$home/ai-home
mkdir -p "$ai_home/.local/bin" "$ai_home/Projects/demo" "$ai_home/tools"
for tool in bash cat find sort cut mkdir dirname git env; do ln -s "$(command -v "$tool")" "$ai_home/tools/$tool"; done
printf '#!/usr/bin/env bash\ncat > "$HOME/menu"\ncat "$HOME/answer"\n' > "$ai_home/.local/bin/fuzzel"
printf '#!/usr/bin/env bash\nprintf "%%s\\n" "$*" >> "$HOME/windows"\n' > "$ai_home/.local/bin/ghostty"
printf '#!/usr/bin/env bash\nshift\nexec "$@"\n' > "$ai_home/.local/bin/setsid"
printf '#!/usr/bin/env bash\n' | tee "$ai_home/.local/bin/muse" "$ai_home/.local/bin/codex" "$ai_home/.local/bin/notify-send" > /dev/null
chmod +x "$ai_home/.local/bin/"*
ai() { env -i HOME="$ai_home" PATH="$ai_home/tools" bash "$root/plugins/ai/bin/skuld-ai" "$@"; }
echo demo > "$ai_home/answer"; ai pick
[ "$(ai project)" = "$ai_home/Projects/demo" ] || { echo "skuld-ai did not record the project"; exit 1; }
echo "Muse Code" > "$ai_home/answer"; ai menu
grep -qx 'Codex' "$ai_home/menu" && ! grep -q 'Claude' "$ai_home/menu" \
    || { echo "skuld-ai menu does not match the installed agents"; cat "$ai_home/menu"; exit 1; }
grep -q -- "--working-directory=$ai_home/Projects/demo .* -C muse\$" "$ai_home/windows"
git -C "$ai_home/Projects/demo" init -q
git -C "$ai_home/Projects/demo" -c user.name=t -c user.email=t@example.com -c core.hooksPath=/dev/null \
    commit -q --allow-empty -m init
: > "$ai_home/windows"; ai all
[ "$(grep -o -- '--class=[^ ]*' "$ai_home/windows" | sort -u | wc -l)" = 2 ] \
    || { echo "skuld-ai all did not open one window per agent"; cat "$ai_home/windows"; exit 1; }

bash "$root/iso/profile/airootfs/usr/local/bin/skuld-install" --list-packages | grep -qx 'skuld-desktop' \
    || { echo "skuld-install --list-packages missing skuld-desktop"; exit 1; }
# the ISO installer: every disk mode and boot loader against a fake machine (no root, no
# real disk), and a real dry run over this machine's own disks when there are any
if ! bash "$root/test/installer-dry-run.sh" > "$home/installer.log" 2>&1; then
    echo "installer dry runs failed"; tail -20 "$home/installer.log"; exit 1
fi
if command -v lsblk > /dev/null; then
    disk=$(lsblk -dpbno NAME,SIZE 2> /dev/null | awk '$2 >= 17179869184 {print $1; exit}')
else
    disk=""
fi
if [ -n "$disk" ]; then
    conf=$home/skuld.conf
    printf 'KEYMAP=us\nTIMEZONE=UTC\nHOSTNAME=box\nUSERNAME=alice\nPASSWORD=pw\nENCRYPT=no\nLOCALE=pt_BR\nDOTFILES=\nAUTO_ERASE=yes\nMODE=erase\nDISK=%s\nBOOTLOADER=systemd-boot\n' \
        "$disk" > "$conf"
    SKULD_CONF="$conf" SKULD_FIRMWARE=uefi bash "$root/iso/profile/airootfs/usr/local/bin/skuld-install" --dry-run \
        < /dev/null > "$home/dry-run.log" 2>&1 || { echo "skuld-install dry run failed"; tail -5 "$home/dry-run.log"; exit 1; }
    grep -q 'skuld-snapshot create' "$home/dry-run.log" || { echo "skuld-install dry run did not take the first snapshot"; exit 1; }
    # BIOS + encryption + NVIDIA takes the other branches (BOOTLOADER appears twice: the
    # last line wins, which is the GRUB one).
    printf 'LUKS_PASSWORD=pw\nBOOTLOADER=grub\n' >> "$conf" && sed -i 's/^ENCRYPT=no/ENCRYPT=yes/' "$conf"
    SKULD_CONF="$conf" SKULD_FIRMWARE=bios SKULD_GPU="intel nvidia" bash "$root/iso/profile/airootfs/usr/local/bin/skuld-install" --dry-run \
        < /dev/null > "$home/dry-run.log" 2>&1 || { echo "skuld-install dry run (bios) failed"; tail -5 "$home/dry-run.log"; exit 1; }
    grep -q 'pacstrap .* grub .*nvidia-open' "$home/dry-run.log" || { echo "skuld-install dry run (bios) installs the wrong packages"; exit 1; }
fi
echo "smoke test passed"
