#!/usr/bin/env python3
"""
Generate the AedwenOS Limine boot menu: the wallpaper and the global
limine.conf options (System Surfaces design, "Bootloader · Limine").

The eagle and "AedwenOS" in the primary colour, and below them a rounded card
with the menu. The background is the boot splash's (the palette's `surface`),
so going from the menu to the splash changes nothing but the content.

Limine can only print fixed-width text, so the picture is split:

- In the wallpaper (1920x1080, stretched): the background, the eagle, the
  "AedwenOS" wordmark (IBM Plex Mono Bold), the card and its border.
- Drawn by Limine, inside the card: the entries, the entry comment and the
  countdown. A long list of snapshots scrolls there.

All colours are roles of the dark Expressive palette (palette_lib.py) at the
seed hue, the ones the desktop uses.

- `term_foreground` is the primary colour. Limine highlights the selected
  entry in reverse video, so the selected entry becomes a primary bar with
  dark text, as in the design. The other entries are drawn in primary as
  well, since reverse video ties the two together.
- The countdown uses the dimmed text colour, with its number in primary
  (`interface_help_colour[_bright]`).
- Entry comments print in the terminal's cyan, which the palette sets to the
  dimmed text colour.

It also writes usr/share/limine/aedwen-limine.conf: the global options both
boot menus start from. Those are the installed system's
(aedwen-bootloader-setup.sh appends its entries) and the live ISO's
(scripts/limine-live-esp.sh).

Usage:
    scripts/generate-limine-wallpaper.py [--seed violet | --hue 295]
                                         [--out PNG] [--conf FILE]
                                         [--eagle PNG]

Requires python-cairo, and IBM Plex Mono for the wordmark (ttf-ibm-plex; cairo
silently falls back to another font without it). The AedwenOS appearance tool
runs this as root, with --hue, to recolour the menu.
"""

import argparse
import math
import os
import sys

import cairo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from palette_lib import DEFAULT_SEED, SEEDS, palette  # noqa: E402

W, H = 1920, 1080
# Limine's terminal starts this far in from every screen edge, whatever the
# resolution. Don't go above 100: Limine 12 drops to its plain text menu when
# fewer than 16 rows (32 px each at this font scale) fit, and a 720 px high
# screen has just enough at 96.
TERM_MARGIN = 96
# The card holds the menu, which starts a few rows below the terminal's top,
# and the countdown two rows from its bottom -- also when a smaller or larger
# screen stretches this picture but not the margin. 1200 px is 66 characters;
# entry comments should stay shorter than that.
CARD_W, CARD_H = 1200, 840
CARD_Y = 164
RADIUS = 44
# header, centred between the top of the screen and the card
HEADER_Y = 88
EAGLE = 56
WORDMARK_PX = 40


def rgb(hex_color, alpha=1.0):
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i : i + 2], 16) / 255 for i in (0, 2, 4)) + (alpha,)


def colours(H_):
    """The menu's colours at hue H_, as roles of the desktop's dark palette."""
    p = palette(H_, dark=True, expressive=True)
    return {
        "backdrop": p["surface"],
        "card": p["sc"],
        "border": p["outline-v"],
        "text": p["on-s"],
        "dim": p["on-sv"],
        "primary": p["primary"],
    }


