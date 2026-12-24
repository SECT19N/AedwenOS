#!/usr/bin/env python3
"""
Generate the real, per-user AedwenOS kdeglobals: the actual [Colors:*] /
[WM] / [ColorEffects:*] values (not just a `ColorScheme=` name pointer).

KColorScheme reads its palette straight out of kdeglobals's own [Colors:*]
groups -- it does NOT automatically resolve `ColorScheme=<name>` to
/usr/share/color-schemes/<name>.colors at runtime. That file only exists so
the "Colors" KCM can list it and copy its sections into kdeglobals when a
user picks it from the UI (this is what `plasma-apply-colorscheme` does).
For a default that actually renders on first login, the values need to be
inlined here directly, in both:
  - iso/airootfs/etc/skel/.config/kdeglobals (real per-user file, wins over
    everything, used by every account `useradd -m` creates: the live user
    and every aedwen-install target)
  - iso/airootfs/etc/xdg/kdeglobals (system fallback, for root / any account
    that bypasses skel)

Usage:
    scripts/generate-kdeglobals.py [--seed violet] [--theme dark] [--variant expressive]

Re-run after editing scripts/palette_lib.py or scripts/generate-colorscheme.py's
render_colors() to keep kdeglobals in sync with the .colors files.
"""

import argparse
import configparser
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from palette_lib import SEEDS  # noqa: E402


def _load_render_colors():
    # generate-colorscheme.py has a hyphen, so import it by path instead of name.
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "generate_colorscheme",
        os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "generate-colorscheme.py"
        ),
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.render_colors, mod.hexname


def build_kdeglobals(seed, dark, expressive):
    render_colors, hexname = _load_render_colors()
    base_text = render_colors(seed, dark, expressive)

    cp = configparser.ConfigParser()
    cp.optionxform = str  # preserve KDE's CamelCase keys
    cp.read_string(base_text)

    # Plasma takes an AccentColor here for the user's own choice: it would keep
    # it when another scheme is applied, and mix it into that scheme's colours.
    cp.remove_option("General", "AccentColor")

    # Extra keys layered on top of the generated colour/WM/effects sections.
    cp.set("General", "font", "IBM Plex Sans,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1")
    cp.set("General", "menuFont", "IBM Plex Sans,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1")
    cp.set("General", "toolBarFont", "IBM Plex Sans,9,-1,5,400,0,0,0,0,0,0,0,0,0,0,1")
    cp.set("General", "fixed", "IBM Plex Mono,10,-1,5,400,0,0,0,0,0,0,0,0,0,0,1")
    # Window titles (Aurorae title bars, scripts/generate-aurorae-theme.py):
    # design 14 px semibold = 10.5 pt at 96 dpi, weight 600.
    if not cp.has_section("WM"):
        cp.add_section("WM")
    cp.set("WM", "activeFont", "IBM Plex Sans,10.5,-1,5,600,0,0,0,0,0,0,0,0,0,0,1")

    cp.set("KDE", "LookAndFeelPackage", "org.kde.aedwen.desktop" if dark else "org.kde.aedwen.light.desktop")
    # The pair the Quick Settings "Dark mode" tile (KDE's DarkModeControl)
    # switches between.
    cp.set("KDE", "DefaultDarkLookAndFeel", "org.kde.aedwen.desktop")
    cp.set("KDE", "DefaultLightLookAndFeel", "org.kde.aedwen.light.desktop")
    cp.set("KDE", "SingleClick", "false")
    # Widget style: Breeze with AedwenOS context menus (packages/aedwen-qstyle).
    # KDE reads this from [KDE]; Qt falls back to Breeze if it isn't installed.
    cp.set("KDE", "widgetStyle", "Aedwen")

    cp.add_section("Icons")
    cp.set("Icons", "Theme", "Aedwen-Icons")

    # System sounds (scripts/generate-sounds.py). KNotifications reads the
    # theme from here; without it KDE falls back to Ocean.
    cp.add_section("Sounds")
    cp.set("Sounds", "Theme", "AedwenOS")

    out = io.StringIO()
    cp.write(out, space_around_delimiters=False)
    return out.getvalue()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", default="violet", choices=SEEDS.keys())
    ap.add_argument("--theme", default="dark", choices=["dark", "light"])
    ap.add_argument(
        "--variant", default="expressive", choices=["baseline", "expressive"]
    )
    ap.add_argument("--skel", default="iso/airootfs/etc/skel/.config/kdeglobals")
    ap.add_argument("--xdg", default="iso/airootfs/etc/xdg/kdeglobals")
    args = ap.parse_args()

    content = build_kdeglobals(
        args.seed, args.theme == "dark", args.variant == "expressive"
    )

    for path in (args.skel, args.xdg):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(content)
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
