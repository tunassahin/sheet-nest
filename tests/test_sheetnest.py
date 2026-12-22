import json
import math
import random
from pathlib import Path

import pytest

from sheetnest import (Part, nest, parts_from_dxf, place, first_fit, rasterise, rotate, seg_box_dist2, shoelace, smallest_gap,
                       to_dxf)
from sheetnest.search import Rng

ROOT = Path(__file__).resolve().parent.parent
rng = random.Random(6)


def rect(w, h, n=1, name="r", angles=(0, 90)):
    return Part(name, ((0, 0), (w, 0), (w, h), (0, h)), (), n, angles)


def star(n=8, r=30.0):
    """A random polygon around the origin, usually not convex."""
    turn = [2 * math.pi * (k + rng.uniform(0.1, 0.9)) / n for k in range(n)]
    return tuple((q * math.cos(t), q * math.sin(t)) for t in turn for q in (r * rng.uniform(0.35, 1),))


# --- the grid -----------------------------------------------------------------------

def test_distance_between_a_segment_and_a_box():
    assert seg_box_dist2(-1, 0.5, 2, 0.5, 0, 0, 1, 1) == 0                        # straight through
    assert seg_box_dist2(0.2, 0.2, 0.3, 0.4, 0, 0, 1, 1) == 0                     # inside
    assert seg_box_dist2(2, 0, 2, 1, 0, 0, 1, 1) == pytest.approx(1)
    assert seg_box_dist2(0, 3, 3, 0, 0, 0, 1, 1) == pytest.approx(0.5)            # corner to the middle of a diagonal
    for _ in range(300):                                                          # against a dense sampling
        a, b = [(rng.uniform(-3, 4), rng.uniform(-3, 4)) for _ in range(2)]
        d = min(math.hypot(max(-x, 0, x - 1), max(-y, 0, y - 1)) for k in range(2001) for t in (k / 2000,)
                for x, y in ((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])),))
        assert math.sqrt(seg_box_dist2(*a, *b, 0, 0, 1, 1)) == pytest.approx(d, abs=2e-3)


def test_whole_rectangles_fill_exactly_their_cells():
    m = rasterise([rect(30, 20).outline], 0, 0.0, 1.0)
    assert (m.w, m.h, m.cells) == (30, 20, 600) and set(m.rows) == {2 ** 30 - 1}


def test_every_cell_the_grown_part_touches_is_set_and_no_other():
    """Compared with the exact distance from each cell to the polygon."""
    for _ in range(25):
        poly, clear = star(), rng.choice([0.0, 1.5, 3.0])
        m = rasterise([poly], 0, clear, 2.0)
        inside = lambda x, y: sum((a[1] > y) != (b[1] > y) and x < a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0])
                                  for a, b in zip(poly, poly[1:] + poly[:1])) % 2 == 1
        for j in range(m.h):
            for i in range(m.w):
                x, y = m.ox + 2 * i, m.oy + 2 * j
                d = math.sqrt(min(seg_box_dist2(*a, *b, x, y, x + 2, y + 2) for a, b in zip(poly, poly[1:] + poly[:1])))
                if abs(d - clear) < 1e-5:
                    continue
                assert (m.rows[j] >> i & 1) == (d < clear or inside(x + 1, y + 1))


def test_holes_are_free_and_shrink_by_the_clearance():
    frame = (rect(60, 50).outline, ((10, 10), (50, 10), (50, 40), (10, 40)))
    with_hole, solid = rasterise(frame, 0, 2.0, 1.0), rasterise(frame[:1], 0, 2.0, 1.0)
    assert solid.cells - with_hole.cells == (40 - 4) * (30 - 4)


def test_first_fit_equals_trying_every_position():
    """The shifts give the same answer as laying the part on each cell in turn."""
    for _ in range(60):
        width, height = rng.randint(20, 90), 60
        sheet = [sum(1 << i for i in range(width) if rng.random() < 0.02) for _ in range(height)]
        m = rasterise([star(r=rng.uniform(4, 14))], rng.choice([0, 90, 30]), 0.0, 1.0)
        want = next(((x, y) for y in range(height - m.h + 1) for x in range(width - m.w + 1)
                     if all(sheet[y + r] & (m.rows[r] << x) == 0 for r in range(m.h))), None)
        assert first_fit(m, sheet, width, 0) == want


