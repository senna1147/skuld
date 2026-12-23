# Themes

A theme sets the palette, the shape of the windows and bars, the terminal colours and the
wallpapers. Skuld applies a theme to Hyprland, waybar, swaync, Ghostty, fuzzel, hyprlock,
starship, btop, GTK and Qt/KDE from one set of colours, so changing the theme changes the
whole desktop.

Themes are read from two places, the user's first:

| Location | Owner | Used for |
|---|---|---|
| `~/.config/skuld/themes/<name>/` | the user | the user's own themes; wins over a built-in of the same name |
| `$SKULD_PATH/themes/<name>/` (default `~/.local/share/skuld/themes/<name>/`) | the project | the built-in theme families and palettes |

The active theme's name is in `~/.config/skuld/theme`.

## Shape and palette

A theme is a palette (its `[colors]` and `[terminal]`) on a shape: the window borders,
gaps, blur and animations (`hypr.lua`), the bars (`waybar*.css`), the notifications
(`swaync.css`), extra GTK rules (`gtk.css`) and the `[ghostty]`, `[fuzzel.*]` and
`[hyprlock]` and `[motion]` tables, plus the terminal's `opacity`. A **shape** is a theme that carries its
own `hypr.lua`: the built-in ones are `modern`, `minimal` and `retro`, and a user theme
with its own `hypr.lua` becomes one too.

Every theme comes with a shape (its family, through `base`). To put another one under any
palette, choose it on its own; it stays when you change theme:

```
skuld theme shape                  # list the shapes and show the current choice
skuld theme shape modern           # Nord, Gruvbox... with rounded glass bars
skuld theme shape auto             # back to the shape each theme comes with
skuld theme set nord --shape retro # both at once
```

### How a shape moves: `[motion]`

Each shape also sets how the desktop moves, so changing the shape changes the animations:

```toml
[motion]
speed = 1.0                  # multiplies every Hyprland animation length (0.5 = twice as fast)
spring = true                # windows open and move with a spring (false: a plain curve)
windows = "popin 88%"        # Hyprland style for windows opening and closing
workspaces = "slidefade 12%" # Hyprland style for switching workspaces
ui_ms = 180                  # length of hover transitions in the bars and notifications
```

| Shape | Feel |
|---|---|
| modern | soft: windows settle with a spring, hovers glide (180 ms) |
| minimal | quiet: shorter slides, no bounce, 0.8 × the length, 120 ms hovers |
| retro | dry: no scaling, no bounce, plain slides at twice the speed, instant hovers |

Keys left out keep the defaults of `default/hypr/skuld.lua`. The animations are written at
the end of the generated `hypr/theme.lua`, after the shape's own `hypr.lua`; the hover
lengths go to the generated `motion.css`, which the bars and notifications import last.

`SUPER+ALT+T` opens the shape menu; the theme menu (`SUPER+T`) has it as its first entry.
The choice is in `~/.config/skuld/shape` (no file: auto), and `theme.json` in the state
layer records the shape in use. The palette's wallpapers stay with the palette.

## Colours from the wallpaper

The `wallpaper` theme has no fixed palette: its colours come from the wallpaper on screen,
and change with it. Pick an image and the bars, borders, terminal, launcher, lock screen,
GTK and Qt all follow.

```
skuld theme wallpaper                       # turn it on (shape: modern, or your `skuld theme shape`)
skuld wallpaper set ~/Pictures/wallpapers/x.png   # or SUPER+SHIFT+W: the palette is redone
```

