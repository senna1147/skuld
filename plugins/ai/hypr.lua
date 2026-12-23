-- Coding agents and code tools, always opened on a project picked with fuzzel.
-- SUPER+ALT keys reuse the last project; the SUPER+A menu can change it.
local ai = skuld_plugin_dir .. "/bin/skuld-ai "
local function bind(keys, cmd, desc)
    hl.bind("SUPER + " .. keys, hl.dsp.exec_cmd(ai .. cmd), { desc = desc })
end

bind("A",         "menu",   "AI and code menu")
bind("SHIFT + A", "pick",   "Choose the current project")
bind("ALT + C",   "claude", "Claude Code on the current project")
bind("ALT + X",   "codex",  "Codex on the current project")
bind("ALT + M",   "muse",   "Muse Code on the current project")
bind("ALT + E",   "editor", "Your editor on the current project")
bind("ALT + G",   "git",    "Review changes with lazygit")
bind("ALT + A",   "all",    "Every installed agent, each in its own worktree")
