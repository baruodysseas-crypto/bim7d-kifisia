"""Import the exclusive-use areas (αποκλειστικές χρήσεις ΑΧ1–ΑΧ6) and the ground-level layout (planting, paving) from the DXF of the
exclusive uses (διάγραμμα αποκλειστικών χρήσεων), into app/data/exclusive_use.json, in the local frame of the model.

The DXF is in the plot's survey frame (rotated ~30°). It is placed on the model by the ETICS outline of the ground floor
(layer ΘΕΡΜΟΠΡΟΣΟΨΗ), which is the model's ground-floor footprint + 10 cm: front-left corner, front and left sides.

    python3 tools/import_exclusive_use.py path/to/exclusive_uses.dxf
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import ezdxf
import numpy as np
from ezdxf import path as zpath
from shapely.geometry import Polygon
from shapely.ops import unary_union

OUT = Path(__file__).resolve().parents[1] / "app" / "data" / "exclusive_use.json"
# areas and vertices as in the table of the drawing; owners: the ground-floor gardens go with the adjacent maisonette, the two
# strips beside the ramp with the two flats of the 2nd floor (assumption, edit here if the deed says otherwise)
TABLE = {"ΑΧ1": (92.72, "Α,Β,Γ,Δ,Δ1,Ε,Κ',Δ2", "Δ1"), "ΑΧ2": (151.07, "Ε,Ζ,Η,Ω,Α',Β',Γ',Δ',Ε',Ζ',Η',Θ',Ι',Κ'", "Δ1"),
         "ΑΧ3": (149.95, "Η,Θ,Ι,Κ,Ξ,Ο,Π,Ρ,Σ,Τ,Υ,Χ,Φ,Ψ,Ω", "Δ2"), "ΑΧ4": (24.80, "Ξ,Μ,Ν,Ο", "Δ4"), "ΑΧ5": (24.93, "Κ,Λ,Μ,Ξ", "Δ5"),
         "ΑΧ6": (78.29, "Λ',Μ',Ν',Ξ'", "Δ2")}


def main(src: str) -> None:
    doc = ezdxf.readfile(src)
    msp = doc.modelspace()
    th = [e for e in msp.query("LWPOLYLINE") if e.dxf.layer == "ΘΕΡΜΟΠΡΟΣΟΨΗ"][0]
    P = np.array([p[:2] for p in th.get_points()])
    # front-left corner, front-right corner and back-left corner of the ETICS outline
    a, b, c = P[2], P[13], P[3]
    ux = (b - a) / np.linalg.norm(b - a)
    uy = (c - a) / np.linalg.norm(c - a)
    o = a + 0.1 * ux + 0.1 * uy

    def T(v):
        v = np.asarray(v, float)[..., :2] - o
        return np.stack([v @ ux, v @ uy + 5.25], -1)

    def r(q):
        return [[round(float(x), 3), round(float(y), 3)] for x, y in q]

    # ΑΧ polygons: the closed outlines of layer Layer1 (ΑΧ1 is drawn incomplete: built from the labelled vertices)
    pl = {}
    for e in msp.query("LWPOLYLINE"):
        if e.dxf.layer == "Layer1":
            pts = [p[:2] for p in e.get_points()]
            pl.setdefault(round(Polygon(pts).area, 2), pts)
    circ = [np.array(e.dxf.center)[:2] for e in msp.query("CIRCLE") if e.dxf.layer == "Layer1"]
    lab = {e.plain_text().strip(): np.array(e.dxf.insert)[:2] for e in msp.query("MTEXT") if e.dxf.layer == "Layer1"}
    near = lambda k: min(circ, key=lambda q: np.linalg.norm(q - lab[k]))          # noqa: E731
    ax1 = [pl[83.62][1], pl[83.62][2], pl[83.62][3], near("Δ"), near("Δ1"), pl[151.08][1], pl[151.08][0], pl[83.62][0]]
    raw = {"ΑΧ1": ax1, "ΑΧ2": pl[151.08], "ΑΧ3": pl[149.96], "ΑΧ4": pl[24.8], "ΑΧ5": pl[24.93], "ΑΧ6": pl[78.12]}
    areas = []
    for k, pts in raw.items():
        q = r(T(np.array(pts)))
        if q[0] == q[-1]:
            q = q[:-1]
        area, verts, owner = TABLE[k]
        areas.append({"id": k, "area_m2": area, "drawn_area_m2": round(Polygon(q).area, 2), "vertices": verts, "owner": owner, "poly": q})

    def hatch(layer, pattern):
        out = []
        for e in msp.query("HATCH"):
            if e.dxf.layer == layer and e.dxf.pattern_name == pattern:
                g = None
                for pp in zpath.from_hatch(e):
                    v = np.array([(p.x, p.y) for p in pp.flattening(0.05)])
                    if len(v) > 2:
                        pg = Polygon(T(v)).buffer(0)
                        g = pg if g is None else g.symmetric_difference(pg)
                if g is not None:
                    out.append(g)
        return unary_union(out)

    def polys(g, amin=0.2):
        return [r(p.exterior.coords) for p in getattr(g, "geoms", [g]) if p.area >= amin]

    lawn = hatch("ΦΥΤΕΥΣΗ_0.15", "GRASS")
    paving = hatch("ΚΟΚΚΙΝΟ", "ANGLE")
    trees = [{"x": round(float(T(np.array(e.dxf.insert))[0]), 2), "y": round(float(T(np.array(e.dxf.insert))[1]), 2), "scale": round(e.dxf.xscale, 2)}
             for e in msp.query("INSERT") if "tree" in e.dxf.name]
    planting = [e.plain_text() for e in msp.query("MTEXT") if e.plain_text().startswith("φ1")]
    data = {"source": "Διάγραμμα αποκλειστικών χρήσεων (DXF): ΑΧ1–ΑΧ6, φύτευση, πλακοστρώσεις, δέντρα",
            "source_en": "Exclusive-use diagram (DXF): ΑΧ1–ΑΧ6, planting, paving, trees",
            "owners_note": "Ιδιοκτησία ανά ΑΧ: οι κήποι του ισογείου στο όμορο διαμέρισμα (Δ1 δυτικά, Δ2 ανατολικά), οι λωρίδες δίπλα στη ράμπα στα Δ4/Δ5 (παραδοχή)",
            "plot_area_m2": 1023.47, "planting_declared": planting[0] if planting else None,
            "areas": areas, "lawn": polys(lawn), "paving": polys(paving), "trees": trees}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    for a_ in areas:
        print(a_["id"], a_["area_m2"], a_["drawn_area_m2"], a_["owner"])
    print("lawn", round(lawn.area, 2), "paving", round(paving.area, 2), "trees", len(trees))


if __name__ == "__main__":
    main(sys.argv[1])
