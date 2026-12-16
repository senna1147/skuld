# Coding agents: give Claude Code the skuld skill and, for every installed ArtCraft app,
# the artcraft skill and the app's MCP server. Runs after the dotfiles step, so skills and
# servers that came with the user's own dotfiles are kept. Claude Code itself is not
# installed by Skuld; the files are simply ready for when it is.

run "$SKULD_PATH/bin/skuld" agents || warn "could not set up the agent skills; rerun: skuld agents"
