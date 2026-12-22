"""Shapes as rows of bits.

A part is put on a grid of square cells. A cell belongs to the part if any point of
the part, grown by the clearance, lies in it. Two parts whose cells don't overlap are
therefore always at least twice the clearance apart: the grid can waste up to a cell,
but it can never let two parts touch.

Every row of cells is one Python integer, bit k being column k. That turns the
question "at which x can this part go?" into a few shifts per row, for all x at once.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

Point = tuple[float, float]


def seg_box_dist2(ax, ay, bx, by, x0, y0, x1, y1) -> float:
    """Squared distance between a segment and an axis-parallel box (0 if they meet)."""
    t0, t1 = 0.0, 1.0
    dx, dy = bx - ax, by - ay
    hit = True
    for d, lo, hi in ((dx, x0 - ax, x1 - ax), (dy, y0 - ay, y1 - ay)):
        if d == 0:
            if lo > 0 or hi < 0:
                hit = False
        else:
            a, b = lo / d, hi / d
            if a > b:
                a, b = b, a
            t0, t1 = max(t0, a), min(t1, b)
    if hit and t0 <= t1:
        return 0.0
    best = math.inf
    for px, py in ((ax, ay), (bx, by)):                       # end points to the box
        ex, ey = max(x0 - px, 0.0, px - x1), max(y0 - py, 0.0, py - y1)
        best = min(best, ex * ex + ey * ey)
    L2 = dx * dx + dy * dy
    if L2 > 0:
        for px, py in ((x0, y0), (x1, y0), (x0, y1), (x1, y1)):   # corners to the segment
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
            ex, ey = px - ax - t * dx, py - ay - t * dy
            best = min(best, ex * ex + ey * ey)
    return best


def rotate(poly, angle: float) -> list[Point]:
    """Rotate about the origin; multiples of 90 degrees are exact."""
    a = angle % 360
    if a == 0:
        return [(x, y) for x, y in poly]
    if a == 90:
        return [(-y, x) for x, y in poly]
    if a == 180:
        return [(-x, -y) for x, y in poly]
    if a == 270:
        return [(y, -x) for x, y in poly]
    c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
    return [(c * x - s * y, s * x + c * y) for x, y in poly]


@dataclass(frozen=True)
class Mask:
    angle: float
    w: int                                      # size in cells
    h: int
    rows: tuple[int, ...]                       # one integer per row, bottom row first
    probes: tuple[tuple[tuple[int, int, int, int], ...], ...]   # see first_fit
    levels: int
    ox: float                                   # cell (0, 0) is at (ox, oy) in the rotated part's coordinates
    oy: float
    cells: int


def rasterise(polys, angle: float, clearance: float, cell: float) -> Mask:
    """polys: the outline first, then the holes."""
    polys = [rotate(p, angle) for p in polys]
    xs, ys = [x for x, _ in polys[0]], [y for _, y in polys[0]]
    ox, oy = min(xs) - clearance, min(ys) - clearance
    w = max(1, math.ceil((max(xs) + clearance - ox) / cell - 1e-7))
    h = max(1, math.ceil((max(ys) + clearance - oy) / cell - 1e-7))
    edge = [0] * h                              # cells the grown outline or a grown hole edge touches
    limit = (clearance - 1e-9) ** 2 if clearance > 1e-9 else 0.0
    eps = 1e-9 * cell
    for p in polys:
        for k in range(len(p)):
            (ax, ay), (bx, by) = p[k], p[(k + 1) % len(p)]
            ax, ay, bx, by = (ax - ox) / cell, (ay - oy) / cell, (bx - ox) / cell, (by - oy) / cell
            c = clearance / cell
            i0, i1 = max(0, math.floor(min(ax, bx) - c)), min(w - 1, math.floor(max(ax, bx) + c))
            j0, j1 = max(0, math.floor(min(ay, by) - c)), min(h - 1, math.floor(max(ay, by) + c))
            lim = limit / (cell * cell)
            for j in range(j0, j1 + 1):
                for i in range(i0, i1 + 1):
                    if edge[j] >> i & 1:
                        continue
                    # shrink the box a hair, so that an edge running along a cell border doesn't count
                    d = seg_box_dist2(ax, ay, bx, by, i + 1e-7, j + 1e-7, i + 1 - 1e-7, j + 1 - 1e-7)
                    if d == 0 or d < lim:
                        edge[j] |= 1 << i
    rows = []
    for j in range(h):
        y = j + 0.5                             # the other cells are fully in or out: test their centres
        cross = []
        for p in polys:
            for k in range(len(p)):
                (ax, ay), (bx, by) = p[k], p[(k + 1) % len(p)]
                ay, by = (ay - oy) / cell, (by - oy) / cell
                if (ay > y) != (by > y):
                    cross.append((ax - ox) / cell + (y - ay) / (by - ay) * (bx - ax) / cell)
        cross.sort()
        row = edge[j]
        for k in range(0, len(cross) - 1, 2):
            i0, i1 = max(0, math.ceil(cross[k] - 0.5)), min(w - 1, math.floor(cross[k + 1] - 0.5))
            if i1 >= i0:
                row |= ((1 << (i1 - i0 + 1)) - 1) << i0
        rows.append(row)
    probes = tuple((r, first, first + n - (1 << n.bit_length() - 1), n.bit_length() - 1) for r in range(h) for first, n in _runs(rows[r]))
    levels = max(p[3] for p in probes) + 1
    first = probes[::8]                         # a few rows from all over the part, which usually settle it
    rest = tuple(p for i, p in enumerate(probes) if i % 8)
    return Mask(angle, w, h, tuple(rows), (first, rest), levels, ox, oy, sum(r.bit_count() for r in rows))


def _runs(row: int) -> tuple[tuple[int, int], ...]:
    out, i = [], 0
    while row >> i:
        i += _lowest(row >> i)
        n = _lowest(~(row >> i))
        out.append((i, n))
        i += n
    return tuple(out)


def _lowest(v: int) -> int:
    """Index of the lowest set bit."""
    return (v & -v).bit_length() - 1


def first_fit(mask: Mask, sheet: list[int], width: int, start: int) -> tuple[int, int] | None:
    """Lowest, then leftmost place for the mask on the sheet, from row `start` up.

    A run of n cells that starts at column f hits an occupied cell c when the part's left
    edge is at c - f, c - f - 1, ... c - f - n + 1. So the forbidden positions are the
    occupied row shifted by f to f + n - 1, all ORed together. n is not a power of two in
    general, but two overlapping runs of length 2^k cover it, and runs of length 2^k can
    be collected from all rows first and smeared together: k doublings in total, instead
    of k for every row. Every eighth row is tried first; in a crowded place that is
    enough to rule it out.
    """
    if mask.w > width:
        return None
    everywhere = (1 << (width - mask.w + 1)) - 1
    for y in range(start, len(sheet) - mask.h + 1):
        free = everywhere
        for probes in mask.probes:
            found = [0] * mask.levels
            for r, a, b, k in probes:
                occupied = sheet[y + r]
                if occupied:
                    found[k] |= occupied >> a | occupied >> b
            blocked = 0
            for k in range(mask.levels - 1, -1, -1):
                blocked |= found[k]
                if k:
                    blocked |= blocked >> (1 << k - 1)
            free &= ~blocked
            if not free:
                break
        else:
            return _lowest(free), y
    return None


def place(mask: Mask, sheet: list[int], x: int, y: int) -> None:
    for r in range(mask.h):
        sheet[y + r] |= mask.rows[r] << x
