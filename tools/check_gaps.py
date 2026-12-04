"""Visual QA of the demo model: finds the gaps an eye would see on the facades.

Checks (tolerance a few cm):
  floating  - an element whose underside touches nothing (hangs in the air)
  open_edge - an edge of a floor / balcony slab with nothing on it (no wall, glass, planter, post) - a fall edge
  rail_end  - a glass balustrade that stops short of the wall / post / glass next to it
  wall_top  - an external wall that stops short of the slab above it

usage:  python tools/check_gaps.py            (prints the list, exit code 1 if anything is found)
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import demo  # noqa: E402

SKIP = {"vegetation"}
CHECK_FLOAT = {"wall", "column", "beam", "slab", "railing", "pergola", "stair", "roof", "fence"}


def _index(project, meshes):
    els = {e["id"]: e for e in project["elements"]}
    ids, ms = [], []
    for eid, m in meshes.items():
        e = els.get(eid)
        if e is None or e["kind"] in SKIP or len(m.faces) == 0:
            continue
        ids.append(eid)
        ms.append(m)
    big = trimesh.util.concatenate(ms)
    owner = np.concatenate([np.full(len(m.faces), i) for i, m in enumerate(ms)])
    return els, ids, ms, big, owner


def _near(big, owner, p, r, exclude=None, kinds=None, ids=None, els=None):
    lo, hi = np.asarray(p) - r, np.asarray(p) + r
    hits = list(big.triangles_tree.intersection(np.concatenate([lo, hi])))
    for t in hits:
        o = owner[t]
        if exclude is not None and o == exclude:
            continue
        if kinds is not None and els[ids[o]]["kind"] not in kinds:
            continue
        return True
    return False


def run(verbose: bool = True) -> list[dict]:
    project, meshes = demo.build_project()
    els, ids, ms, big, owner = _index(project, meshes)
    out: list[dict] = []
    z_ground = demo.LEVELS["ground"] - 0.6
    # --- floating elements
    for i, (eid, m) in enumerate(zip(ids, ms)):
        e = els[eid]
        if e["kind"] in ("window", "door", "railing") and "frame" not in e["name"].lower():
            pass
        z0 = m.bounds[0][2]
        if e["kind"] not in CHECK_FLOAT or z0 < z_ground or e["name"].startswith("real "):
            continue
        V = m.vertices[m.vertices[:, 2] < z0 + 0.01]
        step = max(1, len(V) // 12)
        ok = any(_near(big, owner, (v[0], v[1], v[2] - 0.02), 0.03, exclude=i) for v in V[::step])
        if not ok and not any(_near(big, owner, (v[0], v[1], v[2] + 0.05), 0.03, exclude=i) for v in V[::step]):
            out.append({"check": "floating", "name": e["name"], "storey": e["storey"], "at": [round(float(x), 2) for x in V[0]]})
    # --- open slab edges (fall edges)
    closers = {"wall", "railing", "column", "pergola", "window", "door", "beam", "stair", "fence"}
    for i, (eid, m) in enumerate(zip(ids, ms)):
        e = els[eid]
        if e["kind"] != "slab" or e["storey"] in ("S01",) or e["name"].endswith("ground") or not (e["name"].startswith("Floor slab") or e["name"].startswith("Balcony slab")):
            continue
        zt = m.bounds[1][2]
        from shapely.geometry import Polygon as SP
        from shapely.ops import unary_union as UU
        tops = [SP(m.vertices[f][:, :2]) for f, nz in zip(m.faces, m.face_normals[:, 2]) if abs(nz) > 0.9 and m.vertices[f][:, 2].min() > zt - 0.01]
        tops = [t for t in tops if t.is_valid and t.area > 1e-6]
        if not tops:
            continue
        top = UU(tops).buffer(0.002).buffer(-0.002)
        for pg in getattr(top, "geoms", [top]):
            ring = pg.exterior
            n = max(2, int(ring.length / 0.3))
            for k in range(n):
                q = ring.interpolate(k / n, normalized=True)
                pt = (q.x, q.y, zt + 0.5)
                if not _near(big, owner, pt, 0.07, exclude=i, kinds=closers, ids=ids, els=els) and \
                        not _near(big, owner, pt, 0.35, exclude=i, kinds={"window", "door"}, ids=ids, els=els):
                    out.append({"check": "open_edge", "name": e["name"], "storey": e["storey"], "at": [round(q.x, 2), round(q.y, 2), round(zt, 2)]})
    # --- railing ends
    for i, (eid, m) in enumerate(zip(ids, ms)):
        e = els[eid]
        if e["kind"] != "railing":
            continue
        comps = m.split(only_watertight=False)
        boxes = [c.bounds for c in comps]
        for ci, c in enumerate(comps):
            b = c.bounds
            ext = b[1] - b[0]
            ax = 0 if ext[0] >= ext[1] else 1
            zm = (b[0][2] + b[1][2]) / 2
            for end in (b[0][ax], b[1][ax]):
                p = [(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2, zm]
                p[ax] = end + (-0.03 if end == b[0][ax] else 0.03)
                own = any(cj != ci and np.all(np.asarray(p) > bb[0] - 0.05) and np.all(np.asarray(p) < bb[1] + 0.05) for cj, bb in enumerate(boxes))
                if not own and not _near(big, owner, p, 0.05, exclude=i, ids=ids, els=els):
                    out.append({"check": "rail_end", "name": e["name"], "storey": e["storey"], "at": [round(float(x), 2) for x in p]})
    # --- external walls short of the slab above
    for i, (eid, m) in enumerate(zip(ids, ms)):
        e = els[eid]
        if e["kind"] != "wall" or not e["name"].startswith("External wall") or e["storey"] in (None,) or "attic" in e["name"]:
            continue
        # the masonry only (inside the outline): the external insulation outside it runs on over the slab edge
        from shapely.geometry import Point as _Pt
        from app import demo as _demo
        foot_ = _demo._poly(_demo.G[e["name"].split()[-1]]).buffer(-0.005, join_style=2)
        Vm = np.array([v for v in m.vertices if foot_.contains(_Pt(v[0], v[1]))])
        if not len(Vm):
            continue
        zt = Vm[:, 2].max()
        V = Vm[Vm[:, 2] > zt - 0.01]
        step = max(1, len(V) // 20)
        for v in V[::step]:
            if not _near(big, owner, (v[0], v[1], zt + 0.03), 0.04, exclude=i, kinds={"slab", "beam", "roof", "column"}, ids=ids, els=els):
                out.append({"check": "wall_top", "name": e["name"], "storey": e["storey"], "at": [round(float(x), 2) for x in v]})
    if verbose:
        from collections import Counter
        print("gaps:", len(out), dict(Counter(o["check"] for o in out)))
        for o in out:
            print(f"  {o['check']:10s} {o['storey']!s:4s} {o['name'][:44]:44s} {o['at']}")
    return out


if __name__ == "__main__":
    sys.exit(1 if run() else 0)
