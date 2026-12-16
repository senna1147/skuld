#!/usr/bin/env bash
# Build the Skuld live ISO: archiso's releng profile + iso/profile/ on top, rebranded,
# with the Skuld packages built from this checkout and carried on the ISO as a pacman
# repository. Everything runs in a privileged Arch container.
# Output: iso/out/skuld-<date>-x86_64.iso and a .sha256 next to it.
#
#   iso/build.sh [--offline] [--config <skuld.conf>] [--repo-url <url>] [--signed]
#
#   --offline          also carry every Arch package an install can need, so the installer
#                      works without a network (a much bigger ISO)
#   --config <file>    embed a skuld.conf (preseeded answers) at /skuld.conf in the ISO
#   --repo-url <url>   where installed systems get Skuld package updates from
#                      (default: the "repo" release of the Skuld repository on GitHub)
#   --signed           that repository is signed: installed systems require signatures
#                      (needs pkg/skuld-keyring/skuld.gpg; see pkg/README.md)
#   --engine <name>    docker or podman (default: whichever is installed, podman first)
#   --max-size <MiB>   fail if the ISO is bigger than this (default 1600; 0 turns it off,
#                      and --offline turns it off unless it is given)
set -euo pipefail

# Container image that runs mkarchiso. Tags move; for reproducible builds pin a digest:
#   docker pull docker.io/archlinux/archlinux:latest
#   docker inspect --format '{{index .RepoDigests 0}}' docker.io/archlinux/archlinux:latest
# and paste the result here, e.g. BUILD_IMAGE="docker.io/archlinux/archlinux@sha256:<digest>".
BUILD_IMAGE="docker.io/archlinux/archlinux:latest"

REPO_URL="https://github.com/senna1147/skuld/releases/download/repo"
OFFLINE=0
SIGNED=no
CONFIG_FILE=""
ENGINE=""
# Size budget for the normal ISO. It was 1.4 GB at v0.2.0; the budget leaves room for
# small additions and stops a release that suddenly carries much more.
MAX_SIZE_MIB=""

ISO_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO_ROOT=$(dirname "$ISO_DIR")
OUT_DIR=$ISO_DIR/out

