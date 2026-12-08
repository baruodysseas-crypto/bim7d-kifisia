"""Demo project: residential building with basement, Potamou 4, Nea Kifisia (building permit 833237, 18/10/2023).

The 3D massing is *synthetic* but built on the real permit data: the footprints are taken from the survey/coverage diagram
(coordinate tables of the basement and ground floor, ΕΓΣΑ87, rotated into a local frame), the floor outlines from the area
calculation sheet (Δ.01), the levels from sections A-A'/B-B', the excavation outline from diagram A.14 and the 49 windows from
the energy study. The openings (windows, balcony doors, doors), the interior partitions and the door positions are read from the floor
plans of the permit drawings (data/openings.json, see tools/extract_openings.py). Column positions and member sections are generated,
so replace the demo by uploading the real 3D export (GLB/OBJ/IFC) of the project when you have it.

Local frame: x along the street front (left to right), y towards the back of the plot, origin at the front-left corner of the
basement. z = 0.00 is the ground floor level (+1.00 on the drawings; natural ground = ground floor level)."""
from __future__ import annotations

import json
import re
import math
from pathlib import Path
from typing import Any

import numpy as np
import trimesh
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box as sbox
from shapely.ops import linemerge, unary_union

from . import fm, ingest, structural

DATA = Path(__file__).parent / "data"
DEMO_REV = 149

# levels relative to the ground floor top (drawings: -2.00 / +1.00 / +4.05 / +7.10 / +10.30 / ridge +13.50)
LEVELS = {"basement": -3.00, "ground": 0.0, "first": 3.05, "second": 6.10, "attic": 9.30, "roof": 12.50}
KNEE = 1.45                       # attic knee wall height (volume calculation of the permit: 1.45 + gable)
OPENINGS = json.loads((DATA / "openings.json").read_text(encoding="utf-8"))
LINTEL_B = 0.20                   # lintel (πρέκι) width = inner masonry leaf; the outer 0.10 m of the wall is the insulation
LINTEL_H = 0.20                   # lintel depth over exterior openings
LINTEL_H_INT = 0.15               # lintel depth over interior doors
LINTEL_BEARING = 0.20             # bearing length on each side of the opening
DOOR_H = 2.10                     # interior / security door height
SLAB_T = 0.20
RAFT_T = 0.25
BLINDING_T = 0.10
PLOT_AREA = 1023.47
W = 18.30                         # width of the building (front line of the basement)


def _mirror(r):
    x0, y0, x1, y1 = r
    return (round(W - x1, 4), y0, round(W - x0, 4), y1)


def _sym(rects):
    return list(rects) + [_mirror(r) for r in rects]


# enclosed floor outlines (rectangles x0,y0,x1,y1). Two mirrored wings (5.75 m + 1.50 m strip) joined by the central core.
G = {
    "basement": _sym([(0, 0, 1.5, 15.55), (1.5, 0, 7.25, 20.35)]) + [(7.25, 0, 11.05, 16.65)],            # 343.9 m2 (330.27 + 13.68)
    "ground": _sym([(0, 5.25, 1.5, 15.55), (1.5, 5.25, 7.25, 20.35)]) + [(7.25, 6.85, 11.05, 16.65)],     # 241.79 m2
    # first floor (one flat): the stairwell front wall stands at y 8.15 (glass strips each side of the timber panel, A.03), with the
    # roof terrace (ΔΩΜΑ) in front of it; behind the core the hall reaches the back wall at 14.45 with the glass door to the terrace.
    # Area sheet 167.31 m2, plan 166.74 m2
    "first": _sym([(0, 6.90, 1.5, 13.10), (1.5, 6.90, 7.25, 17.70)]) + [(7.25, 8.15, 11.05, 14.45)],      # 166.74 m2 (A.03: stairwell front at 8.15)
    # second floor: the common hall (ΚΛΙΜΑΚΟΣΤΑΣΙΟ) with the two entrances runs from its front wall at y 8.15 to the back of the core
    # at 13.10; in front of it the roof terrace (ΔΩΜΑ) (Αρχιτεκτονικα.dxf). Area sheet 186.11 m2, plan 185.54 m2
    "second": _sym([(0, 5.25, 1.5, 13.10), (1.5, 5.25, 7.25, 17.70)]) + [(7.25, 8.15, 11.05, 13.10)],     # 185.54 m2
    "attic": [(0, 5.25, 7.25, 13.10), (11.05, 5.25, 18.30, 13.10)],                                      # 2 x 56.9 m2 (81.23 m2 with height >= 1.80 m)
}
# semi-open spaces (ημιυπαίθριοι) and balconies (εξώστες) of the area calculation
SEMI_OPEN = {"ground": [(7.35, 5.25, 10.95, 6.85)], "first": _sym([(0.5, 5.25, 7.25, 6.90)]), "second": [(7.35, 13.10, 10.95, 14.45)]}           # 2nd: ΗΜΙΥΠΑΙΘΡΙΟΣ behind the core
BALCONY_TARGET = {"first": 58.92, "second": 96.06}


def _balconies() -> dict[str, list[tuple]]:
    side = _sym([(-1.1, 5.25, 0.0, 13.10)])
    first_other = side + _sym([(-1.1, 13.10, 1.5, 15.80)])
    d1 = (BALCONY_TARGET["first"] - sum((r[2] - r[0]) * (r[3] - r[1]) for r in first_other)) / (W + 2.2)
    second_other = side + _sym([(0.0, 17.70, 7.25, 20.35)])
    d2 = (BALCONY_TARGET["second"] - sum((r[2] - r[0]) * (r[3] - r[1]) for r in second_other)) / (W + 2.2)
    return {"first": first_other + [(-1.1, round(5.25 - d1, 3), W + 1.1, 5.25)],
            "second": second_other + [(-1.1, round(5.25 - d2, 3), W + 1.1, 5.25)]}


BALCONY = _balconies()
STOREY_ORDER = ["basement", "ground", "first", "second", "attic"]
MEMBER_SHEET = {"basement": "basement_roof", "ground": "ground_roof", "first": "first_floor", "second": "second_floor", "attic": "attic"}

# excavation outline of diagram A.14 (432.58 m2, perimeter 92.69 m), local frame (about 1 m working space around the basement)
EXC_OUTLINE = [(-1.0, -1.0), (19.3, -1.0), (19.3, 16.57), (17.8, 16.57), (17.8, 21.36), (10.05, 21.36), (10.05, 17.65), (8.25, 17.65),
               (8.25, 21.36), (0.5, 21.36), (0.5, 16.55), (-1.0, 16.55)]
EXC_AREA = 432.58
EXC_PERIMETER = 92.69
# plot (A,B,Γ,Δ) in the local frame; the street (Ποταμού) is the A-Δ side at y = -6.99
PLOT = [(-3.16, -6.99), (-3.14, 34.11), (23.25, 30.08), (22.78, -6.99)]

APARTMENTS = [
    {"id": "D1", "storey": "ground", "area_m2": 109.78, "permille": 154, "name_el": "Διαμέρισμα Δ1", "name_en": "Apartment D1"},
    {"id": "D2", "storey": "ground", "area_m2": 109.78, "permille": 154, "name_el": "Διαμέρισμα Δ2", "name_en": "Apartment D2"},
    {"id": "D3", "storey": "first", "area_m2": 149.45, "permille": 197, "name_el": "Διαμέρισμα Δ3", "name_en": "Apartment D3"},
    {"id": "D4", "storey": "second", "area_m2": 124.75, "permille": 198, "name_el": "Διαμέρισμα Δ4 (με σοφίτα)", "name_en": "Apartment D4 (with attic)"},
    {"id": "D5", "storey": "second", "area_m2": 124.75, "permille": 198, "name_el": "Διαμέρισμα Δ5 (με σοφίτα)", "name_en": "Apartment D5 (with attic)"},
]
# areas by use (fire-protection study, May 2023) - used by the fire module
AREAS = {"parking_m2": 184.08, "storage_m2": 96.11, "basement_flat_m2": 64.07, "ground_m2": 241.79, "first_m2": 167.31,
         "second_m2": 185.93, "attic_m2": 133.20, "gfa_total_m2": 1072.49, "height_m": 12.50, "population": 43}
# data of the coverage/area calculation sheet Δ.01 (permit drawings)
# budget (προϋπολογισμός) stated on building permit 833237, net, EUR; None until entered
PERMIT_BUDGET_EUR: float | None = None

PERMIT = {
    "limits": {"coverage_pct": 40.0, "far": 0.50, "far_bonus_pct": 5.0, "volume_factor": 5.0, "height_m": 10.50, "roof_extra_m": 2.00,
               "side_setback_m": 3.025, "green_share_of_uncovered": 2 / 3, "semi_open_pct": 20.0, "balconies_pct": 40.0},
    "declared": {"coverage_m2": 247.55, "far_area_m2": 537.26, "volume_m3": 2207.33, "height_m": 12.30, "side_setback_m": 3.15,
                 "planting_m2": 530.61, "parking_spaces": 6, "semi_open_m2": 32.90, "balconies_m2": 154.98, "basement_excluded_m2": 330.27,
                 "floors_far_m2": {"ground": 219.56, "first": 149.45, "second": 168.25}, "stairwell_m2": {"ground": 22.23, "first": 17.86, "second": 17.86},
                 "attic_m2": 81.23, "volumes_m3": {"ground": 755.028, "first": 578.25, "second": 606.57, "attic": 267.48},
                 # areas of every level as listed on sheet Δ.01 (basement = 330.27 + 13.68 stairwell; attic = area outside the building factor)
                 "areas_m2": {"basement": 343.95, "ground": 241.79, "first": 167.31, "second": 186.11, "attic": 81.23},
                 "basement_stairwell_m2": 13.68, "floors_nok": 3, "mandatory_split_coverage_m2": 350.0,
                 "trees": {"front_required": 7, "front_provided": 14, "total_required": 5, "total_provided": 9}},
}


def _poly(rects):
    return unary_union([sbox(*r) for r in rects])


def _elevator_stop(x0, y0, x1, y1, z, z_top) -> dict[str, tuple[str, list, dict]]:
    """One stop of the lift in the clear shaft (x0, y0)–(x1, y1), the door on the y0 side, floor finish at z, slab soffit at z_top.
    Returns the parts by material: name -> (colour, meshes, extra properties)."""
    B = _box_mesh
    xm = (x0 + x1) / 2
    cx0, cy0, cx1, cy1 = x0 + 0.10, y0 + 0.12, x1 - 0.10, y1 - 0.10        # car outline (guide rails and clearances round it)
    h, t = 2.25, 0.03
    steel = [B(cx0, cy0, z, cx0 + t, cy1, z + h), B(cx1 - t, cy0, z, cx1, cy1, z + h), B(cx0, cy1 - t, z, cx1, cy1, z + h),    # sides, back
             B(cx0, cy0, z, xm - 0.45, cy0 + t, z + h), B(xm + 0.45, cy0, z, cx1, cy0 + t, z + h), B(xm - 0.45, cy0, z + 2.05, xm + 0.45, cy0 + t, z + h),
             B(cx0, cy0, z + h, cx1, cy1, z + h + 0.08)]                                                               # roof of the car
    doors_car = [B(xm - 0.45, cy0 - 0.025, z, xm - 0.002, cy0, z + 2.05), B(xm + 0.002, cy0 - 0.025, z, xm + 0.45, cy0, z + 2.05)]
    floor = [B(cx0, cy0, z - 0.12, cx1, cy1, z)]
    mirror = [B(cx0 + 0.15, cy1 - t - 0.006, z + 0.95, cx1 - 0.15, cy1 - t, z + 2.05)]
    rail = [trimesh.creation.cylinder(radius=0.02, segment=[(cx0 + 0.12, cy1 - 0.08, z + 0.90), (cx1 - 0.12, cy1 - 0.08, z + 0.90)], sections=10)]
    for xb in (cx0 + 0.18, cx1 - 0.18):
        rail.append(trimesh.creation.cylinder(radius=0.012, segment=[(xb, cy1 - 0.08, z + 0.90), (xb, cy1 - t, z + 0.90)], sections=8))
    light = [B(cx0 + 0.20, cy0 + 0.25, z + h - 0.015, cx1 - 0.20, cy1 - 0.25, z + h)]
    cop = [B(cx1 - t - 0.012, cy0 + 0.12, z + 0.85, cx1 - t, cy0 + 0.36, z + 1.55)]
    buttons = []
    for k in range(5):                                                         # -1, 0, 1, 2 and alarm
        zb = z + 0.95 + k * 0.11
        b_ = trimesh.creation.cylinder(radius=0.016, height=0.008, sections=12)
        b_.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (0, 1, 0)))
        b_.apply_translation((cx1 - t - 0.016, cy0 + 0.24, zb))
        buttons.append(b_)
    # landing: the front wall of the shaft with the door opening (1.00 x 2.15), flush with the corridor walls on both sides of the
    # shaft (24 cm), the stainless frame and the two landing doors
    yf = y0 - 0.24
    wall = [B(x0, yf, z, xm - 0.50, y0, z_top), B(xm + 0.50, yf, z, x1, y0, z_top), B(xm - 0.50, yf, z + 2.15, xm + 0.50, y0, z_top)]
    frame = [B(xm - 0.55, yf - 0.02, z, xm - 0.45, yf, z + 2.20), B(xm + 0.45, yf - 0.02, z, xm + 0.55, yf, z + 2.20),
             B(xm - 0.55, yf - 0.02, z + 2.10, xm + 0.55, yf, z + 2.20), B(xm - 0.50, yf, z - 0.01, xm + 0.50, y0 + 0.06, z + 0.004)]
    doors_l = [B(xm - 0.45, y0 - 0.06, z + 0.004, xm - 0.002, y0 - 0.03, z + 2.10), B(xm + 0.002, y0 - 0.06, z + 0.004, xm + 0.45, y0 - 0.03, z + 2.10)]
    call = [B(xm + 0.58, yf - 0.015, z + 1.00, xm + 0.66, yf, z + 1.22)]
    call_btn = []
    for zb in (z + 1.06, z + 1.16):
        b_ = trimesh.creation.cylinder(radius=0.018, height=0.008, sections=12)
        b_.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2, (1, 0, 0)))
        b_.apply_translation((xm + 0.62, yf - 0.018, zb))
        call_btn.append(b_)
    display = [B(xm - 0.15, yf - 0.025, z + 2.24, xm + 0.15, yf, z + 2.34)]
    vis = {"landscape": "visual", "measure": "count"}
    return {
        "Elevator car panels": ("#b9bec3", steel + doors_car + cop, {}),
        "Elevator car floor": ("#3b3d40", floor, vis),
        "Elevator car mirror": ("#dfe7ec", mirror, vis),
        "Elevator car handrail": ("#d7dbde", rail, vis),
        "Elevator car ceiling light": ("#fff8e6", light, dict(vis, light="lift")),
        "Elevator car buttons": ("#f0c24b", buttons, vis),
        "Lift shaft front wall": ("#efebe4", wall, {}),
        "Lift landing frame": ("#c9ced2", frame, vis),
        "Lift landing door": ("#b7bfc6", doors_l, {}),
        "Lift call button": ("#2b2e31", call + display, vis),
        "Lift call button light": ("#7fd36b", call_btn, vis),
    }


def _box_mesh(x0, y0, z0, x1, y1, z1) -> trimesh.Trimesh:
    m = trimesh.creation.box(extents=(abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)))
    m.apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return m