def rounded_rect(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def draw(path, c, eagle_png):
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    ctx = cairo.Context(surface)
    ctx.set_source_rgba(*rgb(c["backdrop"]))
    ctx.paint()

    x, y = (W - CARD_W) / 2, CARD_Y
    rounded_rect(ctx, x, y, CARD_W, CARD_H, RADIUS)
    ctx.set_source_rgba(*rgb(c["card"]))
    ctx.fill()
    # 1 px inset border (design), 1.5 px at this scale
    rounded_rect(ctx, x + 0.75, y + 0.75, CARD_W - 1.5, CARD_H - 1.5, RADIUS - 0.75)
    ctx.set_line_width(1.5)
    ctx.set_source_rgba(*rgb(c["border"]))
    ctx.stroke()

    # header above the card: eagle + wordmark, centred together
    ctx.select_font_face("IBM Plex Mono", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(WORDMARK_PX)
    word = "AedwenOS"
    ext = ctx.text_extents(word)
    gap = 16
    total = EAGLE + gap + ext.x_advance
    hx = (W - total) / 2
    cy = HEADER_Y
    if eagle_png and os.path.exists(eagle_png):
        mask = cairo.ImageSurface.create_from_png(eagle_png)
        s = EAGLE / max(mask.get_width(), mask.get_height())
        ctx.save()
        ctx.translate(hx, cy - EAGLE / 2)
        ctx.scale(s, s)
        ctx.set_source_rgba(*rgb(c["primary"]))
        ctx.mask_surface(mask, 0, 0)
        ctx.restore()
    else:
        total = ext.x_advance
        hx = (W - total) / 2 - EAGLE - gap
    ctx.set_source_rgba(*rgb(c["primary"]))
    ctx.move_to(hx + EAGLE + gap, cy - (ext.y_bearing + ext.height / 2))
    ctx.show_text(word)

    tmp = path + ".tmp"
    surface.write_to_png(tmp)
    os.replace(tmp, path)


def conf_text(c):
    hx = lambda k: c[k].lstrip("#")  # noqa: E731
    # black, red, green, brown, blue, magenta, cyan, gray; cyan carries the
    # entry comments, so it is the dimmed text colour
    palette8 = [hx("card"), "ff9b93", "a6d6a0", "e7c27a", hx("primary"), hx("primary"), hx("dim"), hx("text")]
    return (
        "# AedwenOS boot menu look -- generated by scripts/generate-limine-wallpaper.py;\n"
        "# do not edit by hand (the Appearance settings rewrite it for a new accent).\n"
        "# Boot entries are appended after this by the installer / build.sh.\n"
        "timeout: 3\n"
        "wallpaper: boot():/limine-wallpaper.png\n"
        "wallpaper_style: stretched\n"
        f"backdrop: {hx('backdrop')}\n"
        f"interface_resolution: {W}x{H}\n"
        "interface_branding:\n"
        "interface_help_hidden: yes\n"
        f"interface_help_colour: {hx('dim')}\n"
        f"interface_help_colour_bright: {hx('primary')}\n"
        f"term_foreground: {hx('primary')}\n"
        f"term_foreground_bright: {hx('text')}\n"
        "term_background: ff000000\n"
        f"term_background_bright: {hx('card')}\n"
        f"term_palette: {';'.join(palette8)}\n"
        f"term_margin: {TERM_MARGIN}\n"
        "term_margin_gradient: 0\n"
        # design: 11.5 px type on a ~640 px preview, about 2x Limine's 8x16
        "term_font_scale: 2x2\n"
    )


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--seed", choices=SEEDS.keys())
    g.add_argument("--hue", type=int, help="custom accent hue, 0-359")
    ap.add_argument("--out", default="iso/airootfs/usr/share/limine/aedwen-wallpaper.png")
    ap.add_argument("--conf", default="iso/airootfs/usr/share/limine/aedwen-limine.conf")
    ap.add_argument("--eagle", default=None,
                    help="eagle mask PNG (default: aedwen-eagle-mask.png next to --out)")
    args = ap.parse_args()

    if args.hue is not None:
        if not 0 <= args.hue <= 359:
            sys.exit("--hue must be 0..359")
        H_ = args.hue
    else:
        H_ = SEEDS[args.seed or DEFAULT_SEED]
    c = colours(H_)
    eagle = args.eagle or os.path.join(os.path.dirname(os.path.abspath(args.out)), "aedwen-eagle-mask.png")

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    draw(args.out, c, eagle)
    print(f"Wrote {args.out} ({W}x{H}, hue={H_})")

    tmp = args.conf + ".tmp"
    with open(tmp, "w") as f:
        f.write(conf_text(c))
    os.replace(tmp, args.conf)
    print(f"Wrote {args.conf}")


if __name__ == "__main__":
    main()
