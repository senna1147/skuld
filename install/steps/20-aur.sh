# AUR: bootstrap yay (from yay-bin) when no helper exists, then install aur.packages.

# The ISO installer (SKULD_USER_ONLY=1) has already done this as root, from packages.
if [[ ${SKULD_USER_ONLY:-0} == 1 ]]; then
    say "done by the system installer: skipping"
    exit 0
fi

if [[ ${SKULD_SKIP_AUR:-0} == 1 ]]; then
    say "SKULD_SKIP_AUR=1: skipping AUR packages"
    exit 0
fi

mapfile -t pkgs < <(list_packages "$SKULD_PATH/install/packages/aur.packages")
mapfile -t missing < <(missing_packages "${pkgs[@]}")
if ((${#missing[@]} == 0)); then
    say "AUR packages already installed"
    exit 0
fi

if ! command -v yay >/dev/null; then
    mapfile -t tools < <(missing_packages base-devel git)
    if ((${#tools[@]})); then
        say "building yay-bin needs: ${tools[*]}"
        as_root pacman -Syu --needed --noconfirm "${tools[@]}"
    fi
    build="${XDG_CACHE_HOME:-$HOME/.cache}/skuld/yay-bin"
    say "no AUR helper found: building yay-bin in $build"
    run rm -rf "$build"
    run git clone --depth 1 https://aur.archlinux.org/yay-bin.git "$build"
    run bash -c 'cd "$1" && makepkg -si --noconfirm' makepkg "$build"
    run rm -rf "$build"
fi

say "installing with yay: ${missing[*]}"
run yay -S --needed --noconfirm "${missing[@]}"
