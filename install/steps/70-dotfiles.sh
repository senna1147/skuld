# Personal dotfiles: applied with chezmoi through the CLI when SKULD_DOTFILES is set.

if [[ -z ${SKULD_DOTFILES:-} ]]; then
    say "no SKULD_DOTFILES set: add your own later with 'skuld dotfiles <git-url>'"
    exit 0
fi

run "$SKULD_PATH/bin/skuld" dotfiles "$SKULD_DOTFILES"
