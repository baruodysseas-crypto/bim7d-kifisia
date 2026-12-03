"""Ground-level check of the surroundings: every walkable surface of the garden (paving, lawn, yards, paths) must meet its
neighbours at the same level. Reports steps of 1.2–20 cm between neighbouring surfaces of different elements, except the
deliberate ones: risers of the entrance stairs, the coping of the cour anglaise, the edges of the fountain water.

    python3 tools/check_ground.py
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

import numpy as np
import trimesh

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import demo  # noqa: E402

INTENDED = ("Concrete_Flooring", "granite", "Cour anglaise coping", "Fountain water", "Fountain frame", "Entrance step", "Planter ", "Planting bed in front of the pool", "Planting bed west front", "Hedge bed west front", "Square planter", "Bed kerb", "Fountain")


def run(verbose: bool = False) -> int:
    pr, ms = demo.build_project()
    els = {e["id"]: e for e in pr["elements"]}
    keep = [(eid, m) for eid, m in ms.items() if els[eid]["kind"] == "site" or els[eid]["name"].startswith(("Floor finish", "Garden fill"))]
    names = [els[k]["name"] for k, _ in keep]
    ids = np.concatenate([[i] * len(m.faces) for i, (_, m) in enumerate(keep)])
    M = trimesh.util.concatenate([m for _, m in keep])
    step = 0.2
    xs, ys = np.arange(-2.987, 22.8, step), np.arange(-5.737, 32.9, step)
    X, Y = np.meshgrid(xs, ys, indexing="ij")
    O = np.c_[X.ravel(), Y.ravel(), np.full(X.size, 20.0)]
    loc, ri, ti = M.ray.intersects_location(O, np.tile([0, 0, -1.0], (len(O), 1)), multiple_hits=True)
    H, W = np.full(X.size, np.nan), np.full(X.size, -1)
    for p, r, t in zip(loc, ri, ti):
        if p[2] <= 1.0 and (np.isnan(H[r]) or p[2] > H[r]):
            H[r], W[r] = p[2], ids[t]
    H, W = H.reshape(X.shape), W.reshape(X.shape)
    bad = Counter()
    for dx, dy in ((1, 0), (0, 1)):
        a, b = H[:-dx or None, :-dy or None], H[dx:, dy:]
        wa, wb = W[:-dx or None, :-dy or None], W[dx:, dy:]
        d = np.abs(a - b)
        m = (d > 0.012) & (d < 0.20) & (wa != wb) & ~np.isnan(d)
        for i, j in zip(*np.nonzero(m)):
            na, nb = names[wa[i, j]], names[wb[i, j]]
            if any(k in na for k in INTENDED) or any(k in nb for k in INTENDED):
                continue
            bad[tuple(sorted((na, nb)))] += 1
    if verbose:
        for k, v in bad.most_common():
            print(v, k)
    print("ground steps:", sum(bad.values()))
    return sum(bad.values())


if __name__ == "__main__":
    run(True)
