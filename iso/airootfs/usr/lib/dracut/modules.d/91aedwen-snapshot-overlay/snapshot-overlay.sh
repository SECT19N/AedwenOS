#!/bin/sh
# The boot menu's snapshots are read-only, and the login screen and much else
# needs a writable root. When the root is a read-only Btrfs subvolume, lay a
# tmpfs over it: the session works as usual and its changes are gone after a
# reboot. limine-snapper-restore still restores the untouched snapshot.
# Sourced by dracut: no exit, and never stop the boot -- without the overlay
# the snapshot still reaches a console.

aedwen_snapshot_overlay() {
    [ "$(findmnt -no FSTYPE --mountpoint "$NEWROOT")" = btrfs ] || return 0
    [ "$(btrfs property get -ts "$NEWROOT" ro 2>/dev/null)" = "ro=true" ] || return 0

    _ov=/run/aedwen-overlay
    mkdir -p "$_ov"
    mount -t tmpfs -o mode=0755 aedwen-overlay "$_ov" || { warn "snapshot overlay: no tmpfs"; return 0; }
    mkdir -p "$_ov/upper" "$_ov/work"
    if mount -t overlay -o "lowerdir=$NEWROOT,upperdir=$_ov/upper,workdir=$_ov/work" overlay "$NEWROOT"; then
        info "snapshot overlay: read-only snapshot, changes are kept in RAM"
        # The Btrfs options of fstab's root line don't fit an overlay, and
        # systemd-remount-fs would fail on them. Goes to the overlay, not to
        # the snapshot.
        sed -i '/^[[:space:]]*[^#[:space:]][^[:space:]]*[[:space:]][[:space:]]*\/[[:space:]]/d' "$NEWROOT/etc/fstab"
    else
        warn "snapshot overlay: mount failed, the root stays read-only"
        umount "$_ov"
    fi
}

aedwen_snapshot_overlay
