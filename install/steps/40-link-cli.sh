# Put the CLI on PATH: ~/.local/bin/skuld -> $SKULD_PATH/bin/skuld.

bindir=$HOME/.local/bin
link=$bindir/skuld
target=$SKULD_PATH/bin/skuld

# Installed as a package, the CLI is already on PATH as /usr/bin/skuld.
if [[ $(readlink -f "$(command -v skuld 2>/dev/null || true)" 2>/dev/null) == "$(readlink -f "$target")" && ! -e $link ]]; then
    say "skuld is already on PATH ($(command -v skuld))"
    exit 0
fi

[[ -d $bindir ]] || run mkdir -p "$bindir"

if [[ -L $link && $(readlink "$link") == "$target" ]]; then
    say "$link already points to $target"
else
    if [[ -e $link && ! -L $link ]]; then
        backup="$link.bak-$(date +%Y%m%d%H%M%S)"
        warn "$link is a regular file: moving it to $backup"
        run mv "$link" "$backup"
    fi
    run ln -sfn "$target" "$link"
fi

case ":$PATH:" in
    *":$bindir:"*) ;;
    *) say "note: $bindir is not on PATH in this shell (fish adds it by default; log in again)" ;;
esac
