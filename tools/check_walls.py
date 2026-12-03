"""Check of the masonry against the frame, per storey, on plan sections at several heights:

  * overlaps: brick walls (partitions and external walls) that run into a column / RC wall (the outer 2 cm plaster skin of the
    external walls over the frame is allowed; stairs may bear in a wall);
  * gaps: open slits up to 12 cm between a brick wall and what it meets (wall, column, door frame, lintel, beam);
  * thickness and alignment of the partitions: only 0.25 m (meets a column / RC wall, flush with its faces) and 0.10 m
    (free-standing); collinear pieces of one wall on one axis.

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
                    and min(g.bounds[2] - g.bounds[0], g.bounds[3] - g.bounds[1]) > 0.004]
            if ov or gaps:
                bad += len(ov) + len(gaps)
                print(f"{key} +{h:.2f} m: {len(ov)} wall(s) into the frame, {len(gaps)} gap(s)")
                for g in ov + gaps:
                    print("   ", tuple(round(v, 2) for v in g.bounds))
    # thickness and alignment of the partitions (joint pieces under 30 cm are not walls)
    for key in demo.STOREY_ORDER:
        rects, _ = demo.partition_rects(key)
        cols = demo._frame_sections(key)
        walls = [r for r in rects if max(r[2] - r[0], r[3] - r[1]) >= 0.30 and min(r[2] - r[0], r[3] - r[1]) >= 0.05]   # joints are not walls
        for r in walls:
            h = (r[2] - r[0]) >= (r[3] - r[1])
            t = (r[3] - r[1]) if h else (r[2] - r[0])
            if min(abs(t - demo.WALL_T_FREE), abs(t - demo.WALL_T_FRAME)) > 0.005:
                bad += 1
                print(f"{key}: partition {tuple(round(v, 2) for v in r)} is {t:.3f} m thick (0.10 / 0.25 only)")
            if abs(t - demo.WALL_T_FRAME) < 0.005:
                f0, f1 = (r[1], r[3]) if h else (r[0], r[2])
                a0, a1 = (r[0], r[2]) if h else (r[1], r[3])
                # the columns on the line of the wall (its whole length, across doors): their range across the wall overlaps it
                near = [c for c in cols if min(f1, (c.bounds[3] if h else c.bounds[2])) - max(f0, (c.bounds[1] if h else c.bounds[0])) > 0.05]
                faces = [v for c in near for v in (((c.bounds[1], c.bounds[3]) if h else (c.bounds[0], c.bounds[2])))]
                if near and not any(abs(f - v) < 0.01 for f in (f0, f1) for v in faces):
                    bad += 1
                    print(f"{key}: 0.25 partition {tuple(round(v, 2) for v in r)} not flush with the column it meets")
        # collinear pieces (axes 1–17 cm apart, gap along the axis under 1.3 m) must share one axis
        for i, a in enumerate(walls):
            for b in walls[i + 1:]:
                ha, hb = (a[2] - a[0]) >= (a[3] - a[1]), (b[2] - b[0]) >= (b[3] - b[1])
                if ha != hb:
                    continue
                axa = (a[1] + a[3]) / 2 if ha else (a[0] + a[2]) / 2
                axb = (b[1] + b[3]) / 2 if hb else (b[0] + b[2]) / 2
                ga = max((b[0] - a[2], a[0] - b[2]) if ha else (b[1] - a[3], a[1] - b[3]))
                if 0.01 < abs(axa - axb) < 0.17 and ga < 1.3:
                    bad += 1
                    print(f"{key}: partitions {tuple(round(v, 2) for v in a)} / {tuple(round(v, 2) for v in b)} not aligned")
    print("walls vs frame:", "OK" if not bad else f"{bad} finding(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
