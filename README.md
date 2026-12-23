<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="site/assets/brand/skuld-wordmark-light.svg">
  <img src="site/assets/brand/skuld-wordmark.svg" alt="Skuld" width="300">
</picture>

**Arch Linux with a tiled Hyprland desktop, already set up for development.**

[Website](https://senna1147.github.io/skuld/) · [Install](#install) · [Themes](https://senna1147.github.io/skuld/themes.html) · [Plugins](https://senna1147.github.io/skuld/plugins.html) · [Docs](https://senna1147.github.io/skuld/docs/index.html)

<img src="site/assets/img/showroom/01-ardosia.webp" alt="Skuld desktop in the ardosia theme: btop and fastfetch over a technical drawing">

</div>

## What it is

Arch with Hyprland, a topbar, Ghostty and fish already set up. **Themes** restyle the whole
desktop, **plugins** add one thing each, and one command, `skuld`, manages both.

| | |
|---|---|
| ![matte-black theme, minimal shape](site/assets/img/showroom/02-matte-black.webp) | ![tokyo-night theme, modern shape](site/assets/img/showroom/03-tokyo-night.webp) |
| `matte-black`, minimal shape | `tokyo-night`, modern shape |
| ![retro-night theme, retro shape](site/assets/img/showroom/04-retro-night.webp) | ![catppuccin theme, modern shape](site/assets/img/showroom/05-catppuccin.webp) |
| `retro-night`, retro shape | `catppuccin`, modern shape |

## Install

**On a blank machine**, [download the ISO](https://github.com/senna1147/skuld/releases/download/v0.4.0/skuld-2026.12.16-x86_64.iso) (1.4 GB,
[checksum](https://github.com/senna1147/skuld/releases/download/v0.4.0/skuld-2026.12.16-x86_64.iso.sha256)),
write it to a USB stick and boot it ([guide](https://senna1147.github.io/skuld/docs/install.html)). The installer
asks a handful of questions and leaves you with the desktop ready at first login:

- **btrfs with a snapshot before every update**, each one bootable from the boot menu.
- **Optional disk encryption**, plus the firmware, graphics and audio drivers your machine needs.
- **Your disk, your call**: erase it, install **alongside** Windows or another Linux
  (GRUB boots both), or use partitions you choose. A disk holding another system is
  never preselected and is named one last time before anything is written.
- **Wi-Fi carries over**: the network you join during the install is there after reboot.

GRUB shows one Skuld entry, Windows, the UEFI settings and, in a submenu, the snapshots.
From then on Skuld updates as ordinary pacman packages from its own signed repository
([pkg/README.md](pkg/README.md)) with `skuld update`.

**On an existing Arch system**, to try the desktop without reinstalling, as your normal user:

```sh
curl -fsSL https://raw.githubusercontent.com/senna1147/skuld/main/install.sh | bash
```

Read the script first if you like; it clones this repository to `~/.local/share/skuld`
and runs `install/all.sh`. Rerunning it is always safe. To see what it would do without
changing anything:

```sh
curl -fsSL https://raw.githubusercontent.com/senna1147/skuld/main/install.sh | SKULD_DRY_RUN=1 bash
```

## First five minutes

| Keys | Does |
|---|---|
| `SUPER + Return` | Terminal |
| `SUPER + Space` | App launcher |
| `SUPER + /` | Search every keybind, live |
| `SUPER + T` | Choose a theme (`SHIFT` cycles, `ALT` picks the shape) |
| `SUPER + SHIFT + W` | Wallpaper picker (`SUPER + W` cycles) |
| `SUPER + ALT + Space` | Skuld menu: install apps, plugins and more |
| `SUPER + E` / `SUPER + B` | File manager / browser |
| `SUPER + 1..9` | Workspaces (`SHIFT` moves the window there) |
| `SUPER + Q` | Close window |

Anything missing? `skuld doctor` tells you what is wrong.

## Day to day

```sh
skuld theme menu            # pick a theme; `skuld theme wallpaper` follows the wallpaper
skuld wallpaper menu        # visual wallpaper grid
skuld keybinds              # search live Hyprland shortcuts
skuld apps list             # recommended apps, by category
skuld plugin add clipboard  # enable a plugin
skuld update                # update, migrate, re-apply
skuld update --system       # the same, plus every pacman and AUR package
skuld doctor                # tells you what is wrong, exits 1 if anything is
```

## Themes and plugins

**Themes** ([docs/themes.md](docs/themes.md)) restyle the whole desktop from one
palette. There are 19: Ardosia, Catppuccin (and Latte), Everforest, Gruvbox, Kanagawa,
Matte Black, Minimal, Modern, Nord, Osaka Jade, Rosé Pine, Tokyo Night and the six of the
Retro family. The wallpaper theme takes its colours from whatever wallpaper you set.
`skuld theme shape` puts any palette in another shape: modern, minimal or retro.

**Plugins** ([docs/plugins.md](docs/plugins.md)) each add one thing, usually a topbar
module plus a keybind. Enable only what you use:

`ai`, `clipboard`, `emoji`, `ocr`, `screen-record`, `scratch-notes`, `docker`, `github`,
`ports`, `tailscale`, `pomodoro`, `media`, `night-light`, `caffeine`, `weather` and
`world-clock`. `skuld plugin list` lists them.

## How it is put together

Three layers, each with one owner:

| Layer | Where | Who owns it |
|---|---|---|
| Project | `/usr/share/skuld` (package) or `~/.local/share/skuld` (checkout) | this repository |
| User | `~/.config/skuld`, `~/.config/hypr`, ... | you |
| State | `~/.local/state/skuld` | generated by `skuld apply` |

`skuld apply` merges the project defaults, your overrides, the enabled plugins and the
active theme into the state layer, which is what the desktop loads. You never edit the
project or the state layer on a machine, so `skuld update` is a package upgrade
(or a `git pull`) and leaves your changes alone.

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): the layers, the layout, the contracts
- [docs/themes.md](docs/themes.md): what a theme is and how to write one
- [docs/plugins.md](docs/plugins.md): what a plugin is and how to write one
- [registry/README.md](registry/README.md): publishing a plugin for others

## Your own configuration

Keep your setup in a dotfiles repository and point Skuld at it:

```sh
skuld dotfiles https://github.com/you/dotfiles
```

That applies it with [chezmoi](https://www.chezmoi.io) and re-applies the desktop. The
installer does the same when `SKULD_DOTFILES` is set, and the ISO installer asks for
the URL, so a fresh machine can go from blank disk to your exact setup in one pass.

A dotfiles repository only needs to write to the user layer: the theme and plugin
choice in `~/.config/skuld`, your own plugins and themes next to them, your monitors
and binds in `~/.config/hypr/hyprland.lua`.

## Apps and the base

The base has one file manager (Luciole), one terminal and the package lists in
[install/packages](install/packages); a package needs a reason that applies to nearly
every user. The installer asks for the developer tools (yes by default) and the browser
(Brave by default; `skuld browser set <name>` changes it).

Everything else is optional and installed only when chosen, from the Skuld menu
(`SUPER + ALT + Space`, "Install apps") or `skuld apps add <id>`. The catalogue is
[install/apps.apps](install/apps.apps). Skuld also installs individual
[ArtCraft](https://github.com/storytold) creative apps (`skuld artcraft add <app>`) and can
prepare agent skills for your desktop (`skuld agents`).

## Status

Early. The desktop, themes, plugins and CLI are in daily use. The ISO installer, the
packages and the snapshots are new: read [iso/README.md](iso/README.md),
[pkg/README.md](pkg/README.md) and [install/README.md](install/README.md) for how they
work and what is deliberately left out.

## Contributing

Try changes in the sandbox first: `skuld dev` applies against a copy of your config
without touching the live session, and `skuld dev doctor` validates the result. Before
sending anything, run `./test/smoke.sh`. Plugins and themes are the easiest way in; see
[docs/plugins.md](docs/plugins.md), [docs/themes.md](docs/themes.md) and
[registry/README.md](registry/README.md).

## Credits

Inspired by [Omarchy](https://github.com/omacom/omarchy) and [Ryoku](https://github.com/Ryoku-dev/ryoku).

The wallpapers in the screenshots, except the one in `ardosia`, come from
[Wallhaven](https://wallhaven.cc) and belong to their authors. They are not part of Skuld.

---

Built in Brazil · Independent Arch Linux distribution.
