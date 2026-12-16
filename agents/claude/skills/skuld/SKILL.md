---
name: skuld
description: Change the user's Skuld desktop (Hyprland, waybar topbar, desktop widget, themes, wallpapers, keybinds). Use when asked for a new module or indicator in the topbar, a keybind or window rule, a new or changed theme, to enable, disable, create or debug a skuld plugin, to install an ArtCraft app, or when something in the bar disappeared or broke.
---

# skuld

The desktop is assembled by the `skuld` CLI from three layers. Read
`~/.local/share/skuld/docs/` (`ARCHITECTURE.md`, `plugins.md`, `themes.md`) before any change
that goes beyond the recipes here.

| Where | Owner | What |
|---|---|---|
| `~/.local/share/skuld/` | the project (a git checkout) | CLI, `default/` (base configs), built-in `themes/` and `plugins/`. **Do not edit it on a machine**: `skuld update` is a `git pull` |
| `~/.config/skuld/theme` | user | name of the active theme |
| `~/.config/skuld/plugins.txt` | user | enabled plugins, one per line (`name [git-url]`); file order is bar order |
| `~/.config/skuld/plugins/`, `themes/`, `hooks/` | user | the user's own plugins, themes and hooks; they win over the project's |
| `~/.config/hypr/hyprland.lua` | user | sets `skuld_user` (terminal, browser, files), loads the project defaults, then the user's own Lua (monitors, extra binds, rules), which wins |
| `~/.config/<app>/<file>` | user | if present, **replaces** the default of the same name in `default/<app>/` |
| `~/.local/state/skuld/` | generated | what the desktop actually loads. Never edit it; run `skuld apply` |

Rule: an optional feature becomes a plugin in `~/.config/skuld/plugins/`; a personal bind,
monitor or rule goes in `~/.config/hypr/hyprland.lua`; a look goes in a theme in
`~/.config/skuld/themes/`. Always finish with `skuld apply` and `skuld doctor`.

## Commands

```
skuld apply [--no-reload]         regenerate the state layer and reload the desktop
skuld doctor                      missing packages, broken fragments, stale generated files (exit 1)
skuld bar restart                 kill and restart the bars
skuld plugin list                 ● enabled, ○ available
skuld plugin new <name> [--bar main|desktop] [--slot left|center|right] [--description "..."]
skuld plugin add <name|registry-id|git-url>    enable and apply
skuld plugin remove <name>        disable and apply
skuld theme list | current | set <name> | next | menu
skuld wallpaper list | next | prev | menu | set <file>
skuld keyboard | set <keymap> | menu    console + desktop layout (US by default)
skuld apps list | add <app...> | menu        recommended apps, by category
skuld artcraft list | add <app...|all>       optional ArtCraft creative apps
skuld agents [--force]            Claude Code skills and MCP servers for skuld and ArtCraft
skuld update                      update the project, run migrations, apply
skuld dotfiles [git-url]          show, or set and apply, the personal dotfiles repository
```

## Plugins

```
<name>/
  plugin.toml     required
  waybar.jsonc    module definitions: { "custom/<name>": { ... } }
  waybar.css      style, imported into the bars the plugin joins
  bin/            scripts
  hypr.lua        optional: binds, window rules, exec (the `hl.*` API)
```

```toml
description = "one line"
packages = ["jq"]          # packages it needs; `plugin add` installs them, `doctor` checks them
bin = ["my-script"]        # scripts from bin/ exposed in ~/.local/bin (optional)

[[waybar]]                 # one block per module
bar = "main"               # main (topbar) | desktop (clock widget)
slot = "right"             # left | center | right
module = "custom/my-module"
before = "cpu"             # or after = "..."; without an anchor it goes to the end of the slot
```

In `waybar.jsonc`, `@plugin@` becomes the plugin's absolute path: always use it in `exec`
(`"exec": "@plugin@/bin/my-script"`), because waybar's PATH is not the shell's. In `hypr.lua`,
`skuld_plugin_dir` is the plugin's directory.

Recipe for a new topbar module:

1. `skuld plugin new <name> --description "..."`.
2. Write `bin/<name>`. With `"return-type": "json"` it prints one line
   `{"text": "...", "tooltip": "...", "class": "..."}`; the tooltip is Pango markup, so escape
   `&` and `<`. It must be fast, never hang (a timeout on every network call) and never fail
   when offline: print an empty or neutral state instead.
3. Set `interval` (seconds) in `waybar.jsonc`, or `"interval": "once"` with `"signal": N` to
   refresh on demand with `pkill -RTMIN+N waybar`.
4. Style it in `waybar.css` by id `#custom-<name>`. **Never write a colour literal**: use the
   theme palette (`@text`, `@accent`, `alpha(@bg, 0.9)`, `mix(@a, @b, 0.5)`).
5. Run the script by hand, then `skuld plugin add <name>` and `skuld doctor`.
6. Look at the result: `grim` takes a screenshot (`grim -g "960,0 960x60" out.png` is the
   right half of a 1920 px topbar).

## Themes

A theme is a folder with `theme.toml` (description, scheme, `[colors]`, `[terminal]`),
optional `hypr.lua`, `waybar.css`, `swaync.css`, `gtk.css`, and `wallpapers/`. `base = "retro"`
inherits another theme's files, so a new palette is usually just `theme.toml` plus wallpapers.
The full key list is in `docs/themes.md`. Everything coloured reads the palette: waybar and
swaync through `@define-color`, scripts through `~/.local/state/skuld/theme.json`, Hyprland
through `skuld.rgba("frame")`.

## When something is wrong

- Start with `skuld doctor`, then `hyprctl configerrors`.
- A module is missing: check that `module` in `plugin.toml` matches the key in `waybar.jsonc`,
  and run the generated `exec` (in `~/.local/state/skuld/waybar/<bar>.jsonc`) in a terminal.
- The bar is gone: `skuld bar restart`; if it stays gone, run the generated
  `waybar -c ... -s ...` command in a terminal to see the CSS or JSON error.
- Only a plugin's script changed: no `apply` needed, waybar picks it up at the next interval.
