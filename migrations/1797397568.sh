#!/usr/bin/env bash
# agent-usage, radio and streamers are no longer built in. `skuld apply` stops at an enabled
# plugin it cannot find, so take them out of plugins.txt. A line with a git URL, or a copy in
# ~/.config/skuld/plugins or vendor/, still works and is left alone.
set -euo pipefail

user=${XDG_CONFIG_HOME:-$HOME/.config}/skuld
list=$user/plugins.txt
[[ -f $list ]] || exit 0

for name in agent-usage radio streamers; do
    if [[ -d $user/plugins/$name || -d ${SKULD_PATH:?}/vendor/$name ]]; then
        continue
    fi
    line="^[[:space:]]*$name[[:space:]]*(#.*)?\$"
    if grep -qE "$line" "$list"; then
        sed -i --follow-symlinks -E "/$line/d" "$list"
        printf 'skuld: the %s plugin was removed from Skuld and from %s\n' "$name" "$list"
    fi
done
