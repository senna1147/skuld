-- Clipboard history. cliphist is fed by the `wl-paste --watch` commands in the
-- autostart of default/hypr/skuld.lua. skuld_plugin_dir is this plugin's directory.
local clip = skuld_plugin_dir .. "/bin/clip-menu"
hl.bind("SUPER + V", hl.dsp.exec_cmd(clip), { desc = "Clipboard history" })
hl.bind("SUPER + C", hl.dsp.exec_cmd(clip), { desc = "Clipboard history" })
hl.bind("SUPER + SHIFT + C", hl.dsp.exec_cmd(clip .. " delete"), { desc = "Delete clipboard entry" })
