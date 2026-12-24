#!/usr/bin/env bash
# Build the AedwenOS ISO with archiso's mkarchiso.
#
#   ./build.sh                       # build into ./out, work in /var/tmp/aedwen-work
#   ./build.sh --fast                # lower squashfs compression for quick dev/test builds
#   WORK=/var/tmp/aedwen ./build.sh  # override the work dir
#   ./build.sh --clean               # just delete the work dir (default or $WORK) and exit
#
# The work dir is mkarchiso's scratch space (chroot, airootfs overlay, squashfs
# staging) -- easily several GB. It's wiped at the START of the next build
# (see `rm -rf "$work"` below) but NOT after a build finishes or if one is
# interrupted/killed, so it sits on disk between runs. Use --clean to reclaim
# that space without doing a build.
#
# Must run on an x86-64 Arch / Arch-based system (needs mkarchiso + pacman).
# Non-Arch hosts: build inside an Arch container/VM -- see README.
#   pacman -S archiso
set -euo pipefail

here="$(dirname "$(readlink -f "$0")")"
profile="$here/iso"
out="${OUT:-$here/out}"

# --fast: skip the slow max-ratio squashfs compression (zstd -19) in favor of
# a much quicker level, for iterating in a VM. Read from iso/profiledef.sh.
export FAST=0
CLEAN=0
for arg in "$@"; do
    case "$arg" in
        --fast) FAST=1 ;;
        --clean) CLEAN=1 ;;
        *) echo "error: unknown argument '$arg'" >&2; exit 1 ;;
    esac
done

# mkarchiso needs a POSIX filesystem for the work dir (creates symlinks, sets
# ownership + xattrs). This repo often lives on NTFS/exFAT, where that fails
# with "cannot create symbolic link ... Invalid argument" and silently yields
# a broken chroot (0-byte initramfs -> "VFS: unable to mount root fs" panic).
# Default work/ to a local ext4/btrfs path; override with WORK=.
work="${WORK:-/var/tmp/aedwen-work}"

if [[ "$CLEAN" == 1 ]]; then
    if [[ $EUID -ne 0 ]]; then
        exec sudo WORK="$work" "$0" --clean
    fi
    echo ">> removing $work"
    rm -rf -- "$work"
    exit 0
fi

fstype="$(findmnt -no FSTYPE --target "$(dirname "$work")" 2>/dev/null || true)"
case "$fstype" in
    ntfs|ntfs3|exfat|vfat|fat|msdos|fuseblk)
        echo "error: work dir '$work' is on '$fstype' -- mkarchiso needs ext4/btrfs/xfs." >&2
        echo "       run: WORK=\$HOME/aedwen-work ./build.sh   (on a POSIX filesystem)" >&2
        exit 1 ;;
esac

if [[ $EUID -ne 0 ]]; then
    exec sudo --preserve-env=SOURCE_DATE_EPOCH,FAST WORK="$work" OUT="$out" "$0" "$@"
fi

command -v mkarchiso >/dev/null || { echo "install 'archiso' first"; exit 1; }
command -v mcopy >/dev/null || { echo "install 'mtools' first (Limine boot menu on the ISO)"; exit 1; }

# --- preflight: fail fast on the things that otherwise surface as a cryptic
# "target not found" or keyring error 20 minutes into the build. ---
localrepo="$profile/localrepo"
for pkg in $(grep -oE '^(calamares|ckbcomp|aedwen-(qstyle|decoration|tools))$' "$profile/packages.x86_64"); do
    if ! compgen -G "$localrepo/${pkg}-[0-9]*.pkg.tar.zst" >/dev/null; then
        echo "error: $pkg is not staged in iso/localrepo/ -- run ./scripts/build-localrepo.sh (as your normal user) first" >&2
        exit 1
    fi
done
[[ -f "$localrepo/aedwen-local.db" ]] || { echo "error: iso/localrepo/aedwen-local.db missing -- run ./scripts/build-localrepo.sh" >&2; exit 1; }
[[ -f /etc/pacman.d/chaotic-mirrorlist ]] || { echo "error: chaotic-mirrorlist not installed on the build host -- see iso/pacman.conf" >&2; exit 1; }
pacman-key --list-keys 3056513887B78AEB &>/dev/null || { echo "error: chaotic-aur key not in the build host keyring -- see iso/pacman.conf" >&2; exit 1; }

