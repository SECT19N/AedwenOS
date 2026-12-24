#!/bin/bash
# AedwenOS: boot read-only Btrfs snapshots with a temporary writable layer
# (see snapshot-overlay.sh). Included whenever the btrfs module is.

check() {
    dracut_module_included btrfs || return 1
    return 0
}

depends() {
    echo btrfs
}

installkernel() {
    hostonly='' instmods overlay
}

install() {
    inst_multiple btrfs findmnt mkdir mount sed umount
    inst_hook pre-pivot 01 "$moddir/snapshot-overlay.sh"
}
