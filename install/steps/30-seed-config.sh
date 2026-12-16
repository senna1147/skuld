# Seed the user layer: copy $SKULD_PATH/config/** into ~/.config/** where the
# destination does not exist yet. Never overwrites: what is there belongs to the user.

src=$SKULD_PATH/config
dst=${XDG_CONFIG_HOME:-$HOME/.config}
theme=${SKULD_THEME:-minimal}

# The theme and plugin choices first, so SKULD_THEME wins over any seeded file.
if [[ -e $dst/skuld/theme ]]; then
    say "keeping $dst/skuld/theme ($(<"$dst/skuld/theme"))"
else
    [[ -d $SKULD_PATH/themes/$theme ]] || warn "theme '$theme' is not a built-in theme"
    write_file "$dst/skuld/theme" "$theme"$'\n'
fi

if [[ -e $dst/skuld/plugins.txt ]]; then
    say "keeping $dst/skuld/plugins.txt"
else
    write_file "$dst/skuld/plugins.txt" $'weather\nclipboard\n'
fi

copied=0 kept=0
if [[ -d $src ]]; then
    while IFS= read -r -d '' file; do
        target=$dst/${file#"$src"/}
        if [[ -e $target || -L $target ]]; then
            kept=$((kept + 1))
            continue
        fi
        run mkdir -p "$(dirname "$target")"
        run cp -P "$file" "$target"
        copied=$((copied + 1))
    done < <(find "$src" \( -type f -o -type l \) -print0 | sort -z)
fi
say "seeded $copied file(s), kept $kept existing"

# Default file manager for inode/directory in mimeapps.list (kept if the user already chose one).
mimeapps=$dst/mimeapps.list
if ! [[ -f $mimeapps ]] || ! grep -Eq '^[[:space:]]*inode/directory=' "$mimeapps"; then
    run python3 - "$mimeapps" "dev.noctalia.luciole.desktop" <<'PY'
import sys
from pathlib import Path

path, desktop = Path(sys.argv[1]), sys.argv[2]
lines = path.read_text().splitlines() if path.is_file() else []
out, section, inserted = [], None, False
for line in lines:
    stripped = line.strip()
    if stripped.startswith("[") and stripped.endswith("]"):
        if section == "[Default Applications]" and not inserted:
            out.append(f"inode/directory={desktop}")
            inserted = True
        section = stripped
    out.append(line)
if not inserted:
    if section == "[Default Applications]":
        out.append(f"inode/directory={desktop}")
    else:
        if out and out[-1].strip():
            out.append("")
        out.append("[Default Applications]")
        out.append(f"inode/directory={desktop}")
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text("\n".join(out) + "\n")
PY
fi

# Default video player: mpv for the common video types, only where the user has not chosen one.
run python3 - "$mimeapps" "mpv.desktop" <<'PY'
import sys
from pathlib import Path

path, desktop = Path(sys.argv[1]), sys.argv[2]
types = [
    "video/mp4", "video/x-matroska", "video/webm", "video/quicktime", "video/x-msvideo",
    "video/x-m4v", "video/mpeg", "video/mp2t", "video/ogg", "video/3gpp", "video/x-flv",
    "video/x-ms-wmv", "video/vnd.avi", "application/mxf",
]
lines = path.read_text().splitlines() if path.is_file() else []
start = next((i for i, l in enumerate(lines) if l.strip() == "[Default Applications]"), None)
if start is None:
    if lines and lines[-1].strip():
        lines.append("")
    lines.append("[Default Applications]")
    start = len(lines) - 1
end = next((i for i in range(start + 1, len(lines)) if lines[i].strip().startswith("[")), len(lines))
while end > start + 1 and not lines[end - 1].strip():
    end -= 1
have = {l.split("=", 1)[0].strip() for l in lines[start + 1:end] if "=" in l}
lines[end:end] = [f"{t}={desktop}" for t in types if t not in have]
path.parent.mkdir(parents=True, exist_ok=True)
path.write_text("\n".join(lines) + "\n")
PY
