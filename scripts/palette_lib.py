"""Shared OKLCH->sRGB palette math for AedwenOS theme generators.

Ported 1:1 from the `palette()` function embedded in the
"AedwenOS System Surfaces" design (claude.ai/design project
"AedwenOS desktop styling"). Keep this in sync with that source if the
design changes -- it is the single place every generator script imports
seed/colour logic from.
"""

import math

# Bump when any generator's output changes. The per-user rebuild helpers
# (aedwen-apps, -icons, -cursors) put it in their stamp, so after an update they
# redraw the files they keep in ~/.local/share and ~/.config.
GENERATOR_VERSION = 6

SEEDS = {"blue": 250, "violet": 295, "teal": 185, "green": 145, "amber": 70, "rose": 10}
SEED_HEX = {
    "blue": "#4d7fdc",
    "violet": "#8a64d6",
    "teal": "#1f9a93",
    "green": "#3f9a52",
    "amber": "#c4841c",
    "rose": "#d0507a",
}


def oklch_to_srgb_hex(L, C, H):
    C = min(C, 0.2)
    a = C * math.cos(math.radians(H))
    b = C * math.sin(math.radians(H))

    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_**3, m_**3, s_**3

    r = 4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s
    g = -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s
    bl = -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s

    def to_srgb(c):
        c = max(0.0, min(1.0, c))
        c = 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
        return round(max(0.0, min(1.0, c)) * 255)

    return "#{:02x}{:02x}{:02x}".format(to_srgb(r), to_srgb(g), to_srgb(bl))


def o(l, c, h):
    return oklch_to_srgb_hex(l, c, h)


def srgb_hex_to_oklch(hex_color):
    """Inverse of oklch_to_srgb_hex: (L, C, H in degrees)."""
    hex_color = hex_color.lstrip("#")

    def lin(i):
        c = int(hex_color[i : i + 2], 16) / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = lin(0), lin(2), lin(4)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s_ = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s_
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s_
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s_
    return L, math.hypot(A, B), math.degrees(math.atan2(B, A)) % 360


def seed_hex_for(hex_color):
    """The seed colour (as in SEED_HEX) for any accent colour, e.g. KDE's
    AccentColor, which is the palette's light primary rather than the seed:
    a preset's own seed when the hue is within 10 degrees of it, otherwise
    a colour at the presets' typical seed lightness/chroma on that hue."""
    _, _, h = srgb_hex_to_oklch(hex_color)
    for name, sh in SEEDS.items():
        if min(abs(h - sh), 360 - abs(h - sh)) <= 10:
            return SEED_HEX[name]
    return oklch_to_srgb_hex(0.6, 0.15, h)


