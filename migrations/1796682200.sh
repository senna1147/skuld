#!/usr/bin/env bash
# The browser is now a choice (`skuld browser set`) instead of Firefox in skuld-desktop.
# Keep Firefox as this machine's browser when it is the one installed, and say how to keep
# pacman from treating it as an orphan now that skuld-desktop no longer depends on it.
set -euo pipefail

choice=${XDG_CONFIG_HOME:-$HOME/.config}/skuld/browser
[[ -e $choice ]] && exit 0
command -v firefox >/dev/null || exit 0

"${SKULD_PATH:?}/bin/skuld" browser set firefox
if pacman -Qqdt 2>/dev/null | grep -qx firefox; then
    printf 'skuld: firefox is no longer a dependency of skuld-desktop. To keep it out of\n'
    printf '       orphan clean-ups, run: sudo pacman -D --asexplicit firefox\n'
fi
