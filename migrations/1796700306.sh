#!/usr/bin/env bash
# Luciole is now the default file manager (replacing Thunar in skuld-desktop) and the
# xdg-desktop-portal FileChooser backend. Seed hyprland-portals.conf when absent, point
# inode/directory at Luciole when unset or still Thunar, and note how to handle Thunar
# if pacman now reports it as an orphan.
set -euo pipefail

cfg=${XDG_CONFIG_HOME:-$HOME/.config}
portal_src=${SKULD_PATH:?}/config/xdg-desktop-portal/hyprland-portals.conf
portal_dst=$cfg/xdg-desktop-portal/hyprland-portals.conf

if [[ ! -e $portal_dst && -f $portal_src ]]; then
    mkdir -p "$(dirname "$portal_dst")"
    cp -P "$portal_src" "$portal_dst"
    printf 'skuld: seeded %s\n' "$portal_dst"
fi

if command -v luciole >/dev/null; then
    python3 - "$cfg/mimeapps.list" "dev.noctalia.luciole.desktop" <<'PY'
import sys
from pathlib import Path

path, desktop = Path(sys.argv[1]), sys.argv[2]
lines = path.read_text().splitlines() if path.is_file() else []
out, section, done, changed = [], None, False, False
for line in lines:
    stripped = line.strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        if section == "[Default Applications]" and not done:
            out.append(f"inode/directory={desktop}")
            done = changed = True
        section = stripped
    elif section == "[Default Applications]" and stripped.split("=", 1)[0] == "inode/directory":
        val = stripped.split("=", 1)[1].strip()
        if val in ("", "thunar.desktop", "Thunar.desktop"):
            out.append(f"inode/directory={desktop}")
            changed = True
        else:
            out.append(line)
        done = True
        continue
    out.append(line)
if not done:
    if section == "[Default Applications]":
        out.append(f"inode/directory={desktop}")
    else:
        if out and out[-1].strip():
            out.append("")
        out.append("[Default Applications]")
        out.append(f"inode/directory={desktop}")
    changed = True
if changed:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(out) + "\n")
    print(f"skuld: default folder handler set to {desktop} in {path}")
PY
fi

if command -v pacman >/dev/null && pacman -Qqdt 2>/dev/null | grep -qx thunar; then
    printf 'skuld: thunar is no longer a dependency of skuld-desktop (Luciole is the new default).\n'
    printf '       To keep it: sudo pacman -D --asexplicit thunar  |  To remove: sudo pacman -Rns thunar\n'
fi
