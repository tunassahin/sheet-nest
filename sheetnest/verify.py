"""An independent check of a nest: exact distances between the polygons, no grid involved."""

from __future__ import annotations

import math

from .search import Nest


def _point_segment(px, py, ax, ay, bx, by) -> float:
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def _segments(a, b, c, d) -> float:
    cross = lambda o, p, q: (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    if cross(a, b, c) * cross(a, b, d) < 0 and cross(c, d, a) * cross(c, d, b) < 0:
        return 0.0
    return min(_point_segment(*a, *c, *d), _point_segment(*b, *c, *d), _point_segment(*c, *a, *b), _point_segment(*d, *a, *b))


def _inside(p, polys) -> bool:
    """In the material: inside the outline and not in a hole (even-odd over all contours)."""
    odd = False
    for poly in polys:
        for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
            if (y0 > p[1]) != (y1 > p[1]) and p[0] < x0 + (p[1] - y0) / (y1 - y0) * (x1 - x0):
                odd = not odd
    return odd


def _middle(poly):
    """A point just inside a polygon: next to the middle of its first edge."""
    (x0, y0), (x1, y1) = poly[0], poly[1]
    n = math.hypot(x1 - x0, y1 - y0)
    for side in (1e-6, -1e-6):
        p = ((x0 + x1) / 2 - side * (y1 - y0) / n, (y0 + y1) / 2 + side * (x1 - x0) / n)
        if _inside(p, [poly]):
            return p
    return poly[0]


def smallest_gap(nest: Nest, reach: float = 10.0) -> tuple[float, float]:
    """(least distance between two parts, least distance to a sheet edge), in mm.

    Distances above `reach` are reported as inf. Overlapping parts give -1.
    """
    placed = []
    for pl in nest.placements:
        polys = nest.polygons(pl)
        xs, ys = [x for x, _ in polys[0]], [y for _, y in polys[0]]
        placed.append((pl.sheet, polys, (min(xs), min(ys), max(xs), max(ys))))
    end = nest.length if nest.length is not None else math.inf
    edge = min(min(b[0], b[1], nest.width - b[2], end - b[3]) for _, _, b in placed)
    gap = math.inf
    for i, (s, P, a) in enumerate(placed):
        for t, Q, b in placed[i + 1:]:
            if s != t or a[0] - b[2] > reach or b[0] - a[2] > reach or a[1] - b[3] > reach or b[1] - a[3] > reach:
                continue
            for p in P:
                for q in Q:
                    for k in range(len(p)):
                        u, v = p[k - 1], p[k]
                        for m in range(len(q)):
                            w, z = q[m - 1], q[m]
                            if (max(u[0], v[0]) + gap < min(w[0], z[0]) or max(w[0], z[0]) + gap < min(u[0], v[0])
                                    or max(u[1], v[1]) + gap < min(w[1], z[1]) or max(w[1], z[1]) + gap < min(u[1], v[1])):
                                continue
                            d = _segments(u, v, w, z)
                            if d < min(gap, reach):
                                gap = d
            if _inside(_middle(P[0]), Q) or _inside(_middle(Q[0]), P):
                return -1.0, edge
    return gap, edge
