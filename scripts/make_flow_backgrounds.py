"""Render the site's background art: ribbons of light traced through a flow field.

Original artwork generated from code (no stock imagery). Thousands of particles drift
through a smooth noise field; their paths are accumulated as light, tone-mapped and
bloomed, so they read like long-exposure silk. Needs numpy, scipy and Pillow, which are
not site requirements:

    python scripts/make_flow_backgrounds.py seed_media/
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy.ndimage import gaussian_filter, map_coordinates, zoom

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")

INK = np.array([10, 10, 9], float)
EMBER = np.array([120, 34, 10], float)
SIGNAL = np.array([255, 77, 26], float)
AMBER = np.array([255, 170, 96], float)
BONE = np.array([246, 238, 224], float)


def smooth_noise(h, w, cells, rng):
    """Smooth noise in [-1, 1] on an h × w grid with roughly `cells` features across."""
    gh, gw = max(2, int(cells * h / w)) + 3, cells + 3
    g = rng.standard_normal((gh, gw))
    z = zoom(g, (h / (gh - 3), w / (gw - 3)), order=3)[:h, :w]
    return z / (np.abs(z).max() + 1e-9)


def ramp(t):
    """Colour for normalised light t in [0, 1]: ink → ember → signal → amber → bone."""
    stops = [(0.0, INK), (0.22, EMBER), (0.5, SIGNAL), (0.78, AMBER), (1.0, BONE)]
    t = np.clip(t, 0, 1)[..., None]
    out = np.zeros(t.shape[:-1] + (3,))
    for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
        k = np.clip((t - t0) / (t1 - t0), 0, 1)
        inside = (t >= t0) & (t <= t1)
        out = np.where(inside, c0 + (c1 - c0) * k, out)
    return out


def render(name, W, H, seed, ribbons, sweep, steps=2000, scale=1.0, darken_lower_left=True,
           fold=0.7, strays=0, exposure=1.1):
    if ONLY and ONLY not in name:
        return
    """ribbons: list of (x0, y0, x1, y1, n) seed segments in 0..1 units; each becomes one silk sheet."""
    W, H = int(W * scale), int(H * scale)
    rng = np.random.default_rng(seed)
    fh, fw = H // 4, W // 4
    yy, xx = np.mgrid[0:fh, 0:fw] / fw
    angle = sweep(xx, yy) + fold * smooth_noise(fh, fw, 3, rng) + 0.18 * smooth_noise(fh, fw, 7, rng)
    vx, vy = np.cos(angle), np.sin(angle)

    pxs, pys, ws = [], [], []
    for x0, y0, x1, y1, n in ribbons:
        t = np.sort(rng.uniform(0, 1, n))
        pxs.append((x0 + (x1 - x0) * t) * W)
        pys.append((y0 + (y1 - y0) * t) * H)
        ws.append(0.6 + 0.4 * np.sin(np.pi * t) * rng.uniform(0.7, 1, n))
    if strays:  # loose single threads scattered through the upper two thirds
        pxs.append(rng.uniform(-0.05, 0.6, strays) * W)
        pys.append(rng.uniform(0.0, 0.7, strays) * H)
        ws.append(rng.uniform(0.15, 0.6, strays))
    px, py, w = np.concatenate(pxs), np.concatenate(pys), np.concatenate(ws)

    light = np.zeros((H, W))
    step = 1.6 * W / 2400
    for s in range(steps):
        fx = np.clip(px / 4, 0, fw - 1.001)
        fy = np.clip(py / 4, 0, fh - 1.001)
        px += map_coordinates(vx, [fy, fx], order=1) * step
        py += map_coordinates(vy, [fy, fx], order=1) * step
        ok = (px >= 0) & (px < W) & (py >= 0) & (py < H)
        fade = np.sin(np.pi * (s + 1) / (steps + 1)) ** 0.6
        jx = px[ok] + rng.normal(0, 0.45, ok.sum())  # sub-pixel jitter: no moiré between dense threads
        jy = py[ok] + rng.normal(0, 0.45, ok.sum())
        inb = (jx >= 0) & (jx < W) & (jy >= 0) & (jy < H)
        np.add.at(light, (jy[inb].astype(int), jx[inb].astype(int)), (w[ok] * fade)[inb])

    k = np.percentile(light[light > 0], 99.3)
    core = 1 - np.exp(-gaussian_filter(light, 0.7 * scale + 0.3) / (k * exposure))
    glow = gaussian_filter(light, 7 * scale)
    glow = 1 - np.exp(-glow / (np.percentile(glow, 99.5) + 1e-9))
    haze = gaussian_filter(light, 90 * scale)
    haze /= haze.max() + 1e-9
    lum = np.clip(core * 0.85 + glow * 0.4 + haze * 0.2, 0, 1)

    img = ramp(lum)
    Y, X = np.mgrid[0:H, 0:W]
    vign = 1 - 0.5 * (((X - W * 0.62) / W) ** 2 * 1.4 + ((Y - H * 0.4) / H) ** 2 * 1.1)
    if darken_lower_left:  # keep the area behind the name calm
        ll = np.clip(1 - X / (W * 0.8), 0, 1) * np.clip((Y - H * 0.5) / (H * 0.5), 0, 1)
        vign *= 1 - 0.6 * ll ** 1.1
    img = img * np.clip(vign, 0.12, 1)[..., None]
    img += rng.normal(0, 1.8, img.shape)  # fine grain
    im = Image.fromarray(np.clip(img, 0, 255).astype("uint8"))
    path = OUT / name
    im.save(path, "WEBP", quality=88, method=6)
    print("saved", path, im.size)


SCALE = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
ONLY = sys.argv[3] if len(sys.argv) > 3 else ""

# Home: silk sheets drift in high on the left, dip, and climb out across the upper right,
# leaving the lower left (behind the name) dark.
render(
    "hero-flow.webp", 2400, 1400, seed=11, scale=SCALE, fold=1.25, strays=900, exposure=0.75,
    ribbons=[(-0.04, 0.06, -0.01, 0.24, 3600), (-0.04, 0.30, -0.02, 0.40, 2200), (0.30, 0.60, 0.36, 0.70, 1500)],
    sweep=lambda x, y: -0.12 + 0.48 * np.sin(x * 2.6 - 0.9) - 0.4 * (y - 0.3),
)
# Project pages: one long current near the top that twists as it crosses.
render(
    "case-flow.webp", 2400, 1100, seed=21, scale=SCALE,
    ribbons=[(-0.04, 0.02, -0.01, 0.34, 4500), (-0.04, 0.40, -0.02, 0.50, 1500)],
    sweep=lambda x, y: -0.06 + 0.38 * np.sin(x * 3.1 - 0.5) - 0.3 * (y - 0.25),
)
