"""HCT (hue, chroma, tone): Material 3's colour space, in pure Python.

HCT is CAM16 hue and chroma with the CIE L* lightness ("tone"). It is what
Material You builds its tonal palettes and its seed colour from, so this is
the engine for taking a seed from a wallpaper or album art and for placing a
colour at an exact tone (which is what makes WCAG contrast predictable).

No dependencies. Validated against Google's material-color-utilities (via the
`materialyoucolor` package) by scripts/check-hct.py.

    from hct import from_hex, to_hex
    h, c, t = from_hex("#8a64d6")      # hue 0..360, chroma 0..~120, tone 0..100
    to_hex(h, 36, 80)                  # the colour at that hue/chroma/tone
                                       # (chroma is reduced if it doesn't fit sRGB)
"""

import math

# --- sRGB <-> XYZ ------------------------------------------------------------
_SRGB_TO_XYZ = (
    (0.41233895, 0.35762064, 0.18051042),
    (0.2126, 0.7152, 0.0722),
    (0.01932141, 0.11916382, 0.95034478),
)
_XYZ_TO_SRGB = (
    (3.2413774792388685, -1.5376652402851851, -0.49885366846268053),
    (-0.9691452513005321, 1.8758853451067872, 0.04156585616912061),
    (0.05562093689691305, -0.20395524564742123, 1.0571799111220335),
)
# CAM16 cone response
_M16 = (
    (0.401288, 0.650173, -0.051461),
    (-0.250268, 1.204414, 0.045854),
    (-0.002079, 0.048952, 0.953127),
)
_M16_INV = (
    (1.8620678, -1.0112547, 0.14918678),
    (0.38752654, 0.62144744, -0.00897398),
    (-0.01584150, -0.03412294, 1.0499644),
)


def _mul(m, v):
    return tuple(m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] for i in range(3))


def _linearize(c8):
    c = c8 / 255.0
    return (c / 12.92 if c <= 0.040449936 else ((c + 0.055) / 1.055) ** 2.4) * 100.0


def _delinearize(v):
    c = v / 100.0
    c = c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055
    return max(0, min(255, round(c * 255.0)))


def y_from_tone(tone):
    """Relative luminance Y (0..100) of a tone (CIE L*)."""
    ft = (tone + 16.0) / 116.0
    e = 216.0 / 24389.0
    return 100.0 * (ft ** 3 if ft ** 3 > e else (116.0 * ft - 16.0) / (24389.0 / 27.0))


def tone_from_y(y):
    yn = y / 100.0
    e = 216.0 / 24389.0
    f = yn ** (1 / 3) if yn > e else (24389.0 / 27.0 * yn + 16.0) / 116.0
    return 116.0 * f - 16.0


# --- CAM16 viewing conditions (sRGB, D65, 11.72 cd/m2, grey background, average surround)
_WHITE = (95.047, 100.0, 108.883)
_LA = 200.0 / math.pi * y_from_tone(50.0) / 100.0
_N = y_from_tone(50.0) / _WHITE[1]
_F = 1.0
_C = 0.69
_NC = _F
_RGB_W = _mul(_M16, _WHITE)
_D = max(0.0, min(1.0, _F * (1.0 - (1.0 / 3.6) * math.exp((-_LA - 42.0) / 92.0))))
_RGB_D = tuple(_D * (100.0 / w) + 1.0 - _D for w in _RGB_W)
_K = 1.0 / (5.0 * _LA + 1.0)
_K4 = _K ** 4
_FL = _K4 * _LA + 0.1 * (1.0 - _K4) ** 2 * (5.0 * _LA) ** (1 / 3)
_Z = 1.48 + math.sqrt(_N)
_NBB = 0.725 / _N ** 0.2
_NCB = _NBB


def _adapt(x):
    f = (_FL * abs(x) / 100.0) ** 0.42
    return math.copysign(400.0 * f / (f + 27.13), x)


def _unadapt(a):
    a = abs(a)
    base = max(0.0, 27.13 * a / (400.0 - a)) if a < 400 else 0.0
    return 100.0 / _FL * base ** (1 / 0.42)


_AW = (lambda a: (40.0 * a[0] + 20.0 * a[1] + a[2]) / 20.0 * _NBB)(
    tuple(_adapt(_RGB_D[i] * _RGB_W[i]) for i in range(3)))
_ALPHA_DEN = (1.64 - 0.29 ** _N) ** 0.73