die() { printf 'build.sh: %s\n' "$*" >&2; exit 1; }
usage() { sed -n '2,18p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

while (($#)); do
    case "$1" in
        --offline) OFFLINE=1; shift ;;
        --signed) SIGNED=yes; shift ;;
        --repo-url) [[ $# -ge 2 ]] || die "--repo-url needs a value"; REPO_URL=$2; shift 2 ;;
        --config) [[ $# -ge 2 ]] || die "--config needs a value"; CONFIG_FILE=$2; shift 2 ;;
        --engine) [[ $# -ge 2 ]] || die "--engine needs a value"; ENGINE=$2; shift 2 ;;
        --max-size) [[ $# -ge 2 ]] || die "--max-size needs a value"; MAX_SIZE_MIB=$2; shift 2 ;;
        -h | --help) usage; exit 0 ;;
        *) usage >&2; die "unknown argument: $1" ;;
    esac
done

[[ "$REPO_URL" =~ ^https?://[^[:space:]\'\"]+$ ]] || die "invalid --repo-url: $REPO_URL"
if [[ -z "$MAX_SIZE_MIB" ]]; then
    if [[ $OFFLINE == 1 ]]; then MAX_SIZE_MIB=0; else MAX_SIZE_MIB=1600; fi
fi
[[ "$MAX_SIZE_MIB" =~ ^[0-9]+$ ]] || die "--max-size needs a whole number of MiB: $MAX_SIZE_MIB"
if [[ "$SIGNED" == yes && ! -f $REPO_ROOT/pkg/skuld-keyring/skuld.gpg ]]; then
    die "--signed needs pkg/skuld-keyring/skuld.gpg (see pkg/README.md)"
fi
if [[ -n "$CONFIG_FILE" ]]; then
    [[ -f "$CONFIG_FILE" ]] || die "--config: no such file: $CONFIG_FILE"
    CONFIG_FILE=$(cd "$(dirname "$CONFIG_FILE")" && pwd)/$(basename "$CONFIG_FILE")
fi

if [[ -z "$ENGINE" ]]; then
    if command -v podman >/dev/null; then ENGINE=podman
    elif command -v docker >/dev/null; then ENGINE=docker
    else die "neither podman nor docker is installed"
    fi
fi
command -v "$ENGINE" >/dev/null || die "$ENGINE is not installed"

# Same version rule as pkg/build.sh, computed here because git refuses to read the
# read-only mount (owned by another user) inside the container.
PKGVER=$(tr -d '[:space:]' <"$REPO_ROOT/version")
if count=$(git -C "$REPO_ROOT" rev-list --count HEAD 2>/dev/null); then PKGVER+=".r$count"; fi

mkdir -p "$OUT_DIR"

MOUNTS=(-v "$REPO_ROOT:/src:ro" -v "$OUT_DIR:/out")
[[ -n "$CONFIG_FILE" ]] && MOUNTS+=(-v "$CONFIG_FILE:/skuld.conf:ro")

printf 'Building with %s in %s\n' "$ENGINE" "$BUILD_IMAGE"
printf '  skuld packages %s, offline: %s, updates from %s (signed: %s), skuld.conf: %s\n' \
    "$PKGVER" "$([[ $OFFLINE == 1 ]] && echo yes || echo no)" "$REPO_URL" "$SIGNED" "${CONFIG_FILE:-none}"

# --privileged: mkarchiso mounts proc/sys/dev inside the root it builds.
"$ENGINE" run --rm -i --privileged \
    "${MOUNTS[@]}" \
    -e SKULD_PKGVER="$PKGVER" \
    -e REPO_URL="$REPO_URL" \
    -e SIGNED="$SIGNED" \
    -e OFFLINE="$OFFLINE" \
    -e HAS_CONFIG="$([[ -n "$CONFIG_FILE" ]] && echo 1 || echo 0)" \
    -e HOST_UID="$(id -u)" \
    -e HOST_GID="$(id -g)" \
    "$BUILD_IMAGE" \
    bash -s <<'IN_CONTAINER'
set -euo pipefail
P=/tmp/profile
A=$P/airootfs
REPO=/tmp/skuld-repo

pacman -Syu --noconfirm --needed archiso fakeroot binutils

# The Skuld packages, from this checkout, as a pacman repository.
rm -rf "$REPO"
bash /src/pkg/build.sh --native --out "$REPO"

rm -rf "$P" /tmp/work
cp -r /usr/share/archiso/configs/releng "$P"

# Overlay our files on top of releng.
cp -a /src/iso/profile/airootfs/. "$A/"
cp /src/iso/profile/syslinux/splash.png "$P/syslinux/splash.png"

# The live system is Skuld too: skuld-system gives it the identity (os-release, issue).
printf '\n[skuld]\nSigLevel = Optional TrustAll\nServer = file://%s\n' "$REPO" >>"$P/pacman.conf"
# Extra live packages (comments and blank lines stripped).
sed -e 's/#.*//' -e 's/[[:space:]]*$//' -e '/^$/d' /src/iso/profile/packages.extra >>"$P/packages.x86_64"

# What the installer reads: where installed systems get updates from.
printf 'SKULD_REPO_URL=%s\nSKULD_SIGNED=%s\n' "$REPO_URL" "$SIGNED" >"$A/etc/skuld-iso.conf"

# The repository the installer installs from, carried on the ISO.
mkdir -p "$A/opt/skuld-repo"
cp "$REPO"/* "$A/opt/skuld-repo/"
if [[ "$OFFLINE" == 1 ]]; then
    # Every package any install can ask for, with dependencies, into the same repository.
    mkdir -p /tmp/offline-db
    mapfile -t wanted < <(bash "$A/usr/local/bin/skuld-install" --list-packages)
    [[ "$SIGNED" == yes ]] && wanted+=(skuld-keyring)
    pacman -Syw --noconfirm --config "$P/pacman.conf" --dbpath /tmp/offline-db \
        --cachedir "$A/opt/skuld-repo" "${wanted[@]}"
    rm -f "$A"/opt/skuld-repo/*.sig "$A"/opt/skuld-repo/skuld.db* "$A"/opt/skuld-repo/skuld.files*
    (cd "$A/opt/skuld-repo" && repo-add --quiet skuld.db.tar.gz ./*.pkg.tar.*)
    touch "$A/opt/skuld-repo/OFFLINE"
fi
if [[ "$HAS_CONFIG" == 1 ]]; then
    cp /skuld.conf "$A/skuld.conf"
fi

# Identity: the image, its boot menus and its directory on the medium say Skuld.
sed -i \
    -e 's|^iso_name=.*|iso_name="skuld"|' \
    -e 's|^iso_label="ARCH_|iso_label="SKULD_|' \
    -e 's|^iso_publisher=.*|iso_publisher="Skuld <https://github.com/senna1147/skuld>"|' \
    -e 's|^iso_application=.*|iso_application="Skuld Installer"|' \
    -e 's|^install_dir=.*|install_dir="skuld"|' \
    "$P/profiledef.sh"
grep -q '^iso_label="SKULD_' "$P/profiledef.sh" || { echo "profiledef.sh: iso_label not patched" >&2; exit 1; }
# The offline ISO gets its own file name, so it never overwrites the normal one.
[[ "$OFFLINE" == 1 ]] && sed -i 's|^iso_name=.*|iso_name="skuld-offline"|' "$P/profiledef.sh"
sed -i \
    -e 's/Arch Linux \(install\|live\) medium/Skuld Installer/g' \
    -e 's/Arch Linux/Skuld/g' \
    "$P"/syslinux/*.cfg "$P"/efiboot/loader/entries/*.conf "$P"/grub/*.cfg
if grep -rIl 'Arch Linux' "$P/syslinux" "$P/efiboot" "$P/grub"; then
    echo "boot menus still mention Arch Linux (files above)" >&2
    exit 1
fi
grep -rq 'Skuld Installer' "$P/efiboot/loader/entries" "$P/syslinux" "$P/grub" ||
    { echo "boot menus were not rebranded: releng changed, update iso/build.sh" >&2; exit 1; }
{
    # Use zstd for SquashFS: much faster than xz and avoids squashfs-tools 4.7.x xz uncompress error 9.
    echo "airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '12' '-b' '1M')"
    echo 'file_permissions+=('
    echo '  ["/usr/local/bin/skuld-install"]="0:0:755"'
    echo '  ["/root/.automated_script.sh"]="0:0:755"'
    [[ "$HAS_CONFIG" == 1 ]] && echo '  ["/skuld.conf"]="0:0:600"'
    echo ')'
} >>"$P/profiledef.sh"
bash -n "$P/profiledef.sh"

mkarchiso -v -w /tmp/work -o /out "$P"

cd /out
for iso in skuld-*.iso; do
    [[ -e "$iso.sha256" && "$iso.sha256" -nt "$iso" ]] || sha256sum "$iso" >"$iso.sha256"
done
chown "$HOST_UID:$HOST_GID" /out/skuld-*
ls -l /out
IN_CONTAINER

# The ISO this run built is the newest one in the output directory.
iso=$(ls -t "$OUT_DIR"/skuld-*.iso 2>/dev/null | head -n 1)
[[ -n "$iso" ]] || die "no ISO in $OUT_DIR"
size_mib=$(( $(stat -c %s "$iso") / 1048576 ))
if (( MAX_SIZE_MIB > 0 )); then
    printf '\nSize: %s MiB (budget %s MiB)\n' "$size_mib" "$MAX_SIZE_MIB"
    (( size_mib <= MAX_SIZE_MIB )) ||
        die "$(basename "$iso") is $size_mib MiB, over the $MAX_SIZE_MIB MiB budget: find what grew, or raise it with --max-size"
else
    printf '\nSize: %s MiB (no budget)\n' "$size_mib"
fi

printf '\nDone: %s\n' "$OUT_DIR"
