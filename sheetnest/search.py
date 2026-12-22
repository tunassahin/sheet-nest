"""Nesting: put every part on as little sheet as possible."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .raster import Mask, Point, first_fit, place, rasterise, rotate

CHORD_TOL = 0.01                    # dxfcheck draws arcs as polygons that are within this of the arc


@dataclass(frozen=True)
class Part:
    name: str
    outline: tuple[Point, ...]
    holes: tuple[tuple[Point, ...], ...] = ()
    quantity: int = 1
    angles: tuple[float, ...] = (0, 90, 180, 270)
    curved: bool = False            # the polygons approximate arcs
    contours: tuple = ()            # dxfcheck contours, for writing lines and arcs back to a DXF

    @property
    def area(self) -> float:
        return abs(shoelace(self.outline)) - sum(abs(shoelace(h)) for h in self.holes)


def shoelace(p) -> float:
    return 0.5 * sum(p[k][0] * p[(k + 1) % len(p)][1] - p[(k + 1) % len(p)][0] * p[k][1] for k in range(len(p)))


@dataclass(frozen=True)
class Placement:
    part: int                       # index in the list of parts
    sheet: int
    angle: float                    # turn the part by this about its own origin ...
    x: float                        # ... then move it by (x, y)
    y: float


@dataclass
class Nest:
    parts: list[Part]
    placements: list[Placement]
    width: float
    length: float | None            # None: an endless strip
    gap: float
    margin: float
    cell: float
    used: list[float] = field(default_factory=list)     # length of each sheet that is used, margins included
    history: list[float] = field(default_factory=list)  # best total length after each iteration

    @property
    def sheets(self) -> int:
        return len(self.used)

    @property
    def total_length(self) -> float:
        """Length of sheet used: full sheets, plus the used part of the last one."""
        return (self.sheets - 1) * (self.length or 0.0) + self.used[-1]

    @property
    def part_area(self) -> float:
        return sum(p.area * p.quantity for p in self.parts)

    @property
    def utilisation(self) -> float:
        """Area of the parts over the area of sheet used."""
        return self.part_area / (self.width * self.total_length)

    def polygons(self, pl: Placement) -> list[list[Point]]:
        """Outline and holes of a placed part, in sheet coordinates."""
        p = self.parts[pl.part]
        return [[(x + pl.x, y + pl.y) for x, y in rotate(q, pl.angle)] for q in (p.outline, *p.holes)]


class Rng:
    """mulberry32, as in the browser version."""

    def __init__(self, seed: int):
        self.a = seed & 0xFFFFFFFF

    def __call__(self) -> float:
        self.a = (self.a + 0x6D2B79F5) & 0xFFFFFFFF
        t = self.a
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296


def _box(part: Part) -> Part:
    xs, ys = [x for x, _ in part.outline], [y for _, y in part.outline]
    a, b, c, d = min(xs), min(ys), max(xs), max(ys)
    return Part(part.name, ((a, b), (c, b), (c, d), (a, d)), (), part.quantity, part.angles, part.curved)


class _Search:
    def __init__(self, parts, width, length, gap, margin, cell, boxes):
        self.parts, self.margin, self.gap, self.cell = parts, margin, gap, cell
        # a part may stick out of the grid by its clearance, because the grid starts half a gap outside the margin
        self.columns = math.floor((width - 2 * margin + gap) / cell + 1e-7)
        self.masks: list[list[Mask]] = []
        for p in parts:
            q = _box(p) if boxes else p
            clear = gap / 2 + (CHORD_TOL if p.curved else 0.0)
            seen, masks = set(), []
            for a in p.angles:
                m = rasterise([q.outline, *q.holes], a, clear, cell)
                if m.rows not in seen:                             # a square is the same four times
                    seen.add(m.rows)
                    masks.append(m)
            self.masks.append(masks)
        tallest = sum(p.quantity * max(m.h for m in ms) for p, ms in zip(parts, self.masks))
        self.rows = tallest if length is None else math.floor((length - 2 * margin + gap) / cell + 1e-7)
        for p, ms in zip(parts, self.masks):
            if not any(m.w <= self.columns and m.h <= self.rows for m in ms):
                raise ValueError(f"{p.name} does not fit on the sheet")

    def run(self, order):
        """Place the parts one after the other. order: list of (part, forced mask or -1).

        Returns the score (rows used, full sheets counted in full), and the placements in cells."""
        sheets, tops, placed, start = [], [], [], {}
        for part, forced in order:
            masks = self.masks[part]
            options = range(len(masks)) if forced < 0 else (forced,)
            s = 0
            while True:
                if s == len(sheets):
                    sheets.append([0] * self.rows)
                    tops.append(0)
                best = None
                for k in options:
                    m = masks[k]
                    # the sheet only fills up, so a copy never fits lower than the copy before it
                    at = first_fit(m, sheets[s], self.columns, start.get((s, part, k), 0))
                    if at is None:
                        start[s, part, k] = self.rows
                        continue
                    start[s, part, k] = at[1]
                    key = (at[1] + m.h, at[1], at[0] + m.w)
                    if best is None or key < best[0]:
                        best = (key, k, at)
                if best is not None:
                    break
                if tops[s] == 0:
                    return None                                    # not even on an empty sheet: a forced angle that is too wide
                s += 1
            _, k, (x, y) = best
            place(masks[k], sheets[s], x, y)
            tops[s] = max(tops[s], y + masks[k].h)
            placed.append((part, s, k, x, y))
        return (len(sheets) - 1) * self.rows + tops[-1], placed, tops


def nest(parts, width: float, length: float | None = None, gap: float = 2.0, margin: float = 5.0,
         cell: float | None = None, iterations: int = 200, seed: int = 1, boxes: bool = False, progress=None) -> Nest:
    """Place all parts on sheets of the given width.

    length: of one sheet; None for an endless strip. gap: least distance between two
    parts; margin: between a part and the edge of the sheet. boxes: treat every part as
    its bounding box, for comparison. The search tries four sorted orders, then improves
    the best one by moving parts in the order and by forcing their angle.
    """
    parts = list(parts)
    if not parts or any(p.quantity < 1 for p in parts):
        raise ValueError("give at least one part, and a positive quantity for each")
    if width <= 2 * margin or (length is not None and length <= 2 * margin) or gap < 0 or margin < 0:
        raise ValueError("the sheet must be larger than its margins, and gap and margin not negative")
    if cell is None:
        cell = (width if length is None else min(width, length)) / 400
    if cell <= 0:
        raise ValueError("the grid cell must be positive")
    S = _Search(parts, width, length, gap, margin, cell, boxes)

    items = [i for i, p in enumerate(parts) for _ in range(p.quantity)]
    size = [(max(m.h for m in ms), max(m.w for m in ms), ms[0].cells) for ms in S.masks]
    keys = (lambda i: -size[i][2], lambda i: -max(size[i][0], size[i][1]), lambda i: -size[i][0] * size[i][1],
            lambda i: -min(size[i][0], size[i][1]))
    order, best = None, None
    for key in keys:
        trial = [(i, -1) for i in sorted(items, key=lambda i: (key(i), i))]
        r = S.run(trial)
        if best is None or r[0] < best[0]:
            order, best = trial, r
    history = [best[0]]
    rng = Rng(seed)
    n = len(items)
    for it in range(iterations):
        trial = list(order)
        i = math.floor(rng() * n)
        if rng() < 0.3 and len(S.masks[trial[i][0]]) > 1:
            part = trial[i][0]
            trial[i] = (part, math.floor(rng() * (len(S.masks[part]) + 1)) - 1)
        else:
            j = math.floor(rng() * n)
            if rng() < 0.5:
                trial[i], trial[j] = trial[j], trial[i]
            else:
                trial.insert(j, trial.pop(i))
        if trial != order:
            r = S.run(trial)
            if r is not None and r[0] <= best[0]:                  # equal is fine: it gets off plateaus
                order, best = trial, r
        history.append(best[0])
        if progress:
            progress(it + 1, iterations)

    score, placed, tops = best
    shift = margin - gap / 2
    out = []
    for part, s, k, x, y in placed:
        m = S.masks[part][k]
        out.append(Placement(part, s, m.angle, shift + x * cell - m.ox, shift + y * cell - m.oy))
    used = [2 * margin - gap + t * cell for t in tops]
    # the exact length: the highest point of a part, plus the margin
    result = Nest(parts, out, width, length, gap, margin, cell, used)
    for s in range(len(tops)):
        used[s] = margin + max(y for pl in out if pl.sheet == s for _, y in result.polygons(pl)[0])
    result.history = [2 * margin - gap + h * cell for h in history]
    return result
