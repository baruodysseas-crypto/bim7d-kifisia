"""Masonry of the floor plans from the clean walls drawing (toixopoiia.dxf) → the "walls" of app/data/plan_walls.json.

The drawing holds the five plans side by side, from left to right: basement, ground, first, second, attic. Layers read:
  0                   masonry (white): every wall as two parallel lines;
  ΠΡΟΤΕΙΝΟΜΕΝΟΣ ΦΟ    columns and RC walls: they place each plan (the Π-shaped lift wall K15, 1.90 x 1.95 m, whose lower-left
                      corner is at (9.40, 11.15) in the model) and they are kept as "columns" of the storey: the model takes the
                      outline of its columns / RC walls from here (user: the drawing is the reference, so the walls close on them);
  ΘΕΡΜΟΠΡΟΣΟΨΗ        external insulation (not read here; the model builds its own).
Openings (doors, windows) are not taken from this drawing. Every coordinate is first squared to the 5 cm grid of the plan
(measured from the lift corner): all dimensions of the building are multiples of 5 cm, so the few mm of drawing error (and
lines a fraction of a degree off square) disappear. Then each pair of parallel lines 4–45 cm apart with nothing between them
Each wall is drawn closed (a rectangle; where it ends on a column or RC wall, the face of that column closes it), so the
lines of layer 0 together with the column outlines are cut into faces: every thin face (up to 45 cm across) outside the
columns is one wall rectangle. The decks, planters, glass and louvres already in plan_walls.json (read from the permit
drawings) are kept.

usage:  python tools/import_walls_dxf.py app/data/src/toixopoiia.dxf
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import ezdxf

sys.path.insert(0, str(Path(__file__).resolve().parent))
from import_plan_walls import LIFT_CORNER  # noqa: E402
from shapely.geometry import LineString, Polygon, box  # noqa: E402
from shapely.ops import polygonize, unary_union  # noqa: E402

ORDER = ["basement", "ground", "first", "second", "attic"]          # left to right in the drawing
GRID = 0.05


def main(path: str) -> None:
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    lifts = []
    for e in msp.query("LWPOLYLINE"):
        if e.dxf.layer != "ΠΡΟΤΕΙΝΟΜΕΝΟΣ ΦΟ":
            continue
        p = [v[:2] for v in e.get_points()]
        xs, ys = [q[0] for q in p], [q[1] for q in p]
        if abs(max(xs) - min(xs) - 1.90) < 0.04 and abs(max(ys) - min(ys) - 1.95) < 0.04 and len(p) >= 8:
            lifts.append((min(xs), min(ys)))
    lifts.sort()
    if len(lifts) != len(ORDER):
        raise SystemExit(f"expected {len(ORDER)} lift walls (one per plan), found {len(lifts)}")
    segs = [(e.dxf.start.x, e.dxf.start.y, e.dxf.end.x, e.dxf.end.y) for e in msp.query("LINE") if e.dxf.layer == "0"]
    for e in msp.query("LWPOLYLINE"):
        if e.dxf.layer == "0":
            p = [v[:2] for v in e.get_points()] + ([e.get_points()[0][:2]] if e.closed else [])
            segs += [(a[0], a[1], b[0], b[1]) for a, b in zip(p[:-1], p[1:])]
    cols_all = [[v[:2] for v in e.get_points()] for e in msp.query("LWPOLYLINE") if e.dxf.layer == "ΠΡΟΤΕΙΝΟΜΕΝΟΣ ΦΟ"]
    # RC walls drawn only as a hatch on the same layer (the perimeter walls of the basement, JIS_WOOD): each boundary path a wall
    hatch_all = []
    for e in msp.query("HATCH"):
        if e.dxf.layer != "ΠΡΟΤΕΙΝΟΜΕΝΟΣ ΦΟ":
            continue
        for pth in e.paths:
            vs = [v[:2] for v in getattr(pth, "vertices", [])]
            if len(vs) >= 3:
                hatch_all.append(vs)
    dst = Path(__file__).resolve().parents[1] / "app" / "data" / "plan_walls.json"
    data = json.loads(dst.read_text(encoding="utf-8"))
    counts = {}
    for st, (ax, ay) in zip(ORDER, lifts):
        X0, Y0 = ax - LIFT_CORNER[0], ay - LIFT_CORNER[1]
        sq = lambda v, o: round(math.floor((v - o) / GRID + 0.5 + 1e-9) * GRID, 4)     # noqa: E731  (5 cm grid of the plan)
        own = [s_ for s_ in segs if X0 - 3 < (s_[0] + s_[2]) / 2 < X0 + 23]
        own = [(sq(x1, X0), sq(y1, Y0), sq(x2, X0), sq(y2, Y0)) for x1, y1, x2, y2 in own]
        own = [s_ for s_ in own if abs(s_[0] - s_[2]) + abs(s_[1] - s_[3]) > 1e-6]
        cols = [Polygon([(sq(q[0], X0), sq(q[1], Y0)) for q in p]).buffer(0) for p in cols_all
                if X0 - 3 < sum(q[0] for q in p) / len(p) < X0 + 23]
        cu = unary_union(cols)
        net = unary_union([LineString([(a_, b_), (c_, d_)]) for a_, b_, c_, d_ in own] +
                          [c.exterior for c in cols if c.geom_type == "Polygon"])
        walls = []
        for f in polygonize(net):
            x0, y0, x1, y1 = f.bounds
            if min(x1 - x0, y1 - y0) > 0.455 or f.intersection(cu).area > 0.5 * f.area:
                continue                                               # a room, or a column
            if abs(f.area - box(x0, y0, x1, y1).area) > 1e-4:
                print(f"  {st}: wall face not rectangular at {tuple(round(v, 2) for v in f.bounds)} – skipped")
                continue
            walls.append([round(v, 3) for v in (x0, y0, x1, y1)])
        data["storeys"].setdefault(st, {})["walls"] = sorted(walls)
        data["storeys"][st]["columns"] = [[[round(x, 3), round(y, 3)] for x, y in c.exterior.coords[:-1]]
                                          for c in cols if c.geom_type == "Polygon" and c.area > 1e-3]
        hp = [Polygon([(sq(q[0], X0), sq(q[1], Y0)) for q in p]).buffer(0) for p in hatch_all
              if X0 - 3 < sum(q[0] for q in p) / len(p) < X0 + 23]
        extra = []
        for g in hp:
            rest = g.difference(cu)
            for r in getattr(rest, "geoms", [rest]):
                if r.geom_type == "Polygon" and r.area > 0.01 and not r.buffer(-0.04).is_empty:
                    extra.append([[round(x, 3), round(y, 3)] for x, y in r.exterior.coords[:-1]])
        data["storeys"][st]["rc_hatch"] = extra                        # for the frame view (the model has its own retaining walls)
        data["storeys"][st]["offset"] = [round(X0, 4), round(Y0, 4)]
        counts[st] = len(walls)
    data["source"] = (f"{Path(path).name} – καθαρό σχέδιο τοιχοποιίας του χρήστη (layer 0, κάνναβος 5 cm, θέση από το φρεάτιο "
                      f"ανελκυστήρα K15)· εξώστες / ζαρντινιέρες / κρύσταλλα από τις κατόψεις της άδειας")
    dst.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
    print(counts, "→", dst)


if __name__ == "__main__":
    main(sys.argv[1])
