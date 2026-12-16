# The browser: SKULD_BROWSER = brave (default), firefox, chromium or none.
# Brave is in the AUR only, so it comes through `skuld apps add brave` (which also writes
# its XWayland flags); if that fails, Firefox is installed instead, so the machine never
# ends up without a browser. The choice is recorded with `skuld browser set`: SUPER+B and
# web links open it.

browser=${SKULD_BROWSER:-brave}
case $browser in
    brave | firefox | chromium) ;;
    none)
        say "SKULD_BROWSER=none: no browser installed (skuld browser set <name> later)"
        exit 0
        ;;
    *) die "SKULD_BROWSER must be brave, firefox, chromium or none, not '$browser'" ;;
esac

# The ISO installer (SKULD_USER_ONLY=1) installed the browser as root; only record it.
if [[ ${SKULD_USER_ONLY:-0} != 1 ]]; then
    if [[ $browser == brave ]] && ! command -v brave >/dev/null; then
        if [[ ${SKULD_SKIP_AUR:-0} == 1 ]]; then
            warn "Brave is in the AUR and SKULD_SKIP_AUR=1: installing Firefox instead"
            browser=firefox
        elif ! run "$SKULD_PATH/bin/skuld" apps add brave; then
            warn "Brave could not be installed from the AUR: installing Firefox instead"
            browser=firefox
        fi
    fi
    if [[ $browser != brave ]]; then
        mapfile -t missing < <(missing_packages "$browser")
        if ((${#missing[@]})); then
            as_root pacman -S --needed --noconfirm "${missing[@]}"
        fi
    fi
elif [[ $browser == brave ]] && command -v brave >/dev/null; then
    # Already installed by the system installer: this only writes Brave's XWayland flags.
    run "$SKULD_PATH/bin/skuld" apps add brave || warn "could not write Brave's flags: skuld apps add brave"
fi

run "$SKULD_PATH/bin/skuld" browser set "$browser"
