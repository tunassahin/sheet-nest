"""Write the example parts: a small batch for a laser, in mm.  python examples/make_examples.py"""

import math
from pathlib import Path

HERE = Path(__file__).resolve().parent


class Drawing:
    def __init__(self):
        self.out = ["0", "SECTION", "2", "ENTITIES"]

    def add(self, kind, *pairs):
        self.out += ["0", kind, "8", "0"]
        for code, v in pairs:
            self.out += [str(code), f"{v:.6f}"]

    def path(self, *pts):
        """A closed outline. A point (x, y, r) is a corner rounded with radius r."""
        n, ends = len(pts), []
        for k in range(n):
            x, y, r = (*pts[k], 0)[:3]
            (ax, ay), (bx, by) = pts[k - 1][:2], pts[(k + 1) % n][:2]
            la, lb = math.hypot(ax - x, ay - y), math.hypot(bx - x, by - y)
            ua, ub = ((ax - x) / la, (ay - y) / la), ((bx - x) / lb, (by - y) / lb)
            if r == 0:
                ends.append(((x, y), (x, y)))
                continue
            half = math.acos(ua[0] * ub[0] + ua[1] * ub[1]) / 2
            t, d = r / math.tan(half), r / math.sin(half)
            m = (ua[0] + ub[0], ua[1] + ub[1])
            lm = math.hypot(*m)
            cx, cy = x + d * m[0] / lm, y + d * m[1] / lm
            p, q = (x + t * ua[0], y + t * ua[1]), (x + t * ub[0], y + t * ub[1])
            a0, a1 = math.atan2(p[1] - cy, p[0] - cx), math.atan2(q[1] - cy, q[0] - cx)
            if ua[0] * ub[1] - ua[1] * ub[0] > 0:            # DXF arcs run counter-clockwise
                a0, a1 = a1, a0
            self.add("ARC", (10, cx), (20, cy), (40, r), (50, math.degrees(a0) % 360), (51, math.degrees(a1) % 360))
            ends.append((p, q))
        for k in range(n):
            (x0, y0), (x1, y1) = ends[k][1], ends[(k + 1) % n][0]
            self.add("LINE", (10, x0), (20, y0), (11, x1), (21, y1))

    def circle(self, x, y, d):
        self.add("CIRCLE", (10, x), (20, y), (40, d / 2))

    def save(self, name):
        (HERE / name).write_text("\n".join(self.out + ["0", "ENDSEC", "0", "EOF", ""]))


def main():
    d = Drawing()                                                       # frame with a large opening
    d.path((0, 0, 10), (320, 0, 10), (320, 220, 10), (0, 220, 10))
    d.path((60, 50, 12), (260, 50, 12), (260, 170, 12), (60, 170, 12))
    for x in (25, 295):
        for y in (25, 195):
            d.circle(x, y, 11)
    d.save("frame.dxf")
    d = Drawing()                                                       # L-shaped bracket
    d.path((0, 0, 6), (190, 0, 6), (190, 55, 6), (55, 55, 8), (55, 190, 6), (0, 190, 6))
    for x, y in ((160, 27.5), (110, 27.5), (27.5, 110), (27.5, 160)):
        d.circle(x, y, 9)
    d.save("bracket.dxf")
    d = Drawing()                                                       # triangular gusset with cut corners
    d.path((0, 0), (150, 0), (150, 20), (20, 150), (0, 150))
    d.circle(45, 45, 30)
    d.save("gusset.dxf")
    d = Drawing()                                                       # flange ring
    d.circle(0, 0, 230)
    d.circle(0, 0, 150)
    for k in range(6):
        d.circle(95 * math.cos(k * math.pi / 3), 95 * math.sin(k * math.pi / 3), 11)
    d.save("flange.dxf")
    d = Drawing()                                                       # washer
    d.circle(0, 0, 52)
    d.circle(0, 0, 17)
    d.save("washer.dxf")
    d = Drawing()                                                       # hook
    d.path((0, 0, 5), (150, 0, 25), (150, 120, 25), (85, 120, 5), (85, 85, 5), (112, 85, 8), (112, 38, 8), (0, 38, 5))
    d.circle(20, 19, 9)
    d.save("hook.dxf")
    d = Drawing()                                                       # small tab
    d.path((0, 0, 4), (90, 0, 4), (90, 35, 4), (0, 35, 4))
    d.circle(18, 17.5, 9)
    d.circle(72, 17.5, 9)
    d.save("tab.dxf")


if __name__ == "__main__":
    main()
