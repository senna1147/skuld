-- Emoji and Nerd Font icon picker via fuzzel.
-- skuld_plugin_dir is this plugin's directory.
local emoji = skuld_plugin_dir .. "/bin/skuld-emoji"
hl.bind("SUPER + SHIFT + period", hl.dsp.exec_cmd(emoji), { desc = "Emoji & icon picker" })