Its rotation is every image in `~/.config/skuld/wallpapers` (including what
`skuld wallpaper get` downloaded for any theme), the `wallpapers` folder inside your Pictures folder (as xdg-user-dirs names
it: `~/Imagens/wallpapers` on a Portuguese system) plus every folder you add with
`skuld wallpaper folder <dir>` (`skuld wallpaper folder` lists them, `--remove` takes one
out), subfolders included; with no images there, the modern wallpapers. Any
theme can do the same with `palette = "wallpaper"` in its `theme.toml`; its `[colors]` and
`[terminal]` (or its base's) are then only the fallback for when the image cannot be read.

How the palette is made (`bin/skuld_cli/palette.py`): ImageMagick reduces the image to 12
colours. A mostly dark image gives a dark scheme, a mostly bright one a light scheme. The
background takes the hue of the most common colour, very dark (or very light) and quiet; the
accent is the most colourful common colour. Every colour is then pushed until it reads on
the background: text at 7:1 contrast, dim text 4.5:1, the accent, warning, error and
success colours and the 16 terminal colours 3:1. `theme.json` in the state layer names the
image in `palette_from`.

## Anatomy of a theme

```
<name>/
  theme.toml      required: description, scheme, wallpapers, colours, terminal, extras
  hypr.lua        optional: borders, rounding, shadow, blur, gaps; runs after the base hyprland.lua
  waybar.css      optional: the shape of the top bar
  waybar.<bar>.css  optional: the shape of another bar, e.g. waybar.desktop.css
  swaync.css      optional: the shape of notifications
  gtk.css         optional: extra rules for GTK apps
  wallpapers/     the wallpapers for the rotation
```

Files that a theme omits are inherited from its `base` theme. The colours always come from the
palette in `theme.toml`, never from literals in the CSS or Lua files: see "How the palette is
used" below.

## theme.toml reference

```toml
description = "Amber phosphor monitor, dark"       # one line
base        = "retro"                              # optional: inherit files from another theme
scheme      = "dark"                               # "dark" or "light"
wallpapers  = "wallpapers"                         # optional: folder with the images

[colors]
bg = "#241a0f"        # ... every required key, see below
# ...

[terminal]            # colours and options for the terminal
background = "#1a1208"
foreground = "#ffb000"
cursor = "#ffd27a"
selection_background = "#ffb000"
selection_foreground = "#1a1208"
opacity = 1.0
palette = ["#1a1208", "#ff5a3c", ...]   # 16 colours, ANSI order

[ghostty]             # extra keys written into the Ghostty config
background-blur = false

[gtk]                 # GTK theme and icon theme names
# theme = "..."
# icons = "..."

[fuzzel.border]       # one table per fuzzel section; its keys go into the generated fuzzel config
width = 2
radius = 0

[hyprlock]            # optional: lock screen rounding, blur and fonts
rounding = 0
blur_passes = 2
```

- **description**: one line.
- **base**: the name of the theme to inherit from. The child normally has only `theme.toml`
  (with its palette and terminal) and a `wallpapers/` folder; the shape comes from the base.
  The `retro-*` family works this way: the shape lives in `themes/retro/`, so changing it
  there changes every member.
- **scheme**: `dark` or `light`. It drives the GTK light/dark preference.
- **wallpapers**: a folder name relative to the theme, or an absolute or `~/` path to any
  folder, for example `wallpapers = "~/Pictures/wallpapers"`.

### `[colors]`

Every theme defines these keys. Values are `#rrggbb` hex colours.

| Key | Meaning |
|---|---|
| `bg` | background of bars, menus and windows |
| `bg_alt` | a second background: hover states, inactive fields |
| `view` | background of text views and lists |
| `border` | the "ink": borders and hard shadows |
| `text` | main text |
| `text_dim` | secondary text |
| `text_faint` | muted text, empty states |
| `text_bright` | emphasised text |
| `accent` | the highlight colour |
| `on_accent` | text on top of `accent` |
| `warn` | warning state |
| `error` | error state |
| `ok` | success state |
| `track` | empty part of a meter or progress bar |

Optional keys. When one is missing, Skuld derives it from the required keys:

| Key | Meaning |
|---|---|
| `shadow` | the hard shadow under windows and notifications |
| `frame` | border of the focused window |
| `frame_inactive` | border of unfocused windows |
| `desk` | text drawn over the wallpaper, such as the desktop clock |
| `desktop` | the colour behind the wallpaper |

On a dark theme, define `shadow`, `frame` and `desk` yourself. Otherwise the frame can
disappear into the dark background. `retro-amber` sets all of the optional keys; `retro` sets
only `desktop`.

## How the palette is used

| Consumer | How it reads the palette |
|---|---|
| waybar, swaync | `@define-color` names built from the `[colors]` keys: `@text`, `@bg`, `@border`, ... |
| Hyprland (`hypr.lua`) | `skuld.rgba("frame")`, `skuld.rgba("shadow")`, `skuld.rgb("desktop")`, ... |
| scripts | read `~/.local/state/skuld/theme.json` |
| Ghostty | `~/.config/ghostty/config` includes the generated `ghostty/config`: the defaults, then `[terminal]` and `[ghostty]`. Your own settings go in `~/.config/ghostty/personal.conf`, read last, so they win; reloaded with SIGUSR2 |
| fuzzel | generated config (base plus colours); run it with `fuzzel --config ~/.local/state/skuld/fuzzel/fuzzel.ini` |
| GTK | `gsettings` for light/dark, theme and icons, plus the libadwaita colour names imported by `~/.config/gtk-{3,4}.0/gtk.css`; open GTK apps pick up new colours only when reopened |
| Qt/KDE (Dolphin) | a `Skuld-<theme>` colour scheme in `~/.local/share/color-schemes`, applied with `plasma-apply-colorscheme` |
| hyprlock | generated `~/.local/state/skuld/hypr/hyprlock.conf` (wallpaper, palette, rounding, blur), sourced by `~/.config/hypr/hyprlock.conf` |
| starship | generated `~/.local/state/skuld/starship.toml` with `[palettes.skuld]`, loaded via `STARSHIP_CONFIG` in fish |
| lazygit | generated `~/.local/state/skuld/lazygit/theme.yml`, read after your own config through `LG_CONFIG_FILE` |
| delta | generated `~/.local/state/skuld/delta/theme.gitconfig`, included by the seeded `~/.config/git/config` |
| fzf | generated `~/.local/state/skuld/fzf/fzfrc`, loaded via `FZF_DEFAULT_OPTS_FILE` |
| tmux | generated `~/.local/state/skuld/tmux/theme.conf`, sourced by the seeded `~/.config/tmux/tmux.conf` |
| btop | generated `~/.local/state/skuld/btop/skuld.theme` (linked into `~/.config/btop/themes/skuld.theme` when btop is installed) |
| Luciole | generated `~/.local/state/skuld/luciole/colors.toml` (linked into `~/.config/luciole/colors.toml` when Luciole is installed; live-reloaded on theme switch) |

In CSS, write the palette names and use functions on them:

```css
background: alpha(@bg, 0.9);
border-color: mix(@accent, @border, 0.5);
color: @text_dim;
```

Never write a colour literal (`#...`, `rgb(...)`) in a base or plugin CSS file. Theme Lua files
use `skuld.rgba` and `skuld.rgb` for the same reason.

## Adding a theme in the retro family

1. Create `~/.config/skuld/themes/<name>/`.
2. Write `theme.toml` with `base = "retro"`, a `description`, `scheme`, every key in
   `[colors]`, a `[terminal]` section and, if you want them, `[ghostty]` and `[fuzzel.*]`
   sections. Start from one of the built-in members of the family and change the colours.
3. Add a `wallpapers/` folder with at least one image, or set `wallpapers` to another folder.
4. Activate and look at it:

   ```
   skuld theme set <name>
   grim ~/<name>.png
   ```

   For a dark theme, set `shadow`, `frame` and `desk` as well (see above).

The retro shape is intentionally plain: square corners, a thick border and a hard shadow,
with no blur and no transparency. A theme that changes the shape as well as the palette should
not set `base = "retro"`; give it its own `hypr.lua`, `waybar.css` and `swaync.css`.
Window title bars, as in the retro reference, would need the `hyprbars` plugin through
`hyprpm`, which is not installed.

## User themes

Put your own theme in `~/.config/skuld/themes/<name>/`. It is found before a built-in of the
same name, so you can copy a built-in theme there and edit the copy. `skuld update` changes only
the project directory, so your copy is not touched.

## Wallpapers

A theme's wallpapers form a rotation, merged with any extra images you drop in
`~/.config/skuld/wallpapers/<theme>/`. Personal wallpapers in `~/.config/skuld/wallpapers/`
and `~/Pictures/wallpapers/` are also browsable from the visual picker (`Tab` to toggle
between the active theme and all wallpapers):

```
skuld wallpaper list
skuld wallpaper next | prev | random
skuld wallpaper menu [--all] [--fuzzel]
skuld wallpaper set <file>
```

### Downloading wallpapers that match

```
skuld wallpaper get                  # 8 top anime wallpapers in the theme's colour
skuld wallpaper get general --count 4 --top 1M
skuld wallpaper get --color none     # any colour
```

`skuld wallpaper get` searches [Wallhaven](https://wallhaven.cc/help/api): SFW only, the top
list of the last year (`--top`), at least 1920x1080, 16:9 or 16:10. With a fixed palette
it filters by the Wallhaven colour nearest to the theme's accent (Wallhaven accepts 29
colours, matched by hue), so a red theme gets red wallpapers; the `wallpaper` theme takes
any colour, since its palette follows the image. Images go to
`~/.config/skuld/wallpapers/<theme>/`, which joins that theme's rotation, and
`sources.txt` there lists each image's Wallhaven page. The images are other people's art:
they stay on your machine and are never part of Skuld.

`skuld wallpaper menu` (`SUPER+SHIFT+W`) opens a lightweight GTK4 visual grid with cached
thumbnails, live search, `Space` for live preview without closing, `Tab` for theme/all scope
and `Ctrl+R` for random (falling back to fuzzel with thumbnail icons if GTK4 is absent).

Transitions use `awww` (or `swww`) when installed, with automatic fallback to `swaybg`.
The current wallpaper is also kept at `~/.local/state/skuld/wallpaper.png` (first frame for
animated GIFs), which is what hyprlock shows. Do not edit that file; it is generated.

## Theme commands and shortcuts

```
skuld theme list
skuld theme current
skuld theme set <name>
skuld theme next
skuld theme menu
```

| Shortcut | Action |
|---|---|
| `SUPER+T` | theme menu (with colour swatches) |
| `SUPER+SHIFT+T` | next theme |
| `SUPER+ALT+T` | shape menu (modern, minimal, retro or auto) |
| `SUPER+W` | next wallpaper |
| `SUPER+SHIFT+W` | visual wallpaper picker |

After editing a theme file, run `skuld apply`.

## Built-in themes

Three visual families (`base = "modern"`, `"minimal"`, or `"retro"`):

**Modern family** (rounded corners, soft blur, floating translucent topbar):
- **modern**: slate glass with indigo accent. Dark. Base of the modern family.
- **ardosia**: slate and fog on drafting paper, like the website. Dark.
- **catppuccin**: Catppuccin Mocha, dark pastel with mauve accent. Dark.
- **catppuccin-latte**: Catppuccin Latte, crisp daytime pastel. Light.
- **tokyo-night**: deep indigo and neon city lights. Dark.
- **rose-pine**: muted rose, pine and gold. Dark.
- **kanagawa**: dark ink with wave blue and autumn gold. Dark.

**Minimal family** (matte surfaces, 1px hairline borders, flush slim topbar, no blur):
- **minimal**: matte charcoal with warm amber accent. Dark. Base of the minimal family.
- **gruvbox**: warm retro groove in earth tones and amber. Dark.
- **nord**: arctic polar night and frost blue. Dark.
- **everforest**: soft woodland green and warm parchment. Dark.
- **osaka-jade**: deep emerald ink with luminous jade accent. Dark.
- **matte-black**: pure obsidian with ember orange accent. Dark.

**From the wallpaper** (`base = "modern"`, `palette = "wallpaper"`):
- **wallpaper**: colours taken from the wallpaper on screen. Dark or light, by the image.

**Retro family** (square corners, thick borders, hard offset shadows, divided bar cells):
- **retro**: cream and ink with an orange accent. Light. Base of the retro family.
- **retro-mint**: mint green and coral. Light.
- **retro-95**: classic grey, navy blue and a turquoise desktop. Light.
- **retro-pink**: pastel pink and lilac. Light.
- **retro-ambar**: amber phosphor monitor, dark.
- **retro-night**: the retro theme inverted: charcoal with cream lines. Dark.
