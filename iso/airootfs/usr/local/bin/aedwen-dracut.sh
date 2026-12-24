#!/usr/bin/env bash
#
# AedwenOS: (re)generate dracut initramfs images using Arch pkgbase naming
# (/boot/initramfs-<pkgbase>.img -- e.g. initramfs-linux-zen.img) and copy the
# matching kernel to /boot/vmlinuz-<pkgbase>, so the filenames the Limine entry
# points at stay stable across kernel upgrades.
#
# On Arch, the vmlinuz copy and the initramfs build are normally done by
# mkinitcpio's pacman hooks. AedwenOS removes mkinitcpio on the installed system
# and uses dracut, so this helper does both jobs.
#
# Driven by the pacman hooks in /etc/pacman.d/hooks/*dracut* (which pass the
# changed module paths on stdin via NeedsTargets). Can also be run by hand:
#
#   aedwen-dracut.sh install   # rebuild for kernels named on stdin; anything
#                              # else there (a DKMS driver, dracut, plymouth,
#                              # ...) is in every image: rebuild them all
#   aedwen-dracut.sh remove    # delete boot files for kernels named on stdin
#   aedwen-dracut.sh all       # rebuild for every installed kernel
#
set -euo pipefail

cmd="${1:-all}"

build() {  # $1 = kver, $2 = pkgbase
    echo ":: dracut: /boot/{vmlinuz,initramfs}-${2} (kernel ${1})"
    # The initramfs first: it is the one that can run out of space, and a new
    # kernel next to an old initramfs would not boot. dracut replaces the old
    # image only once the new one is complete.
    if ! dracut --force --quiet --kver "$1" "/boot/initramfs-${2}.img"; then
        echo "error: no new initramfs for ${2}; /boot still has the previous kernel and initramfs." >&2
        df -h /boot >&2
        return 1
    fi
    install -Dm644 "/usr/lib/modules/${1}/vmlinuz" "/boot/vmlinuz-${2}"
}

purge() {  # $1 = pkgbase
    echo ":: dracut: removing /boot/{vmlinuz,initramfs}-${1}"
    rm -f "/boot/vmlinuz-${1}" "/boot/initramfs-${1}.img"
}

build_all() {
    local kdir kver pkgbase
    for kdir in /usr/lib/modules/*/; do
        [[ -e "${kdir}pkgbase" ]] || continue
        kver="${kdir#/usr/lib/modules/}"; kver="${kver%/}"
        read -r pkgbase < "${kdir}pkgbase"
        build "$kver" "$pkgbase"
    done
}

if [[ "$cmd" == all ]]; then
    build_all
    exit 0
fi

mapfile -t targets
if [[ "$cmd" == install ]]; then
    for target in "${targets[@]}"; do
        if [[ "${target#/}" != usr/lib/modules/*/pkgbase ]]; then
            build_all
            exit 0
        fi
    done
fi

for target in "${targets[@]}"; do
    target="${target#/}"
    [[ "$target" == usr/lib/modules/*/pkgbase ]] || continue
    kver="${target#usr/lib/modules/}"; kver="${kver%/pkgbase}"
    read -r pkgbase < "/$target"   # pkgbase file is present for both install and PreTransaction remove
    case "$cmd" in
        install) build "$kver" "$pkgbase" ;;
        remove)  purge "$pkgbase" ;;
    esac
done
