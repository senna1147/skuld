-- Screen and region recorder. Press SUPER+ALT+R to start (opens mode picker)
-- or stop an active recording. skuld_plugin_dir is this plugin's directory.
local rec = skuld_plugin_dir .. "/bin/skuld-record"
hl.bind("SUPER + ALT + R", hl.dsp.exec_cmd(rec .. " toggle"), { desc = "Record screen or region (toggle)" })
