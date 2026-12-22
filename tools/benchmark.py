"""Nest the published benchmark sets and compare with the best lengths known.

    python tools/benchmark.py [iterations]

The strip has a fixed width and the length used is minimised; no gap, no margin. Best
known: the optimum by construction for the two jigsaws, otherwise the records of sparrow
(Gardeyn, Vanden Berghe and Wauters, 2025, https://github.com/JeroenGar/sparrow).
"""

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from sheetnest import Part, nest, smallest_gap  # noqa: E402

BEST = {"dighe1": 100.0, "dighe2": 100.0, "fu": 30.84, "jakobs1": 10.98, "jakobs2": 22.00, "shapes0": 57.00, "blaz1": 25.05,
        "shirts": 59.39, "albano": 9692.0, "marques": 75.18}


def load(name):
    """The sets are drawn with the strip along x; here it runs along y, so x and y are swapped."""
    d = json.loads((ROOT / "examples" / "benchmarks.json").read_text())[name]
    parts = [Part(f"{name}-{i}", tuple((y, x) for x, y in p["outline"]), (), p["quantity"], tuple(p["angles"]))
             for i, p in enumerate(d["parts"])]
    return parts, d["board"][1]


def main(iterations=2000):
    print(f"{'set':10s}{'parts':>6s}{'sorted':>10s}{'searched':>10s}{'best known':>12s}{'longer by':>11s}{'utilisation':>13s}{'time':>8s}")
    for name, best in BEST.items():
        parts, width = load(name)
        t = time.time()
        r = nest(parts, width, None, 0.0, 0.0, width / 400, iterations)
        t = time.time() - t
        assert smallest_gap(r)[0] >= 0, name
        print(f"{name:10s}{len(r.placements):6d}{r.history[0]:10.5g}{r.total_length:10.5g}{best:12.5g}"
              f"{100 * (r.total_length / best - 1):10.1f}%{100 * r.utilisation:12.1f}%{t:7.1f}s", flush=True)


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 2000)
