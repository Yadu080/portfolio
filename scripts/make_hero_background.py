"""Render the hero background: a contour "loss landscape" receding to a horizon.

Original artwork generated from code (no stock imagery). Needs numpy, matplotlib
and Pillow, which are not site requirements:

    python scripts/make_hero_background.py seed_media/hero-landscape.webp
"""
import io
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1] if len(sys.argv) > 1 else "hero-landscape.webp"
W, H = 2400, 1400
INK = (12, 12, 10)
BONE = np.array([236, 232, 223]) / 255
SIGNAL = np.array([255, 77, 26]) / 255
rng = np.random.default_rng(80)

# ---- height field: a few basins (minima) on a gently rolling surface
n = 900
x, y = np.meshgrid(np.linspace(-3, 3, n), np.linspace(-3, 3, n))
z = 0.12 * (x**2 + 0.6 * y**2)
basins = [(0.9, -0.2, 0.55, 1.45), (-1.4, 0.9, 0.7, 0.9), (-0.3, -1.7, 0.5, 0.6), (-2.1, -0.9, 0.6, 0.55), (2.1, 1.6, 0.5, 0.5)]
for bx, by, s, d in basins:
    z -= d * np.exp(-((x - bx) ** 2 + (y - by) ** 2) / (2 * s**2))
for _ in range(7):
    fx, fy, ph = rng.uniform(0.6, 2.2), rng.uniform(0.6, 2.2), rng.uniform(0, 6.28)
    z += 0.05 * np.sin(fx * x + ph) * np.cos(fy * y - ph)

# ---- contour lines (bone), deepest basin in signal orange
levels = np.linspace(z.min(), z.max(), 46)
fig = plt.figure(figsize=(10, 10), dpi=300)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_axis_off()
fig.patch.set_alpha(0)
depth = (levels - levels.min()) / (levels.max() - levels.min())
colors = [tuple(SIGNAL) + (1.0,) if d < 0.2 else tuple(BONE) + (0.85 - 0.35 * d,) for d in depth]
widths = [1.1 if d < 0.2 else 0.7 for d in depth]
ax.contour(x, y, z, levels=levels, colors=colors, linewidths=widths)
buf = io.BytesIO()
fig.savefig(buf, format="png", transparent=True)
plt.close(fig)
plane = Image.open(buf).convert("RGBA")

# ---- tilt the plane into perspective: wide at the bottom, narrow at the horizon
def coeffs(src, dst):
    m = []
    for (xs, ys), (xd, yd) in zip(src, dst):
        m.append([xd, yd, 1, 0, 0, 0, -xs * xd, -xs * yd])
        m.append([0, 0, 0, xd, yd, 1, -ys * xd, -ys * yd])
    a = np.array(m, dtype=float)
    b = np.array(src, dtype=float).reshape(8)
    return np.linalg.solve(a, b).tolist()

pw, ph = plane.size
horizon = int(H * 0.30)
dst = [(W * 0.30, horizon), (W * 0.70, horizon), (W * 1.55, H * 1.08), (-W * 0.55, H * 1.08)]
src = [(0, 0), (pw, 0), (pw, ph), (0, ph)]
ground = plane.transform((W, H), Image.PERSPECTIVE, coeffs(src, dst), Image.BICUBIC)

# fade lines into the distance
fade = Image.linear_gradient("L").resize((W, H))
fade = fade.point(lambda v: int(255 * min(1, max(0, (v - horizon * 255 / H) / 255 * 2.2)) ** 1.4))
alpha = Image.fromarray((np.array(ground.split()[-1]) * (np.array(fade) / 255)).astype("uint8"))
ground.putalpha(alpha)

# ---- sky and glow
base = Image.new("RGB", (W, H), INK)
glow = Image.new("L", (W, H), 0)
gd = ImageDraw.Draw(glow)
gd.ellipse((W * 0.30, horizon - H * 0.26, W * 1.05, horizon + H * 0.22), fill=150)
glow = glow.filter(ImageFilter.GaussianBlur(160))
base = Image.composite(Image.new("RGB", (W, H), (92, 34, 14)), base, glow)
haze = Image.new("L", (W, H), 0)
ImageDraw.Draw(haze).rectangle((0, horizon - 6, W, horizon + 6), fill=190)
haze = haze.filter(ImageFilter.GaussianBlur(40))
base = Image.composite(Image.new("RGB", (W, H), (190, 84, 40)), base, haze)
bloom = ground.filter(ImageFilter.GaussianBlur(6))
base.paste(bloom, (0, 0), bloom.split()[-1].point(lambda a: int(a * 0.8)))
base.paste(ground, (0, 0), ground)

# ---- vignette and a dark floor so the name keeps its contrast
v = np.ones((H, W))
yy, xx = np.mgrid[0:H, 0:W]
v *= 1 - 0.5 * (((xx - W * 0.55) / (W / 2)) ** 2 * 0.55 + ((yy - H * 0.45) / (H * 0.7)) ** 2 * 0.35)
v *= 1 - 0.35 * np.clip((yy - H * 0.6) / (H * 0.4), 0, 1) ** 1.3
arr = np.array(base).astype(float) * np.clip(v, 0, 1)[..., None]
arr += rng.normal(0, 2.2, arr.shape)  # fine grain
Image.fromarray(np.clip(arr, 0, 255).astype("uint8")).save(OUT, "WEBP", quality=84, method=6)
print("saved", OUT)
