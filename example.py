"""A small batch in 3 mm steel: true shapes against bounding boxes."""

import sys
from dataclasses import replace
from pathlib import Path

from sheetnest import nest, parts_from_dxf, smallest_gap, to_dxf

HERE = Path(__file__).resolve().parent
BATCH = {"frame": 5, "bracket": 14, "gusset": 16, "flange": 6, "hook": 12, "washer": 30, "tab": 20}
WIDTH, GAP, MARGIN, THICKNESS = 1000.0, 3.0, 10.0, 3.0


def parts(angles=(0, 90, 180, 270)):
    return [p for name, n in BATCH.items() for p in parts_from_dxf(str(HERE / "examples" / f"{name}.dxf"), n, angles)]


def main(iterations=1000):
    print(f"{sum(BATCH.values())} parts, sheet {WIDTH:.0f} mm wide, {GAP:g} mm between parts, {MARGIN:g} mm at the edges\n")
    print(f"{'':34s}{'length used':>12s}{'utilisation':>13s}{'steel':>10s}{'smallest gap':>14s}")
    batch = parts()
    solid = [replace(p, holes=()) for p in batch]
    area = sum(p.area * p.quantity for p in batch)
    for label, job, kw in (("bounding boxes", batch, dict(boxes=True)), ("outlines only, holes not used", solid, {}),
                           ("true shapes, sorted by size", batch, dict(iterations=0)), (f"true shapes, {iterations} search steps", batch, {})):
        r = nest(job, WIDTH, None, GAP, MARGIN, **{"iterations": iterations, **kw})
        kg = WIDTH * r.total_length * THICKNESS * 7.85e-6
        print(f"{label:34s}{r.total_length:9.0f} mm{100 * area / WIDTH / r.total_length:11.1f} %{kg:7.1f} kg{smallest_gap(r)[0]:11.2f} mm")
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(to_dxf(r))
        print(f"\nwrote {sys.argv[1]}")


if __name__ == "__main__":
    main()
