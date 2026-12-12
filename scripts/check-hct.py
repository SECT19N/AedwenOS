#!/usr/bin/env python3
"""Check scripts/hct.py (HCT colour space) and palette_lib.m3_palette().

1. hct.py against values taken from Google's material-color-utilities
   (frozen below, so this needs nothing installed): hex -> (hue, chroma, tone)
   and (hue, chroma, tone) -> hex, the latter within 3 per channel where the
   two gamut mappers differ slightly.
2. The tone of a generated colour is the tone asked for (that is the point of
   HCT: contrast follows from tone, whatever the hue or chroma).
3. m3_palette() holds the WCAG limits for every seed hue, dark and light, so a
   seed taken from any wallpaper or album art gives readable roles.

  python3 -I scripts/check-hct.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hct  # noqa: E402
from palette_lib import contrast_ratio, m3_palette  # noqa: E402

FORWARD = [  # hex, hue, chroma, tone (material-color-utilities)
    ("#4d7fdc", 266.63, 54.77, 53.95), ("#8a64d6", 301.91, 59.06, 51.12),
    ("#1f9a93", 190.84, 41.85, 57.57), ("#3f9a52", 150.05, 52.82, 56.86),
    ("#c4841c", 73.02, 47.47, 60.18), ("#d0507a", 3.13, 63.05, 52.46),
    ("#6750a4", 298.98, 47.86, 40.08), ("#ff0000", 27.41, 113.36, 53.23),
    ("#00ff00", 142.14, 108.41, 87.74), ("#0000ff", 282.79, 87.23, 32.3),
    ("#808080", 209.49, 1.9, 53.59), ("#ffffff", 209.49, 2.87, 100.0),
    ("#123456", 255.35, 29.91, 21.04), ("#fedcba", 68.23, 17.04, 89.77),
]
INVERSE = [  # hue, chroma, tone, hex
    (265, 36, 80, "#acc7ff"), (265, 36, 40, "#435e91"), (25, 84, 80, "#ffb4ab"),
    (25, 84, 40, "#ba1a1a"), (150, 48, 70, "#6dbc77"), (300, 16, 30, "#4a4458"),
    (60, 24, 90, "#ffdcc1"), (200, 6, 98, "#f4fbfa"), (330, 8, 12, "#251d24"),
    (110, 120, 50, "#7d7b00"),
]
# (foreground, background, minimum); the Material 3 roles
PAIRS = [("on-s", "surface", 4.5), ("on-sv", "sc-highest", 4.5), ("on-primary", "primary", 4.5),
         ("on-pc", "pc", 4.5), ("on-sec-c", "sec-c", 4.5), ("on-ter-c", "ter-c", 4.5),
         ("on-err-c", "err-c", 4.5), ("on-secondary", "secondary", 4.5),
         ("on-tertiary", "tertiary", 4.5), ("on-err", "err", 4.5),
         ("inverse-on-s", "inverse-s", 4.5),
         ("primary", "surface", 3.0), ("outline", "surface", 3.0), ("outline", "sc-highest", 3.0)]


def main():
    fails = []
    for x, h, c, t in FORWARD:
        gh, gc, gt = hct.from_hex(x)
        dh = min(abs(gh - h), 360 - abs(gh - h))
        if (c > 3 and dh > 0.1) or abs(gc - c) > 0.1 or abs(gt - t) > 0.1:
            fails.append(f"from_hex {x}: got {gh:.2f} {gc:.2f} {gt:.2f}, want {h} {c} {t}")
    for h, c, t, want in INVERSE:
        got = hct.to_hex(h, c, t)
        d = max(abs(int(got[i:i + 2], 16) - int(want[i:i + 2], 16)) for i in (1, 3, 5))
        if d > 3:
            fails.append(f"to_hex({h}, {c}, {t}): got {got}, want {want}")
    for h in range(0, 360, 7):
        for c in (0, 8, 36, 84):
            for t in (4, 20, 50, 80, 96):
                got = hct.from_hex(hct.to_hex(h, c, t))[2]
                if abs(got - t) > 0.8:
                    fails.append(f"tone of to_hex({h}, {c}, {t}) is {got:.2f}")
    n = 0
    for h in range(0, 360, 3):
        seed = hct.to_hex(h, 50, 50)
        for dark in (True, False):
            p = m3_palette(seed, dark)
            for fg, bg, need in PAIRS:
                n += 1
                r = contrast_ratio(p[fg], p[bg])
                if r < need:
                    fails.append(f"m3_palette hue {h} {'dark' if dark else 'light'} {fg} on {bg}: {r:.2f} (need {need})")
    for f in fails[:30]:
        print("FAIL", f)
    print(f"hct: {len(FORWARD)} forward + {len(INVERSE)} inverse fixtures, tone grid, {n} m3_palette pairs, "
          f"{len(fails)} failing")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
