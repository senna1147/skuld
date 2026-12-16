---
name: skuld-dev
description: Develop, test, and validate Skuld plugins, themes, and desktop configurations using `skuld dev` sandbox mode without affecting the live desktop session.
---

# Skuld Development (`skuld-dev`)

Use this skill when creating or modifying Skuld plugins, themes, or core CLI/desktop configs.

## 1. Isolated Sandbox Testing (`skuld dev`)

Always test changes in an isolated sandbox before touching the live desktop:

```sh
# Test apply with a copy of ~/.config/skuld (never reloads live bars/hyprland)
skuld dev

# Test from a clean config
skuld dev --clean

# Keep the temporary directory to inspect generated state files
skuld dev --keep

# Use a fixed sandbox directory
skuld dev --dir /tmp/skuld-sandbox apply

# Run any skuld subcommand inside the sandbox
skuld dev doctor
skuld dev theme set retro-95
```

Environment variables supported by `skuld` directly:
- `SKULD_CONFIG_DIR`: overrides `XDG_CONFIG_HOME` for `~/.config/skuld` and app overrides.
- `SKULD_STATE_DIR`: overrides `XDG_STATE_HOME/skuld` for generated desktop configs.
- `SKULD_PATH`: points to a local checkout (e.g. `/home/yay/www/skuld`).

## 2. Creating a Plugin

1. Scaffold a new plugin:
   ```sh
   skuld plugin new <name> --bar main --slot right --description "..."
   ```
   Plugins live in `~/.config/skuld/plugins/<name>/` (user) or `plugins/<name>/` (project).

2. Structure of `plugin.toml`:
   - Metadata: `name`, `description`, `packages` (optional Arch packages).
   - Waybar modules/styles: `waybar/` fragments (`config.jsonc`, `style.css`) and slot placement (`left`, `center`, `right`).
   - Hyprland rules/binds: `hypr/` Lua fragments.

3. Test the plugin in sandbox:
   ```sh
   skuld dev --keep plugin add <name>
   skuld dev --dir /tmp/skuld-sandbox doctor
   ```

## 3. Creating a Theme

1. Themes live in `~/.config/skuld/themes/<name>/` (user) or `themes/<name>/` (project).
2. A theme directory contains:
   - `theme.toml`: defines `base` (optional, e.g. `"retro"`) and the required color keys (`bg`, `bg_alt`, `view`, `border`, `text`, `text_dim`, `text_faint`, `text_bright`, etc.).
   - `wallpapers/`: image files for `skuld wallpaper`.
3. Test the theme in sandbox:
   ```sh
   skuld dev --keep theme set <name>
   ```

## 4. Verification

Before finishing any change to `bin/skuld` or `bin/skuld_cli/`:
```sh
bash test/smoke.sh
```
