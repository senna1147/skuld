-- GitHub notifications and PR review requests via `gh` and fuzzel.
-- skuld_plugin_dir is this plugin's directory.
local gh = skuld_plugin_dir .. "/bin/skuld-github"
hl.bind("SUPER + SHIFT + G", hl.dsp.exec_cmd(gh .. " menu"), { desc = "GitHub notifications & PRs" })
