# Skuld packages

Skuld is delivered as pacman packages from its own repository, `[skuld]`. The ISO
installs from them, and an installed system updates them with `pacman -Syu` (or
`skuld update`, which does that and then migrates and re-applies the desktop).

| Package | What it is |
|---|---|
| `skuld` | the project layer in `/usr/share/skuld` (CLI, defaults, themes, plugins, per-user setup) and `/usr/bin/skuld` |
| `skuld-desktop` | meta package: `skuld` plus everything in `install/packages/base.packages` and the cursor theme |
| `skuld-dev` | meta package: `install/packages/dev.packages` |
| `skuld-qt` | meta package: `install/packages/qt.packages` (optional) |
| `skuld-system` | what makes a machine Skuld: `os-release` and `issue`, `skuld-snapshot` with its pacman hook, the short GRUB menu helper, zram swap |
| `bibata-modern-classic` | the cursor theme the defaults name, repackaged from upstream (`provides=bibata-cursor-theme`) |
| `skuld-keyring` | the repository's signing key; only built once a key exists (below) |

The meta packages read the lists in `install/packages/`, so those files stay the one
place where a package is added, with its reason.

`skuld-system` is only installed by the ISO. `install.sh` on somebody's existing Arch
system never pulls it in: it would rename their distribution.

## Build

```sh
pkg/build.sh                 # in a container (podman or docker); result in pkg/out/
pkg/build.sh --native        # on Arch, without a container
```

`pkg/out/` is a complete repository (`skuld.db` plus the packages). To try it:

```ini
# /etc/pacman.conf
[skuld]
SigLevel = Optional TrustAll
Server = file:///path/to/skuld/pkg/out
```

The version is the `version` file plus the commit count (`0.1.0.r42`), so every commit on
main is an upgrade for installed systems.

## Publishing

The GitHub release tagged `repo` is the repository:

```ini
[skuld]
Server = https://github.com/senna1147/skuld/releases/download/repo
```

GitHub Actions is off while the account is locked for billing (`ci/README.md`), so it is
built and uploaded by hand after a change that touches packages:

```sh
pkg/build.sh --native --sign 7338A967F6B18881E1EED7449D5FD7A94CDBC0B0
gh release upload repo pkg/out/* --clobber
```

The ISO installer writes that section into `/etc/pacman.conf` of the installed system.
If the URL does not answer during the install (nothing published yet), it writes the
section commented out, because a dead repository makes every `pacman -Syu` fail.

## Signing

Every package and the database are signed with the key
`7338A967F6B18881E1EED7449D5FD7A94CDBC0B0`, "Skuld packages
<senna1147@users.noreply.github.com>". Its public half is committed in `pkg/skuld-keyring/`
(`skuld.gpg` plus the trust entry `skuld-trusted`), so `skuld-keyring` is part of every
build and installed systems verify the repository with `SigLevel = Required
DatabaseOptional`.

`skuld-keyring`'s install script imports the key with `pacman-key --populate skuld`; the
ISO installer calls the same thing explicitly and only writes `Required` when the key is
really in the target keyring. Otherwise it writes `Optional TrustAll` and says so, because
requiring a signature from a key the system does not have turns every `pacman -Syu` into
an "unknown key" error. `skuld update` refreshes `archlinux-keyring` and re-populates the
Skuld key before upgrading, which also repairs an install that missed the import.

The secret half never enters the repository. It lives in `~/.gnupg` of the machine that
builds and in the repository secret `SKULD_GPG_KEY`, which `packages.yml` imports when
Actions runs again. Build like this:

```sh
pkg/build.sh --native --sign 7338A967F6B18881E1EED7449D5FD7A94CDBC0B0
iso/build.sh --signed        # installed systems get skuld-keyring
```

Sign every published build: installed systems verify signatures now, so an unsigned
upload is rejected instead of silently trusted. A machine installed before signing keeps
`SigLevel = Optional TrustAll` until `sudo pacman -S skuld-keyring` and the `Required
DatabaseOptional` line are applied to its `[skuld]` section by hand.

### Moving an installed system to the new key

The key changed on 2026-12-01: the old key `036CEC09…` no longer signs anything. A system
that already trusts only the old key refuses the new `[skuld]` packages with "unknown key"
until it trusts the new one. Run this once, as root, on each such machine:

```sh
curl -fsSL https://raw.githubusercontent.com/senna1147/skuld/main/pkg/skuld-keyring/skuld.gpg -o /tmp/skuld.gpg
gpg --show-keys /tmp/skuld.gpg        # must show 7338A967F6B18881E1EED7449D5FD7A94CDBC0B0
sudo pacman-key --add /tmp/skuld.gpg
sudo pacman-key --lsign-key 7338A967F6B18881E1EED7449D5FD7A94CDBC0B0
sudo pacman -Syu
```

The old key can stay in the keyring; it is harmless. `sudo pacman-key --delete 036CEC09D750C983EBB3E86DCAD55DE399854860`
removes it.