def test_quarter_turns_are_exact():
    p = star()
    for a in (90, 180, 270, -90, 450):
        q = rotate(p, a)
        assert abs(shoelace(q)) == pytest.approx(abs(shoelace(p)), rel=1e-12)
        assert rotate(q, -a) == list(p)
    assert rotate([(1.0, 0.0)], 30)[0] == pytest.approx((math.sqrt(3) / 2, 0.5))


# --- nesting ------------------------------------------------------------------------

def random_job():
    parts = [Part(f"p{k}", star(rng.randint(3, 10), rng.uniform(10, 45)), (), rng.randint(1, 5), rng.choice([(0,), (0, 180), (0, 90, 180, 270), (0, 45)]))
             for k in range(rng.randint(2, 5))]
    parts.append(Part("frame", rect(90, 80).outline, (((12, 12), (78, 12), (78, 68), (12, 68)),), 2))
    return parts


def test_no_nest_ever_breaks_the_gap_or_the_margin():
    """Checked with exact polygon distances, which don't know about the grid."""
    for k in range(12):
        gap, margin = rng.choice([0.5, 2, 5]), rng.choice([0, 8])
        length = rng.choice([None, 260.0])
        r = nest(random_job(), 220, length, gap, margin, rng.choice([1.0, 2.0]), iterations=5, seed=k)
        g, edge = smallest_gap(r)
        assert g >= gap - 1e-9 and edge >= margin - 1e-9
        assert len(r.placements) == sum(p.quantity for p in r.parts)
        assert length is None or max(r.used) <= length


def test_the_checker_sees_an_overlap():
    r = nest([rect(20, 20, 2)], 100, None, 1, 0, 1.0, 0)
    a, b = r.placements
    r.placements[1] = type(b)(b.part, b.sheet, b.angle, a.x + 5, a.y + 5)
    assert smallest_gap(r)[0] <= 0
    r.placements[1] = type(b)(b.part, b.sheet, b.angle, a.x, a.y)                 # exactly on top of each other
    assert smallest_gap(r)[0] <= 0


def test_two_l_shapes_interlock():
    """As boxes they need 60 x 30, as shapes they fill 40 x 30 without waste."""
    ell = Part("L", ((0, 0), (30, 0), (30, 10), (10, 10), (10, 30), (0, 30)), (), 2)
    r = nest([ell], 40, None, 0, 0, 1.0, 0)
    assert r.total_length == 30 and r.utilisation == pytest.approx(1000 / 1200)
    assert nest([ell], 40, None, 0, 0, 1.0, 0, boxes=True).total_length == 60


def test_small_parts_go_into_the_holes_of_large_ones():
    frame = Part("frame", rect(100, 100).outline, (((20, 20), (80, 20), (80, 80), (20, 80)),), 1)
    r = nest([frame, rect(25, 25, 4, "chip")], 100, None, 2, 0, 1.0, 0)
    assert r.total_length == pytest.approx(100, abs=1)


