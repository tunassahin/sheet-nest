"""Command line:  python -m sheetnest plate.dxf:4 gusset.dxf:10 --width 1000 --out nested"""

from __future__ import annotations

import argparse
import sys

from . import nest, parts_from_dxf, smallest_gap, to_dxf


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m sheetnest", description="Nest DXF parts on a sheet.")
    p.add_argument("parts", nargs="+", metavar="FILE.dxf[:QUANTITY]")
    p.add_argument("--width", type=float, required=True, help="sheet width, mm")
    p.add_argument("--length", type=float, help="sheet length, mm (default: an endless strip)")
    p.add_argument("--gap", type=float, default=3.0, help="least distance between parts, mm")
    p.add_argument("--margin", type=float, default=10.0, help="least distance to the sheet edge, mm")
    p.add_argument("--cell", type=float, help="grid cell, mm (default: 1/400 of the sheet)")
    p.add_argument("--angles", default="0,90,180,270", help="allowed rotations, e.g. 0,180 for sheet with a grain")
    p.add_argument("--iterations", type=int, default=300)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--thickness", type=float, help="mm; with --density, prints the mass of the sheet used")
    p.add_argument("--density", type=float, default=7.85, help="g/cm3 (default steel)")
    p.add_argument("--out", help="write OUT-1.dxf, OUT-2.dxf ... one per sheet")
    a = p.parse_args(argv)
    try:
        angles = tuple(float(v) for v in a.angles.split(","))
        parts = []
        for spec in a.parts:
            path, sep, n = spec.rpartition(":")
            if not (sep and n.isdigit()):
                path, n = spec, "1"
            parts += parts_from_dxf(path, int(n), angles)
        r = nest(parts, a.width, a.length, a.gap, a.margin, a.cell, a.iterations, a.seed)
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 2
    g, edge = smallest_gap(r)
    print(f"{len(r.placements)} parts on {r.sheets} sheet{'s' if r.sheets > 1 else ''}, {r.total_length:.0f} mm of a {a.width:g} mm wide sheet used")
    print(f"utilisation {100 * r.utilisation:.1f} %, smallest gap {g:.2f} mm, smallest margin {edge:.2f} mm")
    if a.thickness:
        kg = a.width * r.total_length * a.thickness * a.density * 1e-6
        print(f"sheet used {kg:.1f} kg, parts {kg * r.utilisation:.1f} kg")
    if a.out:
        for s in range(r.sheets):
            name = f"{a.out}-{s + 1}.dxf"
            with open(name, "w", newline="\r\n") as f:
                f.write(to_dxf(r, s))
            print(f"wrote {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
