"""Regenerate docs/nests.png:  python docs/make_figures.py"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import PathPatch
from matplotlib.path import Path as Curve

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from example import GAP, MARGIN, WIDTH, parts  # noqa: E402
from sheetnest import nest, shoelace  # noqa: E402

batch = parts()
boxes = nest(batch, WIDTH, None, GAP, MARGIN, iterations=1000, boxes=True)
shapes = nest(batch, WIDTH, None, GAP, MARGIN, iterations=1000)
colors = plt.get_cmap("tab10").colors
fig, axes = plt.subplots(2, 1, figsize=(12, 11.4), sharex=True)
for ax, r, title in ((axes[0], boxes, "Bounding boxes"), (axes[1], shapes, "True shapes")):
    for pl in r.placements:
        v, c = [], []
        for k, poly in enumerate(r.polygons(pl)):            # drawn with the strip along x: a quarter turn
            if (shoelace(poly) > 0) != (k == 0):             # holes run the other way round, so they stay empty
                poly = poly[::-1]
            v += [(y, WIDTH - x) for x, y in poly + poly[:1]]
            c += [Curve.MOVETO] + [Curve.LINETO] * (len(poly) - 1) + [Curve.CLOSEPOLY]
        ax.add_patch(PathPatch(Curve(v, c), fc=(*colors[pl.part % 10], 0.8), ec="#1b1d22", lw=0.6))
    ax.add_patch(plt.Rectangle((0, 0), r.total_length, WIDTH, fill=False, ec="#1b1d22", lw=1.4))
    ax.set_title(f"{title}: {r.total_length:.0f} mm of sheet, {100 * r.utilisation:.0f} % used", loc="left", fontsize=12)
    ax.set_aspect("equal")
    ax.set_ylim(-15, WIDTH + 15)
    ax.set_xlim(-15, boxes.total_length + 15)
    ax.axis("off")
fig.tight_layout()
fig.savefig(ROOT / "docs" / "nests.png", dpi=100, facecolor="white")
