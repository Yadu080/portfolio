"""A colour field for each project, taken from its own screenshot.

The most characteristic colour of the cover (saturated, and covering a real area) becomes
the panel a project sits on: vivid behind a dark screenshot, deep behind a light one, and
pale when the screenshot is nearly colourless. Lightness is then adjusted until the text on
it has comfortable contrast. Works for any cover uploaded in the studio.
"""
import colorsys
import math
from pathlib import Path

from PIL import Image

_cache = {}


def _rgb(L, C, H):
    """OKLCH -> linear sRGB (may fall outside 0..1)."""
    a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
    l, m, s = ((L + x * a + y * b) ** 3 for x, y in ((0.3963377774, 0.2158037573), (-0.1055613458, -0.0638541728), (-0.0894841775, -1.2914855480)))
    return (
        4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
        -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
        -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s,
    )


def _hue(r, g, b):
    """OKLCH hue of an sRGB colour given as 0..1."""
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in (r, g, b))
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return math.degrees(math.atan2(0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s, 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s)) % 360


def _colour(L, C, H):
    """Closest displayable colour: chroma gives way before lightness does."""
    while C > 0 and not all(-0.0005 <= v <= 1.0005 for v in _rgb(L, C, H)):
        C -= 0.004
    return [min(1.0, max(0.0, v)) for v in _rgb(L, max(C, 0), H)]


def _hex(linear):
    return "#" + "".join(f"{round((12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055) * 255):02x}" for v in linear)


def _contrast_with_white(linear):
    r, g, b = linear
    return 1.05 / (0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05)


def _panel(kind, hue, strength=1.0):
    if kind == "pale":
        return {"kind": kind, "bg": _hex(_colour(0.915, 0.018, hue)), "ink": "#0b0d11", "mute": "#41464f"}
    if kind == "vivid" and 85 < hue < 150:  # yellow-greens go muddy when dark, so keep them bright
        return {"kind": "bright", "bg": _hex(_colour(0.88, 0.19, hue)), "ink": "#0b0d11", "mute": "#2c3410"}
    L, C = (0.60, 0.20) if kind == "vivid" else (0.40, 0.115)
    colour = _colour(L, C * strength, hue)
    while _contrast_with_white(colour) < 5.4:
        L -= 0.01
        colour = _colour(L, C * strength, hue)
    return {"kind": kind, "bg": _hex(colour), "ink": "#ffffff", "mute": _hex(_colour(0.93, 0.035, hue))}


DEFAULT = _panel("deep", 266, 1.7)  # drawn covers use the site's own blue


def _measure(path: Path) -> dict:
    with Image.open(path) as im:
        px = list(im.convert("RGB").resize((96, 64), Image.BILINEAR).getdata())
    bins, light, grey, paper = {}, 0.0, 0, [0, 0, 0, 0]
    for r, g, b in px:
        h, l, _ = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        light += l / len(px)
        if l > 0.8:
            paper = [paper[0] + r, paper[1] + g, paper[2] + b, paper[3] + 1]
        chroma = (max(r, g, b) - min(r, g, b)) / 255
        if chroma < 0.12:
            grey += 1
            continue
        weight = chroma**1.3
        w, sr, sg, sb = bins.get(int(h * 24), (0.0, 0.0, 0.0, 0.0))
        bins[int(h * 24)] = (w + weight, sr + r * weight, sg + g * weight, sb + b * weight)
    if not bins:
        return DEFAULT
    near = lambda k: bins.get(k % 24, (0,))[0]  # neighbouring hues support each other
    w, sr, sg, sb = bins[max(bins, key=lambda k: near(k) + 0.5 * (near(k - 1) + near(k + 1)))]
    hue = _hue(sr / w / 255, sg / w / 255, sb / w / 255)
    if light > 0.72 and 1 - grey / len(px) < 0.16:
        return _panel("pale", _hue(*(v / paper[3] / 255 for v in paper[:3])))  # the tint of its own paper
    return _panel("vivid" if light < 0.35 else "deep", hue)


def of(project) -> dict:
    if not project.cover:
        return DEFAULT
    try:
        path = Path(project.cover.path)
        key = (str(path), path.stat().st_mtime)
        if key not in _cache:
            _cache[key] = _measure(path)
        return _cache[key]
    except (OSError, ValueError):
        return DEFAULT
