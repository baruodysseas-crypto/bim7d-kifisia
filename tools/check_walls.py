"""Check of the masonry against the frame, per storey, on plan sections at several heights:

  * overlaps: brick walls (partitions and external walls) that run into a column / RC wall (the outer 2 cm plaster skin of the
    external walls over the frame is allowed; stairs may bear in a wall);
  * gaps: open slits up to 12 cm between a brick wall and what it meets (wall, column, door frame, lintel, beam).

    python tools/check_walls.py        -> prints the findings, exit code 1 if any overlap or gap is found
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from shapely.geometry import box as B  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

from app import demo  # noqa: E402

HEIGHTS = (0.15, 0.60, 1.20, 2.20, 2.40)
GAP = 0.06


def main() -> int:
    proj, meshes = demo.build_project()
    bad = 0
    for sd in proj["storeys"]:
        sid, key = sd["id"], sd["key"]
        foot = demo._poly(demo.G[key])
        skin = foot.boundary.buffer(0.025, cap_style=3, join_style=2).union(demo.sbox(-50, -50, 80, 80).difference(foot))
        for h in HEIGHTS:
            z = sd["elevation_m"] + h
            frame, walls, solids = [], [], []
            for e in proj["elements"]:
                if e.get("storey") != sid or e["id"] not in meshes or (e.get("layer") or "").startswith("land_"):
                    continue
                if e["kind"] not in ("wall", "column", "stair", "door", "window", "beam", "slab") and ("frame" not in e["name"].lower() or "Lift landing" in e["name"]):
                    continue
                for c in meshes[e["id"]].split(only_watertight=False):
                    b = c.bounds
                    if not (b[0][2] <= z <= b[1][2]):
                        continue
                    r = B(b[0][0], b[0][1], b[1][0], b[1][1])
                    if e["kind"] == "column" or (e["kind"] == "wall" and e.get("material") == "concrete"):   # a stair may bear in a wall
                        r = demo._plan_section(c, z) or r
                        frame.append(r)
                    elif e["kind"] == "wall" and e.get("material") == "masonry":
                        r = demo._plan_section(c, z) or r
                        walls.append(r)
                    solids.append(r)
            if not walls:
                continue
            fu = unary_union(frame).difference(skin) if frame else None
            ov = [w.intersection(fu) for w in walls] if fu is not None else []
            ov = [o for o in ov if o.area > 1e-3]
            allu = unary_union(solids)
            sl = allu.buffer(GAP, join_style=2, cap_style=3).buffer(-GAP, join_style=2, cap_style=3).difference(allu)
            wu = unary_union(walls)
            gaps = [g for g in getattr(sl, "geoms", [sl]) if g.area > 2e-4 and g.distance(wu) < 0.005
                    and min(g.bounds[2] - g.bounds[0], g.bounds[3] - g.bounds[1]) > 0.004
                    and 2 * g.area / g.length > 0.002]                # not a hairline (rounding of a few tenths of a mm)
            if ov or gaps:
                bad += len(ov) + len(gaps)
                print(f"{key} +{h:.2f} m: {len(ov)} wall(s) into the frame, {len(gaps)} gap(s)")
                for g in ov + gaps:
                    print("   ", tuple(round(v, 2) for v in g.bounds), round(g.area, 5))
    print("walls vs frame:", "OK" if not bad else f"{bad} finding(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
