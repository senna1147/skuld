-- Quick floating Markdown scratchpad notes in Ghostty.
-- skuld_plugin_dir is this plugin's directory.
local notes = skuld_plugin_dir .. "/bin/skuld-notes"
hl.bind("SUPER + ALT + N",         hl.dsp.exec_cmd(notes),           { desc = "Quick Markdown scratchpad" })
hl.bind("SUPER + ALT + SHIFT + N", hl.dsp.exec_cmd(notes .. " daily"), { desc = "Daily Markdown note" })

hl.window_rule({
    name   = "float-skuld-notes",
    match  = { class = "^dev\\.skuld\\.notes$" },
    float  = true,
    center = true,
    size   = { 780, 560 },
})
