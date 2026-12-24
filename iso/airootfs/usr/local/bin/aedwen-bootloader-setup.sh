#!/usr/bin/env bash
# AedwenOS: write the installed system's Limine boot entries and register
# Limine with the firmware. Run once by aedwen-postinstall, inside the target
# chroot, when /etc/fstab and the dracut initramfs exist. Removed from the
# target by the last install step.
set -euo pipefail

ROOT_UUID=$(findmnt -no UUID /)
# zswap off: the kernel turns it on by default, and in front of zram it only
# compresses every page a second time.
ROOT_ARGS="root=UUID=$ROOT_UUID rw rootfstype=btrfs rootflags=subvol=@ zswap.enabled=0"
CMDLINE="$ROOT_ARGS quiet splash"
if [[ -f /etc/aedwen-nvidia-detected ]]; then CMDLINE+=" nvidia_drm.modeset=1"; fi
# Hibernation target: the real swap partition Calamares' "suspend" choice
# creates (see partition.conf), already in /etc/fstab by this point. zram
# (higher priority, see /etc/systemd/zram-generator.conf) handles day-to-day
# swapping instead -- this partition exists only so `systemctl hibernate` has
# somewhere to write the resume image. No swap line in fstab just means no
# resume= and hibernate stays unavailable.
SWAP_UUID=$(awk '$3 == "swap" && sub(/^UUID=/, "", $1) { print $1; exit }' /etc/fstab)
if [[ -n $SWAP_UUID ]]; then CMDLINE+=" resume=UUID=$SWAP_UUID"; fi

# The global look (timeout, wallpaper, colours) is shared with the live ISO's
# menu: scripts/generate-limine-wallpaper.py writes it.
#
# The kernels are sub-entries of an "AedwenOS" group because
# limine-snapper-sync only takes snapshots of kernels it finds as
# "//<kernel>" inside "/<OS>". It adds the "Snapshots" group there itself, with
# the first snapshot (an empty one written here would be a dead entry).
# default_entry must name the kernel: the default is entry 1, here the group,
# and Limine doesn't boot automatically when the default is a group.
#
# Fallback entry: same kernel and initramfs (dracut builds a generic,
# non-host-only image anyway), but boot messages instead of the splash and
# nomodeset, so a broken GPU driver can't stop you reaching a console.
{
    cat /usr/share/limine/aedwen-limine.conf
    cat <<EOF
default_entry: AedwenOS/linux-zen

/+AedwenOS
//linux-zen
    protocol: linux
    kernel_path: boot():/vmlinuz-linux-zen
    module_path: boot():/initramfs-linux-zen.img
    cmdline: $CMDLINE
//fallback
    comment: Basic graphics, if the desktop won't start
    protocol: linux
    kernel_path: boot():/vmlinuz-linux-zen
    module_path: boot():/initramfs-linux-zen.img
    cmdline: $ROOT_ARGS nomodeset
EOF
} >/boot/limine.conf

# Firmware boot entry. Best effort: some firmware (and VMs without NVRAM)
# refuse it, and BOOTX64.EFI at the fallback path still boots.
ESP=$(findmnt -no SOURCE /boot)
DISK=/dev/$(lsblk -no PKNAME "$ESP" | head -1)
PART=$(lsblk -no PARTN "$ESP" | tr -d ' ' | head -1)
efibootmgr --create --disk "$DISK" --part "$PART" \
  --label AedwenOS --loader '\EFI\BOOT\BOOTX64.EFI' --unicode || true
