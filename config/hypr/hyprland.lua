-- Your Hyprland config. The defaults (binds, rules, autostart) live in the Skuld project
-- and update with it; this file is yours and is never overwritten.

-- Apps used by the default binds. Uncomment to change (the file manager is Luciole).
-- skuld_user = { terminal = "ghostty", browser = "brave", files = "dolphin" }

-- The project is a checkout in ~/.local/share/skuld, or /usr/share/skuld when installed as a package.
local function skuld_project()
    local checkout = os.getenv("HOME") .. "/.local/share/skuld"
    local f = io.open(checkout .. "/default/hypr/skuld.lua", "r")
    if f then f:close() return checkout end
    return "/usr/share/skuld"
end
dofile((os.getenv("SKULD_PATH") or skuld_project()) .. "/default/hypr/skuld.lua")

-- Everything below runs after the defaults, so it wins. Monitors, extra binds, window rules:
-- hl.monitor({ output = "HDMI-A-1", mode = "1920x1080@75", position = "0x0", scale = 1 })
-- hl.bind("SUPER + A", hl.dsp.exec_cmd("my-app"))