def _cam16(xyz):
    rgb_c = _mul(_M16, xyz)
    ra, ga, ba = (_adapt(_RGB_D[i] * rgb_c[i]) for i in range(3))
    a = ra - 12.0 * ga / 11.0 + ba / 11.0
    b = (ra + ga - 2.0 * ba) / 9.0
    u = (20.0 * ra + 20.0 * ga + 21.0 * ba) / 20.0
    p2 = (40.0 * ra + 20.0 * ga + ba) / 20.0
    hue = math.degrees(math.atan2(b, a)) % 360.0
    j = 100.0 * (p2 * _NBB / _AW) ** (_C * _Z)
    e_hue = 0.25 * (math.cos(math.radians(hue if hue >= 20.14 else hue + 360.0) + 2.0) + 3.8)
    t = 50000.0 / 13.0 * _NC * _NCB * e_hue * math.hypot(a, b) / (u + 0.305)
    alpha = t ** 0.9 * _ALPHA_DEN
    return hue, alpha * math.sqrt(j / 100.0), j


def from_hex(hex_color):
    """(hue, chroma, tone) of "#rrggbb"."""
    h = hex_color.lstrip("#")
    lin = tuple(_linearize(int(h[i:i + 2], 16)) for i in (0, 2, 4))
    xyz = _mul(_SRGB_TO_XYZ, lin)
    hue, chroma, _ = _cam16(xyz)
    return hue, chroma, tone_from_y(xyz[1])


def _linrgb_for(j, chroma, hue):
    """Linear RGB (0..100 scale, may be out of gamut) of CAM16 (J, C, h)."""
    alpha = 0.0 if chroma == 0 or j == 0 else chroma / math.sqrt(j / 100.0)
    t = (alpha / _ALPHA_DEN) ** (1 / 0.9)
    hr = math.radians(hue)
    e_hue = 0.25 * (math.cos(hr + 2.0) + 3.8)
    ac = _AW * (j / 100.0) ** (1.0 / _C / _Z)
    p1 = 50000.0 / 13.0 * e_hue * _NC * _NCB
    p2 = ac / _NBB
    hs, hc = math.sin(hr), math.cos(hr)
    gamma = 23.0 * (p2 + 0.305) * t / (23.0 * p1 + 11.0 * t * hc + 108.0 * t * hs)
    a, b = gamma * hc, gamma * hs
    ra = (460.0 * p2 + 451.0 * a + 288.0 * b) / 1403.0
    ga = (460.0 * p2 - 891.0 * a - 261.0 * b) / 1403.0
    ba = (460.0 * p2 - 220.0 * a - 6300.0 * b) / 1403.0
    rgb_c = tuple(math.copysign(_unadapt(v), v) / _RGB_D[i] for i, v in enumerate((ra, ga, ba)))
    return _mul(_XYZ_TO_SRGB, _mul(_M16_INV, rgb_c))


def _solve(hue, chroma, y):
    """Linear RGB of the colour with this hue and chroma and luminance y,
    or None when it does not fit in sRGB."""
    j = math.sqrt(y) * 11.0
    for i in range(5):
        lin = _linrgb_for(j, chroma, hue)
        if min(lin) < 0.0:
            return None
        fnj = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
        if fnj <= 0.0:
            return None
        if i == 4 or abs(fnj - y) < 0.002:
            return None if max(lin) > 100.01 else lin
        j -= (fnj - y) * j / (2.0 * fnj)
    return None


def to_hex(hue, chroma, tone):
    """The colour at (hue, chroma, tone). A chroma that does not fit in sRGB at
    that tone is reduced until it does, so the tone is always exact."""
    if chroma < 1.0 or tone <= 0.0 or tone >= 100.0:
        v = _delinearize(y_from_tone(max(0.0, min(100.0, tone))))
        return "#{0:02x}{0:02x}{0:02x}".format(v)
    hue %= 360.0
    y = y_from_tone(tone)
    lo, hi, mid = 0.0, chroma, chroma
    best = None
    first = True
    while abs(lo - hi) >= 0.01:
        lin = _solve(hue, mid, y)
        if lin is not None:
            best = lin
            if first:
                break
            lo = mid
        else:
            hi = mid
        first = False
        mid = lo + (hi - lo) / 2.0
    if best is None:
        v = _delinearize(y)
        return "#{0:02x}{0:02x}{0:02x}".format(v)
    return "#{:02x}{:02x}{:02x}".format(*(_delinearize(v) for v in best))
