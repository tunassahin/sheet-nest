# sheet-nest — how many parts fit on the sheet?

![tests](https://github.com/tunassahin/sheet-nest/actions/workflows/tests.yml/badge.svg)

A small, tested Python library that **nests sheet parts by their true shape**: L-shaped brackets interlock, triangles pair up, and small parts go into the openings of large ones. It reads DXF files, keeps the gap your machine needs between parts, and writes the nested sheet back as a DXF with true arcs.

Try it in the browser at [tunasahin.com/projects/sheet-nest](https://tunasahin.com/projects/sheet-nest/): drop your own DXF files, set the quantities and the sheet, download the result. The files are never uploaded; the page runs a line-by-line JavaScript port that gives the same nests.

![the same batch nested as bounding boxes and as true shapes](docs/nests.png)

*103 parts on a 1000 mm wide sheet, 3 mm apart. Same search, same time; the only difference is whether a part is treated as its bounding box or as its real shape.*

## The worked example

A batch of seven parts (5 frames, 14 brackets, 16 gussets, 6 flanges, 12 hooks, 30 washers, 20 tabs) in 3 mm steel. `python example.py`:

| | Sheet length used | Utilisation | Steel |
|---|---|---|---|
| Bounding boxes | 2132 mm | 49.7 % | 50.2 kg |
| Outlines only, openings not used | 1690 mm | 62.7 % | 39.8 kg |
| True shapes, sorted by size | 1675 mm | 63.3 % | 39.4 kg |
| **True shapes, 1000 search steps** | **1588 mm** | **66.8 %** | **37.4 kg** |

**Nesting by shape saves a quarter of the steel** on this batch, 12.8 kg of 50. Most of it comes from parts interlocking; the openings of the frames and flanges give another 6 %.

## How it works

1. **Bits instead of polygons.** Each part is put on a grid, and a cell counts as occupied if any point of the part, grown by half the gap, touches it. Two parts whose cells don't overlap are therefore always at least one gap apart. The grid can waste up to a cell per contact, but it can never let two parts touch.
2. **All positions at once.** A row of the sheet is one long integer. The question "at which x would this part hit something?" becomes a few shifts and ORs per row, answered for every x at the same time. Runs of cells are collected by powers of two, so a row costs two shifts however wide the part is.
3. **Bottom-left placement.** Each part goes to the lowest, then leftmost free place, in whichever allowed rotation ends lowest. Openings need no special case: they are just free cells.
4. **Search.** Four sorted orders first (area, longest side, box area, shortest side), then a hill climb that moves parts in the order or forces a rotation and keeps what is not worse.

The result is checked by a separate function that knows nothing about the grid: it measures the exact distance between the polygons.

## Against published benchmarks

`python tools/benchmark.py` nests ten sets from the [ESICUP collection](https://github.com/ESICUP/datasets) used in research on this problem: strip of fixed width, shortest length wins, no gap. 2000 search steps, grid of 1/400 of the width, pure Python on one core.

| Set | Parts | Sorted order | After the search | Best known | Longer by | Time |
|---|---|---|---|---|---|---|
| shirts | 99 | 65.7 | 63.8 | 59.4 | 7 % | 27 s |
| albano | 24 | 11417 | 10492 | 9692 | 8 % | 38 s |
| jakobs1 | 25 | 13.0 | 12.0 | 11.0 | 9 % | 6 s |
| marques | 24 | 84.5 | 82.4 | 75.2 | 10 % | 16 s |
| fu | 12 | 38.1 | 34.4 | 30.8 | 12 % | 15 s |
| shapes0 | 43 | 69.2 | 64.0 | 57.0 | 12 % | 12 s |
| blaz1 | 28 | 30.1 | 28.4 | 25.0 | 13 % | 25 s |
| jakobs2 | 25 | 29.2 | 26.3 | 22.0 | 20 % | 16 s |
| dighe1 (jigsaw) | 16 | 154 | 130 | 100 | 30 % | 21 s |
| dighe2 (jigsaw) | 10 | 155 | 136 | 100 | 36 % | 12 s |

The best known lengths are the records of [sparrow](https://github.com/JeroenGar/sparrow) (Gardeyn, Vanden Berghe and Wauters, 2025), a state-of-the-art solver written in Rust; for the two jigsaws they are the optimum by construction. **On ordinary parts this library is about 10 % behind the state of the art.** On jigsaws, where every piece has exactly one right place, a bottom-left search is simply the wrong tool.

## What's inside

| Module | Contents |
|---|---|
| [`sheetnest/raster.py`](sheetnest/raster.py) | Distance from a segment to a cell, conservative rasterisation of an outline with holes, the first free place of a part on a sheet |
| [`sheetnest/search.py`](sheetnest/search.py) | Parts, placements, the bottom-left rule and the search; endless strip or sheets of fixed length |
| [`sheetnest/verify.py`](sheetnest/verify.py) | Exact smallest gap and margin of a finished nest |
| [`sheetnest/dxf.py`](sheetnest/dxf.py) | Parts from DXF through [dxf-check](https://github.com/tunassahin/dxf-check), nested sheets to DXF |
| [`tools/benchmark.py`](tools/benchmark.py) | The table above |

## Verification (tests)

- Every cell of 25 random parts is compared with the exact distance to the polygon: set if the grown part touches it, free if not.
- The shifted-integer search returns the same place as trying every position one by one, on 60 random sheets.
- On 12 random jobs with gaps, margins, several sheets and 45° turns, the exact checker finds no gap and no margin below what was asked, and it does find an overlap made on purpose.
- A 60 × 40 rectangle cut into nine random pieces is put back together within 10 % of the optimum, sometimes exactly.
- Two L-shapes interlock without waste; small parts go into an opening; parts with a grain direction are never turned by 90°.
- A nested DXF read back by dxf-check has the right number of parts, no issues, and the same total cut length and area as the single files.
- The same seed gives the same nest, and the search never makes a nest longer.

## Usage

```bash
pip install -r requirements.txt
python example.py                       # ~1 min
python -m sheetnest frame.dxf:5 washer.dxf:30 --width 1000 --gap 3 --thickness 3 --out nested
python -m sheetnest bracket.dxf:40 --width 1250 --length 2500 --angles 0,180 --out nested
pytest                                  # 20 tests, ~6 s
python tools/benchmark.py               # ~3 min
python docs/make_figures.py             # regenerate the figure
```

```python
from sheetnest import nest, parts_from_dxf, smallest_gap, to_dxf

parts = parts_from_dxf("frame.dxf", 5) + parts_from_dxf("washer.dxf", 30)
r = nest(parts, width=1000, gap=3, margin=10, iterations=300)
print(r.total_length, r.utilisation, smallest_gap(r))
open("nested.dxf", "w").write(to_dxf(r))
```

## Limits

- A grid cell is 1/400 of the sheet by default (2.5 mm on 1000 mm), and each contact can waste up to one. A finer `--cell` packs tighter and takes longer.
- Rotations come from a list. Free rotation would help odd shapes.
- It minimises sheet, nothing else: no common-line cutting, no lead-ins, no heat or tip-up rules. A part nested in an opening has to be cut before the part around it; [dxf-check](https://github.com/tunassahin/dxf-check) orders the cuts that way.
- Pure Python with a simple search. For production volumes, use a dedicated nesting program.

The benchmark data in `examples/benchmarks.json` is converted from the ESICUP collection (CC0). MIT licence.
