#!/usr/bin/env bash
# Load every AedwenOS shell widget (org.aedwen.*) against the Plasma
# installed on this machine and fail on QML errors.
#
# The widgets use some KDE-internal QML APIs (kicker, volume, brightness,
# power profiles, ...) that can change between Plasma releases; AedwenOS is
# rolling, so run this after a Plasma update and before building an ISO.
# Quick-settings tiles that fail to load are reported by name.
#
# Nothing is installed: widgets are loaded from the repo through
# XDG_DATA_DIRS / QML_IMPORT_PATH, offscreen, with a throwaway config and
# data dir, and on a private D-Bus session (re-exec below), so your own
# desktop and settings are untouched. The private bus matters: the launcher
# seeds its pinned apps through kactivitymanagerd, which lives on the session
# bus and would otherwise write them into your real start menu.
#
# Usage: scripts/check-shell.sh            (needs plasmawindowed: plasma-sdk
#                                           or plasma-workspace's own copy)
set -uo pipefail

# Re-run on a private session bus so nothing reaches the real desktop's daemons.
if [[ -z ${AEDWEN_CHECK_ISOLATED:-} ]]; then
    command -v dbus-run-session >/dev/null || { echo "dbus-run-session not found (needed so the check cannot touch your desktop)" >&2; exit 2; }
    AEDWEN_CHECK_ISOLATED=1 exec dbus-run-session -- "$0" "$@"
fi

root=$(cd "$(dirname "$0")/.." && pwd)
air=$root/iso/airootfs
tmp=$(mktemp -d)

# Services started on the private bus (kactivitymanagerd, ksecretd, the desktop
# portal) outlive it and this script. Stop everything on *this* bus, and only
# that: the desktop's own services have another address in their environment.
cleanup() {
    local pid
    for pid in $(pgrep -u "$EUID" .); do
        [[ $pid != "$$" ]] || continue
        if { tr '\0' '\n' <"/proc/$pid/environ"; } 2>/dev/null \
            | grep -qxF "DBUS_SESSION_BUS_ADDRESS=$DBUS_SESSION_BUS_ADDRESS"; then
            kill "$pid" 2>/dev/null
        fi
    done
    rm -rf "$tmp"
}
trap cleanup EXIT
trap 'exit 130' INT TERM

command -v plasmawindowed >/dev/null || { echo "plasmawindowed not found" >&2; exit 2; }

export QT_QPA_PLATFORM=offscreen QT_FORCE_STDERR_LOGGING=1
export XDG_DATA_DIRS=$air/usr/share:/usr/local/share:/usr/share
export QML_IMPORT_PATH=$air/usr/lib/qt6/qml

check() { # one widget; writes $tmp/<id>.result
    local id=$1 log=$tmp/$1.log errors
    # its own config and data: the widgets run side by side
    export XDG_CONFIG_HOME=$tmp/$id/config XDG_DATA_HOME=$tmp/$id/data
    mkdir -p "$XDG_CONFIG_HOME" "$XDG_DATA_HOME"
    cp "$air/etc/xdg/kdeglobals" "$XDG_CONFIG_HOME/"
    timeout -k 2 8 plasmawindowed "$id" >"$log" 2>&1
    # QML errors carry the file:line of the offending .qml; tile failures are
    # logged by the quick-settings popup itself.
    errors=$(grep -E "(\.qml:[0-9]+|aedwen quicksettings: tile .* failed)" "$log" \
             | grep -vE "Injection of parameters into signal handlers is deprecated" | sort -u)
    if [[ -n $errors ]]; then
        { echo "FAIL $id"; sed 's/^/    /' <<<"$errors"; } >"$tmp/$id.result"
    else
        echo "ok   $id" >"$tmp/$id.result"
    fi
}

# plasmawindowed never exits by itself, so each widget takes the full timeout:
# run a few at a time.
jobs=0
for dir in "$air"/usr/share/plasma/plasmoids/org.aedwen.*; do
    check "$(basename "$dir")" &
    (( ++jobs % 4 )) || wait
done
wait
cat "$tmp"/*.result
! grep -q '^FAIL' "$tmp"/*.result
