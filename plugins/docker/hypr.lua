-- Docker containers menu and floating log/shell terminal.
-- skuld_plugin_dir is this plugin's directory.
local docker = skuld_plugin_dir .. "/bin/skuld-docker"
hl.bind("SUPER + SHIFT + D", hl.dsp.exec_cmd(docker .. " menu"), { desc = "Docker containers" })

hl.window_rule({
    name   = "float-skuld-docker",
    match  = { class = "^dev\\.skuld\\.docker$" },
    float  = true,
    center = true,
    size   = { 900, 560 },
})
