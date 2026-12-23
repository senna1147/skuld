#!/usr/bin/env bash
# Ghostty reads config-file includes after the file that names them, so a setting written in
# ~/.config/ghostty/config lost to the Skuld one. Move those settings to personal.conf and
# include it last. Comments and the user's other includes stay where they are.
set -euo pipefail

dir=${XDG_CONFIG_HOME:-$HOME/.config}/ghostty
config=$dir/config personal=$dir/personal.conf
[[ -f $config ]] || exit 0
grep -qE '^[[:space:]]*config-file[[:space:]]*=.*skuld/ghostty/config' "$config" || exit 0
grep -qE '^[[:space:]]*config-file[[:space:]]*=.*personal\.conf' "$config" && exit 0

setting='^[[:space:]]*[^#[:space:]]'
include='^[[:space:]]*config-file[[:space:]]*='
own=$(grep -E "$setting" "$config" | grep -vE "$include" || true)
if [[ -n $own ]]; then
    # what is already in personal.conf stays last, so it still wins
    old=$(cat "$personal" 2>/dev/null || true)
    printf '%s\n' "$own" ${old:+"$old"} > "$personal"
fi
kept=$(grep -vE "$setting" "$config" |
    grep -vF -e 'Your Ghostty config. Skuld defaults' -e 'anything you set after this line wins.' || true)
includes=$(grep -E "$include" "$config")
printf '%s\n' ${kept:+"$kept"} "$includes" \
    '# Your own settings go in personal.conf: it is read last, so they win.' \
    'config-file = ?personal.conf' > "$config"
[[ -z $own ]] || printf 'skuld: your Ghostty settings are now in %s\n' "$personal"
