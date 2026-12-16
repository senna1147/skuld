-- modern: rounded corners, translucent glass blur, soft shadow, clean accent border.
-- Colours come from the active theme's palette (also serves themes with base = "modern").
hl.config({
    general = {
        gaps_in     = 6,
        gaps_out    = 12,
        border_size = 2,
        col = {
            active_border   = skuld.rgba("accent", "ee"),
            inactive_border = skuld.rgba("frame_inactive", "88"),
        },
    },
    decoration = {
        rounding         = 10,
        active_opacity   = 1.0,
        inactive_opacity = 0.96,
        shadow = {
            enabled        = true,
            sharp          = false,
            range          = 22,
            render_power   = 3,
            offset         = "0 4",
            color          = skuld.rgba("shadow", "aa"),
            color_inactive = skuld.rgba("shadow", "55"),
        },
        blur = {
            enabled  = true,
            size     = 6,
            passes   = 3,
            vibrancy = 0.18,
            noise    = 0.015,
        },
    },
    misc = { background_color = skuld.rgb("desktop") },
})
