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
# data dir, and on a private D-Bus session, so your own desktop and settings
# are untouched. The private bus matters: the launcher seeds its pinned apps
# through kactivitymanagerd, which lives on the session bus and would otherwise
# write them into your real start menu. Each widget gets a bus of its own,
# because plasmawindowed is a single-instance app: on a shared one, the later
# widgets open inside the first one's process and their errors end up there.
#
# Usage: scripts/check-shell.sh            (needs plasmawindowed: plasma-sdk
#                                           or plasma-workspace's own copy)
set -uo pipefail

# Services started on a private bus (kactivitymanagerd, ksecretd, the desktop
# portal) outlive it. Stop everything on *this* bus, and only that: the
# desktop's own services have another address in their environment. Wait until
# they are gone, as they may still be writing to the throwaway folders.
stop_bus() {
    local pid try found sig=TERM
    for try in {1..30}; do
        found=0
        for pid in $(pgrep -u "$EUID" .); do
            [[ $pid != "$$" ]] || continue
            if { tr '\0' '\n' <"/proc/$pid/environ"; } 2>/dev/null \
                | grep -qxF "DBUS_SESSION_BUS_ADDRESS=$DBUS_SESSION_BUS_ADDRESS"; then
                kill -s "$sig" "$pid" 2>/dev/null && found=1
            fi
        done
        (( found )) || return 0
        (( try < 15 )) || sig=KILL
        sleep 0.1
    done
}

# Called by check() below, on the private bus of one widget.
if [[ ${1:-} == --on-private-bus ]]; then
    trap stop_bus EXIT
    trap 'exit 130' INT TERM
    timeout -k 2 8 plasmawindowed "$2" >"$3" 2>&1
    exit
fi

for tool in dbus-run-session plasmawindowed; do
    command -v "$tool" >/dev/null || { echo "$tool not found" >&2; exit 2; }
done

root=$(cd "$(dirname "$0")/.." && pwd)
air=$root/iso/airootfs
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
trap 'exit 130' INT TERM

export QT_QPA_PLATFORM=offscreen QT_FORCE_STDERR_LOGGING=1
export XDG_DATA_DIRS=$air/usr/share:/usr/local/share:/usr/share
export QML_IMPORT_PATH=$air/usr/lib/qt6/qml

check() { # one widget; writes $tmp/<id>.result
    local id=$1 log=$tmp/$1.log errors rc
    # its own config and data: the widgets run side by side
    export XDG_CONFIG_HOME=$tmp/$id/config XDG_DATA_HOME=$tmp/$id/data
    mkdir -p "$XDG_CONFIG_HOME" "$XDG_DATA_HOME"
    cp "$air/etc/xdg/kdeglobals" "$XDG_CONFIG_HOME/"
    dbus-run-session -- bash "$root/scripts/check-shell.sh" --on-private-bus "$id" "$log" >"$tmp/$id.bus" 2>&1
    rc=$?
    # QML errors carry the file:line of the offending .qml; tile failures are
    # logged by the quick-settings popup itself.
    errors=$(grep -E "(\.qml:[0-9]+|aedwen quicksettings: tile .* failed)" "$log" \
             | grep -vE "Injection of parameters into signal handlers is deprecated" | sort -u)
    # 124 and 137: still running when the time was up, as it should be
    if [[ $rc != 124 && $rc != 137 ]]; then
        errors+=${errors:+$'\n'}"stopped by itself (exit code $rc): $(tail -n 1 "$log")"
    fi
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
