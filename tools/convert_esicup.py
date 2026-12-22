"""Turn ESICUP benchmark files (XML, CC0) into examples/benchmarks.json.

    git clone --depth 1 https://github.com/ESICUP/datasets
    python tools/convert_esicup.py datasets/2d_irregular
"""

import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

FILES = {"dighe1": "dighe/dighe1.xml", "dighe2": "dighe/dighe2.xml", "fu": "fu/fu.xml", "jakobs1": "jakobs/jakobs1.xml",
         "jakobs2": "jakobs/jakobs2.xml", "shapes0": "shapes/shapes0.xml", "blaz1": "blaz/blaz.xml", "shirts": "shirts/shirts.xml",
         "albano": "albano/albano.xml", "marques": "marques/marques.xml"}


def convert(path):
    root = ET.parse(path).getroot()
    for e in root.iter():
        e.tag = e.tag.split("}")[-1]
    polys = {}
    for p in root.iter("polygon"):
        polys[p.get("id")] = [(float(s.get("x0")), float(s.get("y0"))) for s in sorted(p.iter("segment"), key=lambda s: int(s.get("n")))]
    prob = root.find("problem")
    board = polys[prob.find("boards/piece/component").get("idPolygon")]
    parts = []
    for piece in prob.findall("lot/piece"):
        comps = piece.findall("component")
        assert len(comps) == 1, path
        angles = [float(a.get("angle")) for a in piece.iter("enumeration")] or [0.0]
        parts.append({"quantity": int(piece.get("quantity")), "angles": sorted(set(angles)), "outline": polys[comps[0].get("idPolygon")]})
    xs, ys = [x for x, _ in board], [y for _, y in board]
    return {"board": [max(xs) - min(xs), max(ys) - min(ys)], "parts": parts}


if __name__ == "__main__":
    base = Path(sys.argv[1])
    out = {n: convert(base / f) for n, f in FILES.items()}
    for n, d in out.items():
        print(n, d["board"], sum(p["quantity"] for p in d["parts"]), {tuple(p["angles"]) for p in d["parts"]})
    Path(__file__).resolve().parent.parent.joinpath("examples/benchmarks.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
