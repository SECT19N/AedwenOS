#!/usr/bin/env bash
# AedwenOS: pick the graphics driver for nvidia cards, the one vendor where the
# built-in drivers fall short. AMD and Intel need nothing: amdgpu, i915/xe and
# Mesa are complete. Runs once, during install, inside the target chroot; DKMS
# and the dracut pacman hooks keep the module built for every later kernel.
#
# The device ID says which generation a card is (checked against pci.ids):
#   1e00 and up   Turing and newer (GTX 16, RTX 20 ...)      nvidia-open-dkms
#   1340 - 1dff   Maxwell, Pascal, Volta (GTX 750 - GTX 10)  nvidia-580xx-dkms,
#                 the last driver for them, from chaotic-aur
#   below 1340    Kepler and older (most of GTX 700 and down)  nouveau: their
#                 last nvidia drivers work poorly with Wayland
#
# AEDWEN_LSPCI: a file to read instead of `lspci -n -d 10de::`, and
# AEDWEN_GPU_DRY_RUN=1: only print the packages; both for testing.
set -euo pipefail

say() { echo ":: gpu-setup: $*"; }

rm -f /etc/aedwen-nvidia-detected

if [[ -n ${AEDWEN_LSPCI:-} ]]; then cards=$(<"$AEDWEN_LSPCI"); else cards=$(lspci -n -d 10de::); fi

# "01:00.0 0300: 10de:2783 (rev a1)". Display controllers (class 03xx) only:
# nvidia's onboard audio and USB-C controllers have the same vendor ID.
found=0 modern=0 legacy=0
while read -r id; do
    [[ -n $id ]] || continue
    found=1
    if (( 16#$id >= 0x1e00 )); then modern=1
    elif (( 16#$id >= 0x1340 )); then legacy=1
    fi
done < <(sed -nE 's/^[^ ]+ 03[0-9a-f]{2}: 10de:([0-9a-f]{4}).*/\1/p' <<<"$cards")

if (( ! found )); then
    say "no nvidia GPU detected, nothing to do"
    exit 0
elif (( legacy )); then
    # also with a newer card next to it: 580xx drives both, the newest only one
    pkgs=(nvidia-580xx-dkms nvidia-580xx-utils lib32-nvidia-580xx-utils)
elif (( modern )); then
    pkgs=(nvidia-open-dkms nvidia-utils lib32-nvidia-utils)
else
    say "this nvidia GPU is too old for the current drivers, using nouveau"
    exit 0
fi

say "nvidia GPU detected, installing ${pkgs[0]}"
if [[ -n ${AEDWEN_GPU_DRY_RUN:-} ]]; then echo "${pkgs[*]}"; exit 0; fi

# -Syu, not -S: the Calamares target is a copy of the ISO image, which ships
# without sync databases (mkarchiso deletes them), and installing against a
# fresh database without upgrading would be a partial upgrade. Needs network;
# without it, warn and leave the system on nouveau rather than failing the
# whole install -- the driver can be installed later with the same command.
if ! pacman -Syu --noconfirm --needed "${pkgs[@]}"; then
    say "warning: nvidia driver install failed (no network?), staying on nouveau" >&2
    say "install later with: sudo pacman -Syu ${pkgs[*]}" >&2
    exit 0
fi

# A driver that doesn't build for the kernel doesn't fail the transaction, but
# its package turns nouveau off: the system would start to a black screen.
for pkgbase in /usr/lib/modules/*/pkgbase; do
    kver=$(basename "$(dirname "$pkgbase")")
    if ! modinfo -k "$kver" nvidia >/dev/null 2>&1; then
        say "warning: ${pkgs[0]} did not build for kernel $kver, going back to nouveau" >&2
        pacman -Rns --noconfirm "${pkgs[@]}" || say "warning: could not remove ${pkgs[*]}" >&2
        exit 0
    fi
done

# Early KMS: load the nvidia modules from the initramfs so plymouth/SDDM start
# on KMS instead of falling back to a VESA/EFI framebuffer.
install -Dm644 /dev/stdin /etc/dracut.conf.d/nvidia.conf <<'EOF'
force_drivers+=" nvidia nvidia_modeset nvidia_uvm nvidia_drm "
EOF

# Read by aedwen-bootloader-setup.sh to append nvidia_drm.modeset=1 to the
# kernel command line.
touch /etc/aedwen-nvidia-detected