def _rects_of(poly) -> list[tuple[float, float, float, float]]:
    """Decompose a rectilinear polygon into few axis-aligned rectangles (no triangulation library needed)."""
    out: list[tuple[float, float, float, float]] = []
    for g in (poly.geoms if isinstance(poly, MultiPolygon) else [poly]):
        if g.is_empty:
            continue
        xs = sorted({round(c[0], 4) for r in [g.exterior, *g.interiors] for c in r.coords})
        ys = sorted({round(c[1], 4) for r in [g.exterior, *g.interiors] for c in r.coords})
        strips = []
        for j in range(len(ys) - 1):
            run = None
            for i in range(len(xs) - 1):
                inside = g.contains(Point((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2))
                if inside and run is None:
                    run = [xs[i], xs[i + 1]]
                elif inside:
                    run[1] = xs[i + 1]
                elif run is not None:
                    strips.append((run[0], ys[j], run[1], ys[j + 1])); run = None
            if run is not None:
                strips.append((run[0], ys[j], run[1], ys[j + 1]))
        strips.sort(key=lambda r: (r[0], r[2], r[1]))
        merged: list[tuple[float, float, float, float]] = []
        for r in strips:
            if merged and merged[-1][0] == r[0] and merged[-1][2] == r[2] and abs(merged[-1][3] - r[1]) < 1e-6:
                merged[-1] = (r[0], merged[-1][1], r[2], r[3])
            else:
                merged.append(r)
        out += merged
    return out


def _slab_mesh(poly, z0, z1) -> trimesh.Trimesh:
    """One mesh (union of boxes) for a rectilinear slab polygon."""
    return trimesh.util.concatenate([_box_mesh(r[0], r[1], z0, r[2], r[3], z1) for r in _rects_of(poly)])


def _prism(section: list[tuple[float, float]], y0: float, y1: float) -> trimesh.Trimesh:
    """Prism with a convex section given in (x, z), extruded along y from y0 to y1."""
    n = len(section)
    v = [(x, y0, z) for x, z in section] + [(x, y1, z) for x, z in section]
    f = []
    for i in range(1, n - 1):
        f += [(0, i + 1, i), (n, n + i, n + i + 1)]
    for i in range(n):
        j = (i + 1) % n
        f += [(i, j, n + j), (i, n + j, n + i)]
    m = trimesh.Trimesh(vertices=np.array(v, float), faces=np.array(f), process=True)
    m.fix_normals()
    return m


def _stair_prism(section: list[tuple[float, float]], x0: float, x1: float) -> trimesh.Trimesh:
    """Prism with a convex section in (y, z), extruded along x from x0 to x1."""
    m = _prism([(y, z) for y, z in section], x0, x1)          # axes: (y,z) -> (x,z), along y -> x ; remap below
    v = m.vertices.copy()
    v = v[:, [1, 0, 2]]                                       # (x'=along, y'=section x, z) -> (x=along, y=section, z)
    out = trimesh.Trimesh(vertices=v, faces=m.faces, process=True)
    out.fix_normals()
    return out


def _fps(points: np.ndarray, n: int) -> np.ndarray:
    """Farthest-point sampling (deterministic)."""
    if n >= len(points):
        return points
    sel = [int(np.argmin(points[:, 0] + points[:, 1] * 0.001))]
    d = np.linalg.norm(points - points[sel[0]], axis=1)
    for _ in range(n - 1):
        i = int(np.argmax(d))
        sel.append(i)
        d = np.minimum(d, np.linalg.norm(points - points[i], axis=1))
    return points[sel]


def _poly_segments(poly) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    segs = []
    geoms = poly.geoms if isinstance(poly, MultiPolygon) else [poly]
    for g in geoms:
        rings = [g.exterior] + list(g.interiors)
        for r in rings:
            c = list(r.coords)
            for a, b in zip(c[:-1], c[1:]):
                if math.dist(a, b) > 0.05:
                    segs.append((a, b))
    return segs


def _wall_segments(poly) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Footprint segments with consecutive collinear edges merged (one wall run per straight facade)."""
    segs = []
    for g in (poly.geoms if isinstance(poly, MultiPolygon) else [poly]):
        for r in [g.exterior] + list(g.interiors):
            c = [tuple(q) for q in list(r.coords)[:-1]]
            n = len(c)
            keep = [i for i in range(n) if abs((c[i][0] - c[i - 1][0]) * (c[(i + 1) % n][1] - c[i][1]) - (c[i][1] - c[i - 1][1]) * (c[(i + 1) % n][0] - c[i][0])) > 1e-6]
            pts = [c[i] for i in keep]
            for a, b in zip(pts, pts[1:] + pts[:1]):
                if math.dist(a, b) > 0.05:
                    segs.append((a, b))
    return segs


def _convex_plate(pts: list[tuple[float, float]], z0: float, z1: float) -> trimesh.Trimesh:
    """Thin plate with a convex polygon outline (site ground)."""
    n = len(pts)
    v = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
    f = []
    for i in range(1, n - 1):
        f += [(0, i + 1, i), (n, n + i, n + i + 1)]
    for i in range(n):
        j = (i + 1) % n
        f += [(i, j, n + j), (i, n + j, n + i)]
    m = trimesh.Trimesh(vertices=np.array(v, float), faces=np.array(f), process=True)
    m.fix_normals()
    return m


def _oriented_box(p, q, z0, h, t) -> trimesh.Trimesh:
    ln = math.dist(p, q)
    m = trimesh.creation.box(extents=(ln, t, h))
    ang = math.atan2(q[1] - p[1], q[0] - p[0])
    m.apply_transform(trimesh.transformations.rotation_matrix(ang, [0, 0, 1]))
    m.apply_translation(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, z0 + h / 2))
    return m



T_ROOF = 0.20
OUT_Z = -0.71                      # street level (top of the pavement): the ground of the neighbouring plots outside the boundary walls
PLOT_OUT = Polygon([(-3.20, -6.25), (-3.20, 33.20), (22.97, 28.83), (22.97, -6.25)])   # outer faces of the boundary walls
GARDEN_Z = 0.02                    # one level for every garden surface (paving and lawn flush), the finish of the yards on the slab
YARD_W_FENCE = (7.23, 7.27)        # slat fence between the entrance path and the west yard (x)
ROOF_BACK_Z = 2.35                # back eaves of the hipped attic roofs above the attic floor (doors 2.05 to the roof terraces)
EAVES, VERGE = 0.40, 0.20          # roof overhangs drawn in the 3D model (eaves / verge)


def _roof_geometry() -> tuple[float, float, float]:
    """(eaves level, ridge level, vertical panel thickness) of the attic roof."""
    z_e, z_r = LEVELS["attic"] + KNEE, LEVELS["roof"]
    half = (G["attic"][0][2] - G["attic"][0][0]) / 2
    slope = math.hypot(half, z_r - z_e)
    return z_e, z_r, T_ROOF / (half / slope)


def _roof_under(x: float, y: float) -> float:
    """Level of the underside of the pitched roof above the point (x, y) (eaves level outside the attic boxes)."""
    for (x0, y0, x1, y1) in G["attic"]:
        if x0 - 1e-6 <= x <= x1 + 1e-6 and y0 - 1e-6 <= y <= y1 + 1e-6:
            return LEVELS["attic"] + ROOF_BACK_Z - 0.35          # flat ceiling of the attic box
    return LEVELS["attic"] + ROOF_BACK_Z - 0.35


def build_parts(members: dict, windows: list[dict]) -> tuple[list[dict], dict]:
    """Parts list of the demo building. Names/layers carry the element kind for the classifier."""
    parts: list[dict] = []
    L = LEVELS
    foot = {st: _poly(G[st]) for st in STOREY_ORDER}
    semi = {st: _poly(r) for st, r in SEMI_OPEN.items()}
    balc = {st: _poly(r) for st, r in BALCONY.items()}
    meta: dict[str, Any] = {"terraces": {}, "wall_lengths": {}, "footprints": {st: round(foot[st].area, 2) for st in STOREY_ORDER},
                            "semi_open": {st: round(sum((r[2] - r[0]) * (r[3] - r[1]) for r in rs), 2) for st, rs in SEMI_OPEN.items()},
                            "balconies": {st: round(sum((r[2] - r[0]) * (r[3] - r[1]) for r in rs), 2) for st, rs in BALCONY.items()}}

    slabs: dict[str, Any] = {}

    def add(name, layer, mesh, **props):
        parts.append({"name": name, "layer": layer, "mesh": mesh, "props": props})

    # --- site: real plot outline, street fence along the A-D side, excavation outline (visible with the section slider)
    add("Site ground", "site", site_plate() if not (DATA / "real3d.npz").exists() else _real_site_plate(), qty_override={"plan_area_m2": PLOT_AREA})
    add("Excavation outline", "excavation", _slab_mesh(Polygon(EXC_OUTLINE), L["basement"] - RAFT_T - BLINDING_T, L["basement"] - RAFT_T - BLINDING_T + 0.03),
        qty_override={"plan_area_m2": EXC_AREA, "perimeter_m": EXC_PERIMETER})

    # --- raft foundation (one element) + foundation beams
    raft = foot["basement"]
    add("Raft foundation", "foundation", _slab_mesh(raft, L["basement"] - RAFT_T, L["basement"]), raft=True,
        qty_override={"perimeter_m": round(raft.length, 3)})
    FR = _frame()
    if FR:
        seen_fb: set[tuple] = set()
        for bm in FR["levels"]["foundation"]["beams"]:
            key = (tuple(round(v, 2) for v in bm["a"]), tuple(round(v, 2) for v in bm["b"]), bm["b_cm"], bm["h_cm"])
            if key in seen_fb:
                continue
            seen_fb.add(key)
            add(f"Foundation beam {bm['id']}", "foundation", _beam_mesh(bm["a"], bm["b"], L["basement"] - bm["h_cm"] / 100, bm["b_cm"] / 100, bm["h_cm"] / 100 - RAFT_T,
                                                                        top=L["basement"] - RAFT_T), source="Σ.01", rebar=",".join(x for x in (bm.get("bars"), bm.get("side")) if x), stirrups=bm.get("stirrups"))
    else:
        cols_b = _column_positions("basement", members)
        for i, bm in enumerate(members["foundation"]["beams"]):
            a, b = _beam_pair(i, cols_b)
            if a is None:
                continue
            add(f"Foundation beam {bm['id']}", "foundation", _beam_mesh(a, b, L["basement"] - bm["h_cm"] / 100, bm["b_cm"] / 100, bm["h_cm"] / 100 - RAFT_T, top=L["basement"] - RAFT_T))

    for si, st in enumerate(STOREY_ORDER):
        z_floor = L[st]
        z_next = L[STOREY_ORDER[si + 1]] if si + 1 < len(STOREY_ORDER) else L["roof"]
        st_poly = foot[st]
        prev = foot[STOREY_ORDER[si - 1]] if si > 0 else None
        # floor slab of the storey: covers the storey below, the storey itself, its semi-open spaces and its balconies (cantilevers)
        if prev is not None:
            prev_st = STOREY_ORDER[si - 1]
            parts_poly = [prev, st_poly] + [semi[k] for k in (prev_st, st) if k in semi]
            dk = _deck(st)
            if dk and si > 0:
                below = _deck(STOREY_ORDER[si - 1])
                if below:
                    dk["planters"] = [g for g in dk["planters"] if not any(g.intersection(b).area > 0.5 * g.area for b in below["planters"])]
            if dk:                                                     # the cantilevers as hatched on the DXF (decks, planters, corner posts)
                parts_poly += dk["deck"] + dk["planters"] + [sbox(*r) for r in dk["posts"]]
            elif st in balc:
                parts_poly.append(balc[st])
            slab = unary_union(parts_poly)
            if dk:
                slab = slab.buffer(0.06, join_style=2).buffer(-0.06, join_style=2)
                if slab.geom_type == "MultiPolygon":
                    slab = max(slab.geoms, key=lambda g: g.area)
                slab = _straighten(slab)                               # one straight edge per side: no 5 cm jogs of the hatch
            holes = [sbox(*r) for r in STAIR_HOLE + [LIFT_SHAFT]] + ([sbox(*r) for r in _private_stair_holes()] if st == "ground" else []) + ([sbox(*r) for r in _attic_stair_holes()] if st == "attic" else [])
            if st == "attic":                                          # no attic floor over the stairwell: it rises to its own roof
                holes.append(sbox(*CORE_ATTIC))
                holes.append(sbox(7.35, 13.10, 10.95, 14.45))            # open to the sky over the 2nd-floor loggias behind the core (Rhino)
            slab_cut = slab.difference(unary_union(holes))
            slabs[st] = slab_cut
            add(f"Floor slab {st}", f"slab_{st}", _slab_mesh(slab_cut, z_floor - SLAB_T, z_floor), qty_override={"perimeter_m": round(slab.length, 3)})
            # floor finishes with the materials of the Rhino model: light stone tiles inside, dark grey tiles on balconies and terraces
            inside = st_poly.difference(unary_union(holes))
            outside = slab_cut.difference(st_poly)
            if dk:
                outside = outside.difference(unary_union(dk["planters"] + [sbox(*r) for r in dk["posts"]]))
            out_tex = ("tile_light", 1.2) if st == "ground" else ("tile_dark", 0.6)      # light stone on the yards, dark grey tiles on the balconies (renders)
            if st == "ground":
                outside = outside.difference(sbox(7.25, -1.0, 11.05, 6.85))    # the entrance path has its own stone slabs (user's image)
            finishes = [("Floor finish interior", inside, "tile_light", 1.2), ("Floor finish balcony", outside, *out_tex)]
            for nm_f, gpoly, tex, tm in finishes:
                gpoly = gpoly.buffer(-0.01, join_style=2)
                if gpoly.is_empty or gpoly.area < 0.3:
                    continue
                try:
                    fm = _slab_mesh(gpoly, z_floor, z_floor + 0.015)
                except Exception:
                    continue
                add(f"{nm_f} {st}", "furniture_finish", fm, tex=tex, tex_m=tm, visual=True)
        # columns
        h_col = z_next - z_floor - SLAB_T
        if FR:
            # real skeleton of the formwork drawings: column/wall outlines and beams in their places, with their reinforcement
            lvl = FR["levels"][st]
            for c in lvl["columns"]:
                P = _clean_poly(c["poly"])
                cx, cy = P.centroid.x, P.centroid.y
                h_c = max(_roof_under(cx, cy) - z_floor, 0.6) if st == "attic" else h_col
                qm = _slab_mesh(P, z_floor, z_floor + h_c)                       # measured member: clear height (floor to soffit)
                # drawn member: continuous through the slab below (the column passes the joint) and, in the attic, up into the pitched roof,
                # so the load path column → slab/beam → column → foundation is visible and no member floats
                z_bot = z_floor - SLAB_T if st != "basement" else z_floor
                z_top = z_floor + h_c
                if st == "attic":
                    _, _, tv = _roof_geometry()
                    inside = any(x0 - 1e-6 <= cx <= x1 + 1e-6 and y0 - 1e-6 <= cy <= y1 + 1e-6 for (x0, y0, x1, y1) in G["attic"])
                    z_top = max(_roof_under(x, y) for x, y in P.exterior.coords) + (tv * 0.5 if inside else 0.0)
                    if CORE_ATTIC[0] - 0.3 <= cx <= CORE_ATTIC[2] + 0.3 and not inside:
                        z_top = L["attic"] + CORE_ROOF_DZ                   # walls of the stairwell / lift: up to the stairwell roof
                        h_c = z_top - SLAB_T - z_floor
                Pd = P
                if st_poly.contains(Point(cx, cy)):                              # drawn 1 cm behind the wall face: one plaster surface
                    q_ = P.intersection(st_poly.buffer(-0.01, join_style=2))
                    if not q_.is_empty and q_.geom_type == "Polygon" and q_.area > 0.3 * P.area:
                        Pd = q_
                add(f"Column {c['id']} {st}", f"column_{st}", _slab_mesh(Pd, z_bot, z_top), section_area_m2=round(P.area, 4),
                    section=c.get("section"), rebar=c.get("long"), stirrups=f"Φ{c.get('stirrup_d')}/{c.get('stirrup_s_cm')}", source=lvl["sheet"],
                    perimeter_m=round(P.length, 3), qty_override={"volume_m3": round(float(qm.volume), 4), "surface_m2": round(float(qm.area), 3), "height_m": round(h_c, 4)})
                if st == "basement" and not raft.buffer(0.05).contains(Point(cx, cy)):
                    # columns of the cours anglaises (light wells, A.01): they rise to the garden and stand on the raft extension below the well
                    parts[-1]["mesh"] = _slab_mesh(P, z_floor, CA_TOP)
            for bm in lvl["beams"]:
                a, b = bm["a"], bm["b"]
                z_top = min(_roof_under(*a), _roof_under(*b)) if st == "attic" else z_floor + h_col
                if st == "attic" and all(CORE_ATTIC[0] - 0.3 <= q[0] <= CORE_ATTIC[2] + 0.3 for q in (a, b)):
                    z_top = L["attic"] + CORE_ROOF_DZ                        # beams of the stairwell roof
                add(f"Beam {bm['id']} {st}", f"beam_{st}", _beam_mesh(a, b, z_top, bm["b_cm"] / 100, bm["h_cm"] / 100 - SLAB_T, top=z_top, drop=True),
                    rebar=",".join(x for x in (bm.get("bars"), bm.get("side")) if x), stirrups=bm.get("stirrups"), source=lvl["sheet"])
            cols = []
            mem = {"columns": [], "beams": []}
        else:
            cols = _column_positions(st, members)
            mem = members[MEMBER_SHEET[st]]
        for (x, y), c in zip(cols, mem["columns"]):
            w, d, t = c["w_cm"] / 100, c["d_cm"] / 100, c["t_cm"]
            h_c = max(_roof_under(x, y) - z_floor, 0.6) if st == "attic" else h_col          # attic columns stop under the pitched roof
            add(f"Column {c['id']} {st}", f"column_{st}", _box_mesh(x - w / 2, y - d / 2, z_floor, x + w / 2, y + d / 2, z_floor + h_c),
                section_area_m2=(w * d if not t else (w + d - t / 100) * t / 100))
        # beams under the next slab
        for i, bm in enumerate(mem["beams"]):
            a, b = _beam_pair(i, cols)
            if a is None:
                continue
            z_top = min(_roof_under(*a), _roof_under(*b)) if st == "attic" else z_floor + h_col
            add(f"Beam {bm['id']} {st}", f"beam_{st}", _beam_mesh(a, b, z_top, bm["b_cm"] / 100, bm["h_cm"] / 100 - SLAB_T, top=z_top, drop=True))
        # external walls (masonry + 10 cm insulation) or retaining walls in the basement; the openings of the plans are cut into them
        # basement: reinforced-concrete walls (τοιχεία) 25 cm up to the slab; upper floors: brick infill up to the beams
        wall_h = (KNEE if st == "attic" else (z_next - z_floor - SLAB_T))
        # masonry 25 cm inside the outline as on the walls drawing (layer 0), with the 10 cm external insulation outside it
        # (layer ΘΕΡΜΟΠΡΟΣΟΨΗ); no insulation inside the outline
        wall_t = 0.25
        insul_t = 0.0 if st == "basement" else ETICS_T
        total_len = 0.0
        ext_ops = [o for o in OPENINGS["ext"] if o["storey"] == st]
        placed: set[int] = set()
        for (a, b) in _wall_segments(st_poly):
            total_len += math.dist(a, b)
            nm = "Retaining wall" if st == "basement" else "External wall"
            if st == "attic":
                wall_h = ROOF_BACK_Z                                    # white box of the attic, flat top (renders)
            core_front = st in ("first", "second") and abs(a[1] - CORE_FRONT_Y) < 1e-6 and abs(b[1] - CORE_FRONT_Y) < 1e-6 \
                and {round(min(a[0], b[0]), 2), round(max(a[0], b[0]), 2)} == {7.25, 11.05}
            if core_front:
                # stairwell front of the 1st / 2nd floor: 15 cm wall in front of the slab edge, y 8.00–8.15 as on the walls drawing
                # (the same line as the attic stairwell front and the timber panel); built 15 cm inwards and moved out by 15 cm
                # it stands in front of the slab edge of the floor above, so it runs up to the wall of that floor (no slab over it)
                asm = _wall_assembly(a, b, st_poly, z_floor, wall_h + (SLAB_T if st == "first" else 0.0), CORE_FRONT_T, ext_ops, placed, None)
                mv = trimesh.transformations.translation_matrix([0.0, -CORE_FRONT_T, 0.0])
                asm["wall"].apply_transform(mv)
                for (m, *_r) in asm["lintels"] + asm["glazing"]:
                    m.apply_transform(mv)
            else:
                skip = []
                if st == "attic" and abs(a[0] - b[0]) < 1e-6 and round(a[0], 2) in (7.25, 11.05):
                    # the attic walls on the stairwell (closed up to its roof, A.05): inside the building, no insulation (drawing)
                    ys_ = (CORE_FRONT_Y - CORE_FRONT_T, 13.10)
                    u_ = sorted(((y_ - a[1]) * (1 if b[1] > a[1] else -1)) for y_ in ys_)
                    skip = [(u_[0], u_[1])]
                asm = _wall_assembly(a, b, st_poly, z_floor, wall_h, wall_t, ext_ops, placed, None, insul=insul_t, insul_skip=skip,
                                     insul_up=0.0 if st == "attic" else SLAB_T)     # over the slab edge up to the next floor
            add(f"{nm} {st}", f"{'retwall' if st == 'basement' else 'wall'}_{st}", asm["wall"])
            for (m, nme, lay, props) in asm["lintels"] + asm["glazing"]:
                add(nme, lay.replace("@", st), m, **props)
        skipped = [i for i, o in enumerate(OPENINGS["ext"]) if o["storey"] == st and i not in placed and o in ext_ops]
        meta.setdefault("openings_unplaced", []).extend(f"{st}:{OPENINGS['ext'][i]['type']}@{OPENINGS['ext'][i]['c']}" for i in skipped)
        if st == "basement" and FR:
            _cours_anglaises(add, FR, z_floor)
        # interior partitions and doors of the plan
        _interior(add, st, z_floor, z_next, meta)
        meta["wall_lengths"][st] = round(total_len, 2)
        # terraces: slab area outside the walls of the storey; glass balustrade on their free edges (not on the yard slab)
        if prev is not None:
            terrace = slab.difference(st_poly)
            meta["terraces"][st] = round(terrace.area, 2)
            if dk:
                # glass balustrade along every free edge of the cantilevers, one straight pane from post to post / wall to wall
                # (renders); it stops only at planters, posts and walls
                solids = dk["planters"] + [sbox(*r) for r in dk["posts"]]
                if st == "second":
                    solids.append(sbox(9.05, 13.10, 9.25, 14.45))        # wall between the loggias
                gm = _glass_gaps(slab, st_poly, solids, z_floor)
                if gm is not None:
                    add(f"Glass balustrade {st}", f"railing_{st}", gm)
            elif st not in ("ground", "attic") and terrace.area > 0.5:      # attic: only the glass drawn on A.05
                edge = terrace.boundary.intersection(slab.boundary)
                lines = [edge] if edge.geom_type == "LineString" else list(getattr(edge, "geoms", []))
                for ln in lines:
                    if ln.geom_type != "LineString":
                        continue
                    c = list(ln.coords)
                    for a, b in zip(c[:-1], c[1:]):
                        mid = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                        if dk and any(g.buffer(0.05).contains(mid) for g in dk["planters"] + [sbox(*r) for r in dk["posts"]]):
                            continue                                 # the planter is the parapet there
                        if math.dist(a, b) > 0.3:
                            add(f"Glass balustrade {st}", f"railing_{st}", _wall_mesh(a, b, slab, z_floor, 1.05, 0.04, outward=True))
            if dk:
                # RC planters on the deck edge (DXF): 8 cm walls up to +0.75 m, soil to +0.65 m
                for i, g in enumerate(dk["planters"]):
                    inner = g.buffer(-0.08, join_style=2)
                    # as in the renders: an RC box on the slab edge, clad in timber outside, planted
                    add(f"Planter RC {st} {i + 1}", "pergola", _slab_mesh(g.difference(inner), z_floor, z_floor + 0.75), color="#7b5235", tex="wood_planks", tex_m=1.2,
                        qty_override={"length_m": round(g.length / 2, 2)})
                    if not inner.is_empty:
                        add(f"Planter soil {st} {i + 1}", "land_vegetation_soil", _slab_mesh(inner, z_floor, z_floor + 0.68), color="#5b4632")
                        add(f"Planter plants {st} {i + 1}", "land_vegetation_plants", _slab_mesh(inner, z_floor + 0.68, z_floor + 1.05), color="#5f8f3a")
                # 40x40 RC posts at the balcony corners (hatched squares of the plan): up to the slab or post above, on the
                # second floor up to the frame beam of the roof plan that ties them
                above = _deck(STOREY_ORDER[si + 1]) if si + 1 < len(STOREY_ORDER) else None
                for i, (x0, y0, x1, y1) in enumerate(dk["posts"]):
                    top = z_next - SLAB_T if (above or st != "second") else z_next
                    if st == "second":
                        top = z_next - 0.10
                    add(f"Post P{i + 1} {st}", f"column_{st}", _box_mesh(x0, y0, z_floor - SLAB_T, x1, y1, top), section_area_m2=round((x1 - x0) * (y1 - y0), 4), source="DXF κάτοψη",
                        **_frame_finish(x0, x1))
                # the frame is closed: between two posts on one line the slab edge is wrapped in the same finish as the posts,
                # so post – slab – post reads as one frame (renders), at the floor of this storey
                ps = dk["posts"]
                for i, a in enumerate(ps):
                    for b in ps[i + 1:]:
                        if (abs(a[0] - b[0]) < 0.2 or abs(a[1] - b[1]) < 0.2) and math.dist(a[:2], b[:2]) <= 9.0 and \
                                ((a[0] + a[2]) / 2 < W / 2) == ((b[0] + b[2]) / 2 < W / 2):
                            bx0, by0, bx1, by1 = min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])
                            add(f"Frame band {st}", f"beam_{st}", _box_mesh(bx0, by0, z_floor - SLAB_T - 0.02, bx1, by1, z_floor + 0.02),
                                source="DXF κάτοψη", **_frame_finish(bx0, bx1))
                if st == "second" and dk["posts"]:
                    ps = dk["posts"]
                    for i, a in enumerate(ps):
                        for b in ps[i + 1:]:
                            same_x, same_y = abs(a[0] - b[0]) < 0.2, abs(a[1] - b[1]) < 0.2
                            if not (same_x or same_y) or math.dist(a[:2], b[:2]) > 9.0 or ((a[0] + a[2]) / 2 < W / 2) != ((b[0] + b[2]) / 2 < W / 2):
                                continue
                            x0, y0 = min(a[0], b[0]), min(a[1], b[1])
                            x1, y1 = max(a[2], b[2]), max(a[3], b[3])
                            add(f"Frame beam {st} P{ps.index(a) + 1}-P{ps.index(b) + 1}", f"beam_{st}", _box_mesh(x0, y0, z_next - 0.45, x1, y1, z_next - 0.10), source="DXF κάτοψη δώματος",
                                **_frame_finish(x0, x1))

    # --- attic: gable walls + two-pitch roof over each attic box (ridge +13.50 on the drawings)
    z_e, z_r, _ = _roof_geometry()
    t_roof = T_ROOF
    roof_area = 0.0
    # renders: the attic is a white box with a flat top (parapet) at +2.35 over its floor; a low two-pitch roof sits inside it,
    # its eaves just under the parapet and its gable end showing to the back; a flat roof strip in front of it to the street
    zp = L["attic"] + ROOF_BACK_Z
    for (x0, y0, x1, y1) in G["attic"]:
        xm = (x0 + x1) / 2
        xi0, xi1 = x0 + 0.25, x1 - 0.25                               # inner face of the 25 cm masonry
        half = xm - xi0
        ze = zp - 0.10
        slope = math.hypot(half, z_r - ze)
        add("Roof flat slab attic", "slab_attic", _box_mesh(xi0, y0 + 0.25, zp - 0.35, xi1, y1 - 0.25, zp - 0.15), color="#efebe4")
        # ring beams of the roof (user: the roofs must bear on the frame, not on the masonry): 25/30 under the flat roof slab along
        # the four sides of the attic box, inside the wall thickness, from column to column; a side already carried by a frame beam
        # at that level is not doubled
        zb0, zb1 = zp - 0.65, zp - 0.35
        att_beams = [p_["mesh"].bounds for p_ in parts if p_["layer"] == "beam_attic" and p_["mesh"].bounds[1][2] > zb0 + 0.05]
        for nm_, (bx0, by0, bx1, by1) in (("front", (x0, y0, x1, y0 + 0.25)), ("back", (x0, y1 - 0.25, x1, y1)),
                                          ("west", (x0, y0, x0 + 0.25, y1)), ("east", (x1 - 0.25, y0, x1, y1))):
            if any(max(min(b_[1][0], bx1) - max(b_[0][0], bx0), 0) > 0.1 and max(min(b_[1][1], by1) - max(b_[0][1], by0), 0) > 0.1 and
                   max(min(b_[1][0], bx1) - max(b_[0][0], bx0), min(b_[1][1], by1) - max(b_[0][1], by0)) > 1.0 for b_ in att_beams):
                continue
            add(f"Roof ring beam attic {nm_} {'west' if xm < W / 2 else 'east'}", "beam_attic", _box_mesh(bx0, by0, zb0, bx1, by1, zb1), color="#efebe4",
                source="συμπλήρωση σκελετού (στήριξη στέγης)")
        roof = _prism([(xi0, ze), (xi1, ze), (xm, z_r)], y0 + 1.20, y1)
        vol = float(_prism([(xi0, ze), (xi1, ze), (xm, z_r), (xm, z_r - T_ROOF), (xi0, ze - T_ROOF)], y0 + 1.20, y1).volume) if False else 2 * T_ROOF * slope * (y1 - y0 - 1.20)
        add("Roof slab pitched", "roof", roof, color="#7c7f83", tex="shingles", tex_m=1.0,
            qty_override={"plan_area_m2": round(2 * slope * (y1 - y0 - 1.20), 3), "thickness_m": T_ROOF,
                          "perimeter_m": round(2 * (2 * slope + (y1 - y0 - 1.20)), 3), "volume_m3": round(vol, 4)})
        roof_area += 2 * slope * (y1 - y0 - 1.20)
    meta["roof_slope_area_m2"] = round(roof_area, 2)

    # --- common stair of the core: U-shaped, 17 risers per floor (plans A.01/A.02); the lift shaft beside it
    for si, st in enumerate(STOREY_ORDER[:-1]):
        if st == "second":                                     # the common stair ends on the 2nd floor (sections of A.06/A.07):
            continue                                           # the flats reach their attic by their own stairs
        z0, z1 = L[st], L[STOREY_ORDER[si + 1]]
        fa, land, fb = _core_stair(z0, z1)
        add(f"Stair flight {st} A", f"stair_{st}", fa)
        add(f"Stair landing {st}", f"stair_{st}", land)
        add(f"Stair flight {st} B", f"stair_{st}", fb)
    x0, y0, x1, y1 = LIFT_SHAFT
    # elevator at every stop (user): the shaft runs from the basement pit to the second floor, a stop on each of these floors; at each
    # stop a full car (stainless panels, mirror, handrail, ceiling light, car operating panel, closed telescopic doors) and the landing
    # (shaft front wall with the door opening, stainless frame, landing doors, call button, floor indicator)
    xm = (x0 + x1) / 2
    for st in STOREY_ORDER:
        z = L[st]
        if st == "attic" or z >= L["roof"]:
            continue
        for nm_, (col_, meshes_, extra_) in _elevator_stop(x0, y0, x1, y1, z, L[STOREY_ORDER[STOREY_ORDER.index(st) + 1]] - SLAB_T).items():
            add(f"{nm_} {st}", "furniture_lift" if nm_.startswith("Elevator") else "furniture_liftdoor", trimesh.util.concatenate(meshes_),
                lift=True, color=col_, **extra_)
    # --- facade finishes of the Rhino model (renders): timber cladding of the stairwell front, eaves band with timber louvres
    zt, z_e = L["attic"], L["attic"] + ROOF_BACK_Z - 0.40       # canopy flush with the top of the attic box
    # the timber panel between the two glass strips of the stairwell front (y 8.00–8.20 of A.03/A.04), from the 1st-floor slab up to
    # the roof of the stairwell; on the ground floor the entrance door itself is the timber part
    add("Timber cladding core front first-attic", "pergola", _box_mesh(8.25, 7.96, L["first"] - SLAB_T, 10.05, 8.00, zt + CORE_ROOF_DZ), color="#8c6038",
        tex="wood_planks", tex_m=1.2, measure="face_x", landscape="wood_cladding_m2")
    panels = [(-1.20, 2.70), (3.07, 6.97), (7.35, 11.25), (11.35, 15.25), (15.62, 19.52)]   # timber louvre panels (Rhino layer doma)
    band_y = (3.50, 5.25)
    band = sbox(-1.60, band_y[0], 19.80, band_y[1]).difference(unary_union([sbox(xa, 3.66, xb, 4.56) for xa, xb in panels]))
    # canopy (ΣΤΕΓΑΣΤΡΟ, roof plan and front elevation of the permit): 0.40 m thick, on the attic walls, full width -1.6 … 19.8
    add("Eaves band", "slab_attic", _slab_mesh(band, z_e, z_e + 0.40), color="#efebe4")
    slats = [_box_mesh(xa, ys, z_e + 0.05, xb, ys + 0.10, z_e + 0.395) for xa, xb in panels for ys in (3.66, 3.86, 4.06, 4.26, 4.46)]
    add("Eaves timber louvres", "pergola", trimesh.util.concatenate(slats), color="#8c6038", tex="wood_planks", tex_m=1.2,
        measure="face", landscape="wood_cladding_m2")

    # --- stairwell above the 2nd floor (attic plan A.05 and sections): its walls rise past the attic floor to the roof of the
    # stairwell (ΔΩΜΑ ΚΛΙΜΑΚΟΣΤΑΣΙΟΥ) at +11.35 of the drawings; front wall with the window 8.25–10.05, back wall on the Π of the lift
    za, zr = L["attic"], L["attic"] + CORE_ROOF_DZ
    add("Stairwell wall front attic", "wall_attic", trimesh.util.concatenate([_box_mesh(7.25, 8.00, za - SLAB_T, 8.25, 8.20, zr - SLAB_T),
        _box_mesh(10.05, 8.00, za - SLAB_T, 11.05, 8.20, zr - SLAB_T), _box_mesh(8.25, 8.00, za - SLAB_T, 10.05, 8.20, za + 0.10)]))
    add("Window stairwell attic", "window_attic", _box_mesh(8.25, 8.07, za + 0.10, 10.05, 8.13, zr - SLAB_T - 0.10), color="#9fc3d6")
    add("Stairwell wall back attic", "wall_attic", trimesh.util.concatenate([_box_mesh(7.25, 12.85, za - SLAB_T, 11.05, 13.10, zr - SLAB_T),
        _box_mesh(7.25, 13.10, za - SLAB_T, 11.05, 13.10 + ETICS_T, zr - SLAB_T)]))     # with its external insulation (drawing)
    add("Roof slab stairwell", "slab_attic", _box_mesh(7.00, 8.00, zr - SLAB_T, 11.30, 13.10, zr), color="#efebe4")
    # the Π of the lift (K15) is closed on the stair side up to the roof as on A.05 (the attic formwork sheet shows its Γ only)
    add("RC wall lift shaft attic", "wall_attic", _box_mesh(9.405, 11.142, za - SLAB_T, 9.654, 12.841, zr - SLAB_T), source="Α.05")

    # --- roof terraces of the attic (A.05): glass balustrade round them, and the canopy (ΠΕΡΙΓΡΑΜΜΑ ΣΤΕΓΑΣΤΡΟΥ) that the attic floor
    # throws out over the 2nd-floor balconies at the side and the back, with timber louvre panels (layer 254 of the plan)
    att = json.loads((DATA / "plan_walls.json").read_text(encoding="utf-8"))["storeys"].get("attic", {}) if (DATA / "plan_walls.json").exists() else {}
    for g in att.get("glass", []):
        add("Glass balustrade attic", "railing_attic", _slab_mesh(Polygon(g).buffer(0), za, za + 1.05))
    lv = [tuple(r) for r in att.get("louvres", [])]
    if lv:
        panels = unary_union([sbox(*r).buffer(0.06, join_style=2) for r in lv]).buffer(-0.04, join_style=2)
        for side in (1, -1):
            mx = (lambda a, b: (a, b)) if side == 1 else (lambda a, b: (W - b, W - a))
            xa, xb = mx(0.0, 1.48)
            xc, xd = mx(0.0, 7.25)
            canopy = unary_union([sbox(xa, 13.10, xb, 19.30), sbox(xc, 17.72, xd, 19.30)])
            holes_c = canopy.intersection(panels)
            add(f"Canopy attic {'west' if side == 1 else 'east'}", "slab_attic", _slab_mesh(canopy.difference(holes_c), za - SLAB_T, za), color="#efebe4")
            sl = [r for r in lv if canopy.contains(sbox(*r).centroid)]
            if sl:
                add(f"Canopy louvres attic {'west' if side == 1 else 'east'}", "pergola",
                    trimesh.util.concatenate([_box_mesh(r[0], r[1], za - SLAB_T + 0.02, r[2], r[3], za - 0.005) for r in sl]),
                    color="#8c6038", tex="wood_planks", tex_m=1.2, measure="face", landscape="wood_cladding_m2")

    # --- front balconies of the attic (renders): the attic floor runs out over the 2nd-floor front cantilevers in front of the
    # attic glazing, with a frameless glass balustrade along the front and the sides
    d2 = _deck("second")
    if d2:
        front = unary_union(d2["deck"] + d2["planters"] + [sbox(*r) for r in d2["posts"]]).buffer(0.06, join_style=2).buffer(-0.06, join_style=2)
        boxes = unary_union([sbox(*r) for r in G["attic"]])
        for xa, xb, nm in ((-2.0, 7.25, "west"), (11.05, 21.0, "east")):
            b = front.intersection(sbox(xa, 0.0, xb, 9.50)).difference(boxes)
            b = b.buffer(0.03, join_style=2).buffer(-0.03, join_style=2)
            if b.area < 1.0:
                continue
            b = max(getattr(b, "geoms", [b]), key=lambda g: g.area)
            b = sbox(*b.bounds).difference(boxes)                     # one clean L, straight sides, no jogs
            b = max(getattr(b, "geoms", [b]), key=lambda g: g.area)
            add(f"Balcony slab attic {nm}", "slab_attic", _slab_mesh(b, za - SLAB_T, za))
            slabs.setdefault("attic_balc", []).append(b)
            add(f"Floor finish balcony attic {nm}", "furniture_finish", _slab_mesh(b.buffer(-0.02, join_style=2), za, za + 0.015),
                tex="tile_dark", tex_m=0.6, visual=True)
            gm = _glass_gaps(b, boxes, [], za)
            if gm is not None:
                add(f"Glass balustrade attic {nm}", "railing_attic", gm)

    # --- the eaves canopy turns down both sides in a Γ (renders): plain concrete, no louvres, over the side balconies of the attic
    for xa, xb in ((-1.60, 0.0), (18.30, 19.80)):
        add("Eaves band side", "slab_attic", _box_mesh(xa, 5.25, z_e, xb, 13.10, z_e + 0.40), color="#efebe4")

    # --- pergolas on the back roof terraces of the attic (A.05 posts 25x25 at y 15.25, renders): white frame on the two posts and
    # the back wall of the attic, timber slats running front–back
    zp = za + ROOF_BACK_Z
    for x0p, x1p, nm in ((1.48, 7.27, "west"), (11.03, 16.82, "east")):
        frame = [_box_mesh(x0p, 13.10, za, x0p + 0.25, 15.499, zp), _box_mesh(x1p - 0.25, 13.10, za, x1p, 15.499, zp),   # side walls
                 _box_mesh(x0p, 15.249, zp - 0.25, x1p, 15.499, zp)]                                   # front beam
        add(f"Pergola frame attic {nm}", "pergola", trimesh.util.concatenate(frame), color="#efebe4", landscape="visual", measure="count")
        slats = [_box_mesh(x, 13.10, zp - 0.17, x + 0.06, 15.249, zp - 0.02) for x in np.arange(x0p + 0.35, x1p - 0.30, 0.16)]
        add(f"Pergola slats attic {nm}", "pergola", trimesh.util.concatenate(slats), color="#8c6038", tex="wood_planks", tex_m=1.2,
            measure="face", landscape="wood_cladding_m2")

    # --- loggias of Δ4/Δ5 behind the core on the 2nd floor (Rhino): split by a wall in the middle, a beam across the open side,
    # open to the sky above
    z2 = L["second"]
    add("Wall between loggias second", "wall_second", _box_mesh(9.05, 13.10, z2, 9.25, 14.45, za - 0.45), material="concrete")
    add("Beam loggias second", "beam_second", _box_mesh(7.25, 14.25, za - 0.45, 11.05, 14.45, za))

    # --- internal stairs of the 2nd-floor flats up to their attic (Αρχιτεκτονικα.dxf: 17 risers, U with winders)
    for side, nm in ((1, "Δ4"), (-1, "Δ5")):
        steps, hh = _attic_stair_steps(L["second"], L["attic"], side)
        add(f"Private stair {nm} second–attic", "stair_second", trimesh.util.concatenate([_tread_solid(p_, t_, L["second"], hh) for p_, t_ in steps]))
    # --- private stairs from the basement storerooms up to the ground-floor maisonettes Δ1 and Δ2 (A.01/A.02)
    for side, nm in ((1, "Δ1"), (-1, "Δ2")):
        add(f"Private stair {nm} basement–ground", "stair_basement", _private_stair(L["basement"], L["ground"], side))
    # --- exterior lighting for the night view: recessed downlights (LED, warm white) in the soffits of every cantilever over a balcony,
    # yard or terrace and in the attic canopy, and low bollards along the entrance path and in the front yards
    def spread(region, step=2.2):
        pts = []
        if region.is_empty:
            return pts
        x0_, y0_, x1_, y1_ = region.bounds
        for xx in np.arange(x0_ + 0.3, x1_, 0.3):
            for yy in np.arange(y0_ + 0.3, y1_, 0.3):
                if region.contains(Point(xx, yy)) and all(np.hypot(xx - a, yy - b) >= step for a, b in pts):
                    pts.append((round(float(xx), 2), round(float(yy), 2)))
        return pts
    def _lines(g):
        if g.is_empty:
            return []
        if g.geom_type == "LineString":
            return [g]
        out = [x for x in getattr(g, "geoms", []) if x.geom_type in ("LineString", "MultiLineString")]
        m = linemerge(unary_union(out)) if out else None
        return [] if m is None or m.is_empty else ([m] if m.geom_type == "LineString" else list(m.geoms))

    strips, downs = [], []

    def soffit(slab_above, st, z, wall_row=True):
        reg = slab_above.difference(foot[st].buffer(0.25, join_style=2))
        if reg.is_empty or reg.area < 0.5:
            return
        # linear LED strip 15 cm inside the free edge of the cantilever, continuous round its corners (as in the night renders)
        ring = slab_above.buffer(-0.15, join_style=2).boundary.intersection(reg.buffer(-0.05, join_style=2))
        for ln in _lines(ring):
            cs = list(ln.coords)
            for p0, p1 in zip(cs[:-1], cs[1:]):
                if np.hypot(p1[0] - p0[0], p1[1] - p0[1]) >= 0.5:
                    strips.append((p0, p1, z, st))
        # one row of recessed spots 40 cm off the facade, evenly spaced, washing the wall
        if wall_row:
            for ln in _lines(foot[st].buffer(0.40, join_style=2).boundary.intersection(reg.buffer(-0.10, join_style=2))):
                n = int(ln.length // 2.4)
                for i_ in range(n):
                    p = ln.interpolate((i_ + 0.5) / n, normalized=True)
                    downs.append((round(p.x, 2), round(p.y, 2), z, st))

    for i, st in enumerate(STOREY_ORDER[1:-1], start=1):
        above = STOREY_ORDER[i + 1]
        if above in slabs:
            soffit(slabs[above], st, L[above] - SLAB_T)
    for b in slabs.get("attic_balc", []):
        soffit(b, "second", L["attic"] - SLAB_T)
    canopy = band.union(unary_union([sbox(-1.60, 5.25, 0.0, 13.10), sbox(18.30, 5.25, 19.80, 13.10)]))
    soffit(canopy.difference(sbox(-2, 3.0, 22, 4.70)), "attic", z_e, wall_row=False)
    # the attic strip stops at the two wings; the recessed stairwell between them has its own strip
    cut = []
    for (p0, p1, z, st) in strips:
        if st == "attic" and abs(p0[1] - p1[1]) < 0.01 and p0[1] < 5.0 and min(p0[0], p1[0]) < 7.25 and max(p0[0], p1[0]) > 11.05:
            xa, xb = sorted((p0[0], p1[0]))
            cut += [((xa, p0[1]), (7.15, p0[1]), z, st), ((11.15, p0[1]), (xb, p0[1]), z, st)]
        else:
            cut.append((p0, p1, z, st))
    strips[:] = cut
    for k, ((x0_, y0_), (x1_, y1_), z, st) in enumerate(strips):
        poly = LineString([(x0_, y0_), (x1_, y1_)]).buffer(0.02, cap_style=2, join_style=2)
        add(f"LED strip {st} {k + 1}", f"furniture_light_{st}", _slab_mesh(poly, z - 0.012, z - 0.002),
            color="#f6f2ea", light="strip", visual=True, source="φωτισμός όψεων (νυχτερινή άποψη)")
    for k, (x, y, z, st) in enumerate(downs):
        add(f"Downlight {st} {k + 1}", f"furniture_light_{st}", _box_mesh(x - 0.06, y - 0.06, z - 0.012, x + 0.06, y + 0.06, z - 0.002),
            color="#f6f2ea", light="down", visual=True, source="φωτισμός όψεων (νυχτερινή άποψη)")
    # no garden bollards on the entrance path (user's image): the path has raised planters on both sides
    return parts, meta


# ---------------------------------------------------------------- core, lift, private stairs, cours anglaises (plans A.01/A.02, sheet Σ.02)
CORE_X = (7.30, 9.30)               # common stair: clear width between K14 and the lift wall (DXF, 2.15 m between axes)
CORE_Y = (9.78, 12.83)              # first riser … back wall of the core
FLIGHT_SPLIT = 8.32                 # axis of the 8 cm wall between the up-flight (west) and the return flight (east)
SPLIT_HALF = 0.04
TREAD = 0.28
LIFT_SHAFT = (9.65, 11.14, 11.06, 12.85)      # clear shaft inside the Π-shaped wall K15 (1.40 m wide), door on the stair side
STAIR_HOLE = [(7.30, 10.34, 9.30, 12.83), (7.30, 9.78, 8.32, 10.34)]   # slab opening over the stair (the arrival strip stays)
CA_TOP = 0.10                       # cours anglaises: walls and columns 10–15 cm above the garden (Rhino garden ≈ −0.05)


WAIST = 0.18                        # depth of the stair slab under the nosing line


def _tread_solid(pts, top, z0, h):
    """One step: prism with the tread outline, from its top down to the underside of the stair slab (never below the floor)."""
    return _convex_plate(pts, max(z0, top - h - WAIST), top)


def _rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _core_stair_steps(z0: float, z1: float):
    """Common U-stair of the core (A.01/A.02): 8 steps up to the back wall, 2 at the back (half landing), 6 back towards the
    entrance and the arrival on the floor – 17 risers. Returns [(outline, top)] for flight A, the landing and flight B."""
    n = 17
    h = (z1 - z0) / n
    xa, xm, xb = CORE_X[0], FLIGHT_SPLIT, CORE_X[1]
    ya, yt = CORE_Y[0], CORE_Y[0] + 8 * TREAD
    xl, xr = xm - SPLIT_HALF, xm + SPLIT_HALF                       # faces of the wall between the two flights
    up = [(_rect(xa, ya + k * TREAD, xl, ya + (k + 1) * TREAD), z0 + (k + 1) * h) for k in range(8)]
    land = [(_rect(xa, yt, xm, CORE_Y[1]), z0 + 9 * h), (_rect(xm, yt, xb, CORE_Y[1]), z0 + 10 * h)]
    # return flight: 6 treads from the landing up to the ground-floor slab level (last tread flush with z1, never above it)
    z_land = z0 + 10 * h
    hd = (z1 - z_land) / 6
    down = [(_rect(xr, yt - (k + 1) * TREAD, xb, yt - k * TREAD), z_land + (k + 1) * hd) for k in range(6)]
    return up, land, down, h, hd


def _core_stair(z0: float, z1: float):
    up, land, down, h, hd = _core_stair_steps(z0, z1)
    mk = lambda st, r: trimesh.util.concatenate([_tread_solid(p, t, z0, r) for p, t in st])
    return mk(up, h), mk(land, h), mk(down, hd)


PRIV_UP_Y, PRIV_DN_Y = (15.40, 16.40), (14.39, 15.30)          # rows of the private stair (west copy; the east one is mirrored)
PRIV_PIVOT = (8.04, 15.35)                                      # centre of the winders
PRIV_X = [6.075, 6.35, 6.62, 6.89, 7.16, 7.43, 7.70, 7.97]      # nosings of steps 1–8 (A.01)
PRIV_XE = 9.05                                                  # outer side of the turn (0.20 m wall between Δ1 and Δ2)


def _private_stair_steps(z0: float, z1: float, side: int):
    """Stair Δ1 (side=1) / Δ2 (side=-1, mirrored), as drawn on A.01/A.02: steps 1–8 eastwards along the back of the boiler room,
    winders 9–12 turning round the pivot at the central wall, steps 13–16 westwards above the boiler room and the arrival
    (17) on the ground floor – 17 risers from the basement to the ground floor."""
    h = (z1 - z0) / 17
    (ua, ub), (da, db) = PRIV_UP_Y, PRIV_DN_Y
    px, py = PRIV_PIVOT
    xe = PRIV_XE
    steps = []
    xs = PRIV_X + [8.36]
    for k in range(8):                                             # 1–8 (step 8 widens to the start of the turn)
        x_in = min(xs[k + 1], px) if k == 7 else xs[k + 1]
        steps.append(([(xs[k], ua), (x_in, ua), (xs[k + 1], ub), (xs[k], ub)], k + 1))
    yb = (15.95, py, 14.80)
    steps += [([(px, py), (8.36, ub), (xe, ub), (xe, yb[0])], 9), ([(px, py), (xe, yb[0]), (xe, yb[1])], 10),
              ([(px, py), (xe, yb[1]), (xe, yb[2])], 11), ([(px, py), (xe, yb[2]), (xe, da), (8.44, da)], 12),
              ([(px, py), (8.44, da), (7.97, da), (7.97, db)], 13)]
    for k, (a, b) in enumerate([(7.70, 7.97), (7.43, 7.70), (7.16, 7.43)]):   # 14–16
        steps.append((_rect(a, da, b, db), 14 + k))
    X = (lambda x: x) if side == 1 else (lambda x: W - x)
    out = []
    for pts, k in steps:
        q = [(X(x), y) for x, y in pts]
        if side == -1:
            q = q[::-1]                                            # keep the outline counter-clockwise after mirroring
        out.append((q, z0 + k * h))
    return out, h


def _private_stair(z0, z1, side):
    st, h = _private_stair_steps(z0, z1, side)
    return trimesh.util.concatenate([_tread_solid(p, t, z0, h) for p, t in st])


CORE_ATTIC = (7.25, 8.15, 11.05, 13.10)
ETICS_T = 0.10                                               # external insulation of the walls (outside the outline)
CORE_FRONT_Y, CORE_FRONT_T = 8.15, 0.15                     # 1st / 2nd floor stairwell front: wall y 8.00–8.15 (walls drawing)                      # stairwell above the 2nd floor (no attic floor there)
CORE_ROOF_DZ = 1.05                                          # its roof: +11.35 of the drawings = attic floor (+10.30) + 1.05
ATTIC_UP_X, ATTIC_DN_X = (6.20, 7.00), (5.30, 6.20)       # internal stairs of the 2nd-floor flats up to the attic (Αρχιτεκτονικα.dxf)
ATTIC_Y0, ATTIC_PIV, ATTIC_TOP = 10.30, (6.15, 12.05), 12.85


def _attic_stair_steps(z0: float, z1: float, side: int):
    """U-stair inside the 2nd-floor flats: steps 1–8 up along +y (x 6.20–7.00), winders 9–12 round the back, 13–16 back along -y
    (x 5.30–6.20) and the arrival on the attic floor – 17 risers; mirrored for the east flat."""
    n, t = 17, 0.25
    h = (z1 - z0) / n
    mx = (lambda x: x) if side == 1 else (lambda x: W - x)
    st = []
    for k in range(8):
        y0 = ATTIC_Y0 + k * t
        st.append(([(mx(ATTIC_UP_X[0]), y0), (mx(ATTIC_UP_X[1]), y0), (mx(ATTIC_UP_X[1]), y0 + t), (mx(ATTIC_UP_X[0]), y0 + t)], z0 + (k + 1) * h))
    px, py = ATTIC_PIV
    ring = [(ATTIC_UP_X[1], py), (ATTIC_UP_X[1], ATTIC_TOP), (ATTIC_DN_X[0], ATTIC_TOP), (ATTIC_DN_X[0], py)]
    path = []                                                  # the outer edge of the winders, split in 4 equal angles
    for a in range(5):
        ang = math.pi * a / 4
        dx, dy = math.cos(ang), math.sin(ang)
        best = None
        for (ax, ay), (bx, by) in zip(ring[:-1], ring[1:]):
            ex, ey = bx - ax, by - ay
            den = dx * ey - dy * ex
            if abs(den) < 1e-9:
                continue
            u = ((ax - px) * ey - (ay - py) * ex) / den
            v = ((ax - px) * dy - (ay - py) * dx) / den
            if u > 0 and -1e-9 <= v <= 1 + 1e-9 and (best is None or u < best[0]):
                best = (u, (px + u * dx, py + u * dy))
        path.append(best[1])
    corners = [(ATTIC_UP_X[1], ATTIC_TOP), (ATTIC_DN_X[0], ATTIC_TOP)]
    for k in range(4):
        a, b = path[k], path[k + 1]
        poly = [(px, py), a] + [c for c in corners if min(math.atan2(a[1] - py, a[0] - px), math.atan2(b[1] - py, b[0] - px)) < math.atan2(c[1] - py, c[0] - px) < max(math.atan2(a[1] - py, a[0] - px), math.atan2(b[1] - py, b[0] - px))] + [b]
        st.append(([(mx(x), y) for x, y in poly], z0 + (9 + k) * h))
    for k in range(4):
        y1 = py - k * t
        st.append(([(mx(ATTIC_DN_X[0]), y1 - t), (mx(ATTIC_DN_X[1]), y1 - t), (mx(ATTIC_DN_X[1]), y1), (mx(ATTIC_DN_X[0]), y1)], z0 + (13 + k) * h))
    return st, h


def _attic_stair_holes():
    out = []
    for side in (1, -1):
        for (x0, y0, x1, y1) in [(ATTIC_DN_X[0], 11.30, ATTIC_UP_X[1], ATTIC_TOP), (ATTIC_UP_X[0], ATTIC_Y0 + 0.75, ATTIC_UP_X[1], 11.30)]:
            out.append((x0, y0, x1, y1) if side == 1 else (W - x1, y0, W - x0, y1))
    return out


def _private_stair_holes():
    out = []
    for side in (1, -1):
        # A.02: steps 1–4 run under the ground floor (the slab stays, wall at x = 7.0–7.1 on it); open over 5–8, the winders and 13–16;
        # the 10 cm wall between the two rows stands on the strip of slab left between them
        for (x0, y0, x1, y1) in [(7.10, PRIV_UP_Y[0], PRIV_XE, PRIV_UP_Y[1]), (PRIV_PIVOT[0], PRIV_DN_Y[0], PRIV_XE, PRIV_UP_Y[0]),
                                 (7.16, PRIV_DN_Y[0], PRIV_PIVOT[0], 15.30)]:
            p, q = (x0, x1) if side == 1 else (W - x1, W - x0)
            out.append((p, y0, q, y1))
    return out


def stair_undersides(st: str) -> list[tuple[float, float, float, float, float]]:
    """Plan boxes of the steps that pass over storey `st`, with the level of their underside (walls below stop there)."""
    L = LEVELS
    out = []
    i = STOREY_ORDER.index(st)
    if i + 1 < len(STOREY_ORDER):
        z0, z1 = L[st], L[STOREY_ORDER[i + 1]]
        up, land, down, h, hd = _core_stair_steps(z0, z1)
        sets = [(up + land, h), (down, hd)]
        if st == "basement":
            sets += [(_private_stair_steps(z0, z1, s)[0], h) for s in (1, -1)]
        for steps, r in sets:
            for pts, top in steps:
                xs, ys = [p[0] for p in pts], [p[1] for p in pts]
                out.append((min(xs), min(ys), max(xs), max(ys), max(z0, top - r - WAIST)))
    return out


def _step_tops_at(st: str, x: float, y: float) -> list[float]:
    """Levels of the step tops near (x, y) (within 0.15 m), for walls that stand on a stair."""
    L = LEVELS
    i = STOREY_ORDER.index(st)
    z0, z1 = L[st], L[STOREY_ORDER[i + 1]]
    out = []
    for side in (1, -1):
        for pts, top in _private_stair_steps(z0, z1, side)[0]:
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            if min(xs) - 0.15 <= x <= max(xs) + 0.15 and min(ys) - 1e-3 <= y <= max(ys) + 1e-3:
                out.append(top)
    return out or [z0]


def _wall_boxes_under_stairs(x0, y0, x1, y1, zb, zt, st):
    """A partition (plan rectangle, from zb to zt) split where steps pass over it: there it stops under the stair."""
    over = [u for u in stair_undersides(st) if u[0] < x1 - 1e-3 and u[2] > x0 + 1e-3 and u[1] < y1 - 1e-3 and u[3] > y0 + 1e-3]
    if not over:
        return [(x0, y0, x1, y1, zt)]
    along_x = (x1 - x0) >= (y1 - y0)
    a0, a1 = (x0, x1) if along_x else (y0, y1)
    cuts = sorted({a0, a1, *[min(max(v, a0), a1) for u in over for v in ((u[0], u[2]) if along_x else (u[1], u[3]))]})
    out = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        if b - a < 1e-3:
            continue
        m = (a + b) / 2
        cx, cy = (m, (y0 + y1) / 2) if along_x else ((x0 + x1) / 2, m)
        top = min([zt] + [u[4] for u in over if u[0] <= cx <= u[2] and u[1] <= cy <= u[3]])
        if top - zb < 0.05:
            continue
        box = (a, y0, b, y1, top) if along_x else (x0, a, x1, b, top)
        if out and abs(out[-1][4] - top) < 1e-6 and abs((out[-1][2] if along_x else out[-1][3]) - a) < 1e-6:
            pv = out[-1]
            out[-1] = (pv[0], pv[1], b, pv[3], top) if along_x else (pv[0], pv[1], pv[2], b, top)
        else:
            out.append(box)
    return out


def _cours_anglaises(add, FR, z_floor: float) -> None:
    """Light wells in front of the basement windows (A.01): their RC walls (Σ.02) up to the garden and the raft extended under them."""
    raft_ext = []
    for w in FR["levels"]["basement"]["walls"]:
        (ax, ay), (bx, by) = w["a"], w["b"]
        if not (min(ay, by) > 20.3 or max(ax, bx) < 0.05):
            continue                                        # walls on the building outline are drawn with the openings above
        t = w["t_m"]
        if abs(ay - by) < 1e-6:
            m = _box_mesh(min(ax, bx), ay - t / 2, z_floor, max(ax, bx), ay + t / 2, CA_TOP)
        else:
            m = _box_mesh(ax - t / 2, min(ay, by), z_floor, ax + t / 2, max(ay, by), CA_TOP)
        add("Cour anglaise wall", "retwall_basement", m, cour_anglaise=True)
    for (x0, y0, x1, y1) in CA_PITS:
        raft_ext.append(_box_mesh(x0, y0, z_floor - RAFT_T, x1, y1, z_floor))
        add("Cour anglaise floor", "foundation", raft_ext[-1], cour_anglaise=True)
        add("Cour anglaise gravel", "land_site_gravel", _box_mesh(x0 + 0.12, y0 + 0.12, z_floor, x1 - 0.12, y1 - 0.12, z_floor + 0.08), color="#b9b3a7")


CA_PITS = [(2.885, 20.35, 5.885, 21.745), (12.335, 20.35, 15.425, 21.745), (-1.385, 6.045, 0.0, 9.045)]


_FRAME_CACHE: dict[str, Any] = {}


def _frame() -> dict[str, Any] | None:
    """Skeleton read from the formwork drawings (app/data/frame_kifisia.json), if present."""
    if "f" not in _FRAME_CACHE:
        p = DATA / "frame_kifisia.json"
        fr = json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
        if fr:
            _columns_from_walls_dxf(fr)
        _FRAME_CACHE["f"] = fr
    return _FRAME_CACHE["f"]


def _columns_from_walls_dxf(fr: dict) -> None:
    """Outline of the columns / RC walls from the walls drawing of the user (plan_walls.json "columns", toixopoiia.dxf): that
    drawing is the reference (user), so the masonry closes exactly on the frame. Each column of the formwork drawings keeps its
    id, reinforcement and beams, with the outline of the drawing that covers it; one outline covering two pieces of the formwork
    drawings goes to the first, the other is dropped; an outline of the drawing with no column under it is added."""
    pw = DATA / "plan_walls.json"
    if not pw.exists():
        return
    st_d = json.loads(pw.read_text(encoding="utf-8")).get("storeys", {})
    for st, lvl in fr.get("levels", {}).items():
        dx = [Polygon(c).buffer(0) for c in st_d.get(st, {}).get("columns", [])]
        dx = [g for g in dx if g.geom_type == "Polygon" and g.area > 1e-3]
        if not dx:
            continue
        used, keep = set(), []
        for c in lvl["columns"]:
            P = _clean_poly(c["poly"])
            hit = max(range(len(dx)), key=lambda i: dx[i].intersection(P).area)
            ov = dx[hit].intersection(P).area
            if ov < 0.3 * P.area:
                keep.append(c)                                     # not in the drawing (e.g. a column outside the plans): as it was
                continue
            if hit in used:
                continue                                           # second formwork piece of one drawn outline
            used.add(hit)
            keep.append(dict(c, poly=[list(v) for v in dx[hit].exterior.coords[:-1]], outline="toixopoiia.dxf"))
        for i, g in enumerate(dx):
            if i not in used and not any(_clean_poly(c["poly"]).intersection(g).area > 0.3 * g.area for c in keep):
                keep.append({"id": f"T{i + 1}", "poly": [list(v) for v in g.exterior.coords[:-1]], "outline": "toixopoiia.dxf",
                             "section": "τοιχείο (σχέδιο τοιχοποιίας)"})
        lvl["columns"] = keep
        # beams on the same 5 cm grid as the drawing (the formwork drawings place them a few mm off): each beam is moved across
        # its axis so that its side faces fall on the grid, i.e. flush with the walls and the faces of the columns it meets
        for bm in lvl.get("beams", []):
            (ax_, ay_), (bx_, by_) = bm["a"], bm["b"]
            w_ = bm["b_cm"] / 100
            hor = abs(ay_ - by_) <= abs(ax_ - bx_)
            c_ = (ay_ + by_) / 2 if hor else (ax_ + bx_) / 2
            f0 = c_ - w_ / 2
            sh = round(round(f0 / 0.05) * 0.05 - f0, 4)
            if 1e-4 < abs(sh) <= 0.025:
                bm["a"] = [ax_, ay_ + sh] if hor else [ax_ + sh, ay_]
                bm["b"] = [bx_, by_ + sh] if hor else [bx_ + sh, by_]
        # a beam end that bears on nothing (no column, RC wall or beam within 5 cm) is carried along its axis to the next column /
        # RC wall of the drawing, up to 1 m away, 10 cm into it (user: the drawing is the reference)
        cu_ = unary_union([_clean_poly(c["poly"]) for c in lvl["columns"]])
        for bm in lvl.get("beams", []):
            others = unary_union([cu_] + [LineString([o["a"], o["b"]]).buffer(o["b_cm"] / 200, cap_style=2)
                                          for o in lvl["beams"] if o is not bm])
            for k_e, k_o in (("a", "b"), ("b", "a")):
                e_, o_ = np.array(bm[k_e], float), np.array(bm[k_o], float)
                if others.distance(Point(*e_)) <= 0.05:
                    continue
                u = (e_ - o_) / max(np.linalg.norm(e_ - o_), 1e-9)
                for t in np.arange(0.01, 1.0, 0.01):
                    q = e_ + u * t
                    if cu_.contains(Point(*q)):
                        bm[k_e] = [round(float(v), 4) for v in (q + u * 0.10)]
                        bm.setdefault("note", "προέκταση ως το τοιχείο / υποστύλωμα του σχεδίου")
                        break


def _clean_poly(coords) -> Polygon:
    """Rectilinear outline of a column/wall from the drawing: snapped to 5 mm and simplified."""
    P = Polygon([(round(x / 0.005) * 0.005, round(y / 0.005) * 0.005) for x, y in coords]).buffer(0).simplify(0.004)
    if P.geom_type != "Polygon":
        P = max(P.geoms, key=lambda g: g.area)
    return P


def _column_positions(st: str, members: dict) -> np.ndarray:
    n = len(members[MEMBER_SHEET[st]]["columns"])
    poly = _poly(G[st if st != "basement" else "basement"])
    # candidates on a 0.6 m grid inside the footprint (inset so the columns stay in the building)
    inner = poly.buffer(-0.35)
    minx, miny, maxx, maxy = inner.bounds
    cand = [(x, y) for x in np.arange(minx, maxx + 1e-6, 0.6) for y in np.arange(miny, maxy + 1e-6, 0.6) if inner.contains(sbox(x - 0.01, y - 0.01, x + 0.01, y + 0.01))]
    return _fps(np.array(cand), n)


def _grid_edges(cols: np.ndarray) -> list[tuple[int, int]]:
    edges = []
    for i, p in enumerate(cols):
        for axis in (0, 1):
            other = 1 - axis
            best, bd = None, 1e9
            for j, q in enumerate(cols):
                if i == j or abs(q[other] - p[other]) > 0.45 or q[axis] <= p[axis] + 0.5:
                    continue
                d = q[axis] - p[axis]
                if d < bd:
                    best, bd = j, d
            if best is not None and bd < 8.0:
                edges.append((i, best))
    return sorted(edges, key=lambda e: math.dist(cols[e[0]], cols[e[1]]))


def _beam_pair(i: int, cols: np.ndarray):
    if len(cols) < 2:
        return None, None
    edges = _grid_edges(cols)
    if not edges:
        return None, None
    a, b = edges[i % len(edges)]
    return cols[a], cols[b]


def _beam_mesh(a, b, z_bottom, width, depth, top=None, drop=False):
    """Axis-aligned beam between two column centres. For drop beams the bottom is z_bottom - depth."""
    (x0, y0), (x1, y1) = a, b
    z0 = z_bottom - depth if drop else z_bottom
    z1 = z_bottom if drop else z_bottom + depth
    if abs(x1 - x0) >= abs(y1 - y0):
        return _box_mesh(min(x0, x1), (y0 + y1) / 2 - width / 2, z0, max(x0, x1), (y0 + y1) / 2 + width / 2, z1)
    return _box_mesh((x0 + x1) / 2 - width / 2, min(y0, y1), z0, (x0 + x1) / 2 + width / 2, max(y0, y1), z1)


def _wall_mesh(a, b, poly, z0, h, t, outward=False):
    """Box along segment a-b, offset inward (towards the polygon) by half the thickness unless outward."""
    (x0, y0), (x1, y1) = a, b
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy)
    nx, ny = -dy / ln, dx / ln
    probe = poly.contains(sbox(mx + nx * 0.2 - 0.01, my + ny * 0.2 - 0.01, mx + nx * 0.2 + 0.01, my + ny * 0.2 + 0.01))
    s = 1.0 if probe else -1.0                     # inward normal sign
    off = (t / 2) * (s if not outward else s)
    cx, cy = mx + nx * off, my + ny * off
    ext = (ln, t, h) if abs(dx) >= abs(dy) else (t, ln, h)
    m = trimesh.creation.box(extents=ext)
    m.apply_translation((cx, cy, z0 + h / 2))
    return m


def _gable_top(x: float) -> float:
    """Top of the attic wall at the abscissa x: knee wall + gable up to the underside of the ridge."""
    z_e, z_r, tv = _roof_geometry()
    for (x0, y0, x1, y1) in G["attic"]:
        if x0 - 1e-6 <= x <= x1 + 1e-6:
            xm, half = (x0 + x1) / 2, (x1 - x0) / 2
            return z_e + (z_r - tv - z_e) * (1 - abs(x - xm) / half)
    return z_e


def _seg_frame(a, b, poly):
    """Length, unit direction and inward unit normal of the footprint segment a-b."""
    ln = math.dist(a, b)
    d = ((b[0] - a[0]) / ln, (b[1] - a[1]) / ln)
    n = (-d[1], d[0])
    mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    if not poly.contains(Point(mx + n[0] * 0.2, my + n[1] * 0.2)):
        n = (-n[0], -n[1])
    return ln, d, n


def _uvz_box(a, d, n, u0, u1, v0, v1, z0, z1) -> trimesh.Trimesh:
    """Axis-aligned box given in the wall frame: u along the wall from a, v inward from the footprint line."""
    pts = [(a[0] + d[0] * u + n[0] * v, a[1] + d[1] * u + n[1] * v) for u in (u0, u1) for v in (v0, v1)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return _box_mesh(min(xs), min(ys), z0, max(xs), max(ys), z1)


def _grid_wall(a, d, n, ln, z0, z1, t, holes) -> trimesh.Trimesh:
    """Wall elevation (0..ln × z0..z1) minus rectangular holes, as ONE welded mesh through the thickness t: cells of the grid of all
    hole edges, shared vertices (no T-joints, no coincident faces), so the facade renders as a single surface."""
    us = sorted({0.0, ln, *[min(max(h[0], 0.0), ln) for h in holes], *[min(max(h[1], 0.0), ln) for h in holes]})
    zs = sorted({z0, z1, *[min(max(h[2], z0), z1) for h in holes], *[min(max(h[3], z0), z1) for h in holes]})
    nu, nz = len(us) - 1, len(zs) - 1
    fill = [[True] * nz for _ in range(nu)]
    for i in range(nu):
        uc = (us[i] + us[i + 1]) / 2
        for j in range(nz):
            zc = (zs[j] + zs[j + 1]) / 2
            if us[i + 1] - us[i] < 1e-6 or zs[j + 1] - zs[j] < 1e-6 or any(h[0] < uc < h[1] and h[2] < zc < h[3] for h in holes):
                fill[i][j] = False
    vid: dict = {}
    V: list = []
    F: list = []
    def P(i, j, v):
        k = (i, j, v)
        if k not in vid:
            u, z, vv = us[i], zs[j], (0.0, t)[v]
            vid[k] = len(V)
            V.append((a[0] + d[0] * u + n[0] * vv, a[1] + d[1] * u + n[1] * vv, z))
        return vid[k]
    def quad(p0, p1, p2, p3):
        F.append((p0, p1, p2)); F.append((p0, p2, p3))
    on = lambda i, j: 0 <= i < nu and 0 <= j < nz and fill[i][j]
    for i in range(nu):
        for j in range(nz):
            if not fill[i][j]:
                continue
            quad(P(i, j, 0), P(i + 1, j, 0), P(i + 1, j + 1, 0), P(i, j + 1, 0))
            quad(P(i, j, 1), P(i, j + 1, 1), P(i + 1, j + 1, 1), P(i + 1, j, 1))
            if not on(i - 1, j):
                quad(P(i, j, 0), P(i, j + 1, 0), P(i, j + 1, 1), P(i, j, 1))
            if not on(i + 1, j):
                quad(P(i + 1, j, 0), P(i + 1, j, 1), P(i + 1, j + 1, 1), P(i + 1, j + 1, 0))
            if not on(i, j - 1):
                quad(P(i, j, 0), P(i, j, 1), P(i + 1, j, 1), P(i + 1, j, 0))
            if not on(i, j + 1):
                quad(P(i, j + 1, 0), P(i + 1, j + 1, 0), P(i + 1, j + 1, 1), P(i, j + 1, 1))
    m = trimesh.Trimesh(np.array(V), np.array(F), process=False)
    trimesh.repair.fix_normals(m)
    return m


def _wall_pieces(length, z0, top, holes):
    """Pieces (ua, ub, z_low, top_a, top_b) of a wall elevation after cutting rectangular holes (u0, u1, z_low, z_high)."""
    cuts = sorted({0.0, length, *[min(max(h[0], 0.0), length) for h in holes], *[min(max(h[1], 0.0), length) for h in holes]})
    out = []
    for ua, ub in zip(cuts[:-1], cuts[1:]):
        if ub - ua < 1e-6:
            continue
        um = (ua + ub) / 2
        merged: list[list[float]] = []
        for lo, hi in sorted((h[2], h[3]) for h in holes if h[0] - 1e-9 <= um <= h[1] + 1e-9):
            if merged and lo <= merged[-1][1] + 1e-9:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        cur = z0
        for lo, hi in merged:
            if lo > cur + 1e-6:
                out.append((ua, ub, cur, lo, lo))
            cur = max(cur, hi)
        ta, tb = top(ua), top(ub)
        if min(ta, tb) > cur + 1e-6:
            out.append((ua, ub, cur, ta, tb))
    return out


def _glazing_mesh(a, d, n, u0, u1, zb, zt, typ: str, v_c: float = 0.15, frame_only: bool = False):
    """Frame (4 bars + mullions) and glass pane of a window / balcony door / entrance, in the outer part of the wall."""
    bar, th = 0.06, 0.08
    v0, v1 = v_c - th / 2, v_c + th / 2
    w = u1 - u0
    ms = [_uvz_box(a, d, n, u0, u0 + bar, v0, v1, zb, zt), _uvz_box(a, d, n, u1 - bar, u1, v0, v1, zb, zt),
          _uvz_box(a, d, n, u0 + bar, u1 - bar, v0, v1, zb, zb + bar), _uvz_box(a, d, n, u0 + bar, u1 - bar, v0, v1, zt - bar, zt)]
    nm = 0 if w < 1.9 else (1 if w < 3.0 else 2)                     # sliding sashes of the large balcony doors
    for k in range(1, nm + 1):
        uc = u0 + w * k / (nm + 1)
        ms.append(_uvz_box(a, d, n, uc - bar / 2, uc + bar / 2, v0, v1, zb + bar, zt - bar))
    pane = _uvz_box(a, d, n, u0 + bar, u1 - bar, v_c - 0.01, v_c + 0.01, zb + bar, zt - bar)
    if frame_only:
        return trimesh.util.concatenate(ms), pane
    ms.append(pane)
    return trimesh.util.concatenate(ms)


def _main_door_mesh(a, d, n, u0, u1, zb, zt, v_c: float = 0.15) -> trimesh.Trimesh:
    """Frame, solid timber leaf and vertical pull handle of the main entrance door."""
    bar, th = 0.06, 0.08
    v0, v1 = v_c - th / 2, v_c + th / 2
    ms = [_uvz_box(a, d, n, u0, u0 + bar, v0, v1, zb, zt), _uvz_box(a, d, n, u1 - bar, u1, v0, v1, zb, zt),
          _uvz_box(a, d, n, u0 + bar, u1 - bar, v0, v1, zt - bar, zt),
          _uvz_box(a, d, n, u0 + bar, u1 - bar, v_c - 0.03, v_c + 0.03, zb, zt - bar)]
    uh = u1 - bar - 0.12
    ms.append(_uvz_box(a, d, n, uh - 0.02, uh + 0.02, v_c - 0.09, v_c - 0.05, zb + 0.6, zb + 1.8))
    return trimesh.util.concatenate(ms)


def _wall_assembly(a, b, poly, z0, wall_h, t, ops, placed, top_fn=None, insul: float = 0.0, insul_up: float = 0.0,
                   insul_skip=()) -> dict[str, Any]:
    """External wall segment a-b with its openings cut out: wall mesh (net), lintels and glazing elements."""
    ln, d, n = _seg_frame(a, b, poly)
    top = top_fn and (lambda u: top_fn(a[0] + d[0] * u)) or (lambda u: z0 + wall_h)
    onx, ony = -n[0], -n[1]
    holes, lintels, glazing = [], [], []
    for oi, o in enumerate(OPENINGS["ext"]):
        if o not in ops or oi in placed or (round(o["n"][0]), round(o["n"][1])) != (round(onx), round(ony)):
            continue
        along_x = abs(d[0]) > 0.5
        line = a[1] if along_x else a[0]
        if abs(o["line"] - line) > 0.06:
            continue
        uc = (o["c"] - a[0]) * d[0] if along_x else (o["c"] - a[1]) * d[1]
        u0, u1 = uc - o["w"] / 2, uc + o["w"] / 2
        if u0 < -0.06 or u1 > ln + 0.06:
            continue
        u0, u1 = max(u0, 0.0), min(u1, ln)
        zb = z0 + o["sill"]
        tmin = min(top(u0), top(u1), top((u0 + u1) / 2))
        zt = min(zb + o["h"], tmin - 0.06)
        lh = min(LINTEL_H, tmin - zt)
        lh = lh if lh >= 0.10 else 0.0
        placed.add(oi)
        holes.append((u0, u1, zb, zt))
        if lh > 0:
            ub0, ub1 = max(u0 - LINTEL_BEARING, 0.0), min(u1 + LINTEL_BEARING, ln)
            L = ub1 - ub0
            # the lintel is cast inside the wall: the wall surface runs over it in one plaster (no seam lines on the facade)
            lintels.append((_uvz_box(a, d, n, ub0, ub1, 0.03, t - 0.03, zt, zt + lh), f"Lintel {o['type']} {len(lintels) + 1}", "lintel_@",
                            {"lintel": True, "span_m": round(u1 - u0, 3), "opening": o["type"],
                             "qty_override": {"length_m": round(L, 3), "width_m": LINTEL_B, "depth_m": round(lh, 3), "section_m2": round(LINTEL_B * lh, 4),
                                              "volume_m3": round(LINTEL_B * lh * L, 4)}}))
        typ = o["type"]
        mesh = _glazing_mesh(a, d, n, u0, u1, zb, zt, typ) if typ != "main_door" else None
        hh = zt - zb
        area = round((u1 - u0) * hh, 3)
        label = {"window": "Window", "balcony_door": "Balcony door", "entrance": "Entrance door / glazing", "garage_door": "Garage door (roller shutter)",
                 "main_door": "Main entrance door (timber)"}[typ]
        props = {"opening": typ, "w_m": round(u1 - u0, 3), "h_m": round(hh, 3), "sill_m": round(o["sill"], 3), "orientation": [int(onx), int(ony)],
                 "heated": o.get("sched_id") is not None, "qty_override": {"area_m2": area}}
        if o.get("sched_id"):
            props.update(window_id=o["sched_id"], U=o["U"], qty_override={"area_m2": o.get("sched_area") or area})
        nm_ = f"{label} W{o['sched_id']}" if o.get("sched_id") else label
        if typ == "garage_door":
            glazing.append((mesh, nm_, "door_@", props))
        elif typ == "main_door":
            # entrance assembly as in the renders: one thin black frame over the whole opening, glass side lights left and right,
            # timber door in the middle with wide timber jambs and a long black pull handle
            uc, wd = (u0 + u1) / 2, 0.75
            fb = 0.05
            frame = [_uvz_box(a, d, n, u0, u0 + fb, 0.10, 0.20, zb, zt), _uvz_box(a, d, n, u1 - fb, u1, 0.10, 0.20, zb, zt),
                     _uvz_box(a, d, n, u0, u1, 0.10, 0.20, zt - fb, zt),
                     _uvz_box(a, d, n, uc - wd - fb, uc - wd, 0.10, 0.20, zb, zt), _uvz_box(a, d, n, uc + wd, uc + wd + fb, 0.10, 0.20, zb, zt),
                     _uvz_box(a, d, n, u0 + fb, uc - wd - fb, 0.10, 0.20, zb, zb + 0.03), _uvz_box(a, d, n, uc + wd + fb, u1 - fb, 0.10, 0.20, zb, zb + 0.03)]
            glazing.append((trimesh.util.concatenate(frame), "Main entrance frame", "furniture_doorframe", {"color": "#1d1f21", "visual": True}))
            for k, (ga, gb) in enumerate(((u0 + fb, uc - wd - fb), (uc + wd + fb, u1 - fb))):
                gp = dict(props, opening="entrance", w_m=round(gb - ga, 3), qty_override={"area_m2": round((gb - ga) * hh, 3)})
                glazing.append((_uvz_box(a, d, n, ga, gb, 0.14, 0.16, zb + 0.03, zt - fb), f"Entrance side light {k + 1}", "window_@", gp))
            wood = [_uvz_box(a, d, n, uc - wd, uc - wd + 0.20, 0.08, 0.22, zb, zt - fb), _uvz_box(a, d, n, uc + wd - 0.20, uc + wd, 0.08, 0.22, zb, zt - fb),
                    _uvz_box(a, d, n, uc - wd + 0.20, uc + wd - 0.20, 0.12, 0.18, zb, zt - fb)]
            uh = uc + wd - 0.38
            handle = _uvz_box(a, d, n, uh - 0.02, uh + 0.02, 0.04, 0.08, zb + 0.55, zb + 1.95)
            dp = dict(props, tex="veneer_warm", tex_m=1.2, color="#7a5034", w_m=round(2 * wd, 3), qty_override={"area_m2": round(2 * wd * hh, 3)})
            glazing.append((trimesh.util.concatenate(wood), nm_, "door_@", dp))
            glazing.append((handle, "Main entrance handle", "furniture_doorframe", {"color": "#1d1f21", "visual": True}))
        else:
            # black aluminium frame as its own element (it reads clearly against the white walls, as in the renders), glass pane
            frame_m, pane_m = _glazing_mesh(a, d, n, u0, u1, zb, zt, typ, frame_only=True)
            glazing.append((pane_m, nm_, "window_@", props))
            glazing.append((frame_m, f"{nm_} frame", "furniture_doorframe", {"color": "#1d1f21", "visual": True}))
    meshes = []
    if top_fn is None:
        # one solid per wall: the elevation (rectangle minus the openings) extruded through the wall, so the facade is one
        # continuous surface without joints between pieces
        meshes.append(_grid_wall(a, d, n, ln, z0, z0 + wall_h, t, holes))
        if insul > 0:
            # external insulation (ΘΕΡΜΟΠΡΟΣΟΨΗ of the walls drawing): outside the masonry, over the columns as well, with the same
            # openings; at an outer corner it runs on to close the corner
            def outer_corner(p_, sgn):
                q = Point(p_[0] + sgn * d[0] * 0.05 - n[0] * 0.05, p_[1] + sgn * d[1] * 0.05 - n[1] * 0.05)
                return not poly.buffer(0.01, join_style=2).contains(q)
            e0 = insul if outer_corner(a, -1) else 0.0
            e1 = insul if outer_corner(b, 1) else 0.0
            ai = (a[0] - n[0] * insul - d[0] * e0, a[1] - n[1] * insul - d[1] * e0)
            zt_i = z0 + wall_h + insul_up
            ih = [(h[0] + e0, h[1] + e0, h[2], h[3]) for h in holes] + [(k0 + e0, k1 + e0, z0 - 1.0, zt_i + 1.0) for k0, k1 in insul_skip]
            meshes.append(_grid_wall(ai, d, n, ln + e0 + e1, z0, zt_i, insul, ih))
        return {"wall": trimesh.util.concatenate(meshes), "lintels": lintels, "glazing": glazing}
    for (ua, ub, zl, ta, tb) in _wall_pieces(ln, z0, top, holes):
        if abs(ta - tb) < 1e-6:
            meshes.append(_uvz_box(a, d, n, ua, ub, 0.0, t, zl, ta))
        else:                                                           # sloped top (attic gable): convex quad prism along the wall thickness
            xa, xb = a[0] + d[0] * ua, a[0] + d[0] * ub
            ys = sorted([a[1], a[1] + n[1] * t])
            meshes.append(_prism([(xa, zl), (xb, zl), (xb, tb), (xa, ta)], ys[0], ys[1]))
    return {"wall": trimesh.util.concatenate(meshes), "lintels": lintels, "glazing": glazing}


_PLAN_WALLS: dict[str, Any] = {}


def _plan_walls(st: str):
    """Wall rectangles of storey `st` read from the DXF of the plans (tools/import_plan_walls.py), or None."""
    if "d" not in _PLAN_WALLS:
        p = DATA / "plan_walls.json"
        _PLAN_WALLS["d"] = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"storeys": {}}
    s = _PLAN_WALLS["d"]["storeys"].get(st)
    return s["walls"] if s else None


def _joined_partitions(st: str, rects: list, reach: float = 0.35) -> list[tuple[float, float, float, float]]:
    """Partitions read from the plan stop a few cm short of the walls, columns and other partitions they meet (drawing joints).
    Each free end is extended along the wall axis, up to `reach`, until it touches the next element, so that all walls join."""
    from shapely.geometry import box as _b
    foot = _poly(G[st])
    t_ext = 0.25
    obst = [foot.difference(foot.buffer(-t_ext, join_style=2))]                     # inner band of the external walls
    FR = _frame()
    if FR and st in FR["levels"]:
        obst += [_clean_poly(c["poly"]) for c in FR["levels"][st]["columns"]]
    out = [tuple(r) for r in rects]
    for i, (x0, y0, x1, y1) in enumerate(out):
        others = unary_union(obst + [_b(*r) for j, r in enumerate(out) if j != i])
        along_x = (x1 - x0) >= (y1 - y0)
        for end in (0, 1):
            step, d = 0.005, 0.0
            while d < reach:
                probe = (_b(x1 + d, y0 + 0.005, x1 + d + step, y1 - 0.005) if end else _b(x0 - d - step, y0 + 0.005, x0 - d, y1 - 0.005)) if along_x else \
                        (_b(x0 + 0.005, y1 + d, x1 - 0.005, y1 + d + step) if end else _b(x0 + 0.005, y0 - d - step, x1 - 0.005, y0 - d))
                if probe.intersects(others) and probe.intersection(others).area > 1e-7:
                    break
                d += step
            if 0.0 < d < reach:
                if along_x:
                    x0, x1 = (x0, x1 + d) if end else (x0 - d, x1)
                else:
                    y0, y1 = (y0, y1 + d) if end else (y0 - d, y1)
        out[i] = (round(x0, 4), round(y0, 4), round(x1, 4), round(y1, 4))
    # close the remaining joints (L and T corners where two walls only touch at a point, slits next to columns/external walls):
    # a morphological closing of all walls fills every gap narrower than 2 × 6 cm; door openings are much wider and stay open
    from shapely.geometry import box as _b2
    walls = unary_union([_b2(*r) for r in out])
    solid = unary_union([walls] + obst)
    closed = solid.buffer(0.06, join_style=2, cap_style=3).buffer(-0.06, join_style=2, cap_style=3)
    fill = closed.difference(solid).intersection(walls.buffer(0.07, join_style=2, cap_style=3))
    # L corners: a wall along x and a wall along y whose ends meet only at a point (or a few cm apart) get the corner square
    hor = [r for r in out if (r[2] - r[0]) >= (r[3] - r[1])]
    ver = [r for r in out if (r[2] - r[0]) < (r[3] - r[1])]
    tol = 0.12
    for A in hor:
        for xe in (A[0], A[2]):
            for B in ver:
                if not (B[0] - tol <= xe <= B[2] + tol):
                    continue
                for ye in (B[1], B[3]):
                    if not (A[1] - tol <= ye <= A[3] + tol):
                        continue
                    q = _b2(min(B[0], xe), min(A[1], ye), max(B[2], xe), max(A[3], ye))
                    if q.area > 0.06:
                        continue
                    fill = fill.union(q.difference(walls))
    for g in (fill.geoms if hasattr(fill, "geoms") else [fill]):
        if g.is_empty or g.area < 1e-4 or g.geom_type != "Polygon":
            continue
        for r in _rects_of(g):
            if (r[2] - r[0]) > 0.005 and (r[3] - r[1]) > 0.005:
                out.append(tuple(round(v, 4) for v in r))
    return out


def _straighten(poly, tol: float = 0.09):
    """Rectilinear outline with straight sides: edges along the same side that differ by a few cm (jogs of the drawn hatch)
    are pushed out to the outermost one."""
    from shapely.geometry import LineString
    add_ = []
    c = list(poly.exterior.coords)
    segs = [(a, b) for a, b in zip(c[:-1], c[1:]) if math.dist(a, b) > 1e-6]
    for horiz in (True, False):
        runs = [((a[1] if horiz else a[0]), min(a[0], b[0]) if horiz else min(a[1], b[1]), max(a[0], b[0]) if horiz else max(a[1], b[1]))
                for a, b in segs if (abs(a[1] - b[1]) < 1e-6 if horiz else abs(a[0] - b[0]) < 1e-6)]
        for i, (k1, s1, e1) in enumerate(runs):
            for k2, s2, e2 in runs[i + 1:]:
                if 1e-6 < abs(k1 - k2) <= tol and (abs(e1 - s2) < 0.02 or abs(e2 - s1) < 0.02):
                    lo, hi = min(k1, k2), max(k1, k2)
                    # the short notch between the two runs is filled (outwards)
                    j0, j1 = (e1, s2) if abs(e1 - s2) < 0.02 else (e2, s1)
                    span = (min(s1, s2), max(e1, e2))
                    piece = sbox(span[0], lo, span[1], hi) if horiz else sbox(lo, span[0], hi, span[1])
                    if piece.difference(poly).area < 0.6 * piece.area:     # only fill notches, never add a whole new strip
                        add_.append(piece)
    out = unary_union([poly] + add_) if add_ else poly
    return max(getattr(out, "geoms", [out]), key=lambda g: g.area)


def _glass_gaps(slab, walls, cover, z: float, h: float = 1.05, t: float = 0.03):
    """Frameless glass balustrade along the free edges of a slab: a band 2–5 cm in from the edge (mitred at the corners, so two
    panes meet cleanly), on every edge not taken by a wall, and stopping exactly at the planters / posts / walls it meets."""
    from shapely.geometry import LineString
    wb = walls.boundary.buffer(0.012)
    pieces = []
    for poly in getattr(slab, "geoms", [slab]):
        c = list(poly.exterior.coords)
        for a, b in zip(c[:-1], c[1:]):
            seg = LineString([a, b])
            if seg.length < 0.3:
                continue
            free = seg.difference(wb)
            for piece in getattr(free, "geoms", [free]):
                if not piece.is_empty and piece.geom_type == "LineString" and piece.length >= 0.25:
                    pieces.append(piece.buffer(0.10, cap_style=3, join_style=2))
    if not pieces:
        return None
    strip = slab.buffer(-0.02, join_style=2).difference(slab.buffer(-(0.02 + t), join_style=2))
    region = strip.intersection(unary_union(pieces)).difference(walls)
    if cover:
        region = region.difference(unary_union(cover))
    ms = []
    for g in getattr(region, "geoms", [region]):
        if g.geom_type == "Polygon" and g.area > 0.004:
            ms.append(_slab_mesh(g, z, z + h))
    return trimesh.util.concatenate(ms) if ms else None


def _frame_finish(x0: float, x1: float) -> dict:
    """Colour of the balcony frames as in the renders: white frame on the west wing, grey plaster frame on the east wing."""
    if (x0 + x1) / 2 < W / 2:
        return {"color": "#efebe4"}
    return {"color": "#a4a8ab", "tex": "stucco", "tex_m": 1.5, "tint": "#ffffff"}


def _box_arms(g, c: float = 0.05):
    """Clean rectilinear form of a strip-like shape (planter drawn with plant symbols): the rows / columns of a 5 cm grid that the
    shape fills over more than 1 m make straight arms (each one rectangle); an L becomes two rectangles, a strip one."""
    import shapely
    x0, y0, x1, y1 = g.bounds
    xs, ys = np.arange(x0 + c / 2, x1, c), np.arange(y0 + c / 2, y1, c)
    X, Y = np.meshgrid(xs, ys)
    M = shapely.contains_xy(g.buffer(0.06), X, Y)          # rows = y, cols = x
    rects = []
    rows = np.where(M.sum(1) * c > 1.0)[0]
    cols = np.where(M.sum(0) * c > 1.0)[0]
    for idx, horiz in ((rows, True), (cols, False)):
        if len(idx) == 0:
            continue
        groups = np.split(idx, np.where(np.diff(idx) > 2)[0] + 1)
        for gr in groups:
            if len(gr) * c < 0.2:
                continue
            band = M[gr, :] if horiz else M[:, gr]
            occ = np.where(band.any(0 if horiz else 1))[0]
            if horiz:
                rects.append((xs[occ.min()] - c / 2, ys[gr.min()] - c / 2, xs[occ.max()] + c / 2, ys[gr.max()] + c / 2))
            else:
                rects.append((xs[gr.min()] - c / 2, ys[occ.min()] - c / 2, xs[gr.max()] + c / 2, ys[occ.max()] + c / 2))
    if not rects:
        return g
    # arm thickness: the narrow dimension of each arm, rounded to 5 cm, at least 0.35 m (box wall + soil)
    out = []
    for (a, b, cc, d) in rects:
        w, h = cc - a, d - b
        if w < h:
            out.append(sbox(a, b, a + max(0.35, round(w / c) * c), d) if True else None)
        else:
            out.append(sbox(a, b, cc, b + max(0.35, round(h / c) * c)))
    u = unary_union(out)
    return max(getattr(u, "geoms", [u]), key=lambda q: q.area)


def _deck(st: str) -> dict | None:
    """Cantilevers of a storey from the DXF plan (tools/import_plan_walls.py): floor-hatched deck polygons,
    planters (plant symbols) and the 40x40 posts at the balcony corners (hatched squares)."""
    path = DATA / "plan_walls.json"
    if not path.exists():
        return None
    s = json.loads(path.read_text(encoding="utf-8"))["storeys"].get(st)
    if not s or "deck" not in s:
        return None
    # planters: the outline of the drawn plants is wavy; the box is its rectilinear hull (notches up to 0.6 m closed, sides straight)
    pl = [_box_arms(Polygon(q).buffer(0)) for q in s["planters"]]
    return {"deck": [Polygon(q).buffer(0) for q in s["deck"]], "planters": pl,
            "posts": [tuple(r) for r in s["posts"]], "glass": [Polygon(q).buffer(0) for q in s.get("glass", [])]}


def _uncovered_outer_walls(st: str, pw: list, partitions: list) -> list[tuple]:
    """Walls of the walls drawing that lie on the outline (so they are not partitions) but are not covered by the model's external
    walls, the columns / RC walls or the partitions (user: no wall of the drawing may be missing): the uncovered parts are built as
    masonry. Openings of the external walls count as covered (the band of the external wall is used, not its mesh)."""
    from shapely.geometry import box as _b
    foot = _poly(G[st])
    t_ext = 0.25
    # the external walls as built: one strip per facade segment, from end to end (at an inner corner the two strips do not meet,
    # the corner square is left to the drawing – user: a wall was missing there)
    strips = [LineString([a_, b_]).buffer(t_ext, cap_style=2, join_style=2).intersection(foot) for a_, b_ in _wall_segments(foot)]
    cover = [unary_union(strips)] + [_b(*r) for r in partitions]
    if st in ("first", "second"):
        cover.append(_b(7.25, CORE_FRONT_Y - CORE_FRONT_T - 0.05, 11.05, CORE_FRONT_Y))     # the stairwell front (see above)
        cover = [c.difference(_b(6.95, CORE_FRONT_Y, 11.35, CORE_FRONT_Y + 0.25)) if i == 0 else c for i, c in enumerate(cover)]
    FR = _frame()
    if FR and st in FR["levels"]:
        cover += [_clean_poly(c["poly"]) for c in FR["levels"][st]["columns"]]
    cu = unary_union(cover)
    inner = foot.buffer(-0.32, join_style=2)
    out = []
    for r in pw:
        if inner.contains(Point((r[0] + r[2]) / 2, (r[1] + r[3]) / 2)):
            continue
        rest = _b(*r).difference(cu)
        for g in getattr(rest, "geoms", [rest]):
            if g.is_empty or g.geom_type != "Polygon" or g.area < 0.003:
                continue
            for q in _rects_of(g):
                if min(q[2] - q[0], q[3] - q[1]) >= 0.04 and (q[2] - q[0]) * (q[3] - q[1]) >= 0.003:
                    out.append(tuple(round(v, 4) for v in q))
    if st in ("first", "second"):
        # the piers at the ends of the stairwell front reach the inner face of its window frames (as drawn on the 1st floor)
        for q in ((7.25, CORE_FRONT_Y, 7.35, 8.20), (10.95, CORE_FRONT_Y, 11.05, 8.20)):
            if not any(abs(q[0] - r[0]) < 1e-6 and abs(q[1] - r[1]) < 1e-6 for r in out):
                out.append(q)
    return out


def _interior(add, st: str, z_floor: float, z_next: float, meta: dict) -> None:
    """Interior partitions of the floor plan (one element per storey) with their doors, lintels and the masonry above the doors."""
    rects = OPENINGS["partitions"].get(st, [])
    pw = _plan_walls(st)
    if pw is not None:
        # walls read from the DXF of the plans: the inner ones are partitions (brick); those on/outside the outline are the RC walls
        inner = _poly(G[st]).buffer(-0.32, join_style=2)
        rects = [tuple(r) for r in pw if inner.contains(Point((r[0] + r[2]) / 2, (r[1] + r[3]) / 2))]
    hanging = []
    if st == "basement":
        hanging = [r for r in rects if abs(r[0] - 9.05) < 0.06 and abs(r[2] - 9.25) < 0.06 and r[1] > 15.2]   # 0.20 wall between Δ1 and Δ2
        rects = [r for r in rects if r not in hanging]
    rects = _joined_partitions(st, rects)
    # (1st / 2nd floor: the basement walls outside the outline are the light wells and the cour anglaise, built on their own; the
    # attic stairwell has its own walls)
    outer_fill = _uncovered_outer_walls(st, pw, rects) if pw is not None and st in ("first", "second") else []
    doors = OPENINGS["doors"].get(st, [])
    if not rects and not doors:
        return
    top_flat = z_next - SLAB_T if st != "attic" else z_floor + 2.7
    boxes, face, length, vol_t = [], 0.0, 0.0, []

    def top_at(x0, x1, y):
        return min(top_flat, _roof_under(x0 + 0.05, y), _roof_under(x1 - 0.05, y)) if st == "attic" else top_flat   # up to the soffit

    for (x0, y0, x1, y1) in rects + outer_fill:
        zt = top_at(x0, x1, (y0 + y1) / 2)
        if zt - z_floor < 0.3:
            continue
        ln_, t_ = max(x1 - x0, y1 - y0), min(x1 - x0, y1 - y0)
        for (a0, b0, a1, b1, top) in _wall_boxes_under_stairs(x0, y0, x1, y1, z_floor, zt, st):
            boxes.append(_box_mesh(a0, b0, z_floor, a1, b1, top))
            face += max(a1 - a0, b1 - b0) * (top - z_floor)
        length += ln_
        vol_t.append(t_)
    extra: list[tuple] = []
    for k, dr in enumerate(doors):
        d, r = dr["dir"], dr["r"]
        ow = round(r + 0.04, 3)
        mx, my = dr["mid"]
        along_x = abs(d[0]) > 0.5
        t_w, c_w = 0.10, (my if along_x else mx)
        for sgn in (1, -1):                                              # thickness / axis of the wall that continues beside the door
            px, py = mx + d[0] * sgn * (ow / 2 + 0.08), my + d[1] * sgn * (ow / 2 + 0.08)
            # the wall that continues beside the door must run in the door's direction (not a wall crossing it)
            hit = next((q for q in rects if ((q[2] - q[0]) >= (q[3] - q[1])) == along_x
                        and q[0] - 0.02 <= px <= q[2] + 0.02 and q[1] - 0.08 <= py <= q[3] + 0.08), None)
            if not hit and _frame() and st in _frame()["levels"]:          # or an RC wall/column of the frame beside the door
                for c in _frame()["levels"][st]["columns"]:
                    P = _clean_poly(c["poly"])
                    for q in _rects_of(P):
                        if min(q[2] - q[0], q[3] - q[1]) >= 0.07 and ((q[2] - q[0]) >= (q[3] - q[1])) == along_x \
                                and q[0] - 0.02 <= px <= q[2] + 0.02 and q[1] - 0.08 <= py <= q[3] + 0.08:
                            hit = q
                            break
                    if hit:
                        break
            if hit:
                t_w = max(min(hit[2] - hit[0], hit[3] - hit[1]), 0.08)
                c_w = (hit[1] + hit[3]) / 2 if along_x else (hit[0] + hit[2]) / 2
                break
        if along_x:
            x0, x1, y0, y1 = mx - ow / 2, mx + ow / 2, c_w - t_w / 2, c_w + t_w / 2
        else:
            x0, x1, y0, y1 = c_w - t_w / 2, c_w + t_w / 2, my - ow / 2, my + ow / 2
        zt = top_at(x0, x1, (y0 + y1) / 2)
        # a door under a stair: its leaf stops at the underside of the stair above (landing or flight), with a 5 cm clearance
        h_door = DOOR_H
        for ax0, ay0, ax1, ay1, und in stair_undersides(st):
            if ax0 < x1 and ax1 > x0 and ay0 < y1 and ay1 > y0:
                h_door = min(h_door, round(und - z_floor - 0.05, 3))
        z_h = z_floor + h_door
        lh = LINTEL_H_INT
        # leaf (closed) and 3-sided frame
        fr = 0.04
        leaf_t = 0.045
        if along_x:
            parts = [_box_mesh(x0, c_w - leaf_t / 2, z_floor, x1, c_w + leaf_t / 2, z_h - fr),
                     _box_mesh(x0 - fr, y0, z_floor, x0, y1, z_h), _box_mesh(x1, y0, z_floor, x1 + fr, y1, z_h), _box_mesh(x0 - fr, y0, z_h - fr, x1 + fr, y1, z_h)]
        else:
            parts = [_box_mesh(c_w - leaf_t / 2, y0, z_floor, c_w + leaf_t / 2, y1, z_h - fr),
                     _box_mesh(x0, y0 - fr, z_floor, x1, y0, z_h), _box_mesh(x0, y1, z_floor, x1, y1 + fr, z_h), _box_mesh(x0, y0 - fr, z_h - fr, x1, y1 + fr, z_h)]
        apt = dr["type"] == "apartment_entrance"
        extra.append((trimesh.util.concatenate(parts), ("Apartment entrance door" if apt else "Interior door") + f" {st} {k + 1}", "door_@",
                      {"opening": "apartment_entrance" if apt else "interior_door", "w_m": round(r, 3), "h_m": h_door, "qty_override": {"area_m2": round(r * h_door, 3)}}))
        if zt - z_h > 0.02:
            lh = min(lh, zt - z_h)
            L = ow + 2 * LINTEL_BEARING
            # the lintel sits inside the wall: 1 cm of plaster of the wall runs over both its faces, so the wall reads as one surface
            sk = 0.01
            if along_x:
                lin = _box_mesh(x0, y0 + sk, z_h, x1, y1 - sk, z_h + lh)
                boxes += [_box_mesh(x0, y0, z_h, x1, y0 + sk, z_h + lh), _box_mesh(x0, y1 - sk, z_h, x1, y1, z_h + lh)]
            else:
                lin = _box_mesh(x0 + sk, y0, z_h, x1 - sk, y1, z_h + lh)
                boxes += [_box_mesh(x0, y0, z_h, x0 + sk, y1, z_h + lh), _box_mesh(x1 - sk, y0, z_h, x1, y1, z_h + lh)]
            extra.append((lin, f"Lintel interior door {st} {k + 1}", "lintel_@",
                          {"lintel": True, "span_m": ow, "opening": "interior_door", "color": "#e6dccb", "qty_override": {"length_m": round(L, 3), "width_m": round(t_w, 3), "depth_m": round(lh, 3),
                                                                                                     "section_m2": round(t_w * lh, 4), "volume_m3": round(t_w * lh * L, 4)}}))
            if zt - (z_h + lh) > 0.02:                                   # masonry above the lintel
                boxes.append(_box_mesh(x0, y0, z_h + lh, x1, y1, zt))
                face += ow * (zt - z_h - lh)
                length += ow
    for (x0, y0, x1, y1) in hanging:
        steps = [b for b in stair_undersides(st) if b[1] < y1 and b[3] > y0 and (abs(b[2] - x0) < 0.05 or abs(b[0] - x1) < 0.05)]
        cuts = sorted({y0, y1, *[min(max(v, y0), y1) for b in steps for v in (b[1], b[3])]})
        for a, b_ in zip(cuts[:-1], cuts[1:]):
            m = (a + b_) / 2
            tops = [b[4] + LEVELS["basement"] * 0 for b in steps if b[1] <= m <= b[3]]
            if not tops:
                continue
            # step top = underside + waist + riser: rebuild it from the step list
            zb = max(t for t in _step_tops_at(st, (x0 + x1) / 2, m))
            boxes.append(_box_mesh(x0, a, zb, x1, b_, top_flat))
    if st == "basement":
        # boiler room: brick wall from the soffit of the private stairs up to the ground-floor slab, so the stairs are closed
        # off from the room below (user, 3D check) – along the inner edge of steps 12–16 (y 14.39) and between Δ1/Δ2 (x 9.05–9.25)
        ye, tw = PRIV_DN_Y[0], 0.10
        for side in (1, -1):
            stp, h = _private_stair_steps(z_floor, z_next, side)
            for pts, top in stp:
                xs, ys = [q[0] for q in pts], [q[1] for q in pts]
                zb = max(z_floor, top - h - WAIST)
                if top_flat - zb < 0.05:
                    continue
                if abs(min(ys) - ye) < 0.02:
                    boxes.append(_box_mesh(min(xs), ye - tw, zb, max(xs), ye, top_flat))
                    face += (max(xs) - min(xs)) * (top_flat - zb)
                if side == 1 and abs(max(xs) - PRIV_XE) < 0.02 and min(ys) < PRIV_UP_Y[0]:
                    y0w, y1w = max(min(ys), ye - tw), min(max(ys), PRIV_UP_Y[0])
                    boxes.append(_box_mesh(PRIV_XE, y0w, zb, W - PRIV_XE, y1w, top_flat))
                    face += (y1w - y0w) * (top_flat - zb)
    if boxes:
        t_avg = float(np.mean(vol_t)) if vol_t else 0.1
        add(f"Internal walls {st}", f"intwall_{st}", trimesh.util.concatenate(boxes), internal=True,
            qty_override={"face_area_m2": round(face, 3), "length_m": round(length, 3), "thickness_m": round(t_avg, 3),
                          "height_m": round(face / max(length, 1e-6), 3), "plan_area_m2": round(length * t_avg, 3)})
    for (m, nme, lay, props) in extra:
        add(nme, lay.replace("@", st), m, **props)


def storeys_def() -> list[dict]:
    names = {"basement": ("Υπόγειο", "Basement"), "ground": ("Ισόγειο", "Ground floor"), "first": ("Α' όροφος", "1st floor"),
             "second": ("Β' όροφος", "2nd floor"), "attic": ("Σοφίτα", "Attic")}
    out = []
    for i, st in enumerate(STOREY_ORDER):
        nxt = LEVELS[STOREY_ORDER[i + 1]] if i + 1 < len(STOREY_ORDER) else LEVELS["roof"]
        out.append({"id": f"S{i:02d}", "key": st, "name_el": names[st][0], "name_en": names[st][1], "elevation_m": LEVELS[st],
                    "height_m": round(nxt - LEVELS[st], 2)})
    return out


# ---------------------------------------------------------------- surroundings, ramp, planting, wood cladding (from the renders / elevations)
# Colours of the render materials (3d.mtl and the photo-realistic renders): white stucco, warm-grey balcony frames, wood (planters,
# louvres, gates), anthracite slat fences, grey concrete boundary walls, lawn, light-grey paving, dark-green pines.
REAL = {"wall": "#efebe4", "column": "#efebe4", "beam": "#efebe4", "slab": "#efebe4", "roof": "#6f6a65", "window": "#4d5f6c", "door": "#7a5a3e",
        "railing": "#cfe2ea", "stair": "#d8d3ca", "footing": "#9a9a96", "fence": "#3a3d40", "site": "#86a364", "pergola": "#8a6242", "vegetation": "#4f7a34"}
C = {"wood": "#8a6242", "wood_dark": "#6e4b30", "frame": "#8f8378", "white": "#f3f1ec", "anthracite": "#33373b", "concrete": "#8e8c87",
     "paving": "#c9c7c1", "ramp": "#5d5f61", "lawn": "#86a364", "hedge": "#3f6b2c", "plants": "#5c8f3a", "pine": "#355a2a", "trunk": "#5a4433", "marble": "#202224"}
RAMP_X = (18.70, 22.30)                       # ramp along the east side, from the street gate down to the garage door (east wall, x = 18.30)
RAMP_Y = (-5.40, 3.90)                        # sloping part; flat at the gate (y < -5.40) and on the landing (y > 3.90)
LANDING_Y = (3.90, 10.60)


def _hexa(pts) -> trimesh.Trimesh:
    return trimesh.convex.convex_hull(np.array(pts, float))


def _ramp_mesh(x0, x1, ya, yb, za, zb, t=0.25) -> trimesh.Trimesh:
    return _hexa([(x0, ya, za), (x1, ya, za), (x0, yb, zb), (x1, yb, zb), (x0, ya, za - t), (x1, ya, za - t), (x0, yb, zb - t), (x1, yb, zb - t)])


def _clip_convex(pts, x0=None, x1=None, y0=None, y1=None):
    from shapely.geometry import box as _b
    P = Polygon(pts).intersection(_b(-1e3 if x0 is None else x0, -1e3 if y0 is None else y0, 1e3 if x1 is None else x1, 1e3 if y1 is None else y1))
    return [tuple(c) for c in list(P.exterior.coords)[:-1]] if not P.is_empty and P.area > 0.01 else None


REAL_RAMP = (18.25, 23.30, 15.60)
PLOT_X = (-3.2, 23.3)            # ramp + landing of the real (Rhino) model: x from, x to, y end of the landing


def _real_site_plate() -> trimesh.Trimesh:
    """Base plate under the real (Rhino) surroundings, open over the basement ramp (street level → garage door) and over the
    cours anglaises, so that both are visible instead of being covered. Built from convex pieces (no triangulation engine)."""
    x0, x1, y1 = REAL_RAMP
    holes = [(x0, -1e3, x1, y1), (0.0, 0.0, 18.30, 20.35)] + [(a, b, c, d) for (a, b, c, d) in CA_PITS]
    xs = sorted({PLOT_X[0], PLOT_X[1], *[h[0] for h in holes], *[h[2] for h in holes]})
    pieces = []
    for xa, xb in zip(xs[:-1], xs[1:]):
        if xb - xa < 1e-3:
            continue
        xm = (xa + xb) / 2
        cut = sorted((h[1], h[3]) for h in holes if h[0] < xm < h[2])
        ylo = -1e3
        for (ha, hb) in cut + [(1e3, 1e3)]:
            if ha <= ylo + 1e-3:                               # overlapping openings: nothing left between them
                ylo = max(ylo, hb)
                continue
            pc = _clip_convex(PLOT, x0=xa, x1=xb, y0=ylo, y1=ha)
            if pc:
                pieces.append(pc)
            ylo = max(ylo, hb)
    return trimesh.util.concatenate([_convex_plate(pc, -1.60, -1.30) for pc in pieces])


def site_plate() -> trimesh.Trimesh:
    """Site ground over the plot with an opening for the basement ramp (convex pieces, no triangulation engine needed)."""
    x0, x1 = RAMP_X[0] - 0.2, RAMP_X[1] + 0.2
    pieces = [_clip_convex(PLOT, x1=x0), _clip_convex(PLOT, x0=x1), _clip_convex(PLOT, x0=x0, x1=x1, y0=LANDING_Y[1] + 0.2)]
    return trimesh.util.concatenate([_convex_plate(pc, -0.30, -0.02) for pc in pieces if pc])


def _pine(x, y, h=9.0, r=2.4) -> tuple[trimesh.Trimesh, trimesh.Trimesh]:
    trunk = trimesh.creation.cylinder(radius=0.18, height=h * 0.55, sections=8)
    trunk.apply_translation((x, y, h * 0.275))
    crown = trimesh.creation.icosphere(subdivisions=1, radius=1.0)
    crown.apply_scale((r, r, h * 0.22))
    crown.apply_translation((x, y, h * 0.72))
    return trunk, crown


def landscape_parts() -> list[dict]:
    """Parts of the surroundings. Layer 'land_<kind>_...' fixes the element kind; props carry the colour and the cost key."""
    out: list[dict] = []

    def add(name, kind, mesh, color, key=None, measure=None, **props):
        pr = {"color": color, **props}
        if key:
            pr["landscape"] = key
            pr["measure"] = measure
        out.append({"name": name, "layer": f"land_{kind}_{name}", "mesh": mesh, "props": pr})

    ys = PLOT[0][1]                                                   # street line (y = -6.99)
    zb = LEVELS["basement"]
    # ---- ramp to the basement: gate apron, slope, landing in front of the garage door, side retaining walls
    add("Ramp apron", "site", _box_mesh(RAMP_X[0], ys, -0.27, RAMP_X[1], RAMP_Y[0], -0.02), C["ramp"], "ramp_m2", "plan")
    add("Basement ramp", "site", _ramp_mesh(RAMP_X[0], RAMP_X[1], RAMP_Y[0], RAMP_Y[1], -0.02, zb), C["ramp"], "ramp_m2", "slope")
    add("Ramp landing", "site", _box_mesh(18.30, LANDING_Y[0], zb - 0.25, RAMP_X[1], LANDING_Y[1], zb), C["ramp"], "ramp_m2", "plan")
    xw0, xw1 = RAMP_X[1], RAMP_X[1] + 0.25
    add("Ramp retaining wall east", "wall", _box_mesh(xw0, RAMP_Y[0], zb - 0.25, xw1, LANDING_Y[1] + 0.25, 0.9), C["concrete"], "ramp_wall_m2", "face")
    add("Ramp retaining wall end", "wall", _box_mesh(18.30, LANDING_Y[1], zb - 0.25, xw1, LANDING_Y[1] + 0.25, 0.0), C["concrete"], "ramp_wall_m2", "face")
    add("Ramp curb west", "wall", _box_mesh(RAMP_X[0] - 0.20, RAMP_Y[0], -0.30, RAMP_X[0], LANDING_Y[0], 0.45), C["concrete"], "ramp_wall_m2", "face")
    # ---- street front: white low wall + anthracite vertical slats, entrance canopy with wooden door and black marble, wooden garage gate
    gate_x = (RAMP_X[0] - 0.1, RAMP_X[1] + 0.1)
    ent_x = (7.55, 10.95)
    for xa, xb in ((PLOT[0][0], ent_x[0]), (ent_x[1], gate_x[0] - 0.45)):
        add(f"Street wall {xa:.0f}", "wall", _box_mesh(xa, ys, -0.02, xb, ys + 0.25, 0.60), C["white"], "fence_wall_m", "length")
        add(f"Street fence slats {xa:.0f}", "fence", _box_mesh(xa, ys + 0.08, 0.60, xb, ys + 0.13, 1.80), C["anthracite"])
    for xp in (gate_x[0] - 0.45, gate_x[1]):
        add(f"Gate pillar {xp:.1f}", "wall", _box_mesh(xp, ys - 0.05, -0.02, xp + 0.45, ys + 0.40, 2.10), C["concrete"], "fence_wall_m", "length")
    add("Garage sliding gate", "door", _box_mesh(gate_x[0], ys + 0.10, 0.0, gate_x[1], ys + 0.16, 1.95), C["wood"], "gate_garage", "count")
    add("Entrance canopy", "pergola", trimesh.util.concatenate([_box_mesh(ent_x[0], ys, -0.02, ent_x[0] + 0.30, ys + 2.2, 2.80), _box_mesh(ent_x[1] - 0.30, ys, -0.02, ent_x[1], ys + 2.2, 2.80),
                                                               _box_mesh(ent_x[0], ys, 2.50, ent_x[1], ys + 2.2, 2.80)]), C["white"], "entrance_canopy", "count")
    add("Pedestrian gate", "door", _box_mesh(ent_x[0] + 0.35, ys + 0.10, 0.0, ent_x[0] + 1.85, ys + 0.16, 2.10), C["wood"], "gate_pedestrian", "count")
    add("Marble panel letterboxes", "wall", _box_mesh(ent_x[0] + 1.95, ys + 0.05, 0.0, ent_x[1] - 0.35, ys + 0.30, 2.10), C["marble"], "marble_m2", "face_x")
    # ---- side and back boundary walls (grey concrete)
    ring = PLOT + [PLOT[0]]
    for i, (a, b) in enumerate(zip(ring[:-1], ring[1:])):
        if i == 3:                                                    # D → A is the street side
            continue
        add(f"Boundary wall {i}", "fence", _oriented_box(a, b, -0.02, 1.50, 0.20), C["concrete"])
    # ---- front gardens: paved path and patios, lawn, hedges along the fence, slat screens between the gardens and the path
    add("Entrance path", "site", _box_mesh(ent_x[0] + 0.3, ys + 0.3, -0.02, ent_x[1] - 0.3, 5.25, 0.03), C["paving"])
    for xa, xb in ((0.0, 7.25), (11.05, 18.30)):
        add(f"Patio {xa:.0f}", "site", _box_mesh(xa, 1.25, -0.02, xb, 5.25, 0.03), C["paving"])
        add(f"Lawn front {xa:.0f}", "site", _box_mesh(xa if xa > 1 else PLOT[0][0] + 0.25, ys + 1.0, -0.02, xb if xb < 18 else RAMP_X[0] - 0.25, 1.25, 0.02), C["lawn"])
        add(f"Hedge front {xa:.0f}", "vegetation", _box_mesh(xa if xa > 1 else PLOT[0][0] + 0.3, ys + 0.35, 0.0, xb if xb < 18 else RAMP_X[0] - 0.3, ys + 1.0, 1.10), C["hedge"], "hedge_m", "length")
    for xs in (ent_x[0] - 0.05, ent_x[1]):
        add(f"Garden screen {xs:.1f}", "fence", _box_mesh(xs, ys + 1.0, 0.0, xs + 0.05, 5.25, 1.60), C["anthracite"])
    add("Lawn back", "site", _box_mesh(-2.8, 20.6, -0.02, 22.4, 29.5, 0.02), C["lawn"])
    add("Hedge back", "vegetation", _box_mesh(-2.6, 29.6, 0.0, 22.2, 30.3, 1.40), C["hedge"], "hedge_m", "length")
    add("Lawn west", "site", _box_mesh(-2.9, -5.0, -0.02, -0.2, 20.6, 0.02), C["lawn"])
    # ---- pine trees around the building (as in the renders)
    for i, (x, y, hh) in enumerate([(-1.8, -3.5, 9.0), (-1.9, 17.5, 10.0), (2.0, 25.5, 11.0), (9.0, 27.0, 9.5), (16.5, 25.0, 10.5), (21.0, 24.0, 9.0), (0.5, 2.0, 7.5), (15.5, 0.8, 7.0)]):
        tr, cr = _pine(x, y, hh)
        add(f"Pine trunk {i + 1}", "vegetation", tr, C["trunk"], "trees", "count")
        add(f"Pine crown {i + 1}", "vegetation", cr, C["pine"])
    # ---- balconies: wooden planters with plants on the front edges, balcony frames, wood louvres and the wooden strip of the stairwell
    for st, (xa, xb), y_front in (("first", (-1.1, 7.25), 3.903), ("second", (11.05, 19.40), 3.281)):
        z = LEVELS[st]
        add(f"Planter {st}", "pergola", _box_mesh(xa + 0.15, y_front, z, xb - 0.15, y_front + 0.45, z + 0.60), C["wood"], "planter_m", "length")
        add(f"Planter plants {st}", "vegetation", _box_mesh(xa + 0.25, y_front + 0.05, z + 0.60, xb - 0.25, y_front + 0.40, z + 1.00), C["plants"])
    zf, zs, zt = LEVELS["first"], LEVELS["second"], LEVELS["attic"]
    for name, (xa, xb), (ya, yb), (z0, z1), col in (("Balcony frame east", (11.05, 19.40), (3.281, 5.25), (zf - 0.45, zt - 0.10), C["frame"]),
                                                     ("Balcony frame west", (-1.10, 7.25), (3.903, 5.25), (zs - 0.30, zt - 0.10), C["white"])):
        tt = 0.35
        frame = trimesh.util.concatenate([_box_mesh(xa, ya, z0, xa + tt, yb, z1), _box_mesh(xb - tt, ya, z0, xb, yb, z1), _box_mesh(xa, ya, z1 - tt, xb, yb, z1)])
        add(name, "wall", frame, col, "frame_m3", "volume")
    for name, (xa, xb), y, (z0, z1) in (("Wood louvres west 1", (-1.10, -1.06), (5.25, 6.75), (zs, zs + 2.6)), ("Wood louvres east 1", (19.36, 19.40), (5.25, 6.75), (zf, zf + 2.6))):
        add(name, "pergola", _box_mesh(xa, y[0], z0, xb, y[1], z1), C["wood"], "wood_cladding_m2", "face")
    add("Wood cladding stairwell ground-first", "pergola", _box_mesh(8.25, 6.80, 0.0, 10.05, 6.84, LEVELS["second"]), C["wood_dark"], "wood_cladding_m2", "face_x")
    add("Wood cladding stairwell second", "pergola", _box_mesh(8.25, 5.20, LEVELS["second"], 10.05, 5.24, LEVELS["attic"]), C["wood_dark"], "wood_cladding_m2", "face_x")
    return out


def skeleton_parts(elements: list[dict], meshes: dict[str, trimesh.Trimesh]) -> tuple[list[dict], dict[str, trimesh.Trimesh]]:
    """The load-bearing frame for the "Σκελετός" view (user): columns, beams, RC walls and slabs from the user's Rhino 7 frame model
    (app/data/skeleton_rhino.npz, made by tools/import_skeleton.py), completed with what that file does not hold, taken from the
    model: foundation (raft and foundation beams), stairs, the walls of the cour anglaise, and the attic and roof above the attic
    floor slab. The Rhino levels are kept: the foundation sits 5 cm lower and the attic and roof 15 cm lower than in the model, so
    the frame closes without gaps. Visual only: the quantities stay with the model elements."""
    path = DATA / "skeleton_rhino.npz"
    if not path.exists():
        return [], {}
    d = np.load(path)
    V, F = d["V"].astype(np.float64), d["F"].astype(np.int64)
    out, sk = [], {}
    rh_cols_attic = []
    SID = {d_["key"]: d_["id"] for d_ in storeys_def()}
    attic = SID["attic"]
    # the walls drawing of the user is the reference for the outline of columns / RC walls (user): the Rhino members keep their look,
    # but a Rhino column or RC wall is cut to the drawn outline it stands on, the parts of a drawn outline Rhino does not cover are
    # added, and a beam off its columns by a few cm is set on their line
    pwj = json.loads((DATA / "plan_walls.json").read_text(encoding="utf-8")).get("storeys", {}) if (DATA / "plan_walls.json").exists() else {}
    # with the RC walls drawn only as a hatch (perimeter walls of the basement and of its light wells, user)
    dxf = {k_: [Polygon(c).buffer(0) for c in v_.get("columns", []) + v_.get("rc_hatch", [])] for k_, v_ in pwj.items()}
    items = json.loads(str(d["index"]))
    zr: dict[str, list] = {}
    for it in items:
        if it["kind"] in ("column", "wall"):
            b = np.array(it["bounds"])
            zr.setdefault(it["storey"], []).append((b[0][2], b[1][2]))
    rh_sec: dict = {}
    for k, it in enumerate(items):
        sid = f"SK{k + 1:04d}"
        m = trimesh.Trimesh(V[it["v0"]:it["v0"] + it["nv"]], F[it["f0"]:it["f0"] + it["nf"]] - it["v0"], process=False)
        b = np.array(it["bounds"])
        if it["kind"] == "beam" and b[1][2] - b[0][2] < 0.3:
            it = dict(it, kind="slab", name=it["name"].replace("Beam", "Slab"))   # a 20 cm plate (cantilever balcony slab), not a beam
        if it["kind"] == "slab":
            # the Rhino file has the slabs as separate panels between the beams, with gaps between them (user): the floor slabs
            # are taken whole from the model (outline of the storey, stair and lift openings), see below
            continue
        ds = dxf.get(it["storey"], [])
        if it["kind"] in ("column", "wall") and ds:
            rect = sbox(b[0][0], b[0][1], b[1][0], b[1][1])
            hit = [gi for gi, g in enumerate(ds) if g.intersection(rect).area > 0.3 * min(rect.area, g.area)]
            if hit:                                                # replaced by the drawn outline (built below, same height)
                for gi in hit:
                    rh_sec.setdefault((it["storey"], gi), []).append((b[0][2], b[1][2]))
                continue
        if it["kind"] == "beam" and ds:
            # a beam whose width sits up to 3 cm off the column it bears on is moved onto the column line
            h = (b[1][0] - b[0][0]) >= (b[1][1] - b[0][1])
            lo, hi = (b[0][1], b[1][1]) if h else (b[0][0], b[1][0])
            for g in ds:
                gb = g.bounds
                ends = (sbox(b[0][0] - 0.05, b[0][1], b[0][0] + 0.05, b[1][1]), sbox(b[1][0] - 0.05, b[0][1], b[1][0] + 0.05, b[1][1])) if h else \
                        (sbox(b[0][0], b[0][1] - 0.05, b[1][0], b[0][1] + 0.05), sbox(b[0][0], b[1][1] - 0.05, b[1][0], b[1][1] + 0.05))
                if not any(e_.intersection(g).area > 0.3 * e_.area for e_ in ends):
                    continue
                c0, c1 = (gb[1], gb[3]) if h else (gb[0], gb[2])
                sh = (c0 - lo) if 0 < c0 - lo <= 0.03 else ((c1 - hi) if -0.03 <= c1 - hi < 0 else 0.0)
                if sh:
                    m = m.copy()
                    m.apply_translation((0, sh, 0) if h else (sh, 0, 0))
                break
            bb = m.bounds                                          # both side faces on the 5 cm grid of the drawing
            ax_i = 1 if h else 0
            f0, f1 = bb[0][ax_i], bb[1][ax_i]
            t0, t1 = round(f0 / 0.05) * 0.05, round(f1 / 0.05) * 0.05
            if t1 > t0 and max(abs(t0 - f0), abs(t1 - f1)) <= 0.025 and (abs(t0 - f0) > 1e-4 or abs(t1 - f1) > 1e-4):
                m = m.copy()
                v_ = m.vertices.copy()
                v_[:, ax_i] = t0 + (v_[:, ax_i] - f0) * (t1 - t0) / (f1 - f0)
                m.vertices = v_
        if it["kind"] == "column" and it["storey"] == "attic":
            b = np.array(it["bounds"])
            rh_cols_attic.append((sid, (b[0][:2] + b[1][:2]) / 2))
        out.append({"id": sid, "name": it["name"], "kind": it["kind"], "storey": SID[it["storey"]], "material": "concrete",
                    "volume_m3": it["volume_m3"], "source": "Rhino σκελετός"})
        sk[sid] = m
    # the drawn columns / RC walls, as prisms over the height of the Rhino members they replace (or of the storey's Rhino columns)
    for st_k, ds in dxf.items():
        if st_k not in zr or st_k not in SID:
            continue
        z0m, z1m = float(np.median([a_ for a_, _ in zr[st_k]])), float(np.median([b_ for _, b_ in zr[st_k]]))
        for gi, g in enumerate(ds):
            if g.is_empty or g.geom_type != "Polygon" or g.area < 0.005:
                continue
            zz = rh_sec.get((st_k, gi))
            z0_, z1_ = (min(a_ for a_, _ in zz), max(b_ for _, b_ in zz)) if zz else (z0m, z1m)
            gb = g.bounds
            kind = "column" if max(gb[2] - gb[0], gb[3] - gb[1]) < 1.3 and min(gb[2] - gb[0], gb[3] - gb[1]) < 0.7 and g.area < 0.6 else "wall"
            sid = f"SKD-{st_k}-{gi + 1}"
            out.append({"id": sid, "name": f"{'Column' if kind == 'column' else 'RC wall'} {st_k} D{gi + 1}", "kind": kind, "storey": SID[st_k],
                        "material": "concrete", "volume_m3": round(g.area * (z1_ - z0_), 3), "source": "σχέδιο τοιχοποιίας (περίγραμμα) · ύψος από το Rhino"})
            sk[sid] = _slab_mesh(g, z0_, z1_)
            if st_k == "attic" and kind == "column":
                rh_cols_attic.append((sid, np.array(g.centroid.coords[0])))
    structural = ("footing", "column", "beam", "slab", "roof", "stair", "wall")
    ours_attic_cols = []
    for e in elements:
        nm, kind, st = e["name"], e["kind"], e.get("storey")
        if kind not in structural or (e.get("layer") or "").startswith("land_") or e["id"] not in meshes:
            continue
        if e.get("material") != "concrete" or nm.startswith(("Lintel", "Frame band")):
            continue
        dz = None
        if kind == "footing":
            dz = -0.05
        elif kind == "wall" and nm.startswith("Cour anglaise"):
            continue                                           # its walls come from the drawing (hatched RC walls of the basement)
        elif kind == "stair" or nm.startswith("Cour anglaise"):
            dz = 0.0
        elif nm.startswith("Roof slab pitched"):
            dz = -0.20                                         # its eaves rest on the flat roof slab (5 cm gap in the model)
        elif kind == "roof" or st == attic:
            dz = -0.15
        elif kind == "slab" and nm.startswith("Floor slab"):
            dz = 0.0                                           # one slab per floor, at the Rhino level (same as the model)
        if dz is None:
            continue
        m = meshes[e["id"]].copy()
        if kind == "column" and st == attic:
            b = m.bounds
            ours_attic_cols.append((b[0][:2] + b[1][:2]) / 2)
        m.apply_translation((0, 0, dz))
        out.append({"id": e["id"], "name": nm, "kind": "slab" if kind == "roof" else kind, "storey": st, "material": "concrete",
                    "volume_m3": round(float(e["qty"].get("volume_m3") or 0), 3), "source": "μοντέλο"})
        sk[e["id"]] = m
    # the short attic posts of the Rhino file stand where the model carries a full attic column up to the roof: the model's wins
    drop = {sid for sid, c in rh_cols_attic if any(np.hypot(*(c - o)) < 0.45 for o in ours_attic_cols)}
    out = [o for o in out if o["id"] not in drop]
    for sid in drop:
        sk.pop(sid)
    return out, sk


def real_parts() -> list[dict]:
    """Surroundings, planting, timber cladding, planters and timber doors from the real Rhino model (app/data/real3d.npz, made by
    tools/import_real3d.py from the light export of 3d.3dm), in the local frame. Empty when the file is missing."""
    path = DATA / "real3d.npz"
    if not path.exists():
        return []
    d = np.load(path)
    V, F = d["V"].astype(np.float64), d["F"].astype(np.int64)
    out = []
    for i, it in enumerate(json.loads(str(d["index"]))):
        if it["layer"] != "khpos":                                 # the building itself is modelled from the DXF; Rhino only for the outside (user)
            continue
        if it["kind"] == "vegetation":                             # the exported leaves are thinned out: dense trees and shrubs are rebuilt below
            continue
        f = F[it["f0"]:it["f0"] + it["nf"]] - it["v0"]
        Vi = V[it["v0"]:it["v0"] + it["nv"]]
        if it["kind"] == "site":                                   # the garden surface is open over the cours anglaises
            c = Vi[f].mean(axis=1)
            inside = np.zeros(len(f), bool)
            for (x0, y0, x1, y1) in CA_PITS:
                inside |= (c[:, 0] > x0) & (c[:, 0] < x1) & (c[:, 1] > y0) & (c[:, 1] < y1) & (c[:, 2] > LEVELS["basement"] + 0.5)
            f = f[~inside]
        c = Vi[f].mean(axis=1)
        drop = np.zeros(len(f), bool)
        if "Iron_Blurry" in it["material"]:                       # railing across the end of the old ramp landing (now garden ΑΧ4/ΑΧ5)
            drop |= (c[:, 0] > 18.4) & (c[:, 1] > 15.3) & (c[:, 1] < 15.5)
        if "granite" in it["material"]:                           # slab at the west end of the fountain: rebuilt below without the part over the water
            drop |= (c[:, 0] > -3.07) & (c[:, 0] < -0.11) & (c[:, 1] > -2.29) & (c[:, 1] < -1.53)
        if "granite" in it["material"]:                           # the path that turned right in front of the pool (user): planting instead
            drop |= (c[:, 0] > -1.72) & (c[:, 1] > -4.05) & (c[:, 1] < -2.85) & (c[:, 2] < -0.3)
        if "Soil" in it["material"]:                              # Rhino soil inside the garden (own levels): replaced by the levelled plates
            drop |= (c[:, 1] > -0.1) | ((c[:, 0] > -1.8) & (c[:, 0] < 7.45) & (c[:, 1] > -5.85) & (c[:, 1] < -3.0)) | ((c[:, 0] > 11.0) & (c[:, 1] > -5.4)) | ((c[:, 0] > -0.2) & (c[:, 0] < 7.3) & (c[:, 1] > -1.7) & (c[:, 2] > -0.5))
        if "Grass_A" in it["material"]:                           # Rhino grass inside ΑΧ6 and by the fountain: replaced by the levelled plates
            drop |= ((c[:, 0] > 11.0) & (c[:, 1] > -5.4) & (c[:, 1] < 0.0)) | ((c[:, 0] > -1.5) & (c[:, 0] < 7.3) & (c[:, 1] > -1.7) & (c[:, 1] < 0.0))
        if "Grass_A" in it["material"]:                           # the Rhino grass behind the front yards: replaced by the lawns of the DXF
            drop |= (c[:, 1] > -0.1) & (c[:, 0] > -3.2) & (c[:, 0] < 23.3)
        if "Waves" in it["material"]:                             # the basin water of the export (pieces at two shades): one water surface below
            drop |= c[:, 2] < 0.2
        if "Grass_A" in it["material"]:                           # grass patches left under the old slab, inside the fountain basin
            drop |= (c[:, 0] > -1.70) & (c[:, 0] < 0.0) & (c[:, 1] > -3.10) & (c[:, 1] < -1.50)
        if "Grass_A" in it["material"] or "Soil" in it["material"]:  # outside the plot (own sloping levels): one lawn at street level instead
            out_plot = (c[:, 0] < -3.18) | (c[:, 0] > 22.95) | (c[:, 1] > 33.18 - (c[:, 0] + 3.2) * 0.1662)
            drop |= out_plot | ((c[:, 1] < -6.25) & (c[:, 2] > -1.0))
        if any(k_ in it["material"] for k_ in ("granite", "Concrete_Flooring", "Soil", "SKU0039")):   # entrance path: rebuilt from the user's image
            drop |= (c[:, 0] > 6.98) & (c[:, 0] < 11.10) & (c[:, 1] > -3.25) & (c[:, 1] < 6.9) & (c[:, 2] > -1.0) & (c[:, 2] < 3.0)
        if "SKU0039" in it["material"]:                           # black end wall of the pool beside the west path (user)
            drop |= (c[:, 0] < -1.6) & (c[:, 1] > -3.15) & (c[:, 1] < -1.5)
        f = f[~drop]
        m = trimesh.Trimesh(Vi, f, process=False)
        if "Soil" in it["material"]:                               # the soil beds of the export are lawns in the renders
            it = dict(it, color="#6f8f4a")
        pr = {"color": it["color"], "source": "Rhino 3d.3dm", "rhino_layer": it["layer"], "rhino_material": it["material"], "landscape": "visual", "measure": "count"}
        if it["kind"] == "pergola" and it["layer"] != "khpos":
            pr.update(landscape="wood_cladding_m2", measure="half_area")        # timber planks of the facades: both faces of each plank in the mesh
        nm = re.sub(r"[^\w.-]+", "_", it["material"]).strip("_")[:40]
        out.append({"name": f"real {it['kind']} {it['layer']} {nm} {i}", "layer": f"land_{it['kind']}_real_{i}", "mesh": m, "props": pr})
    return out + _vegetation(d, V, [p["mesh"] for p in out if p["layer"].startswith("land_site_real")])


def _bldg_outline():
    """Plan of the building with all its cantilevers (for keeping the planting out of it)."""
    polys = [_poly(G[st]) for st in STOREY_ORDER]
    for st in ("first", "second"):
        dk = _deck(st)
        if dk:
            polys += dk["deck"] + dk["planters"] + [sbox(*r) for r in dk["posts"]]
    return unary_union(polys).buffer(0.05)


def _vegetation(d, V, ground_meshes=()) -> list[dict]:
    """Trees and shrubs at the places of the Rhino planting, rebuilt dense: every tree crown found in the leaf cloud gets a trunk and a
    layered crown, every patch of low planting gets round shrubs side by side (hedges); foliage texture on all of them."""
    from scipy import ndimage
    idx = json.loads(str(d["index"]))
    P = np.vstack([V[it["v0"]:it["v0"] + it["nv"]] for it in idx if it["layer"] in ("khpos", "ισογειο") and it["kind"] == "vegetation"]).astype(np.float64)
    out: list[dict] = []
    rng = np.random.default_rng(11)
    global BLDG
    BLDG = _bldg_outline()
    leaf = dict(color="#4f7a34", tex="foliage", tex_m=0.9, source="Rhino 3d.3dm (θέσεις)", landscape="visual", measure="count")
    # --- trees: crowns are the local maxima of the height of the tall leaves (1 m cells, 5 m neighbourhood)
    Q = P[P[:, 2] > 2.6]
    c = 1.0
    x0, y0 = np.floor(Q[:, 0].min()), np.floor(Q[:, 1].min())
    ix, iy = ((Q[:, 0] - x0) / c).astype(int), ((Q[:, 1] - y0) / c).astype(int)
    Z = np.zeros((ix.max() + 1, iy.max() + 1)); np.maximum.at(Z, (ix, iy), Q[:, 2])
    Cn = np.zeros_like(Z); np.add.at(Cn, (ix, iy), 1)
    peaks = np.argwhere((Z == ndimage.maximum_filter(Z, size=5)) & (Z > 0) & (Cn > 20))
    trees: list[tuple[float, float, float]] = []
    for k, (i, j) in enumerate(peaks):
        cx, cy = x0 + (i + 0.5) * c, y0 + (j + 0.5) * c
        near = Q[(abs(Q[:, 0] - cx) < 3) & (abs(Q[:, 1] - cy) < 3)]
        if len(near) < 500:
            continue
        top, base = float(Z[i, j]), float(near[:, 2].min())
        r = float(min(3.0, np.percentile(np.hypot(near[:, 0] - cx, near[:, 1] - cy), 85)))
        # stand on the real ground of the Rhino site (ray straight down), not on the lowest leaf
        g = None
        for gm in ground_meshes:
            try:
                hit, _, _ = gm.ray.intersects_location([[cx, cy, 50.0]], [[0, 0, -1.0]])
            except Exception:
                hit = []
            for h in hit:
                g = h[2] if g is None else max(g, h[2])
        if g is None:
            g = LEVELS["ground"] - 0.15
        if not PLOT_OUT.contains(Point(cx, cy)):
            g = OUT_Z                                          # outside the plot: the levelled ground at street level
        # keep the crown out of the building: its radius stops 0.3 m short of the walls and cantilevers; a tree that would stand
        # inside them is dropped
        if abs(cx + 1.5) < 0.6 and abs(cy + 5.5) < 0.6:          # the tree at the front west corner: into the soil of the corner (user)
            cx, cy, g = -2.40, -5.15, -0.60
        dist = BLDG.distance(Point(cx, cy))
        if dist < 1.0:
            continue
        r = min(r, dist - 0.3)
        if top - g < 3.0:
            continue
        base = max(base, g + 1.8)
        trees.append((cx, cy, r))
        trunk = trimesh.creation.cylinder(radius=0.16, height=top - g - 0.5, sections=10)
        trunk.apply_translation((cx, cy, g + (top - g - 0.5) / 2))
        out.append({"name": f"Tree trunk {k + 1}", "layer": "land_vegetation_trunk", "mesh": trunk, "props": {"color": "#5a4330", "landscape": "visual", "measure": "count"}})
        # natural crown: many foliage clumps scattered in the crown volume (umbrella pines of the renders: wide, flat-topped,
        # denser at the top), in two shades; a few branches from the trunk up into the crown
        h_c = top - base
        clumps = ([], [])
        for t in range(int(26 + r * 8)):
            u = rng.uniform(0, 2 * np.pi)
            rad = r * np.sqrt(rng.uniform(0.0, 1.0)) * 0.85
            zf = rng.uniform(0.25, 1.0) ** 0.6
            zc = base + 0.4 + zf * (h_c - 1.2)
            rr = rng.uniform(0.55, 1.05) * (0.7 + 0.3 * zf) * min(1.0, r / 2.4)
            bb = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
            bb.apply_scale((rr * rng.uniform(1.0, 1.4), rr * rng.uniform(1.0, 1.4), rr * rng.uniform(0.55, 0.8)))
            bb.apply_translation((cx + rad * np.cos(u), cy + rad * np.sin(u), zc))
            clumps[t % 2].append(bb)
        for t in range(4):                                         # branches
            u = t * np.pi / 2 + rng.uniform(-0.4, 0.4)
            p0 = np.array([cx, cy, base + 0.3 + 0.35 * t])
            p1 = p0 + np.array([np.cos(u) * r * 0.6, np.sin(u) * r * 0.6, h_c * 0.45])
            out_b = trimesh.creation.cylinder(radius=0.06, segment=[p0, p1], sections=6)
            out.append({"name": f"Tree branch {k + 1}.{t + 1}", "layer": "land_vegetation_trunk", "mesh": out_b,
                        "props": {"color": "#5a4330", "landscape": "visual", "measure": "count"}})
        out.append({"name": f"Tree crown {k + 1}", "layer": "land_vegetation_crown", "mesh": trimesh.util.concatenate(clumps[0]),
                    "props": dict(leaf, measure="count", landscape="trees")})
        out.append({"name": f"Tree foliage {k + 1}", "layer": "land_vegetation_crown2", "mesh": trimesh.util.concatenate(clumps[1]),
                    "props": dict(leaf, color="#3f6a2c", tint="#b9d39c", landscape="visual")})
    # --- shrubs and hedges: round bushes on a 0.6 m grid wherever the low planting is
    L_ = P[P[:, 2] <= 2.6]
    for cx, cy, r in trees:                                    # the low part of the tree crowns is not a shrub
        L_ = L_[np.hypot(L_[:, 0] - cx, L_[:, 1] - cy) > r * 0.95]
    c = 0.6
    x0, y0 = np.floor(L_[:, 0].min()), np.floor(L_[:, 1].min())
    ix, iy = ((L_[:, 0] - x0) / c).astype(int), ((L_[:, 1] - y0) / c).astype(int)
    Cn = np.zeros((ix.max() + 1, iy.max() + 1)); np.add.at(Cn, (ix, iy), 1)
    Zt = np.full(Cn.shape, -1e9); np.maximum.at(Zt, (ix, iy), L_[:, 2])
    Zb = np.full(Cn.shape, 1e9); np.minimum.at(Zb, (ix, iy), L_[:, 2])
    lab, nlab = ndimage.label(Cn >= 8)
    for k in range(1, nlab + 1):
        cells = np.argwhere(lab == k)
        if len(cells) < 2:
            continue
        bs = []
        for i, j in cells:
            if BLDG.contains(Point(x0 + (i + 0.5) * c, y0 + (j + 0.5) * c)):
                continue                                       # no shrub inside the building
            px, py = x0 + (i + 0.5) * c, y0 + (j + 0.5) * c
            if 0.0 < px < YARD_W_FENCE[0] and 0.7 < py < 5.3:
                continue                                       # west yard: open lawn and tiles, the hedge stays along the street
            if 7.0 < px < 11.3 and -3.25 < py < 6.9:
                continue                                       # entrance path: its own planters (user's image)
            if (-1.3 < px < 7.2 and -1.7 < py < 0.2) or (-1.8 < px < 7.2 and -5.0 < py < -3.0):
                continue                                       # strip between the pool and the west yard: paved path with planting rows (user)
            zb, zt = Zb[i, j], Zt[i, j]
            h = max(0.5, zt - zb)
            b = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
            b.apply_scale((0.42 * rng.uniform(0.9, 1.15), 0.42 * rng.uniform(0.9, 1.15), h / 2 * 1.05))
            b.apply_translation((x0 + (i + 0.5) * c + rng.uniform(-0.08, 0.08), y0 + (j + 0.5) * c + rng.uniform(-0.08, 0.08), zb + h / 2))
            bs.append(b)
        if not bs:
            continue
        out.append({"name": f"Shrubs {k}", "layer": "land_vegetation_shrub", "mesh": trimesh.util.concatenate(bs),
                    "props": dict(leaf, color="#56803a", tex_m=0.7, measure="count", landscape="visual")})
    return out


def _aabb_gap(a, b) -> tuple[float, int, float]:
    """Separation of two axis-aligned boxes: (largest gap, axis, signed shift that closes it). Negative gap = they overlap."""
    best = (-1e9, 0, 0.0)
    for ax in range(3):
        g1 = b[0][ax] - a[1][ax]                     # b beyond a
        g2 = a[0][ax] - b[1][ax]                     # a beyond b
        g, sh = (g1, g1) if g1 >= g2 else (g2, -g2)
        if g > best[0]:
            best = (g, ax, sh)
    return best


def connect_real_parts(parts: list[dict], tol: float = 0.02, snap: float = 0.40) -> list[dict]:
    """Pieces of the Rhino model that do not touch the building (exported without their fixings) are connected to it:
    a gap up to `snap` is closed by moving the piece onto the nearest element; the timber pergola of the roof terrace,
    whose posts and bearers are not in the export, gets steel bearers on posts standing on the balcony frames.
    Returns the added support members; the moved pieces carry the property `snapped_m`."""
    solid = [p for p in parts if not p["layer"].startswith("land_vegetation") and p["layer"] not in ("site", "excavation")]
    boxes = [(p, p["mesh"].bounds) for p in solid]
    added: list[dict] = []
    for p in parts:
        if not p["layer"].startswith("land_") or "_real_" not in p["layer"] or p["layer"].startswith(("land_vegetation", "land_site")):
            continue
        bb = p["mesh"].bounds
        cand = [(_aabb_gap(bb, ob), q) for q, ob in boxes if q is not p]
        (gap, ax, shift), q = min(cand, key=lambda c: c[0][0])
        if gap <= tol:
            # boxes touch, but the piece may still hover over a slab or the ground: measure the clear drop under its base
            drop = _drop_clearance(p["mesh"], [(qq, ob) for qq, ob in boxes if qq is not p])
            if drop is None or drop < 0.08 or drop > snap:          # a few cm under cladding fixed to a wall is normal; only hovering pieces move
                continue
            gap, ax, shift = drop, 2, -drop
        if gap <= snap:
            t = [0.0, 0.0, 0.0]
            t[ax] = shift - math.copysign(0.002, shift) if abs(shift) > 0.004 else shift
            p["mesh"] = p["mesh"].copy(); p["mesh"].apply_translation(t)
            p["props"]["snapped_m"] = round(abs(t[ax]), 3)
            continue
        if p["props"].get("rhino_layer") == "doma" and "pergola" in p["layer"]:
            added += _terrace_pergola_supports(p["mesh"], boxes)
    return added


def _drop_clearance(mesh: trimesh.Trimesh, boxes) -> float | None:
    """Smallest vertical clearance between the base of `mesh` and the surfaces right under it (None: nothing under it)."""
    V = mesh.vertices
    zmin = V[:, 2].min()
    pts = V[V[:, 2] <= zmin + 0.01][:, :2]
    if not len(pts):
        return None
    pts = np.unique(np.round(pts, 3), axis=0)
    best = None
    for q, ob in boxes:
        if ob[1][2] > zmin + 0.01 or ob[1][0] < pts[:, 0].min() or ob[0][0] > pts[:, 0].max() or ob[1][1] < pts[:, 1].min() or ob[0][1] > pts[:, 1].max():
            if not (ob[0][2] <= zmin + 0.01 and ob[1][0] >= pts[:, 0].min() and ob[0][0] <= pts[:, 0].max() and ob[1][1] >= pts[:, 1].min() and ob[0][1] <= pts[:, 1].max()):
                continue
        T = q["mesh"].triangles
        a, b, c = T[:, 0], T[:, 1], T[:, 2]
        v0, v1 = b[:, :2] - a[:, :2], c[:, :2] - a[:, :2]
        den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        ok = np.abs(den) > 1e-9
        a, v0, v1, den, b, c = a[ok], v0[ok], v1[ok], den[ok], b[ok], c[ok]
        for x, y in pts:
            wx, wy = x - a[:, 0], y - a[:, 1]
            u = (wx * v1[:, 1] - v1[:, 0] * wy) / den
            v = (v0[:, 0] * wy - wx * v0[:, 1]) / den
            inside = (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6)
            if not inside.any():
                continue
            z = a[inside, 2] + u[inside] * (b[inside, 2] - a[inside, 2]) + v[inside] * (c[inside, 2] - a[inside, 2])
            z = z[z <= zmin + 0.005]
            if len(z):
                d = float(zmin - z.max())
                best = d if best is None else min(best, d)
    return best


def _terrace_pergola_supports(mesh: trimesh.Trimesh, boxes) -> list[dict]:
    """Two steel bearers (100x200) along the pergola under its slats and steel posts (120x120) down to whatever is below
    (balcony frame or slab), at most ~3.6 m apart; posts only where there is something to stand on."""
    (x0, y0, z0), (x1, y1, z1) = mesh.bounds
    bw, bh, pw = 0.10, 0.20, 0.12
    lines = [y0 + 0.30, y1 - 0.12]                                  # bearer axes (slats overhang the front bearer)
    out = []
    for yl in lines:
        out.append({"name": "Pergola steel bearer (support)", "layer": "land_pergola_support", "mesh": _box_mesh(x0 + 0.05, yl - bw / 2, z0 - bh, x1 - 0.05, yl + bw / 2, z0),
                    "props": {"color": "#3d4043", "landscape": "visual", "measure": "count", "added_support": True}})
    n = max(2, math.ceil((x1 - x0) / 3.6) + 1)
    xs = [x0 + 0.15 + i * ((x1 - x0) - 0.30) / (n - 1) for i in range(n)]
    for yl in lines:
        for x in xs:
            top = z0 - bh
            below = [ob[1][2] for q, ob in boxes if ob[0][0] <= x <= ob[1][0] and ob[0][1] <= yl <= ob[1][1] and ob[1][2] <= top - 0.3]
            if not below:
                continue
            zb = max(below)
            if top - zb > 4.0:
                continue
            out.append({"name": "Pergola steel post (support)", "layer": "land_pergola_support",
                        "mesh": _box_mesh(x - pw / 2, yl - pw / 2, zb, x + pw / 2, yl + pw / 2, top),
                        "props": {"color": "#3d4043", "landscape": "visual", "measure": "count", "added_support": True}})
    return out


def landscape_quantities(parts: list[dict]) -> dict[str, float]:
    """Cost quantities of the surroundings (ramp, gates, hedges, trees, planters, frames…) from the parts of landscape_parts()."""
    q: dict[str, float] = {}
    for p in parts:
        k, m = p["props"].get("landscape"), p["props"].get("measure")
        if not k:
            continue
        (x0, y0, z0), (x1, y1, z1) = p["mesh"].bounds
        dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
        v = {"plan": dx * dy, "slope": dx * (dy ** 2 + dz ** 2) ** 0.5, "face": max(dx, dy) * dz, "face_x": dx * dz, "length": max(dx, dy), "count": 1.0,
             "volume": float(abs(p["mesh"].volume))}.get(m, 0.0)
        q[k] = q.get(k, 0.0) + v
    return {k: round(v, 3) for k, v in q.items()}



# ---------------------------------------------------------------- exclusive uses (ΑΧ1–ΑΧ6) and ground-level layout of their DXF
def _ax_label(poly, building) -> dict[str, Any]:
    """Where to write the code of an exclusive-use area on a plan: inside its open part, upright when it is a narrow strip."""
    g = Polygon(poly).buffer(0).difference(building.buffer(0.3))
    g = max(getattr(g, "geoms", [g]), key=lambda q: q.area)
    core = next((g.buffer(-b) for b in (2.0, 1.2, 0.6) if not g.buffer(-b).is_empty), g)
    core = max(getattr(core, "geoms", [core]), key=lambda q: q.area)
    pt = core.centroid if core.contains(core.centroid) else core.representative_point()
    x0, y0, x1, y1 = g.bounds
    return {"label": [round(pt.x, 2), round(pt.y, 2)], "upright": (x1 - x0) < 3.0 and (y1 - y0) > 2 * (x1 - x0)}


def exclusive_use() -> dict[str, Any]:
    """Exclusive-use areas, planting and paving of the exclusive-use diagram (app/data/exclusive_use.json, made by
    tools/import_exclusive_use.py), in the local frame. Empty dict when the file is missing."""
    path = DATA / "exclusive_use.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _ear_clip(pts: list[tuple[float, float]]) -> list[tuple[int, int, int]]:
    """Triangles of a simple polygon (ear clipping, counter-clockwise input)."""
    idx = list(range(len(pts)))
    tris = []

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= -1e-12 and cross(b, c, p) >= -1e-12 and cross(c, a, p) >= -1e-12
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        n = len(idx)
        for k in range(n):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % n]
            a, b, c = pts[i0], pts[i1], pts[i2]
            if cross(a, b, c) <= 1e-12:
                continue
            if any(inside(pts[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2))
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        tris.append(tuple(idx))
    return tris


def _poly_plate(poly, z0: float, z1: float, cell: float = 2.0) -> trimesh.Trimesh | None:
    """Thin plate of any polygon (concave, skewed edges, holes) as one welded surface: constrained Delaunay triangles of the whole
    polygon (shapely ≥ 2.1), so a lawn or a paving reads as one piece without seams; older shapely: grid pieces by ear clipping."""
    from shapely.geometry import box as _b
    from shapely.geometry.polygon import orient
    if poly is None or poly.is_empty:
        return None
    meshes = []
    for pg in getattr(poly, "geoms", [poly]):
        if pg.geom_type != "Polygon" or pg.area < 1e-4:
            continue
        pg = orient(pg.simplify(0.0), 1.0)
        tri_fn = getattr(__import__("shapely"), "constrained_delaunay_triangles", None)
        if tri_fn is None:                                       # fallback: grid pieces
            x0, y0, x1, y1 = pg.bounds
            for gx in np.arange(x0, x1, cell):
                for gy in np.arange(y0, y1, cell):
                    piece = pg.intersection(_b(gx, gy, gx + cell, gy + cell))
                    for pc in getattr(piece, "geoms", [piece]):
                        if pc.geom_type == "Polygon" and pc.area > 1e-4 and not pc.interiors:
                            q = list(orient(pc.simplify(0.0), 1.0).exterior.coords)[:-1]
                            n = len(q)
                            tris = _ear_clip(q)
                            v = [(x, y, z0) for x, y in q] + [(x, y, z1) for x, y in q]
                            f = [(n + a, n + b, n + c) for a, b, c in tris] + [(c, b, a) for a, b, c in tris]
                            meshes.append(trimesh.Trimesh(np.array(v, float), np.array(f), process=False))
            continue
        tris = [t for t in tri_fn(pg).geoms if pg.buffer(1e-6).contains(t)]
        key: dict[tuple[float, float], int] = {}
        pts: list[tuple[float, float]] = []

        def vid(x, y):
            k = (round(x, 6), round(y, 6))
            if k not in key:
                key[k] = len(pts)
                pts.append((x, y))
            return key[k]
        faces = []
        for t in tris:
            a, b, c = [vid(x, y) for x, y in list(t.exterior.coords)[:3]]
            (ax_, ay_), (bx_, by_), (cx_, cy_) = pts[a], pts[b], pts[c]
            if (bx_ - ax_) * (cy_ - ay_) - (by_ - ay_) * (cx_ - ax_) < 0:
                b, c = c, b
            faces.append((a, b, c))
        n = len(pts)
        rings = [pg.exterior] + list(pg.interiors)
        side = []
        for ring in rings:
            cs = list(ring.coords)
            for (xa, ya), (xb, yb) in zip(cs[:-1], cs[1:]):
                i, j = vid(xa, ya), vid(xb, yb)
                side.append((i, j))
        n = len(pts)
        v = [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
        f = [(n + a, n + b, n + c) for a, b, c in faces] + [(c, b, a) for a, b, c in faces]
        for i, j in side:
            f += [(i, j, n + j), (i, n + j, n + i)]
        meshes.append(trimesh.Trimesh(np.array(v, float), np.array(f), process=False))
    return trimesh.util.concatenate(meshes) if meshes else None


def _slat_fence(a, b, z0: float, h: float = 1.60, pitch: float = 0.10, w: float = 0.04) -> trimesh.Trimesh:
    """Black vertical-slat fence along a-b (same as the fences of the front gardens): slats every 10 cm and a top rail."""
    ln = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / ln, (b[1] - a[1]) / ln
    ms = []
    for t in np.arange(0.02, ln - w, pitch):
        p = (a[0] + ux * t, a[1] + uy * t)
        q = (a[0] + ux * (t + w), a[1] + uy * (t + w))
        ms.append(_oriented_box(p, q, z0, h, w))
    ms.append(_oriented_box(a, b, z0 + h - 0.04, 0.04, w + 0.02))
    return trimesh.util.concatenate(ms)


def exclusive_use_parts() -> tuple[list[dict], float]:
    """Ground-level layout from the exclusive-use DXF (user: what is not drawn as planting is paving): lawns where it draws them,
    paving on the rest of the exclusive uses and along the boundary, the strips ΑΧ4/ΑΧ5 at garden level (the ramp landing in front
    of the garage door ends at them, with a retaining wall and a parapet), the tree that the boundary path curves round, and black
    slat fences on the common borders of neighbouring exclusive uses and on the open sides of ΑΧ1 and ΑΧ6.
    Returns the parts and the fence length (m)."""
    d = exclusive_use()
    if not d:
        return [], 0.0
    out: list[dict] = []
    foot = _poly(G["ground"]).buffer(0.10, join_style=2)
    pits = unary_union([sbox(a, b_, c, e) for (a, b_, c, e) in CA_PITS])
    areas = {a["id"]: Polygon(a["poly"]).buffer(0) for a in d["areas"]}
    owner = {a["id"]: a["owner"] for a in d["areas"]}
    # inside the boundary walls of the Rhino model (west wall inner face x = -3.00, back wall from (-3.12, 32.97) to (23.17, 28.80),
    # east wall x = 22.77): nothing of the layout runs past them
    site_in = Polygon([(-3.00, -5.80), (-3.00, 32.95), (22.77, 28.85), (22.77, -5.80)])
    grass = unary_union([Polygon(q).buffer(0) for q in d["lawn"]])

    def add(name, kind, mesh, **pr):
        if mesh is not None:
            out.append({"name": name, "layer": f"land_{kind}_ax_{len(out)}", "mesh": mesh, "props": {"source": "Διάγραμμα αποκλειστικών χρήσεων (DXF)", **pr}})
    # ΑΧ4/ΑΧ5: the Rhino landing of the ramp runs on at basement level under them; here they are at garden level
    strips = unary_union([areas["ΑΧ4"], areas["ΑΧ5"]])
    sx0, sy0, sx1, _ = strips.bounds
    zb = LEVELS["basement"]
    add("Garden fill ΑΧ4–ΑΧ5", "wall", _box_mesh(18.30, sy0 + 0.25, zb - 0.30, sx1 - 0.02, 15.70, -0.06), color="#a3a19c")
    add("Retaining wall ΑΧ4–ΑΧ5 (ramp landing)", "wall", _box_mesh(18.30, sy0, zb - 0.30, sx1 - 0.02, sy0 + 0.25, 1.00), color="#a3a19c",
        landscape="ramp_wall_m2", measure="face_x")
    lawn = grass.intersection(site_in).difference(foot).difference(pits)
    # path along the back boundary wall, 0.80 m wide (user)
    bl = LineString([(-3.00, 32.95), (22.77, 28.85)])
    o1, o2 = bl.offset_curve(0.80), bl.offset_curve(-0.80)
    oc = o1 if site_in.contains(o1.interpolate(0.5, normalized=True)) else o2
    back_path = Polygon(list(bl.coords) + list(oc.coords)[::-1] if oc is o2 else list(bl.coords) + list(oc.coords)[::-1]).buffer(0)
    back_path = back_path.buffer(0.3, join_style=2).intersection(site_in).intersection(
        Polygon(list(bl.coords) + list(oc.coords)[::-1]).buffer(0)) if False else back_path.intersection(site_in)
    grass = grass.difference(back_path)
    lawn = lawn.difference(back_path)
    wedge = sbox(-1.80, 9.0, -0.05, 10.60)                   # the end of the lawn strip by the cour anglaise, in front of the hedge: paved (user)
    lawn = lawn.difference(wedge)
    filled = []
    for k in ("ΑΧ2", "ΑΧ3"):                                 # slivers between the hatches of the DXF become lawn too (no lines in the grass)
        free = areas[k].intersection(site_in).difference(foot).difference(pits).difference(grass)
        small = [q for q in getattr(free, "geoms", [free]) if q.area < 2.0]
        filled += small
    lawn = unary_union([lawn] + filled).buffer(0.02, join_style=2).buffer(-0.02, join_style=2).intersection(site_in).difference(foot).difference(pits)
    grass = unary_union([grass] + filled)
    # one lawn for the whole garden (no seams between the exclusive uses), 5 mm under the paving and running 3 cm beneath its edges,
    # so lawn and paving always meet without a line; the share of each exclusive use is kept in its properties (7D)
    lawn_all = lawn.buffer(0.03, join_style=2).difference(back_path.buffer(-0.03)).intersection(site_in).difference(_poly(G["ground"])).difference(pits).difference(wedge)
    shares = {k: round(lawn.intersection(g).area, 2) for k, g in areas.items() if lawn.intersection(g).area > 0.5}
    add("Lawn back garden", "site", _poly_plate(lawn_all, -0.05, GARDEN_Z - 0.005), color="#6f8f4a", tex="grass", tex_m=1.5,
        exclusive_use="|".join(shares), area_m2=round(lawn.area, 2), lawn_by_exclusive_use=shares)
    # paving of the exclusive uses where the DXF draws no planting: by the house at the back (ΑΧ2, ΑΧ3), the strips ΑΧ4/ΑΧ5, the side
    # of ΑΧ1 along the west wall of the house and the front part of ΑΧ6 (the yards on the basement roof carry their stone tiles already)
    slab_yards = sbox(0.0, -0.05, 18.30, 5.30)
    ax1_pave = Polygon()
    for k in ("ΑΧ1", "ΑΧ2", "ΑΧ3", "ΑΧ4", "ΑΧ5", "ΑΧ6"):
        pc = areas[k].intersection(site_in).difference(grass).difference(foot).difference(pits).difference(slab_yards).difference(back_path)
        z_top = GARDEN_Z
        if k == "ΑΧ1":
            pc = pc.intersection(sbox(-5, -1.45, 0.0, 20))            # beside the house only; the pool and its planting stay in front
        if k == "ΑΧ6":
            pc = pc.intersection(sbox(11.07, -10, 18.30, 20))         # between the fence of the entrance path and the wall of the ramp
        if k == "ΑΧ1":
            ax1_pave = pc                                             # merged below with the boundary paving into one surface
            continue
        if pc.area > 0.3:
            add(f"Paving {k} ({owner[k]})", "site", _poly_plate(pc, z_top - 0.07, z_top), color="#c9c7c1", tex="tile_light", tex_m=1.2,
                exclusive_use=k, owner=owner[k], area_m2=round(pc.area, 2))
    # common paving along the west and back walls, carried straight on to the street wall (user) as one raised strip
    paving = unary_union([Polygon(q).buffer(0) for q in d["paving"]]).intersection(sbox(-10, -0.05, 40, 40))
    paving = paving.intersection(site_in).difference(foot).difference(pits)
    west = unary_union([paving, ax1_pave, sbox(-3.00, -5.80, -1.76, -0.05), sbox(-3.00, -0.05, 0.0, 10.60), back_path]).buffer(0.01, join_style=2).buffer(-0.01, join_style=2)
    west = west.intersection(site_in).difference(foot).difference(pits)
    west_soil = sbox(-3.00, -5.80, -1.76, -4.35)                   # corner left of the end of the pool path: soil at lawn level (user)
    west = west.difference(sbox(-3.00, -5.80, -1.76, -2.55))      # the pool path runs on to the wall and climbs 3 steps to this paving
    add("Paving west side and along the boundary", "site", _poly_plate(west, -0.05, 0.02), color="#c9c7c1", tex="tile_light", tex_m=1.2,
        area_m2=round(west.area, 2), exclusive_use="ΑΧ1", owner=owner["ΑΧ1"])
    add("Paving along the boundary, front (base)", "site", _box_mesh(-3.00, -2.55, -0.85, -1.76, -0.05, -0.05), color="#c9c7c1")
    add("Soil bed west corner", "site", _poly_plate(west_soil, -0.85, -0.60), color="#6e5640", tex="soil", tex_m=1.5)
    # 3 steps (user) at the west end of the pool path, up towards the house to the boundary paving: risers 20.7 cm, treads 30 cm
    for i_, zt_ in enumerate((-0.60 + 0.207, -0.60 + 0.414)):
        add(f"Step pool path {i_ + 1}", "site", _box_mesh(-3.00, -3.15 + 0.30 * i_, -0.85, -1.76, -2.85 + 0.30 * i_, zt_),
            color="#c9c7c1", tex="tile_light", tex_m=1.2)
    # strip between the pool and the west yard (user): paved path between two planting rows
    add("Paving between pool and yard", "site", _poly_plate(sbox(-1.30, -1.05, 7.20, -0.55), -0.30, GARDEN_Z), color="#c9c7c1", tex="tile_light", tex_m=1.2)
    add("Planting between pool and yard", "site", _poly_plate(unary_union([sbox(-1.30, -1.55, 7.20, -1.05), sbox(-1.30, -0.55, 7.20, -0.05)]), -0.30, GARDEN_Z),
        color="#6f8f4a", tex="grass", tex_m=1.5)
    rng_b = np.random.default_rng(5)
    rows = []
    for yy in (-1.30, -0.30):
        for xx in np.arange(-1.0, 6.9, 0.45):
            b = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
            rr = rng_b.uniform(0.24, 0.30)
            b.apply_scale((rr, rr, rr * 1.25))
            b.apply_translation((xx + rng_b.uniform(-0.05, 0.05), yy, rr * 1.1))
            rows.append(b)
    for yy in (-4.78, -3.20):                                # both sides of the 1.20 m path in front of the pool (user)
        for xx in np.arange(-1.45, 7.0, 0.40):
            b = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
            rr = rng_b.uniform(0.22, 0.27)
            b.apply_scale((rr, rr, rr * 1.4)); b.apply_translation((xx + rng_b.uniform(-0.04, 0.04), yy, -0.58 + rr * 1.3))
            rows.append(b)
    for xx in np.arange(11.6, 17.4, 0.45):                   # ΑΧ6: a row along the street fence, inside the yard (user)
        b = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
        rr = rng_b.uniform(0.26, 0.32)
        b.apply_scale((rr, rr, rr * 1.25)); b.apply_translation((xx + rng_b.uniform(-0.05, 0.05), -4.95, 0.08 + rr * 1.15))
        rows.append(b)
    for yy in np.arange(-1.0, 0.1, 0.45):                    # ΑΧ6: the planting along the ramp runs on to the fence
        b = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
        b.apply_scale((0.32, 0.32, 0.42)); b.apply_translation((17.85, yy, 0.40))
        rows.append(b)
    add("Planting rows (bushes)", "vegetation", trimesh.util.concatenate(rows), color="#4f7a34", tex="foliage", tex_m=0.9, landscape="visual", measure="count")
    # planting bed in front of the pool where the path turned right (user): up to the rim, so the pool wall does not show
    # everything else of the garden at the same level, so no ground of other levels shows between the plates
    covered = [p_["mesh"] for p_ in out if p_["layer"].startswith("land_site")]
    cov = []
    for m_ in covered:
        tops = m_.triangles[m_.face_normals[:, 2] > 0.9]
        cov += [Polygon(t[:, :2]).buffer(0.005) for t in tops if Polygon(t[:, :2]).area > 1e-6]
    base = site_in.intersection(sbox(-3.0, -0.05, 22.77, 40)).difference(_poly(G["ground"])).difference(pits)
    for ex_ in (sbox(18.25, -10, 22.9, 10.55), sbox(0.0, -0.05, 18.30, 5.30), sbox(7.0, -10, 11.1, 5.3)):
        base = base.difference(ex_)
    base = base.difference(unary_union(cov)).buffer(-0.004, join_style=2)       # drop the hairlines, then run 2 cm under the neighbours
    base = base.buffer(0.024, join_style=2).intersection(site_in).difference(pits)
    base = unary_union([g_ for g_ in getattr(base, "geoms", [base]) if g_.area > 0.02])
    if not base.is_empty:
        add("Paving garden (remaining)", "site", _poly_plate(base, -0.05, GARDEN_Z - 0.003), color="#c9c7c1", tex="tile_light", tex_m=1.2,
            area_m2=round(base.area, 2))
    # path in front of the pool (user): 1.20 m wide, at the level of the entrance path and joined to it, planting beds on both sides
    add("Planting bed in front of the pool", "site", _poly_plate(unary_union([sbox(-1.76, -5.80, 7.27, -4.35), sbox(-1.76, -3.15, 7.27, -3.02)]), -0.85, -0.60),
        color="#6f8f4a", tex="grass", tex_m=1.5)
    add("Path in front of the pool", "site", _poly_plate(sbox(-3.00, -4.35, 7.40, -3.15), -0.85, -0.60), color="#c9c7c1", tex="tile_light", tex_m=1.2,
        area_m2=round(10.40 * 1.20, 2))
    # the tree the boundary path curves round (DXF), crown kept off the cantilevers of the house
    for t in d.get("trees", []):
        if t["x"] < -1.9 and 0 < t["y"] < 6:
            rng = np.random.default_rng(7)
            cx, cy, g, top, r = t["x"] - 0.55, t["y"], 0.02, 8.6, 1.0
            trunk = trimesh.creation.cylinder(radius=0.15, segment=[(t["x"], t["y"], g), (cx, cy, top - 1.2)], sections=10)
            add("Tree trunk (DXF)", "vegetation", trunk, color="#5a4330", landscape="visual", measure="count")
            cl = ([], [])
            for q in range(36):
                u = rng.uniform(0, 2 * np.pi)
                rad = r * np.sqrt(rng.uniform(0, 1)) * 0.85
                zf = rng.uniform(0.25, 1.0) ** 0.6
                rr = rng.uniform(0.5, 0.8)
                bb = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
                bb.apply_scale((rr * 1.2, rr * 1.2, rr * 0.7))
                bb.apply_translation((cx + rad * np.cos(u), cy + rad * np.sin(u), top - 2.6 + zf * 2.2))
                cl[q % 2].append(bb)
            leaf = dict(tex="foliage", tex_m=0.9, landscape="visual", measure="count")
            add("Tree crown (DXF)", "vegetation", trimesh.util.concatenate(cl[0]), color="#4f7a34", **dict(leaf, landscape="trees"))
            add("Tree foliage (DXF)", "vegetation", trimesh.util.concatenate(cl[1]), color="#3f6a2c", tint="#b9d39c", **leaf)
    # fences: common borders of neighbouring exclusive uses (not between the paved strip of ΑΧ3 and ΑΧ4, user), the open west side
    # of ΑΧ1 and the side of ΑΧ6 along the ramp
    fence_len = 0.0

    def fence(a_, b_, label):
        nonlocal fence_len
        sg = LineString([a_, b_]).intersection(site_in.buffer(-0.02))
        if sg.is_empty or sg.length < 0.5:
            return
        a_, b_ = sg.coords[0], sg.coords[-1]
        add(f"Slat fence {label}", "fence", _slat_fence(a_, b_, 0.0), color="#2f3336", landscape="fence_m", measure="length", exclusive_use=label)
        fence_len += math.dist(a_, b_)
    # no fences in ΑΧ4/ΑΧ5 (user): the strips stay open, closed by the boundary wall and the parapet over the ramp
    # cour anglaise of ΑΧ1: one uniform stone coping round its three open sides (user), no railings
    cop = sbox(-1.45, 5.98, -0.005, 9.11).difference(sbox(-1.14, 6.29, 0.0, 8.79))
    add("Cour anglaise coping", "site", _poly_plate(cop, 0.10, 0.16), color="#d8d4cc", tex="tile_light", tex_m=1.2)
    add("Slat fence ΑΧ1", "fence", _slat_fence((-0.03, 5.24), (-0.03, 2.95), 0.0), color="#2f3336", landscape="fence_m",
        measure="length", exclusive_use="ΑΧ1")
    fence_len += 2.29
    # decorative fountain (not a pool, user): the stone slab at its west end stops at the water, and the black frame of the
    # fountain closes round that end as well
    add("Stone slab at the fountain", "site", _box_mesh(-3.00, -2.29, -0.20, -1.75, -1.54, GARDEN_Z), color="#b8b6b0", tex="tile_light", tex_m=1.2)
    add("Fountain frame west end", "wall", _box_mesh(-1.75, -3.12, -0.60, -1.65, -1.52, 0.14), color="#2b2d30")
    add("Fountain frame north, west part", "wall", _box_mesh(-1.75, -1.62, -0.30, -0.06, -1.52, 0.14), color="#2b2d30")
    add("Fountain water", "site", _box_mesh(-1.65, -3.00, -0.25, 7.10, -1.62, -0.05), color="#7fb3e0")
    fence((18.20, 0.0), (18.20, 5.25), "ΑΧ6")                # ΑΧ6 along the ramp, from the planting to the house (user)
    return out, round(fence_len, 2)


def site_surround_parts(parts: list[dict]) -> list[dict]:
    """Ground outside the plot (user): one lawn at street level round the boundary walls, wide enough for every tree to stand on
    it, and the whole site filled with soil below street level, so from the sides only soil shows under the road and the lawn."""
    out: list[dict] = []
    xs, ys = [-6.0, 26.5], [-11.0, 33.36]
    for p in parts:
        if p["name"].startswith("Tree trunk"):
            for c_ in p["mesh"].split(only_watertight=False):
                b = c_.bounds
                xs += [b[0][0] - 2.0, b[1][0] + 2.0]
                ys += [b[1][1] + 2.0]
    x0, x1, y1 = min(xs), max(xs), max(ys)
    road = sbox(-6.0, -11.0, 26.5, -6.90)                   # road and pavement of the Rhino site
    land = sbox(x0, -6.90, x1, y1)
    lawn = land.difference(PLOT_OUT).difference(sbox(7.0, -7.0, 11.10, -6.20)).difference(sbox(18.25, -7.0, 22.97, -6.20))
    out.append({"name": "Lawn outside the plot (street level)", "layer": "land_site_surround_0", "mesh": _poly_plate(lawn, OUT_Z - 0.10, OUT_Z),
                "props": {"color": "#6f8f4a", "tex": "grass", "tex_m": 1.5, "landscape": "visual", "source": "περιβάλλων χώρος (οπτικό)"}})
    site = unary_union([road, land])
    z_bot = -4.40
    rim = site.buffer(0.06, join_style=2).difference(site)
    soil = dict(color="#6e5640", tex="soil", tex_m=1.5, landscape="visual", source="περιβάλλων χώρος (οπτικό)")
    for k_, (reg, top) in enumerate(((rim.intersection(sbox(-99, -99, 99, -6.90)), -0.88), (rim.difference(sbox(-99, -99, 99, -6.90)), OUT_Z - 0.003))):
        if not reg.is_empty:
            out.append({"name": f"Soil fill, sides {k_ + 1}", "layer": f"land_site_surround_{k_ + 1}", "mesh": _poly_plate(reg, z_bot, top), "props": dict(soil)})
    out.append({"name": "Soil fill, base", "layer": "land_site_surround_3", "mesh": _poly_plate(site.buffer(0.06, join_style=2), z_bot - 0.05, z_bot),
                "props": dict(soil)})
    return out


def ramp_fill_parts() -> list[dict]:
    """Under the ramp to the basement (Rhino ramp, x 18.30–22.85): solid reinforced concrete (user), from 1 cm under the ramp
    surface down to the foundation level, along the slope and under the landing in front of the garage door."""
    prof = [(-6.25, -0.72), (-5.50, -0.76), (5.75, -2.56), (10.55, -2.56)]
    z_bot = -3.35
    sec = Polygon([(y, z - 0.01) for y, z in prof] + [(10.55, z_bot), (-6.25, z_bot)])
    m = _poly_plate(sec, 18.30, 22.85)
    m = trimesh.Trimesh(m.vertices[:, [2, 0, 1]], m.faces, process=False)
    return [{"name": "Ramp fill, reinforced concrete", "layer": "land_wall_ramp_fill", "mesh": m,
             "props": {"color": "#a3a19c", "material": "Οπλισμένο σκυρόδεμα C25/30", "volume_m3": round(abs(m.volume), 2),
                       "source": "γέμισμα κάτω από τη ράμπα του υπογείου (οπλισμένο σκυρόδεμα)"}}]


def entrance_path_parts() -> list[dict]:
    """Path to the main entrance, copied from the user's image: large light-grey stone slabs, four steps with an anthracite
    nosing band from the lower landing at the gate up to the entrance level, a raised planter with stone coping on each side
    (ornamental grasses and shrubs on the left, a clipped hedge on the right) and the black slat fence behind the left planter.
    Purely visual (exterior)."""
    out: list[dict] = []
    src = "είσοδος: αντιγραφή από την εικόνα του χρήστη (οπτικό)"

    def add(name, kind, mesh, **pr):
        out.append({"name": name, "layer": f"land_{kind}_entrance_{len(out)}", "mesh": mesh, "props": {"source": src, "landscape": "visual", **pr}})
    X0, X1 = 7.27, 11.03                                   # between the boundary fences of the path
    stone = dict(color="#d5d7d8", tex="stone_slab", tex_m=1.2)
    z_low, z_top, n = -0.60, 0.025, 4
    rise = (z_top - z_low) / n
    y_s, tread = -3.25, 0.35
    for i in range(n):                                     # steps: stone tread, anthracite band on the nosing and the riser
        ya, zt = y_s + i * tread, z_low + (i + 1) * rise
        add(f"Entrance step {i + 1}", "site", _box_mesh(X0, ya, z_low - 0.10, X1, ya + tread, zt), **stone)
        add(f"Entrance step {i + 1} nosing", "site", _box_mesh(X0, ya - 0.004, zt - 0.035, X1, ya + 0.05, zt + 0.002), color="#3b3e42")
    y_l = y_s + n * tread                                  # entrance level, up to the door
    add("Entrance path", "site", _box_mesh(X0, y_l, -0.10, X1, 6.85, z_top), **stone)
    zc, yb0, yb1 = 0.47, y_l + 0.30, 3.20                  # raised planters, stone coping 6 cm, soil 7 cm under the coping
    for nm_, (a_, b_) in (("left", (X0 + 0.02, 7.89)), ("right", (10.63, X1 - 0.02))):
        ring = sbox(a_, yb0, b_, yb1).difference(sbox(a_ + 0.06, yb0 + 0.06, b_ - 0.06, yb1 - 0.06))
        add(f"Planter {nm_} coping", "site", _poly_plate(ring, z_top, zc), **stone)
        add(f"Planter {nm_} soil", "site", _box_mesh(a_ + 0.06, yb0 + 0.06, z_top, b_ - 0.06, yb1 - 0.06, zc - 0.07), color="#4a3a2c", tex="soil", tex_m=1.0)
    rng = np.random.default_rng(21)
    zs = zc - 0.07
    tufts, bush_l = [], []                                 # left: ornamental grasses (tufts of thin blades) between rounded shrubs
    for k_, yy in enumerate(np.arange(yb0 + 0.35, yb1 - 0.2, 0.55)):
        cx = 7.58 + rng.uniform(-0.05, 0.05)
        if k_ % 2 == 0:
            for _ in range(22):
                h_ = rng.uniform(0.45, 0.75)
                bl = trimesh.creation.cone(radius=0.018, height=h_, sections=4)
                ang, tilt = rng.uniform(0, 2 * np.pi), rng.uniform(0.15, 0.45)
                bl.apply_transform(trimesh.transformations.rotation_matrix(tilt, (np.cos(ang), np.sin(ang), 0)))
                bl.apply_translation((cx + rng.uniform(-0.06, 0.06), yy + rng.uniform(-0.06, 0.06), zs))
                tufts.append(bl)
        else:
            b = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
            rr = rng.uniform(0.24, 0.30)
            b.apply_scale((rr, rr, rr * 1.15)); b.apply_translation((cx, yy, zs + rr * 0.9))
            bush_l.append(b)
    add("Planter left grasses", "vegetation", trimesh.util.concatenate(tufts), color="#9bb865")
    add("Planter left shrubs", "vegetation", trimesh.util.concatenate(bush_l), color="#4f7a34", tex="foliage", tex_m=0.9)
    bush_r = []                                            # right: clipped hedge of round shrubs
    for yy in np.arange(yb0 + 0.25, yb1 - 0.15, 0.32):
        b = trimesh.creation.icosphere(subdivisions=2, radius=1.0)
        rr = rng.uniform(0.17, 0.21)
        b.apply_scale((rr, rr * 1.3, rr * 2.2)); b.apply_translation((10.82, yy, zs + rr * 1.9))
        bush_r.append(b)
    add("Planter right hedge", "vegetation", trimesh.util.concatenate(bush_r), color="#4a7631", tex="foliage", tex_m=0.9)
    sl = [_box_mesh(7.23, y, z_low - 0.05, 7.27, y + 0.04, 1.80) for y in np.arange(-3.12, 5.20, 0.10)]
    sl.append(_box_mesh(7.22, -3.15, 1.76, 7.28, 5.25, 1.80))   # black slat fence behind the left planter, from the fountain path to the building
    add("Slat fence entrance path west", "fence", trimesh.util.concatenate(sl), color="#2f3336", measure="length")
    sr = [_box_mesh(11.03, y, z_low - 0.05, 11.07, y + 0.04, 1.80) for y in np.arange(-3.12, 5.20, 0.10)]
    sr.append(_box_mesh(11.02, -3.15, 1.76, 11.08, 5.25, 1.80))   # the same fence behind the right planter, towards the east yard
    add("Slat fence entrance path east", "fence", trimesh.util.concatenate(sr), color="#2f3336", measure="length")
    return out


def _plan_section(mesh: trimesh.Trimesh, z: float):
    """Plan section of a solid at height z (shapely), or None."""
    try:
        sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        if sec is None:
            return None
        p2 = sec.to_2D(to_2D=np.eye(4))
        p2 = p2[0] if isinstance(p2, tuple) else p2
        u = unary_union(list(p2.polygons_full))
        return u if not u.is_empty and u.area > 1e-5 else None
    except Exception:
        return None


def _trim_walls_at_columns(parts: list[dict], skin: float = 0.02) -> None:
    """Masonry cannot pass through a column or an RC wall (user): every brick wall (partitions and external walls) is cut back to
    the faces of the columns, RC walls and stairwell / lift walls of its storey, using their real section (L / T / Π). Of the
    external walls only the masonry inside the outline is cut (the external insulation outside it runs over the frame; `skin` keeps
    an outer strip of the masonry if wanted). Box-shaped wall pieces are cut in plan; pieces of other shapes are left as they are."""
    from shapely.geometry import box as _b
    for st in STOREY_ORDER:
        rc = []                                               # (plan section, z0, z1)
        for p_ in parts:
            lay, nm = p_["layer"], p_["name"]
            is_rc = lay == f"column_{st}" or (lay in (f"stair_{st}", f"wall_{st}", f"retwall_{st}") and
                                               (p_["props"].get("material") == "concrete" or nm.startswith(("Stairwell wall", "RC wall", "Retaining wall"))))
            if lay == f"retwall_{st}" and not nm.startswith("Retaining wall"):
                is_rc = False
            if not is_rc:
                continue
            for c in p_["mesh"].split(only_watertight=False):
                b = c.bounds
                if b[1][2] - b[0][2] < 0.5:
                    continue
                g = _plan_section(c, (b[0][2] + b[1][2]) / 2)
                if g is None:
                    g = _b(b[0][0], b[0][1], b[1][0], b[1][1])
                rc.append((g, b[0][2], b[1][2]))
        if not rc:
            continue
        foot = _poly(G[st])
        outer = (foot.boundary.buffer(skin, cap_style=3, join_style=2) if skin > 0 else Polygon()).union(sbox(-50, -50, 80, 80).difference(foot))
        for p_ in parts:
            lay, nm = p_["layer"], p_["name"]
            masonry = lay == f"intwall_{st}" or (lay in (f"wall_{st}", f"retwall_{st}") and not nm.startswith(("RC wall", "Retaining wall"))
                                                   and p_["props"].get("material") != "concrete")
            if not masonry:
                continue
            external = lay != f"intwall_{st}"
            new, cut = [], 0
            for c in p_["mesh"].split(only_watertight=False):
                b = c.bounds
                rect = _b(b[0][0], b[0][1], b[1][0], b[1][1])
                is_box = len(c.vertices) <= 8 or (c.is_watertight and abs(c.volume - rect.area * (b[1][2] - b[0][2])) < 0.02 * max(c.volume, 1e-6))
                hit = [(g, z0, z1) for g, z0, z1 in rc if z0 < b[1][2] - 0.01 and z1 > b[0][2] + 0.01 and g.intersection(rect).area > 1e-5]
                # a wall piece with openings is rectilinear (all faces axis-aligned): it is cut band by band in height
                ortho = bool(len(c.face_normals)) and bool(np.all(np.isclose(np.abs(c.face_normals), 0, atol=1e-4) |
                                                               np.isclose(np.abs(c.face_normals), 1, atol=1e-4)))
                if not hit or not (is_box or ortho):
                    new.append(c)
                    continue
                # bands: the levels of the piece itself and the tops / bottoms of the columns it meets (a column that stops
                # under a beam or a short post cuts the wall only over its own height)
                zs = {round(float(b[0][2]), 4), round(float(b[1][2]), 4)}
                if not is_box:
                    zs |= {round(float(v), 4) for v in c.vertices[:, 2]}
                zs |= {round(float(v), 4) for _, z0, z1 in hit for v in (z0, z1) if b[0][2] < v < b[1][2]}
                zs = sorted(zs)
                pieces, expect, failed, touched = [], 0.0, False, False
                for za, zb in zip(zs[:-1], zs[1:]):
                    if zb - za < 1e-3:
                        continue
                    sec = rect if is_box else _plan_section(c, (za + zb) / 2)
                    if sec is None:
                        failed = True                                   # a band that cannot be read: the piece stays whole
                        break
                    expect += sec.area * (zb - za)
                    band_cut = [g for g, z0, z1 in hit if z0 < zb - 0.005 and z1 > za + 0.005]
                    cutter = unary_union(band_cut) if band_cut else Polygon()
                    if external and not cutter.is_empty:
                        cutter = cutter.difference(outer)
                    if not cutter.is_empty and sec.intersection(cutter).area > 1e-5:
                        touched = True
                    rest = sec.difference(cutter) if not cutter.is_empty else sec
                    for g in getattr(rest, "geoms", [rest]):
                        if g.is_empty or g.area < 1e-5 or g.geom_type != "Polygon":
                            continue
                        for r in _rects_of(g):
                            if (r[2] - r[0]) > 0.003 and (r[3] - r[1]) > 0.003:
                                pieces.append(_box_mesh(r[0], r[1], za, r[2], r[3], zb))
                if not touched:
                    new.append(c)
                    continue
                # the bands must rebuild the whole piece (same volume before the cut), otherwise it stays as it was
                if not is_box and (failed or (c.is_watertight and abs(expect - abs(c.volume)) > 0.01 * abs(c.volume) + 1e-3)):
                    new.append(c)
                    continue
                if not pieces and not is_box:
                    new.append(c)
                    continue
                cut += 1
                new += pieces
            if cut:
                p_["mesh"] = trimesh.util.concatenate(new)
                p_["props"]["cut_at_columns"] = cut


def _seal_wall_slivers(parts: list[dict], gap: float = 0.06) -> None:
    """Small gaps (up to 2 x `gap`, i.e. 12 cm) left between a masonry wall (partition or external wall) and what it meets –
    another wall, a column or RC wall (its real section, L / T / Π included), a door frame, the masonry and lintel over a door, a
    beam, the lift shaft – are filled with masonry (user: all walls must join, checked visually). Plan sections are taken at several
    heights (beside the doors, over the door heads, under the beams and the soffit); each gap is filled over the full height where it
    is open, between the elements under and over it, and joins the wall it closes. Openings (doors, windows, passages) are far
    wider and are not touched."""
    from shapely.geometry import box as _b
    solid_layers = ("intwall_", "wall_", "retwall_", "column_", "door_", "window_", "stair_", "lintel_", "beam_", "slab_")
    for st in STOREY_ORDER:
        z_floor = LEVELS[st]
        items = []                                            # (part, plan geometry, z0, z1, mesh component)
        for p_ in parts:
            lay = p_["layer"]
            if not (any(lay == f"{k_}{st}" for k_ in solid_layers) or p_["name"] == f"Lift shaft front wall {st}"):
                continue
            for c in p_["mesh"].split(only_watertight=False):
                b = c.bounds
                r = _b(b[0][0], b[0][1], b[1][0], b[1][1])
                if r.area < 1e-6:
                    continue
                items.append([p_, r, b[0][2], b[1][2], c if lay.startswith("column_") else None])
        masonry = [it for it in items if it[0]["layer"] in (f"intwall_{st}", f"wall_{st}", f"retwall_{st}")]
        if not masonry:
            continue
        added: dict[int, list] = {}
        for h in (0.15, 0.60, 1.20, 2.20, 2.40, 2.60, 2.75):
            z = z_floor + h
            here = []
            for it in items:
                if it[2] <= z <= it[3]:
                    g = _plan_section(it[4], z) if it[4] is not None else None
                    here.append(g if g is not None else it[1])
            mas = [it for it in masonry if it[2] <= z <= it[3]]
            if not mas:
                continue
            allu = unary_union(here)
            slivers = allu.buffer(gap, join_style=2, cap_style=3).buffer(-gap, join_style=2, cap_style=3).difference(allu)
            for g in getattr(slivers, "geoms", [slivers]):
                if g.is_empty or g.geom_type != "Polygon" or g.area < 2e-4:
                    continue
                near = [it for it in mas if it[1].distance(g) < 0.005]
                if not near:
                    continue
                host = next((it for it in near if it[0]["layer"] == f"intwall_{st}"), near[0])
                top = max(it[3] for it in near)        # up to the soffit; an element above (beam, stair) stops it lower
                for rc in _rects_of(g):
                    if (rc[2] - rc[0]) < 0.004 or (rc[3] - rc[1]) < 0.004:
                        continue
                    q = _b(*rc).buffer(-0.001, join_style=2)
                    z0 = max([z_floor] + [it[3] for it in items if it[3] <= z and it[1].intersects(q)])
                    z1 = min([top] + [it[2] for it in items if it[2] >= z and it[1].intersects(q)])
                    if z1 - z0 > 0.02:
                        added.setdefault(id(host[0]), [host[0]]).append(_box_mesh(rc[0], rc[1], z0, rc[2], rc[3], z1))
                        items.append([host[0], _b(*rc), z0, z1, None])
        for v in added.values():
            p_, ms = v[0], v[1:]
            p_["mesh"] = trimesh.util.concatenate([p_["mesh"]] + ms)
            p_["props"]["sealed_gaps"] = p_["props"].get("sealed_gaps", 0) + len(ms)


def _add_furniture(parts: list[dict]) -> None:
    """Furniture of the flats (rooms from the furniture layer of the plans) and of the balconies / terraces (on their free area)."""
    from app import furniture
    free, foot = {}, {}
    for st in ("first", "second", "attic"):
        z = LEVELS[st]
        regs = []
        for p_ in parts:
            if p_["name"].startswith(f"Floor finish balcony {st}"):
                m = p_["mesh"]
                g = _plan_section(m, m.bounds[1][2] - 0.001)
                if g is not None:
                    regs.append(g)
        if not regs:
            continue
        F = _poly(G[st])
        R = unary_union(regs).difference(F.buffer(0.12, join_style=2))
        obs = []
        for p_ in parts:
            if p_["layer"].startswith(("furniture", "site", "excavation", "land_site")) or p_["name"].startswith("Floor finish"):
                continue
            b = p_["mesh"].bounds
            if b[1][2] < z + 0.2 or b[0][2] > z + 1.0 or not sbox(b[0][0], b[0][1], b[1][0], b[1][1]).intersects(R):
                continue
            for c in p_["mesh"].split(only_watertight=False):
                bb = c.bounds
                if bb[1][2] > z + 0.2 and bb[0][2] < z + 1.0:
                    obs.append(sbox(bb[0][0], bb[0][1], bb[1][0], bb[1][1]))
        fr = R.difference(unary_union(obs).buffer(0.15, join_style=2)) if obs else R
        free[st] = [g for g in getattr(fr, "geoms", [fr]) if g.geom_type == "Polygon" and g.area > 1.0]
        foot[st] = F

    def add(name, layer, mesh, **props):
        parts.append({"name": name, "layer": layer, "mesh": mesh, "props": props})

    furniture.build(add, LEVELS, free, foot)


def display_meshes(elements: list[dict], meshes: dict) -> dict:
    """Meshes for the 3D view. A wall element is built from many boxes (around the openings, cut at the columns, the sealed slits);
    on screen their touching faces showed as thin lines and the wall looked like a stack of blocks (user). For the view the pieces
    of each wall are joined into one solid (boolean union), so its faces are continuous; the element meshes used for quantities and
    checks stay as they are. If a union fails the wall keeps its pieces."""
    out = dict(meshes)
    for e in elements:
        m = meshes.get(e["id"])
        if m is None or e.get("kind") != "wall":
            continue
        cs = m.split(only_watertight=False)
        if len(cs) < 2:
            continue
        try:
            u = trimesh.boolean.union(cs, engine="manifold")
        except Exception:
            continue
        if u.is_empty or abs(u.volume) < 0.5 * max(abs(c.volume) for c in cs):
            continue
        out[e["id"]] = u
    return out


def build_project(project_id: str = "demo-kifisia") -> tuple[dict[str, Any], dict[str, trimesh.Trimesh]]:
    members = json.loads((DATA / "members.json").read_text(encoding="utf-8"))
    windows = json.loads((DATA / "windows.json").read_text(encoding="utf-8"))
    gantt = json.loads((DATA / "gantt.json").read_text(encoding="utf-8"))
    parts, meta3d = build_parts(members, windows)
    _trim_walls_at_columns(parts, skin=0.0)                    # masonry stops at the face of the columns / RC walls (user)
    _seal_wall_slivers(parts)                                  # partitions joined to everything they meet (user: no small gaps)
    _seal_wall_slivers(parts)                                  # again: a slit next to a fill of the first pass
    land = landscape_parts()
    rp = real_parts()
    land_q = landscape_quantities(land)
    if rp:                                                     # the real model replaces the drawn surroundings; their cost quantities stay
        land_q.pop("wood_cladding_m2", None)                   # (timber cladding is measured on the real planks)
        land_q.pop("frame_m3", None)                           # the balcony frames stay as elements and are measured there
        land_q.pop("trees", None)                              # the trees are the crowns rebuilt at the places of the Rhino planting
        parts += rp                                            # the balcony frames are now the DXF posts and frame beams
        parts += connect_real_parts(parts)                     # fixings missing from the Rhino export (nothing hangs in the air)
        ax_parts, ax_fence = exclusive_use_parts()             # ground-level layout and borders of the exclusive uses (their DXF)
        parts += ax_parts
        parts += site_surround_parts(parts)                    # lawn at street level round the plot, soil fill below it (user)
        parts += entrance_path_parts()                         # path to the main entrance, as in the user's image
        parts += ramp_fill_parts()                             # the ramp to the basement sits on solid reinforced concrete (user)
        land_q["fence_m"] = round(land_q.get("fence_m", 0.0) + ax_fence, 3)
    else:
        land_q = {}
        parts += land
    # facade check: frame members (columns, beams) of a storey that stick out of its walls by a few cm are pulled back 1 cm behind the
    # wall face, so the plaster reads as one surface (no strips / lines of members on the facade)
    inner_of = {st: _poly(G[st]).buffer(-0.01, join_style=2) for st in STOREY_ORDER}
    for pt in parts:
        lay = pt["layer"]
        st = lay.split("_", 1)[1] if "_" in lay else ""
        if not (lay.startswith("column_") or lay.startswith("beam_")) or st not in inner_of or pt["name"].startswith(("Post", "Frame")):
            continue
        poly, outer = inner_of[st], _poly(G[st])
        V = np.array(pt["mesh"].vertices)
        moved = False
        for k, (x, y, z) in enumerate(V):
            q = Point(x, y)
            if poly.contains(q):
                continue
            if outer.buffer(0.12).contains(q) and outer.buffer(-0.5).distance(q) < 0.62:
                from shapely.ops import nearest_points
                p2 = nearest_points(poly.boundary, q)[0]
                if abs(p2.x - x) < 0.13 and abs(p2.y - y) < 0.13:
                    V[k, 0], V[k, 1] = p2.x, p2.y
                    moved = True
        if moved:
            pt["mesh"] = trimesh.Trimesh(V, pt["mesh"].faces, process=False)
    for pt in parts:                                           # door leaves in the veneers of the Rhino model
        if pt["layer"].startswith("door_") and "tex" not in pt["props"]:
            dark = any(k in pt["name"].lower() for k in ("entrance", "garage", "external"))
            pt["props"].update(tex="veneer_dark" if dark else "veneer_warm", tex_m=1.2)
    _add_furniture(parts)                                      # furniture inside and on the balconies (user; visual only)
    layer_map = {"foundation": "footing", "retwall_basement": "wall", "excavation": "site"}
    for pt in parts:
        for pre, kd in (("lintel_", "beam"), ("window_", "window"), ("door_", "door"), ("intwall_", "wall"), ("furniture_", "furniture")):
            if pt["layer"].startswith(pre):
                layer_map[pt["layer"]] = kd
    for pt in parts:
        if pt["layer"].startswith("land_"):
            layer_map[pt["layer"]] = pt["layer"].split("_")[1]
    elements = ingest.build_elements(parts, layer_map=layer_map)
    storeys = storeys_def()
    ingest.assign_storeys(elements, [{"id": s["id"], "elevation_m": s["elevation_m"]} for s in storeys])
    for e, p in zip(elements, parts):
        if p["props"].get("rhino_layer") == "khpos" or p["layer"].startswith("land_site"):
            e["storey"] = None                               # garden, fences and gates of the Rhino model belong to the plot, not to the basement
        if p["layer"].startswith("retwall"):
            e["material"] = "concrete"
            e["props"]["retaining"] = True                   # retaining walls are concrete
        if p["layer"].startswith("door_") and p["props"].get("opening") == "garage_door":
            e["material"] = "steel"
        if p["props"].get("raft"):
            e["props"]["raft"] = True
        if p["props"].get("qty_override"):
            e["qty"].update(p["props"]["qty_override"])      # exact plan area / perimeter of non-rectangular slabs and pitched roofs
        for k_ in ("color", "landscape", "measure"):
            if p["props"].get(k_) is not None:
                e["props"][k_] = p["props"][k_]
        if "color" not in e["props"]:                        # colour of the render material
            e["props"]["color"] = "#a3a19c" if e.get("material") == "concrete" and e["kind"] == "wall" else REAL.get(e["kind"], "#c8c8c8")
    meshes = {e["id"]: p["mesh"] for e, p in zip(elements, parts)}
    enclosed = {st: sum(r[2] * 0 + (r[2] - r[0]) * (r[3] - r[1]) for r in _rects_of(_poly(G[st]))) for st in STOREY_ORDER}
    gfa = round(sum(PERMIT["declared"]["areas_m2"].values()), 2)           # all levels incl. basement and attic, as listed on sheet Δ.01
    ground_cov = round(enclosed["ground"] + meta3d["semi_open"]["ground"], 2)
    meta3d["enclosed_m2"] = {k: round(v, 2) for k, v in enclosed.items()}
    meta3d["coverage_model_m2"] = ground_cov
    project = {
        "id": project_id, "version": 1,
        "name": "Πολυκατοικία Ποταμού 4, Νέα Κηφισιά (demo)", "name_en": "Residential building, Potamou 4, Nea Kifisia (demo)",
        "meta": {
            "landscape_qty": land_q,
            "location": {"municipality": "Κηφισιά", "address": "Ποταμού 4, Ο.Τ. 426, Νέα Κηφισιά", "lat": 38.0746, "lon": 23.8130,
                         "climate_zone": "B", "altitude_m": 190},
            "permit": {"number": "833237", "date": "2023-10-18", "authority": "ΥΔΟΜ Κηφισιάς", **PERMIT},
            "use": "residential", "apartments": 5, "plot_area_m2": PLOT_AREA, "gfa_m2": gfa, "far_area_m2": PERMIT["declared"]["far_area_m2"], "height_m": PERMIT["declared"]["height_m"],
            "conditioned_area_m2": round(sum(a["area_m2"] for a in APARTMENTS), 2), "population": AREAS["population"],
            # coverage (κάλυψη) of the permit = ground floor 241.79 + semi-open 5.76; it drives the uncovered site area
            "coverage_m2": PERMIT["declared"]["coverage_m2"],
            "planting_m2": PERMIT["declared"]["planting_m2"],
            "common_area_m2": round(sum(PERMIT["declared"]["stairwell_m2"].values()), 2),
            "basement_finished_m2": AREAS["basement_flat_m2"],
            "excavation": {"area_m2": EXC_AREA, "perimeter_m": EXC_PERIMETER, "depth_m": round(-LEVELS["basement"] + RAFT_T + BLINDING_T, 2),
                           "source": "A.14 Διάγραμμα εκσκαφών / excavation diagram"},
            "structure": {"system": "RC frame with walls", "concrete": "C25/30", "steel": "B500C", "code": "EAK 2000/2003", "seismic_zone": "II",
                          "a_g": 0.24, "soil": "B", "T1": 0.15, "T2": 0.60, "gamma_I": 1.0, "q": 3.0, "theta": 1.0, "Tx": 0.40, "Ty": 0.40,
                          "beta0": 2.5, "Rd": 1.962, "code_level_default": "greek"},
            "flood_site": {"street_level_m": -1.0, "near_watercourse": False, "basement_entry": "ramp", "existing_mitigations": ["barriers"],
                           "source": "Τομές άδειας: ±0,00 = πεζοδρόμιο εισόδου, ισόγειο +1,00· χωρίς ρέμα κοντά στο οικόπεδο (εκτός ΖΔΥΚΠ)· η ράμπα έχει κατώφλι και αυλάκι (εσχάρα) στην είσοδο"},
            "structural": structural.load_demo(),
            "synthetic_geometry": True, "demo_rev": DEMO_REV, "walls_net_of_openings": True,
            "openings_source": "Κατόψεις Αρχιτεκτονικα.dxf / floor plans of the permit drawings (app/data/openings.json)",
        },
        "storeys": storeys,
        "apartments": APARTMENTS,
        "areas": AREAS,
        "elements": elements,
        "geometry3d": meta3d,
        "schedule": {"tasks": gantt, "start_date": "2023-04-03"},
        # reference values of the real studies of the permit, for the "model <-> study" table (app/validation.py)
        "study_reference": {"permit_budget_eur": PERMIT_BUDGET_EUR, "schedule_weeks": 47, "schedule_tasks": 26,
                            "kenak": {"class": "A+", "primary_kwh_m2": 26.2, "Um": 0.540, "heating_need_kwh_m2": 8.8, "cooling_need_kwh_m2": 50.8}},
        "layer_map": {},
    }
    project["meta"]["location"]["address"] = "Ποταμού 4, Ο.Τ. 426, Νέα Κηφισιά"
    project["properties"] = fm.demo_properties()
    ex = exclusive_use()
    if ex:                                                     # 7D: exclusive uses of the open space (ΑΧ1–ΑΧ6) with their owners and the plan
        gpoly = _poly(G["ground"])
        project["exclusive_use"] = {
            "source": ex["source"], "source_en": ex["source_en"], "owners_note": ex.get("owners_note"),
            "open_area_m2": round(ex["plot_area_m2"] - PERMIT["declared"]["coverage_m2"], 2),
            "areas": [{**{k: a[k] for k in ("id", "area_m2", "owner", "vertices", "poly")}, **_ax_label(a["poly"], gpoly)} for a in ex["areas"]],
            "plan": {"plot": [list(p) for p in PLOT], "building": [[round(x, 3), round(y, 3)] for x, y in gpoly.exterior.coords]}}
    return project, meshes