def desktop_seed(kread):
    """The seed of the look a KDE desktop has now; kread(file, group, key) reads
    its settings. An accent the user set in KDE's own Colors page wins.
    Otherwise it is the active colour scheme's: kdeglobals has no AccentColor
    then, since Plasma would tint every scheme with it (generate-kdeglobals.py)."""
    import os

    rgb = kread("kdeglobals", "General", "AccentColor")
    if not rgb:
        dirs = [os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")]
        dirs += (os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share").split(":")
        name = kread("kdeglobals", "General", "ColorScheme")
        for d in dirs:
            try:
                with open(os.path.join(d, "color-schemes", name + ".colors")) as f:
                    rgb = next((l.split("=", 1)[1] for l in f if l.startswith("AccentColor=")), "")
                break
            except OSError:
                continue
    try:
        r, g, b = (int(v) for v in rgb.split(",")[:3])
    except ValueError:
        return SEED_HEX[DEFAULT_SEED]
    return seed_hex_for(f"#{r:02x}{g:02x}{b:02x}")


def palette(H, dark, expressive):
    k = 1.5 if expressive else 1.0
    T = H + 70
    if dark:
        return {
            "surface": o(0.155, 0.012 * k, H),
            "sc-low": o(0.18, 0.015 * k, H),
            "sc": o(0.205, 0.016 * k, H),
            "sc-high": o(0.235, 0.017 * k, H),
            "sc-highest": o(0.265, 0.018 * k, H),
            "on-s": o(0.92, 0.012, H),
            "on-sv": o(0.8, 0.025, H),
            "outline": o(0.62, 0.02, H),
            "outline-v": o(0.36, 0.02, H),
            "primary": o(0.82, 0.11 * k, H),
            "on-primary": o(0.28, 0.09, H),
            "pc": o(0.38, 0.1 * k, H),
            "on-pc": o(0.93, 0.05, H),
            "sec-c": o(0.33, 0.035 * k, H),
            "on-sec-c": o(0.9, 0.025, H),
            "ter-c": o(0.37, 0.08 * k, T),
            "on-ter-c": o(0.93, 0.05, T),
            "err-c": o(0.4, 0.13, 25),
            "on-err-c": o(0.92, 0.05, 25),
            "err": o(0.8, 0.13, 25),
        }
    return {
        "surface": o(0.985, 0.006, H),
        "sc-low": o(0.965, 0.01 * k, H),
        "sc": o(0.95, 0.012 * k, H),
        "sc-high": o(0.935, 0.014 * k, H),
        "sc-highest": o(0.915, 0.016 * k, H),
        "on-s": o(0.21, 0.015, H),
        "on-sv": o(0.42, 0.025, H),
        "outline": o(0.56, 0.02, H),
        "outline-v": o(0.84, 0.015, H),
        "primary": o(0.5, 0.14 * k, H),
        "on-primary": o(1, 0, H),
        "pc": o(0.9, 0.06 * k, H),
        "on-pc": o(0.3, 0.1, H),
        "sec-c": o(0.91, 0.03 * k, H),
        "on-sec-c": o(0.28, 0.03, H),
        "ter-c": o(0.91, 0.06 * k, T),
        "on-ter-c": o(0.3, 0.08, T),
        "err-c": o(0.92, 0.06, 25),
        "on-err-c": o(0.35, 0.13, 25),
        "err": o(0.5, 0.18, 25),
    }


def _hc(H, dark):
    """High-contrast roles (System Surfaces design, section 09: `hc(H)`).
    The design only defines the dark set; the light one mirrors it (black
    on white, primary at the same chroma, dark enough for 7:1)."""
    if dark:
        return {
            "surface": "#000000", "sc-low": "#0a0a0a", "sc": "#111111", "sc-high": "#161616",
            "sc-highest": "#1f1f1f", "on-s": "#ffffff", "on-sv": "#f0f0f0", "outline": "#ffffff",
            "outline-v": "#cfcfcf", "primary": o(0.9, 0.12, H), "on-primary": "#000000",
            "pc": o(0.9, 0.12, H), "on-pc": "#000000", "sec-c": "#ffffff", "on-sec-c": "#000000",
            "err": "#ffb4ab",
        }
    return {
        "surface": "#ffffff", "sc-low": "#f5f5f5", "sc": "#eeeeee", "sc-high": "#e9e9e9",
        "sc-highest": "#e0e0e0", "on-s": "#000000", "on-sv": "#0f0f0f", "outline": "#000000",
        "outline-v": "#303030", "primary": o(0.35, 0.14, H), "on-primary": "#ffffff",
        "pc": o(0.35, 0.14, H), "on-pc": "#ffffff", "sec-c": "#000000", "on-sec-c": "#ffffff",
        "err": "#8c0009",
    }


def _mix(a, b, t):
    a, b = a.lstrip("#"), b.lstrip("#")
    return "#" + "".join(
        f"{round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t):02x}" for i in (0, 2, 4)
    )


CONTRASTS = ("standard", "medium", "high")


def palette_contrast(H, dark, expressive, contrast="standard"):
    """palette() at a contrast level (Appearance settings, "Contrast"):
    standard is the design palette, high swaps in the high-contrast roles,
    medium is halfway between the two."""
    p = palette(H, dark, expressive)
    if contrast == "standard":
        return p
    hc = _hc(H, dark)
    if contrast == "high":
        return {k: hc.get(k, v) for k, v in p.items()}
    # medium: halfway between the two. The high-contrast containers flip
    # polarity (a dark container becomes a light one), so mixing a fill and
    # its on-colour independently would make them cross over and meet. Keep
    # the standard container fills and move only their text halfway to
    # the extreme (white on dark, black on light).
    keep_fill = {"pc", "sec-c"}
    extreme = hc["on-s"]
    mixed = {k: (_mix(v, hc[k], 0.5) if k in hc and k not in keep_fill else v) for k, v in p.items()}
    mixed["on-pc"] = _mix(p["on-pc"], extreme, 0.5)
    mixed["on-sec-c"] = _mix(p["on-sec-c"], extreme, 0.5)
    return mixed


def mix_hex(a, b, t):
    """a + (b - a) * t per channel, the same as Theme.qml's mix()."""
    return _mix(a, b, t)


# Minimum contrast for text the shell derives (WCAG AA).
READABLE_MIN = 4.5


def readable_on(text, bg, fg, surface):
    """Theme.qml's readable(): `text` if it reads on `bg`, otherwise whichever
    of the scheme's two extremes (foreground, surface) reads better. Derived
    "on-container" colours need this because the high-contrast roles flip a
    container's polarity, which leaves a mixed colour on a same-tone fill."""
    if contrast_ratio(text, bg) >= READABLE_MIN:
        return text
    return fg if contrast_ratio(fg, bg) >= contrast_ratio(surface, bg) else surface


# --- Material 3 tonal palette (HCT) -------------------------------------------
# palette() above is the AedwenOS design's own palette: OKLCH values chosen by
# hand (deeper darks than Material). m3_palette() is Material 3's own: every
# role is a fixed tone (CIE L*) of a tonal palette built from a seed colour,
# which is what lets any seed (a wallpaper, album art) give a palette whose
# contrast is known in advance: contrast depends on tone alone, never on hue.
# Tone targets are the Material 3 spec's; chroma is the Tonal Spot scheme's.
_M3_TONES = {
    # role: (dark tone, light tone, palette)   palettes: a1 primary, a2 secondary,
    # a3 tertiary, n1 neutral, n2 neutral variant, e error
    "surface": (6, 98, "n1"), "dim": (6, 87, "n1"), "bright": (24, 98, "n1"),
    "sc-lowest": (4, 100, "n1"), "sc-low": (10, 96, "n1"), "sc": (12, 94, "n1"),
    "sc-high": (17, 92, "n1"), "sc-highest": (22, 90, "n1"),
    "on-s": (90, 10, "n1"), "on-sv": (80, 30, "n2"),
    "outline": (60, 50, "n2"), "outline-v": (30, 80, "n2"),
    "primary": (80, 40, "a1"), "on-primary": (20, 100, "a1"),
    "pc": (30, 90, "a1"), "on-pc": (90, 10, "a1"),
    "secondary": (80, 40, "a2"), "on-secondary": (20, 100, "a2"),
    "sec-c": (30, 90, "a2"), "on-sec-c": (90, 10, "a2"),
    "tertiary": (80, 40, "a3"), "on-tertiary": (20, 100, "a3"),
    "ter-c": (30, 90, "a3"), "on-ter-c": (90, 10, "a3"),
    "err": (80, 40, "e"), "on-err": (20, 100, "e"),
    "err-c": (30, 90, "e"), "on-err-c": (90, 10, "e"),
    "inverse-s": (90, 20, "n1"), "inverse-on-s": (20, 95, "n1"),
    "inverse-primary": (40, 80, "a1"),
}


def m3_palette(seed_hex, dark):
    """Material 3 Tonal Spot roles for a seed colour, as "#rrggbb", under the
    AedwenOS role names plus the ones palette() does not have (secondary,
    tertiary, on-err, sc-lowest, dim, bright, inverse-*, tint)."""
    from hct import from_hex, to_hex

    hue = from_hex(seed_hex)[0]
    pal = {"a1": (hue, 36), "a2": (hue, 16), "a3": (hue + 60, 24),
           "n1": (hue, 6), "n2": (hue, 8), "e": (25, 84)}
    out = {}
    for role, (td, tl, which) in _M3_TONES.items():
        h, c = pal[which]
        out[role] = to_hex(h, c, td if dark else tl)
    out["tint"] = out["primary"]
    return out


def hex_to_rgb_csv(hex_color):
    hex_color = hex_color.lstrip("#")
    return ",".join(str(int(hex_color[i : i + 2], 16)) for i in (0, 2, 4))


# Shape tokens for the two design variants, ported from the design's SHAPES
# table (AedwenOS Desktop - Material 3). AedwenOS ships Expressive, but every
# shape-dependent generator takes the variant so stock M3 ("baseline") can be
# offered too -- read radii from here rather than hard-coding them.
#   ctl_hover_r: corner radius a round control morphs to on hover/press
#   (None = stays a circle)
SHAPES = {
    "baseline": {
        "r_win": 12, "r_inner": 8, "r_pop": 28, "r_card": 16, "r_tile": 16,
        "r_bar": 16, "ctl_hover_r": None,
        "ease": (0.2, 0, 0, 1), "dur_ms": 300,
    },
    "expressive": {
        "r_win": 16, "r_inner": 10, "r_pop": 32, "r_card": 20, "r_tile": 20,
        "r_bar": 999, "ctl_hover_r": 10,
        "ease": (0.34, 1.45, 0.55, 1), "dur_ms": 420,
    },
}
VARIANTS = tuple(SHAPES)


def shapes(variant):
    return SHAPES[variant]


DEFAULT_SEED = "violet"
DEFAULT_DARK = True
DEFAULT_EXPRESSIVE = True


def luminance(hex_color):
    """WCAG relative luminance of a "#rrggbb" colour."""
    h = hex_color.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast_ratio(a, b):
    """WCAG contrast ratio between two "#rrggbb" colours (1..21)."""
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)
