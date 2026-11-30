"""Walls of the architectural floor plans (DXF of the permit drawings) → app/data/plan_walls.json.

Each wall in the DXF is drawn as two parallel lines (layers 0.50 / 0.5, magenta); columns and RC walls are closed outlines on
layer «ΠΡΟΤΕΙΝΟΜΕΝΟΣ ΦΟ» (cyan, hatched). Every pair of parallel lines 4–45 cm apart with nothing between them becomes a wall
rectangle, in the local frame of the model (x along the front, y towards the back, metres). The plans are stacked in the DXF:
each storey is located by its Π-shaped lift wall (K15, 1.90 × 1.95 m), whose corner is at (9.40, 11.15) in the model.

usage:  python tools/import_plan_walls.py Αρχιτεκτονικα.dxf
"""
import json
import sys
from pathlib import Path

import ezdxf

LIFT_CORNER = (9.40, 11.15)
# DXF position of the lift wall (lower-left corner) of each storey's plan (from top to bottom of the drawing)
ANCHORS = {"basement": (2280.094, 1785.773), "ground": (2279.449, 1759.748), "first": (2279.449, 1736.403),
           "second": (2279.449, 1712.177), "attic": (2279.449, 1688.548)}       # Αρχιτεκτονικα.dxf (A.01–A.05)


def load(path):
    d = ezdxf.readfile(path)
    segs, cols = [], []
    for e in d.modelspace():
        L = e.dxf.layer
        if L in ("0.50", "0.5"):
            if e.dxftype() == "LINE":
                segs.append((e.dxf.start.x, e.dxf.start.y, e.dxf.end.x, e.dxf.end.y))
            elif e.dxftype() == "LWPOLYLINE":
                p = [v[:2] for v in e.get_points()]
                if e.closed:
                    p = p + [p[0]]
                segs += [(a[0], a[1], b[0], b[1]) for a, b in zip(p[:-1], p[1:])]
        elif L == "ΠΡΟΤΕΙΝΟΜΕΝΟΣ ΦΟ" and e.dxftype() == "LWPOLYLINE":
            cols.append([v[:2] for v in e.get_points()])
    return segs, cols


def wall_rects(segs, X0, Y0, region=(-2.0, -0.5, 20.5, 22.5), tmin=0.04, tmax=0.45):
    H, V = [], []
    for x1, y1, x2, y2 in segs:
        x1, x2, y1, y2 = x1 - X0, x2 - X0, y1 - Y0, y2 - Y0
        if not (region[0] < min(x1, x2) and max(x1, x2) < region[2] and region[1] < min(y1, y2) and max(y1, y2) < region[3]):
            continue
        if abs(y1 - y2) < 2e-3 and abs(x1 - x2) > 1e-3:
            H.append((min(x1, x2), max(x1, x2), (y1 + y2) / 2))
        elif abs(x1 - x2) < 2e-3 and abs(y1 - y2) > 1e-3:
            V.append((min(y1, y2), max(y1, y2), (x1 + x2) / 2))
    rects = []
    for S, horiz in ((H, True), (V, False)):
        S = sorted(S, key=lambda s: s[2])
        for i, a in enumerate(S):
            for b in S[i + 1:]:
                g = b[2] - a[2]
                if g < tmin:
                    continue
                if g > tmax:
                    break
                lo, hi = max(a[0], b[0]), min(a[1], b[1])
                if hi - lo < 0.03:
                    continue
                if any(a[2] + 1e-3 < c[2] < b[2] - 1e-3 and min(c[1], hi) - max(c[0], lo) > 0.02 for c in S):
                    continue
                r = (lo, a[2], hi, b[2]) if horiz else (a[2], lo, b[2], hi)
                rects.append([round(v, 4) for v in r])
    return rects


