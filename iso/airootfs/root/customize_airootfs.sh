#!/usr/bin/env bash
# Standard archiso hook: mkarchiso runs this via arch-chroot while building the
# live root, then deletes it. Bakes a fully populated, trusted keyring into the
# squashfs so `pacman -S` works on the live medium without a runtime
# `pacman-key --init` (which fails on the read-only-backed live root -- see
# aedwen-install for the equivalent step run against the installed system).
set -e -u
pacman-key --init
# Keyring names are the file stems under /usr/share/pacman/keyrings/ --
# chaotic-keyring ships "chaotic.gpg", not "chaotic-aur.gpg".
pacman-key --populate archlinux chaotic

# Keep glibc's full /etc/locale.gen and enable one line in it. Calamares and
# aedwen-install can only enable lines that are there: with a short file of our
# own, any other language ended up selected but never generated.
sed -i 's/^#\(en_US\.UTF-8 UTF-8\)/\1/' /etc/locale.gen
grep -q '^en_US\.UTF-8 UTF-8' /etc/locale.gen
grep -q '^#ckb_IQ UTF-8' /etc/locale.gen

# mkarchiso installs packages with the *host's* pacman. CachyOS patches its
# pacman to record the source repo as an %INSTALLED_DB% field in
# /var/lib/pacman/local/*/desc; vanilla Arch pacman (what the ISO ships) does
# not know that key and warns "unknown key '%INSTALLED_DB%' in local database"
# once per package. Strip the field so the local db is plain Arch format.
# No-op when building on a host whose pacman does not write it.
sed -i '/^%INSTALLED_DB%$/,/^$/d' /var/lib/pacman/local/*/desc

# The [aedwen-local] packages are built ahead of time, against whatever Arch
# shipped that day. When a library they use moves to a new version, pacman
# doesn't notice and the ISO gets an installer that can't start. Stop here
# instead, before the slow compression.
broken=0
for pkg in calamares aedwen-qstyle aedwen-decoration aedwen-tools; do
    missing="$(pacman -Qlq "$pkg" 2>/dev/null | while read -r f; do
        [[ -f $f && $(head -c4 "$f" | tr -d '\0') == $'\x7fELF' ]] || continue
        ldd "$f" 2>/dev/null | awk '/not found/ {print $1}'
    done | sort -u | xargs)"
    [[ -z $missing ]] && continue
    echo "error: $pkg needs libraries this ISO doesn't have: $missing" >&2
    broken=1
done
if (( broken )); then
    echo "error: rebuild them with ./scripts/build-localrepo.sh --force, then build the ISO again" >&2
    exit 1
fi
