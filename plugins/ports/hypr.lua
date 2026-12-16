-- Localhost TCP ports scanner: open in browser, copy URL, or stop a stuck dev server.
-- skuld_plugin_dir is this plugin's directory.
local ports = skuld_plugin_dir .. "/bin/skuld-ports"
hl.bind("SUPER + SHIFT + P", hl.dsp.exec_cmd(ports), { desc = "Localhost ports (open or kill)" })