# iso/pacman.conf is only used by mkarchiso on the build host; render the
# absolute local-repo path into a temp copy rather than hardcoding a checkout
# location in the repo.
pacconf="$(mktemp --suffix=.pacman.conf)"
trap 'rm -f "$pacconf"' EXIT
sed "s|@LOCALREPO@|$localrepo|" "$profile/pacman.conf" > "$pacconf"

# Tie the ISO's version string (and thus its output filename -- see
# iso/profiledef.sh) to the exact source it was built from, so same-day
# rebuilds don't overwrite each other and the artifact is traceable back to
# a commit. `-c safe.directory` sidesteps git's ownership check, since this
# runs as root against a repo owned by the invoking user.
export GIT_HASH
GIT_HASH="$(git -C "$here" -c safe.directory="$here" rev-parse --short HEAD 2>/dev/null || echo unknown)"
export GIT_DIRTY=""
[[ -n "$(git -C "$here" -c safe.directory="$here" status --porcelain 2>/dev/null)" ]] && GIT_DIRTY="-dirty"

[[ "$FAST" == 1 ]] && echo "--fast: using low squashfs compression for a quicker build"

# The folders the files below go in. Made here so that they belong to the
# invoking user: left to "install -D", root would own them, and git could then
# not switch branches or pull.
install -d -o "${SUDO_UID:-0}" -g "${SUDO_GID:-0}" \
    "$profile/airootfs/usr/share/aedwenos" "$profile/airootfs/usr/lib/aedwen"
# Ship the package list onto the ISO: aedwen-postinstall removes what is below
# its LIVE ONLY marker from an installed system. Owned by the invoking user, not root.
install -Dm644 -o "${SUDO_UID:-0}" -g "${SUDO_GID:-0}" "$profile/packages.x86_64" \
    "$profile/airootfs/usr/share/aedwenos/packages.x86_64"
# aedwen-cursors, aedwen-icons and aedwen-apps build the accent/tonal cursor, icon and Konsole/Kate themes on the user's machine
# with the same generator the static themes come from. The Appearance
# settings (aedwen-tools) run the colour scheme, Plymouth and Limine
# generators from here too, for a custom accent or contrast.
install -Dm644 -o "${SUDO_UID:-0}" -g "${SUDO_GID:-0}" -t "$profile/airootfs/usr/lib/aedwen" \
    "$here/scripts/generate-cursors.py" "$here/scripts/generate-icons.py" \
    "$here/scripts/generate-app-themes.py" "$here/scripts/generate-desktop-wallpaper.py" \
    "$here/scripts/icon_glyphs.json" "$here/scripts/icon_symbolic_glyphs.json" "$here/scripts/palette_lib.py" \
    "$here/scripts/generate-colorscheme.py" "$here/scripts/generate-plymouth-assets.py" \
    "$here/scripts/generate-limine-wallpaper.py" "$here/scripts/m3_shapes.py" \
    "$here/scripts/generate-gtk-theme.py" "$here/scripts/hct.py"
# the eagle mark the wallpaper generator draws (aedwen-apps)
install -Dm644 -o "${SUDO_UID:-0}" -g "${SUDO_GID:-0}" \
    "$profile/airootfs/etc/calamares/branding/aedwenos/logo.png" "$profile/airootfs/usr/lib/aedwen/eagle.png"

# Python caches left by running the helpers from the checkout: git ignores
# them, but mkarchiso would copy them onto the ISO (into /usr/local/bin).
find "$profile/airootfs" -type d -name __pycache__ -prune -exec rm -rf -- {} +

rm -rf "$work"
mkdir -p "$work" "$out"

mkarchiso -v -w "$work" -o "$out" -C "$pacconf" "$profile"

# archiso only boots UEFI through systemd-boot; swap in the AedwenOS Limine
# menu (the one the installed system gets) on the finished ISO.
iso="$(ls -t "$out"/*.iso | head -n1)"
"$here/scripts/limine-live-esp.sh" "$iso" "$work/x86_64/airootfs"

echo
echo "ISO written to: $out"
ls -lh "$out"/*.iso