def deck_items(doc, X0, Y0, region=(-3, 1, 22, 23)):
    """Cantilever deck of a storey from the plan: floor hatch of balconies/terraces (ANSI37, layer 252), planters
    (plant symbols, layer prasino) and the 40x40 posts at the balcony corners (ANSI32 squares)."""
    from ezdxf import bbox as ebbox
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    inside = lambda xs, ys: region[0] < min(xs) and max(xs) < region[2] and region[1] < min(ys) and max(ys) < region[3]
    floor, posts, glass = [], [], []
    for e in doc.modelspace().query("HATCH"):
        if e.dxf.layer == "GYALI":                                  # glass balustrades drawn as thin solid strips
            for path in e.paths:
                pts = [(v[0] - X0, v[1] - Y0) for v in path.vertices] if hasattr(path, "vertices") else \
                      [(ed.start[0] - X0, ed.start[1] - Y0) for ed in path.edges if hasattr(ed, "start")]
                if len(pts) >= 3 and inside([p[0] for p in pts], [p[1] for p in pts]):
                    glass.append([[round(x, 3), round(y, 3)] for x, y in Polygon(pts).buffer(0).simplify(0.005).exterior.coords])
            continue
        if e.dxf.layer != "252" or e.dxf.pattern_name not in ("ANSI37", "ANSI32"):
            continue
        for path in e.paths:
            pts = [(v[0] - X0, v[1] - Y0) for v in path.vertices] if hasattr(path, "vertices") else \
                  [(ed.start[0] - X0, ed.start[1] - Y0) for ed in path.edges if hasattr(ed, "start")]
            if len(pts) < 3 or not inside([p[0] for p in pts], [p[1] for p in pts]):
                continue
            pg = Polygon(pts).buffer(0)
            x0, y0, x1, y1 = pg.bounds
            if e.dxf.pattern_name == "ANSI32":
                if 0.3 < x1 - x0 < 0.45 and 0.3 < y1 - y0 < 0.45:
                    posts.append([round(v, 3) for v in (x0, y0, x1, y1)])
            elif pg.area > 0.3:
                floor.append(pg)
    plants = []
    for e in doc.modelspace():
        if e.dxf.layer != "prasino" or e.dxftype() == "HATCH":
            continue
        try:
            b = ebbox.extents([e])
        except Exception:
            continue
        if b.has_data and inside([b.extmin.x - X0, b.extmax.x - X0], [b.extmin.y - Y0, b.extmax.y - Y0]):
            plants.append(box(b.extmin.x - X0, b.extmin.y - Y0, b.extmax.x - X0, b.extmax.y - Y0))
    U = unary_union([p.buffer(0.15, join_style=2) for p in plants]).buffer(-0.15, join_style=2) if plants else None
    planters = [[[round(x, 3), round(y, 3)] for x, y in g.simplify(0.03).exterior.coords] for g in getattr(U, "geoms", [U]) if U is not None and g.area > 0.3]
    D = unary_union(floor) if floor else None
    deck = [[[round(x, 3), round(y, 3)] for x, y in g.simplify(0.02).exterior.coords] for g in getattr(D, "geoms", [D]) if D is not None and g.area > 0.3]
    return {"deck": deck, "planters": planters, "posts": posts, "glass": glass}


def louvres(doc, X0, Y0, region=(-3, 12, 22, 23)):
    """Timber louvre slats of the attic canopy (thin ANSI37 strips, layer 254), as rectangles."""
    from shapely.geometry import Polygon
    out = []
    for e in doc.modelspace().query("HATCH"):
        if e.dxf.layer != "254":
            continue
        for path in e.paths:
            pts = [(v[0] - X0, v[1] - Y0) for v in path.vertices] if hasattr(path, "vertices") else \
                  [(ed.start[0] - X0, ed.start[1] - Y0) for ed in path.edges if hasattr(ed, "start")]
            if len(pts) < 3 or not all(region[0] < x < region[2] and region[1] < y < region[3] for x, y in pts):
                continue
            x0, y0, x1, y1 = Polygon(pts).buffer(0).bounds
            if min(x1 - x0, y1 - y0) < 0.12 and max(x1 - x0, y1 - y0) > 0.8:
                out.append([round(v, 3) for v in (x0, y0, x1, y1)])
    return out


def main(path):
    segs, cols = load(path)
    doc = ezdxf.readfile(path)
    out = {"source": f"{Path(path).name} – κατόψεις της άδειας (τοίχοι: layers 0.50/0.5, υποστυλώματα/τοιχεία: ΠΡΟΤΕΙΝΟΜΕΝΟΣ ΦΟ)", "storeys": {}}
    for st, (ax, ay) in ANCHORS.items():
        X0, Y0 = ax - LIFT_CORNER[0], ay - LIFT_CORNER[1]
        out["storeys"][st] = {"offset": [round(X0, 4), round(Y0, 4)], "walls": wall_rects(segs, X0, Y0)}
        if st in ("first", "second"):
            out["storeys"][st].update(deck_items(doc, X0, Y0))
        elif st == "attic":                                   # roof terraces: only their glass and the louvres of the canopy
            dk = deck_items(doc, X0, Y0)                      # (the plants and floors drawn there belong to the storeys below)
            out["storeys"][st].update(glass=dk["glass"], louvres=louvres(doc, X0, Y0))
    dst = Path(__file__).resolve().parents[1] / "app" / "data" / "plan_walls.json"
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=0), encoding="utf-8")
    print({k: len(v["walls"]) for k, v in out["storeys"].items()}, "→", dst)


if __name__ == "__main__":
    main(sys.argv[1])
