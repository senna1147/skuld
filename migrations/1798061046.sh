#!/usr/bin/env bash
# git and tmux now take the theme's colours through files in config/. Seed them only where
# there is no configuration yet. Then repair the MCP servers an older `skuld agents` wrote
# without the folder that some ArtCraft apps need to start.
set -euo pipefail

cfg=${XDG_CONFIG_HOME:-$HOME/.config}

seed() {   # seed <file under config/> <the other place the tool reads>
    if [[ -e $cfg/$1 || -L $cfg/$1 || -e $2 || -L $2 ]]; then
        return 0
    fi
    mkdir -p "$(dirname "$cfg/$1")"
    cp "${SKULD_PATH:?}/config/$1" "$cfg/$1"
    printf 'skuld: seeded %s\n' "$cfg/$1"
}

seed git/config "$HOME/.gitconfig"
seed tmux/tmux.conf "$HOME/.tmux.conf"

"${SKULD_PATH:?}/bin/skuld" agents || printf 'skuld: could not set up the agent skills; rerun: skuld agents\n' >&2
