"""Import the load-bearing frame of the user's Rhino 7 model (σκελετός .3dm) into app/data/skeleton_rhino.npz, in the local frame
of the demo (x along the street, y into the plot, z = 0 at the ground floor).

    python tools/import_skeleton.py path/skeleton.3dm

Only the 3D solids of the layers "Default" (columns, beams and RC walls drawn together) and "plakes" (slabs) are read; the 2D
drawings, dimensions and Make2D curves of the same file are ignored. Each solid is classified by its shape and given the storey
of its base. A slab far away from the building (drawn aside in the file) is dropped."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import rhino3dm as r
import trimesh

OFFSET = np.array([0.0, 65.96, 3.05])                 # Rhino file → demo frame (checked on the columns: median gap ≈ 0.2 m)
LAYERS = ("Default", "plakes")
STOREYS = [("basement", -3.05), ("ground", 0.0), ("first", 3.05), ("second", 6.10), ("attic", 9.15)]
OUT = Path(__file__).resolve().parents[1] / "app" / "data" / "skeleton_rhino.npz"


def _mesh(m: r.Mesh) -> trimesh.Trimesh | None:
    if m is None or len(m.Faces) == 0:
        return None
    V = np.array([[m.Vertices[i].X, m.Vertices[i].Y, m.Vertices[i].Z] for i in range(len(m.Vertices))], float)
    F = []
    for i in range(len(m.Faces)):
        f = m.Faces[i]
        F.append((f[0], f[1], f[2]))
        if f[2] != f[3]:
            F.append((f[0], f[2], f[3]))
    return trimesh.Trimesh(V, np.array(F), process=True)


def mesh_of(g) -> trimesh.Trimesh | None:
    if g.ObjectType.name == "Extrusion":
        t = _mesh(g.GetMesh(r.MeshType.Any))
        if t is not None:
            return t
        g = g.ToBrep(False)
        if g is None:
            return None
    parts = [_mesh(f.GetMesh(r.MeshType.Any)) for f in g.Faces]
    parts = [p for p in parts if p is not None]
    if not parts:
        return None
    t = trimesh.util.concatenate(parts)
    t.merge_vertices(digits_vertex=4)
    return t


def classify(layer: str, b: np.ndarray) -> str:
    dx, dy, dz = b[1] - b[0]
    if layer == "plakes":
        return "slab"
    if dz > 1.0 and min(dx, dy) < 0.7 and max(dx, dy) < 1.3:
        return "column"
    if dz > 1.0:
        return "wall"
    return "beam"


def storey_of(z0: float) -> str:
    best = STOREYS[0][0]
    for sid, z in STOREYS:
        if z0 >= z - 0.45:
            best = sid
    return best


def main(src: str) -> None:
    f = r.File3dm.Read(src)
    lay = {l.Index: l.FullPath for l in f.Layers}
    V, F, index = [], [], []
    nv = nf = 0
    names = {"column": "Column", "beam": "Beam", "wall": "RC wall", "slab": "Slab"}
    count: dict[str, int] = {}
    for o in f.Objects:
        L = lay.get(o.Attributes.LayerIndex)
        g = o.Geometry
        if L not in LAYERS or g.ObjectType.name not in ("Brep", "Extrusion"):
            continue
        bb = g.GetBoundingBox()
        b = np.array([[bb.Min.X, bb.Min.Y, bb.Min.Z], [bb.Max.X, bb.Max.Y, bb.Max.Z]]) + OFFSET
        if b[0][0] > 25 or b[1][1] < -5:                     # drawn aside, away from the building
            continue
        t = mesh_of(g)
        if t is None:                                        # no render mesh in the file: its bounding box (all are prisms)
            t = trimesh.creation.box(bounds=b - OFFSET)
        t.apply_translation(OFFSET)
        kind = classify(L, b)
        st = storey_of(b[0][2])
        count[kind] = count.get(kind, 0) + 1
        vol = float(abs(t.volume)) if t.is_watertight else float(np.prod(b[1] - b[0]))
        index.append({"name": f"{names[kind]} {st} R{count[kind]}", "kind": kind, "storey": st, "v0": nv, "nv": len(t.vertices),
                      "f0": nf, "nf": len(t.faces), "volume_m3": round(vol, 4), "bounds": np.round(b, 3).tolist()})
        V.append(t.vertices); F.append(t.faces + nv)
        nv += len(t.vertices); nf += len(t.faces)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT, V=np.vstack(V).astype(np.float32), F=np.vstack(F).astype(np.int32), index=json.dumps(index, ensure_ascii=False))
    print(OUT, len(index), count, "vertices", nv)


if __name__ == "__main__":
    main(sys.argv[1])
