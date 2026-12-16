# Optional ArtCraft apps: installed only when SKULD_ARTCRAFT names them
# ("photocraft,vectorcraft", or "all"; ids are in install/artcraft.apps).
# They are extras from GitHub releases, so a failure here never fails the install.

# The ISO installer (SKULD_USER_ONLY=1) has already done this as root, from packages.
if [[ ${SKULD_USER_ONLY:-0} == 1 ]]; then
    say "done by the system installer: skipping"
    exit 0
fi

apps=${SKULD_ARTCRAFT:-}
if [[ -z $apps || $apps == none ]]; then
    say "no SKULD_ARTCRAFT set: add apps later with 'skuld artcraft add <app>' (skuld artcraft list)"
    exit 0
fi

# shellcheck disable=SC2086  # the list is split on purpose
run "$SKULD_PATH/bin/skuld" artcraft add ${apps//,/ } \
    || warn "some ArtCraft apps were not installed; rerun: skuld artcraft add ${apps//,/ }"
