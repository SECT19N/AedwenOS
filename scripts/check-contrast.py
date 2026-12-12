#!/usr/bin/env python3
"""Check the WCAG contrast of every palette: seeds x dark/light x
expressive/baseline x standard/medium/high.

Text pairs must reach 4.5:1 (standard), 6:1 (medium), 7:1 (high); non-text
pairs (outline, primary against the surface) 3:1, 4.5:1 (medium and high).
Exits 1 on any failure.

Besides the palette's own role pairs, it checks the text colours the shell
derives for containers (a mirror of Theme.qml's pcFg, secCFg, terCFg, errCFg
and readable()): they are mixed from other colours rather than taken from the
palette, so a palette that passes can still give unreadable text there.

  python3 -I scripts/check-contrast.py          # failures only
  python3 -I scripts/check-contrast.py -v       # every ratio
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from palette_lib import CONTRASTS, SEEDS, contrast_ratio, palette_contrast  # noqa: E402
from palette_lib import mix_hex, readable_on  # noqa: E402

# (foreground role, background role, kind)
PAIRS = [
    ("on-s", "surface", "text"), ("on-s", "sc-highest", "text"),
    ("on-sv", "surface", "text"), ("on-sv", "sc-highest", "text"),
    ("on-primary", "primary", "text"), ("on-pc", "pc", "text"),
    ("on-sec-c", "sec-c", "text"), ("on-err-c", "err-c", "text"),
    ("primary", "surface", "ui"), ("outline", "surface", "ui"),
    ("outline", "sc-highest", "ui"),
    ("on-ter-c", "ter-c", "text"),
    ("on-sv", "sc-low", "text"), ("on-sv", "sc", "text"), ("on-sv", "sc-high", "text"),
    ("on-s", "sc-low", "text"), ("on-s", "sc", "text"), ("on-s", "sc-high", "text"),
    ("err", "surface", "text"), ("err", "sc-highest", "text"),
    ("primary", "sc-high", "ui"), ("primary", "sc-highest", "ui"),
    # tooltip: surface-coloured text on the inverse surface (on-s)
    ("surface", "on-s", "text"),
]


def derived_pairs(p, dark):
    """(label, foreground, background) for the container text Theme.qml derives."""
    fg, sf = p["on-s"], p["surface"]
    err_c = mix_hex(sf, p["err"], 0.35 if dark else 0.25)
    out = []
    for label, text, bg in (
        ("pcFg on pc", mix_hex(p["primary"], fg, 0.65), p["pc"]),
        ("secCFg on sec-c", mix_hex(fg, p["primary"], 0.12), p["sec-c"]),
        ("terCFg on ter-c", mix_hex(fg, p["ter-c"], 0.15), p["ter-c"]),
        ("errCFg on err-c", mix_hex(fg, p["err"], 0.25), err_c),
    ):
        out.append((label, readable_on(text, bg, fg, sf), bg))
    return out
MIN = {"standard": {"text": 4.5, "ui": 3.0},
       "medium": {"text": 6.0, "ui": 4.5},
       "high": {"text": 7.0, "ui": 4.5}}


def _load(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"),
                                                  os.path.join(os.path.dirname(os.path.abspath(__file__)), name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def surface_pairs(p, dark):
    """Text on the see-through shell panels, and the inactive GTK title.

    Panels are 86% opaque over a blurred wallpaper (Theme.acrylic): the worst
    wallpaper is pure white under a dark panel and pure black under a light
    one, so test text and glyphs on the fill mixed with that backdrop."""
    from palette_lib import mix_hex
    out = []
    back = "#ffffff" if dark else "#000000"
    for name, role in (("bar", "sc"), ("popup", "sc-high")):
        eff = mix_hex(back, p[role], 0.86)
        for fg in ("on-s", "on-sv"):
            out.append((f"{name} over {'white' if dark else 'black'}: {fg}", p[fg], eff))
    # GTK headerbar:backdrop .title is drawn at opacity 0.62
    out.append(("GTK inactive title", mix_hex(p["sc"], p["on-s"], 0.62), p["sc"]))
    return out


def app_theme_pairs():
    """(label, foreground, background, need) for the Konsole scheme and the
    Kate themes, which carry their own colours (generate-app-themes.py)."""
    import re
    app = _load("generate-app-themes")
    out = []
    for seed, hue in SEEDS.items():
        for high in (False, True):
            scheme, bg, _ = app.konsole_scheme(hue, high)
            cols = {m.group(1): m.group(2) for m in re.finditer(r"\[(\w+)\]\nColor=([\d,]+)", scheme)}
            hexc = lambda csv: "#" + "".join(f"{int(v):02x}" for v in csv.split(","))
            for name, csv in cols.items():
                if name.startswith("Background") or name in ("Color0", "Color0Faint"):
                    continue   # black slot: meant to be dark
                out.append((f"konsole {seed} {'high' if high else 'std'} {name}", hexc(csv), bg,
                            7.0 if high else 4.5))
        for expressive in (True, False):
            for level in CONTRASTS:
                for dark in (True, False):
                    theme, styles, p = app.kate_theme("x", hue, dark, expressive, level)
                    need = 7.0 if level == "high" else 4.5
                    tag = f"kate {seed} {'dark' if dark else 'light'} {'expr' if expressive else 'base'} {level}"
                    for name, st in styles.items():
                        bg = st.get("background-color", p["surface"])
                        out.append((f"{tag} {name}", st["text-color"], bg, need))
                    out.append((f"{tag} LineNumbers", theme["editor-colors"]["LineNumbers"], p["surface"], need))
    return out


def main():
    verbose = "-v" in sys.argv
    fails = checked = 0
    for seed, hue in SEEDS.items():
        for dark in (True, False):
            for expressive in (True, False):
                for level in CONTRASTS:
                    p = palette_contrast(hue, dark, expressive, level)
                    for fg, bg, kind in PAIRS:
                        if fg not in p or bg not in p:
                            continue
                        ratio = contrast_ratio(p[fg], p[bg])
                        need = MIN[level][kind]
                        checked += 1
                        bad = ratio < need
                        fails += bad
                        if bad or verbose:
                            print(f"{'FAIL' if bad else 'ok  '} {seed:6} {'dark ' if dark else 'light'} "
                                  f"{'expr' if expressive else 'base'} {level:8} {fg} on {bg}: "
                                  f"{ratio:5.2f} (need {need})")
                    for label, fg, bg in derived_pairs(p, dark) + surface_pairs(p, dark):
                        ratio = contrast_ratio(fg, bg)
                        # an inactive window's title is dimmed on purpose: AA is enough
                        need = 4.5 if "inactive" in label else MIN[level]["text"]
                        checked += 1
                        bad = ratio < need
                        fails += bad
                        if bad or verbose:
                            print(f"{'FAIL' if bad else 'ok  '} {seed:6} {'dark ' if dark else 'light'} "
                                  f"{'expr' if expressive else 'base'} {level:8} {label}: "
                                  f"{ratio:5.2f} (need {need})")
    for label, fg, bg, need in app_theme_pairs():
        ratio = contrast_ratio(fg, bg)
        checked += 1
        bad = ratio < need
        fails += bad
        if bad or verbose:
            print(f"{'FAIL' if bad else 'ok  '} {label}: {ratio:5.2f} (need {need})")
    print(f"{checked} pairs checked, {fails} failing")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
