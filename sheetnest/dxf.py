"""Parts from DXF files, and nested sheets back to DXF. Reading and tracing the outlines
is done by dxf-check (https://github.com/tunassahin/dxf-check)."""

from __future__ import annotations

import math

from .search import Nest, Part


def parts_from_dxf(path: str, quantity: int = 1, angles=(0, 90, 180, 270), name: str | None = None) -> list[Part]:
    """Every closed outline in the drawing, with the holes in it, as a part."""
    from dxfcheck import Settings, check, read_dxf              # only needed here

    with open(path, "rb") as f:
        rep = check(read_dxf(f.read()), Settings())
    bad = [i.message for i in rep.issues if i.kind in ("open", "crossing", "junction")]
    if bad:
        raise ValueError(f"{path}: {bad[0]}")
    if not rep.parts:
        raise ValueError(f"{path}: no closed outline found")
    name = name or path.replace("\\", "/").rsplit("/", 1)[-1].removesuffix(".dxf")
    out = []
    for n, p in enumerate(rep.parts, 1):
        cs = [rep.contours[i] for i in (p["outline"], *p["holes"])]
        out.append(Part(name if len(rep.parts) == 1 else f"{name}-{n}", tuple(cs[0].poly), tuple(tuple(c.poly) for c in cs[1:]),
                        quantity, tuple(angles), any(e.kind == "arc" for c in cs for e, _ in c.edges), tuple(cs)))
    return out


def to_dxf(nest: Nest, sheet: int = 0) -> str:
    """One nested sheet as an R12 DXF in mm, with true arcs. Each part is on a layer of its own name."""
    out = ["0", "SECTION", "2", "ENTITIES"]

    def entity(kind, layer, *pairs):
        out.extend(["0", kind, "8", layer])
        for code, v in pairs:
            out.extend([str(code), f"{v:.6f}"])

    for pl in nest.placements:
        if pl.sheet != sheet:
            continue
        part = nest.parts[pl.part]
        layer = "".join(c if c.isalnum() or c in "-_" else "_" for c in part.name).upper() or "PART"
        a = math.radians(pl.angle)
        c, s = {0: (1.0, 0.0), 90: (0.0, 1.0), 180: (-1.0, 0.0), 270: (0.0, -1.0)}.get(pl.angle % 360, (math.cos(a), math.sin(a)))
        move = lambda x, y: (c * x - s * y + pl.x, s * x + c * y + pl.y)
        if not part.contours:                                     # a part given as polygons
            for poly in nest.polygons(pl):
                for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
                    entity("LINE", layer, (10, x0), (20, y0), (11, x1), (21, y1))
        for contour in part.contours:
            for e, _ in contour.edges:
                if e.kind == "line":
                    (x0, y0), (x1, y1) = move(e.x0, e.y0), move(e.x1, e.y1)
                    entity("LINE", layer, (10, x0), (20, y0), (11, x1), (21, y1))
                    continue
                x, y = move(e.cx, e.cy)
                if abs(abs(e.sweep) - 2 * math.pi) < 1e-9:
                    entity("CIRCLE", layer, (10, x), (20, y), (40, e.r))
                else:                                             # DXF arcs always run counter-clockwise
                    a0, a1 = (e.a0, e.a0 + e.sweep) if e.sweep > 0 else (e.a0 + e.sweep, e.a0)
                    entity("ARC", layer, (10, x), (20, y), (40, e.r), (50, math.degrees(a0 + a) % 360), (51, math.degrees(a1 + a) % 360))
    out += ["0", "ENDSEC", "0", "EOF", ""]
    return "\n".join(out)