def test_a_cut_up_sheet_is_put_back_together():
    """A 60 x 40 rectangle cut into random rectangles: 40 is the optimum."""
    lengths = []
    for seed in range(6):
        r = random.Random(seed)
        pieces = [(60, 40)]
        while len(pieces) < 9:
            w, h = pieces.pop(max(range(len(pieces)), key=lambda i: pieces[i][0] * pieces[i][1]))
            if w >= h:
                c = r.randint(w // 4, w - w // 4)
                pieces += [(c, h), (w - c, h)]
            else:
                c = r.randint(h // 4, h - h // 4)
                pieces += [(w, c), (w, h - c)]
        n = nest([rect(w, h, 1, f"{w}x{h}") for w, h in pieces], 60, None, 0, 0, 1.0, 2000)
        lengths.append(n.total_length)
        assert n.total_length >= 40 and n.total_length == 60 * 40 / 60 / n.utilisation
    assert min(lengths) == 40 and max(lengths) <= 44


def test_search_never_makes_it_worse_and_is_repeatable():
    job = random_job()
    a, b = (nest(job, 200, None, 2, 5, 2.0, 60, seed=3) for _ in range(2))
    assert a.placements == b.placements and a.history == sorted(a.history, reverse=True)
    assert nest(job, 200, None, 2, 5, 2.0, 0).history[0] == a.history[0]


def test_sheets_of_fixed_length():
    r = nest([rect(45, 45, 9)], 100, 100, 2, 2, 1.0, 0)
    assert r.sheets == 3 and [sum(p.sheet == s for p in r.placements) for s in range(3)] == [4, 4, 1]
    assert r.total_length == pytest.approx(2 * 100 + 2 + 45 + 2, abs=1)


def test_grain_direction_is_respected():
    r = nest([rect(80, 10, 6, angles=(0, 180))], 90, None, 0, 0, 1.0, 50)
    assert {p.angle % 180 for p in r.placements} == {0} and r.total_length == 60


def test_impossible_jobs_are_refused():
    with pytest.raises(ValueError, match="does not fit"):
        nest([rect(300, 200)], 150)
    for kw in (dict(gap=-1), dict(margin=60), dict(cell=0)):
        with pytest.raises(ValueError):
            nest([rect(10, 10)], 100, **kw)
    with pytest.raises(ValueError):
        nest([], 100)


def test_published_sets_within_a_few_percent_of_the_recorded_result():
    """Sorted order only; see tools/benchmark.py for the full table."""
    from tools.benchmark import load
    for name, limit in (("shirts", 67.5), ("jakobs1", 13.5), ("marques", 87.0)):
        parts, width = load(name)
        r = nest(parts, width, None, 0, 0, width / 200, 0)
        assert r.total_length <= limit and smallest_gap(r)[0] >= 0


def test_random_numbers_match_the_browser_version():
    r = Rng(12345)
    assert [r() for _ in range(3)] == pytest.approx([0.9797282677609473, 0.3067522644996643, 0.484205421525985], abs=1e-15)


# --- DXF ----------------------------------------------------------------------------

def test_dxf_parts_come_back_out_with_the_same_geometry(tmp_path):
    from dxfcheck import check_file
    names = {"frame": 1, "bracket": 3, "gusset": 2, "flange": 2, "washer": 5, "hook": 2, "tab": 3}
    parts = [p for n, q in names.items() for p in parts_from_dxf(str(ROOT / "examples" / f"{n}.dxf"), q, (0, 90, 180, 270, 45))]
    r = nest(parts, 600, None, 3, 10, 2.0, 5)
    out = tmp_path / "nested.dxf"
    out.write_text(to_dxf(r))
    sheet = check_file(str(out), thickness=1)
    assert len(sheet.parts) == 18 and sheet.issues == []
    alone = {n: check_file(str(ROOT / "examples" / f"{n}.dxf"), thickness=1) for n in names}
    assert sheet.cut_length == pytest.approx(sum(q * alone[n].cut_length for n, q in names.items()), rel=1e-6)
    assert sum(p["area"] for p in sheet.parts) == pytest.approx(sum(q * alone[n].parts[0]["area"] for n, q in names.items()), rel=1e-6)
    assert smallest_gap(r)[0] >= 3 - 1e-9


def test_open_outlines_are_refused(tmp_path):
    f = tmp_path / "open.dxf"
    line = "0\nLINE\n8\n0\n10\n{}\n20\n{}\n11\n{}\n21\n{}\n"
    f.write_text("0\nSECTION\n2\nENTITIES\n" + line.format(0, 0, 50, 0) + line.format(50, 0, 50, 50) + "0\nENDSEC\n0\nEOF\n")
    with pytest.raises(ValueError, match="[Oo]pen contour"):
        parts_from_dxf(str(f))


def test_command_line(tmp_path, capsys):
    from sheetnest.__main__ import main
    ex = ROOT / "examples"
    args = [f"{ex / 'bracket.dxf'}:4", str(ex / "washer.dxf"), "--width", "500", "--iterations", "3", "--thickness", "3", "--out", str(tmp_path / "n")]
    assert main(args) == 0
    text = capsys.readouterr().out
    assert "5 parts on 1 sheet" in text and "kg" in text and (tmp_path / "n-1.dxf").exists()
    assert main([str(ex / "frame.dxf"), "--width", "100"]) == 2
