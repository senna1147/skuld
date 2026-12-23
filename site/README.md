# Skuld website

The static site for Skuld. Plain HTML, one stylesheet and a few small scripts, with no
build step and no dependencies. Every link is relative, so the `site/` directory can be
served as-is from any host or opened from disk.

## Preview

```sh
python3 -m http.server 8000 -d site
# http://localhost:8000
```

## Pages

| File | What |
|---|---|
| `index.html` | Landing page: what Skuld is, features, themes, plugins, install. |
| `docs/index.html` | Documentation home and quick start. |
| `docs/install.html` | The ISO, the script for existing Arch systems, first boot, updates. |
| `docs/usage.html` | Keybinds, the `skuld` command, themes, plugins, apps, dotfiles. |
| `themes.html` | All 19 built-in themes, generated from the theme files. |
| `plugins.html` | The 16 built-in plugins and how to write one. |
| `assets/` | Stylesheet, scripts, favicon, screenshots and theme thumbnails. |

## Theme cards and palette data

The gallery on `themes.html` and the live theme switcher data (`assets/js/themes-data.js`)
are generated from `themes/*/theme.toml`, so the descriptions, shapes and colours always
match the distribution:

```sh
python3 site/tools/gen_theme_cards.py          # rewrite cards + themes-data.js
python3 site/tools/gen_theme_cards.py --check  # exit 1 if either is stale
```

Each card uses the theme's wallpaper thumbnail at
`site/assets/img/themes/<name>.webp`. To add a theme, build its thumbnail from one
of its wallpapers:

```sh
magick themes/<name>/wallpapers/<wallpaper>.png \
    -resize '880x495^' -gravity center -extent 880x495 -strip -quality 80 \
    site/assets/img/themes/<name>.webp
```

Then regenerate the cards.

## Identity

The site is a technical drawing: one ink on graph paper.

- **Colour**: light mode is paper `#f2f4f5` and ink `#182825`; dark mode is slate `#1b2328`
  and fog `#dfe6e8`. There is no accent colour: what is selected is solid ink, and a chosen
  Skuld theme colours only the windows and its own marker.
- **Type**: IBM Plex Sans and IBM Plex Mono, which Skuld installs (`ttf-ibm-plex`).
- **Logo**: the S mark is also the first letter of the name: mark, then `kuld` in IBM Plex Sans
  SemiBold. Flat, no gradient. Files in `assets/brand/`, with a `-light` version for dark grounds.
- **Drawings**: `assets/js/machine.js` holds them, one kind for each subject. They explain the
  page they are on: an orbit for each shape and a body for each theme, a switch for each
  plugin, the three layers, the partitions of a shared disk. Update the numbers with the page.
- A drawing never sits behind running text, and nothing moves until the pointer does.
- The first mode follows the system; the button in the header changes it.

## Editing

- Colours, spacing and components live in `assets/css/skuld.css`, used by every page. Every
  colour is a token at the top, light and dark side by side. Keep text at 4.5:1 in both.
- Layout changes at 640px and 1024px; those rules are at the end of the file.
- `assets/js/theme.js` runs the light/dark button. A small script in each `<head>` sets the
  mode before the first paint; keep the two in step.
- `assets/js/site.js` adds the phone menu, the stage controls, the copy buttons, the
  screenshot grid and the theme filters. Text and links work without it.
- The package list on the homepage mirrors `install/packages/*.packages`; update both.
- `assets/img/og.png` is the link preview: the homepage at 1200x630.
- House style: lowercase `skuld`, `SUPER`+`Key` in `<kbd>`, commands in `<code>`.

## Publishing

The site is live at **https://senna1147.github.io/skuld/**.

GitHub Pages serves the `gh-pages` branch, which holds this directory at its root
plus a `.nojekyll` file. GitHub Actions is not available on this account, so
publishing is a plain branch push:

```sh
site/publish.sh
```

That copies the committed `site/` tree into a fresh `gh-pages` commit and
force-pushes it; Pages rebuilds within a minute. Commit your changes to `site/`
first — the script refuses to publish a dirty tree.

The site can still be uploaded anywhere else as-is: it is static and every link
is relative.
