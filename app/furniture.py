"""Furniture for the 3D view (user: modern house in Kifisia, inside every flat and outside on the balconies and terraces).

Visual only: the pieces are "furniture" elements, outside the cost and the quantities of the building.
* Inside: the rooms and the places of the pieces follow the furniture layer (#EPIPLA) of the user's floor plans
  (αρχιτεκτονικα_πληρης.dxf), read once into the list SPEC below (model coordinates, 5 cm), mirrored to the right-hand flat
  where the plan is symmetric. Shapes are simple modern pieces (sofas, tables, beds, kitchens, bathrooms).
* Outside: lounge sets, dining tables and a barbecue are placed on the free part of each balcony / terrace (clear of the
  walls, columns, planters and railings), largest free rectangle first.
"""
from __future__ import annotations

import math

import numpy as np
import trimesh
from shapely.geometry import Polygon, box as sbox
from shapely.ops import unary_union

# palette: light fabric, oak, walnut, white lacquer, black metal, stone tops, white ceramic
FABRIC, FABRIC_DK, CUSHION = "#d9d3c9", "#6d7175", "#ebe6dc"
OAK, WALNUT, LACQUER, METAL, STONE, CERAMIC = "#b48a5a", "#5e4130", "#f1efea", "#2b2c2e", "#e8e6e1", "#f7f7f5"
RUG, LINEN, DUVET = "#c8bfb1", "#f4f2ee", "#cfc7bb"
ALU, TEAK, OUT_CUSHION, STEEL = "#3a3d40", "#9a7048", "#e4dfd5", "#a2a8ab"
WOOD = dict(tex="veneer_warm", tex_m=1.2)
WOOD_DK = dict(tex="veneer_dark", tex_m=1.2)
TEAK_T = dict(tex="wood_planks", tex_m=1.0)
MARBLE = dict(tex="marble_light", tex_m=1.2)


def _b(x0, y0, z0, x1, y1, z1):
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    return trimesh.creation.box(extents=(x1 - x0, y1 - y0, z1 - z0),
                                transform=trimesh.transformations.translation_matrix(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))


def _cyl(cx, cy, r, z0, z1, sec=32):
    m = trimesh.creation.cylinder(radius=r, height=z1 - z0, sections=sec)
    m.apply_translation((cx, cy, (z0 + z1) / 2))
    return m


class _Out:
    """Collects the pieces of one storey: one element per material of a piece."""
    def __init__(self, add, st, z):
        self.add, self.st, self.z, self.n = add, st, z + 0.012, 0          # on the floor finish

    def put(self, name, parts, color, **pr):
        ms = [p for p in parts if p is not None]
        if not ms:
            return
        self.n += 1
        z = self.z
        m = trimesh.util.concatenate([p.copy() for p in ms])
        m.apply_translation((0, 0, z))
        self.add(f"{name} {self.st} {self.n}", f"furniture_{self.st}", m, color=color, visual=True, **pr)


# ------------------------------------------------------------------ pieces (z from the finished floor, 0)
def sofa(o, x0, y0, x1, y1, back, arms=True, seat=0.42, top=0.80, color=FABRIC, name="Sofa"):
    """Sofa in the rectangle, its back on the side `back` (N/S/E/W)."""
    t, a = 0.18, 0.14
    base = [_b(x0 + 0.03, y0 + 0.03, 0.0, x1 - 0.03, y1 - 0.03, 0.10)]
    body = [_b(x0, y0, 0.10, x1, y1, seat)]
    bk = {"N": (x0, y1 - t, x1, y1), "S": (x0, y0, x1, y0 + t), "E": (x1 - t, y0, x1, y1), "W": (x0, y0, x0 + t, y1)}[back]
    body.append(_b(bk[0], bk[1], seat, bk[2], bk[3], top))
    if arms:
        if back in "NS":
            body += [_b(x0, y0, seat, x0 + a, y1, 0.60), _b(x1 - a, y0, seat, x1, y1, 0.60)]
        else:
            body += [_b(x0, y0, seat, x1, y0 + a, 0.60), _b(x0, y1 - a, seat, x1, y1, 0.60)]
    o.put(name, body, color)
    o.put(name + " base", base, METAL)
    # loose seat cushions
    cs = []
    if back in "NS":
        n = max(1, round((x1 - x0 - 2 * a) / 0.9))
        w = (x1 - x0 - 2 * a) / n
        ya, yb = (y0 + 0.05, y1 - t) if back == "N" else (y0 + t, y1 - 0.05)
        for i in range(n):
            cs.append(_b(x0 + a + i * w + 0.01, ya, seat, x0 + a + (i + 1) * w - 0.01, yb, seat + 0.08))
    else:
        n = max(1, round((y1 - y0 - 2 * a) / 0.9))
        w = (y1 - y0 - 2 * a) / n
        xa, xb = (x0 + 0.05, x1 - t) if back == "E" else (x0 + t, x1 - 0.05)
        for i in range(n):
            cs.append(_b(xa, y0 + a + i * w + 0.01, seat, xb, y0 + a + (i + 1) * w - 0.01, seat + 0.08))
    o.put(name + " cushions", cs, CUSHION)


def coffee_round(o, cx, cy, r=0.4):
    o.put("Coffee table", [_cyl(cx, cy, r, 0.36, 0.40)], OAK, **WOOD)
    o.put("Coffee table base", [_cyl(cx, cy, 0.08, 0.0, 0.36, 16)], METAL)


def coffee_rect(o, x0, y0, x1, y1):
    o.put("Coffee table", [_b(x0, y0, 0.34, x1, y1, 0.38)], OAK, **WOOD)
    o.put("Coffee table base", [_b(x0 + 0.08, y0 + 0.08, 0.0, x1 - 0.08, y1 - 0.08, 0.34)], METAL)


def rug(o, x0, y0, x1, y1, color=RUG):
    o.put("Rug", [_b(x0, y0, 0.0, x1, y1, 0.008)], color)


def table(o, x0, y0, x1, y1, h=0.75, top_kw=WOOD, color=OAK, name="Dining table"):
    o.put(name, [_b(x0, y0, h - 0.04, x1, y1, h)], color, **(top_kw or {}))
    lg = 0.05
    o.put(name + " legs", [_b(x0 + 0.06, y0 + 0.06, 0, x0 + 0.06 + lg, y0 + 0.06 + lg, h - 0.04), _b(x1 - 0.06 - lg, y0 + 0.06, 0, x1 - 0.06, y0 + 0.06 + lg, h - 0.04),
                         _b(x0 + 0.06, y1 - 0.06 - lg, 0, x0 + 0.06 + lg, y1 - 0.06, h - 0.04), _b(x1 - 0.06 - lg, y1 - 0.06 - lg, 0, x1 - 0.06, y1 - 0.06, h - 0.04)], METAL)


def chair(o, cx, cy, face, color=FABRIC_DK, frame=METAL, name="Chair", s=0.46):
    """Chair centred at (cx, cy) looking towards `face` (N/S/E/W: where the table is)."""
    h = s / 2
    seat = _b(cx - h, cy - h, 0.43, cx + h, cy + h, 0.48)
    off = {"N": (0, -h + 0.03), "S": (0, h - 0.03), "E": (-h + 0.03, 0), "W": (h - 0.03, 0)}[face]
    if face in "NS":
        back = _b(cx - h, cy + off[1] - 0.03, 0.48, cx + h, cy + off[1] + 0.03, 0.86)
    else:
        back = _b(cx + off[0] - 0.03, cy - h, 0.48, cx + off[0] + 0.03, cy + h, 0.86)
    o.put(name, [seat, back], color)
    lg = 0.03
    o.put(name + " legs", [_b(cx + sx * (h - 0.04) - lg / 2, cy + sy * (h - 0.04) - lg / 2, 0, cx + sx * (h - 0.04) + lg / 2, cy + sy * (h - 0.04) + lg / 2, 0.43)
                           for sx in (-1, 1) for sy in (-1, 1)], frame)


def dining_set(o, x0, y0, x1, y1, chairs=6, **kw):
    """Table in the middle of the rectangle (its long side along the long side of the rectangle) with chairs round it."""
    W, H = x1 - x0, y1 - y0
    along_x = W >= H
    L = max(1.2, min(max(W, H) - 0.45, 2.0 if chairs >= 6 else 1.4))
    D = max(0.8, min(min(W, H) - 0.55, 0.95))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    tx0, ty0, tx1, ty1 = (cx - L / 2, cy - D / 2, cx + L / 2, cy + D / 2) if along_x else (cx - D / 2, cy - L / 2, cx + D / 2, cy + L / 2)
    table(o, tx0, ty0, tx1, ty1, **{k: v for k, v in kw.items() if k in ("top_kw", "color", "name")})
    ck = {k: v for k, v in kw.items() if k in ("frame",)}
    ccol = kw.get("chair_color", FABRIC_DK)
    per = max(1, (chairs - (2 if chairs >= 6 else 0)) // 2)
    for i in range(per):
        f = (i + 0.5) / per
        if along_x:
            x = tx0 + f * (tx1 - tx0)
            chair(o, x, ty0 - 0.28, "N", ccol, **ck); chair(o, x, ty1 + 0.28, "S", ccol, **ck)
        else:
            y = ty0 + f * (ty1 - ty0)
            chair(o, tx0 - 0.28, y, "E", ccol, **ck); chair(o, tx1 + 0.28, y, "W", ccol, **ck)
    if chairs >= 6:
        if along_x:
            chair(o, tx0 - 0.30, cy, "E", ccol, **ck); chair(o, tx1 + 0.30, cy, "W", ccol, **ck)
        else:
            chair(o, cx, ty0 - 0.30, "N", ccol, **ck); chair(o, cx, ty1 + 0.30, "S", ccol, **ck)


def bed(o, x0, y0, x1, y1, head, double=True):
    """Bed with its headboard on the side `head`; (x0..y1) is the bed itself."""
    o.put("Bed frame", [_b(x0, y0, 0.08, x1, y1, 0.30)], OAK, **WOOD)
    o.put("Bed plinth", [_b(x0 + 0.08, y0 + 0.08, 0.0, x1 - 0.08, y1 - 0.08, 0.08)], METAL)
    o.put("Mattress", [_b(x0 + 0.03, y0 + 0.03, 0.30, x1 - 0.03, y1 - 0.03, 0.52)], LINEN)
    hb = 0.08
    if head == "N":
        hbm = _b(x0 - 0.05, y1, 0.0, x1 + 0.05, y1 + hb, 1.05); duv = _b(x0 + 0.02, y0 + 0.02, 0.52, x1 - 0.02, y1 - 0.55, 0.57)
        pil = [_b(x0 + 0.12, y1 - 0.48, 0.52, (x0 + x1) / 2 - 0.05, y1 - 0.12, 0.64), _b((x0 + x1) / 2 + 0.05, y1 - 0.48, 0.52, x1 - 0.12, y1 - 0.12, 0.64)]
    elif head == "S":
        hbm = _b(x0 - 0.05, y0 - hb, 0.0, x1 + 0.05, y0, 1.05); duv = _b(x0 + 0.02, y0 + 0.55, 0.52, x1 - 0.02, y1 - 0.02, 0.57)
        pil = [_b(x0 + 0.12, y0 + 0.12, 0.52, (x0 + x1) / 2 - 0.05, y0 + 0.48, 0.64), _b((x0 + x1) / 2 + 0.05, y0 + 0.12, 0.52, x1 - 0.12, y0 + 0.48, 0.64)]
    elif head == "E":
        hbm = _b(x1, y0 - 0.05, 0.0, x1 + hb, y1 + 0.05, 1.05); duv = _b(x0 + 0.02, y0 + 0.02, 0.52, x1 - 0.55, y1 - 0.02, 0.57)
        pil = [_b(x1 - 0.48, y0 + 0.12, 0.52, x1 - 0.12, (y0 + y1) / 2 - 0.05, 0.64), _b(x1 - 0.48, (y0 + y1) / 2 + 0.05, 0.52, x1 - 0.12, y1 - 0.12, 0.64)]
    else:
        hbm = _b(x0 - hb, y0 - 0.05, 0.0, x0, y1 + 0.05, 1.05); duv = _b(x0 + 0.55, y0 + 0.02, 0.52, x1 - 0.02, y1 - 0.02, 0.57)
        pil = [_b(x0 + 0.12, y0 + 0.12, 0.52, x0 + 0.48, (y0 + y1) / 2 - 0.05, 0.64), _b(x0 + 0.12, (y0 + y1) / 2 + 0.05, 0.52, x0 + 0.48, y1 - 0.12, 0.64)]
    o.put("Headboard", [hbm], FABRIC)
    o.put("Duvet", [duv], DUVET)
    o.put("Pillows", pil, CUSHION)


def nightstand(o, x0, y0, x1, y1):
    o.put("Bedside table", [_b(x0, y0, 0.12, x1, y1, 0.50)], OAK, **WOOD)
    o.put("Bedside lamp", [_cyl((x0 + x1) / 2, (y0 + y1) / 2, 0.08, 0.50, 0.78, 16)], LINEN)


def bed_set(o, x0, y0, x1, y1, head, w=1.6, L=2.0, stands=True):
    """Double bed centred in the rectangle across its head side, with a bedside table on each side."""
    if head in "NS":
        cx = (x0 + x1) / 2
        by0, by1 = (y1 - L, y1) if head == "N" else (y0, y0 + L)
        bed(o, cx - w / 2, by0, cx + w / 2, by1, head)
        if stands:
            hy0, hy1 = (by1 - 0.42, by1) if head == "N" else (by0, by0 + 0.42)
            nightstand(o, cx - w / 2 - 0.5, hy0, cx - w / 2 - 0.05, hy1); nightstand(o, cx + w / 2 + 0.05, hy0, cx + w / 2 + 0.5, hy1)
    else:
        cy = (y0 + y1) / 2
        bx0, bx1 = (x1 - L, x1) if head == "E" else (x0, x0 + L)
        bed(o, bx0, cy - w / 2, bx1, cy + w / 2, head)
        if stands:
            hx0, hx1 = (bx1 - 0.42, bx1) if head == "E" else (bx0, bx0 + 0.42)
            nightstand(o, hx0, cy - w / 2 - 0.5, hx1, cy - w / 2 - 0.05); nightstand(o, hx0, cy + w / 2 + 0.05, hx1, cy + w / 2 + 0.5)


def wardrobe(o, x0, y0, x1, y1, h=2.40):
    o.put("Wardrobe", [_b(x0, y0, 0.0, x1, y1, h)], LACQUER)
    # door joints as shallow handles strip
    o.put("Wardrobe handles", [_b(x0 + 0.02, y0 + 0.02, 1.0, x1 - 0.02, y1 - 0.02, 1.02)], METAL)


def counter(o, x0, y0, x1, y1, top=MARBLE, front=LACQUER):
    o.put("Kitchen base units", [_b(x0, y0, 0.10, x1, y1, 0.86)], front)
    o.put("Kitchen plinth", [_b(x0 + 0.05, y0 + 0.05, 0.0, x1 - 0.05, y1 - 0.05, 0.10)], METAL)
    o.put("Kitchen worktop", [_b(x0 - 0.01, y0 - 0.01, 0.86, x1 + 0.01, y1 + 0.01, 0.90)], STONE, **(top or {}))


def tall_unit(o, x0, y0, x1, y1, h=2.25):
    o.put("Kitchen tall units", [_b(x0, y0, 0.0, x1, y1, h)], LACQUER)


def hob(o, cx, cy, along_x=True):
    w, d = (0.75, 0.5) if along_x else (0.5, 0.75)
    o.put("Hob", [_b(cx - w / 2, cy - d / 2, 0.90, cx + w / 2, cy + d / 2, 0.906)], METAL)


def island(o, x0, y0, x1, y1, stools_side=None, n_stools=3):
    o.put("Kitchen island", [_b(x0, y0, 0.10, x1, y1, 0.86)], WALNUT, **WOOD_DK)
    o.put("Kitchen island plinth", [_b(x0 + 0.05, y0 + 0.05, 0.0, x1 - 0.05, y1 - 0.05, 0.10)], METAL)
    ov = 0.25
    tx0, ty0, tx1, ty1 = x0, y0, x1, y1
    if stools_side == "S":
        ty0 -= ov
    elif stools_side == "N":
        ty1 += ov
    elif stools_side == "E":
        tx1 += ov
    elif stools_side == "W":
        tx0 -= ov
    o.put("Kitchen island top", [_b(tx0, ty0, 0.86, tx1, ty1, 0.90)], STONE, **MARBLE)
    if stools_side:
        st = []
        for i in range(n_stools):
            f = (i + 0.5) / n_stools
            if stools_side in "NS":
                x = x0 + f * (x1 - x0); y = (ty0 - 0.25) if stools_side == "S" else (ty1 + 0.25)
            else:
                y = y0 + f * (y1 - y0); x = (tx1 + 0.25) if stools_side == "E" else (tx0 - 0.25)
            st += [_cyl(x, y, 0.19, 0.62, 0.68), _cyl(x, y, 0.025, 0.0, 0.62, 12)]
        o.put("Bar stools", st, METAL)


def media(o, x0, y0, x1, y1, wall):
    """Low walnut console against the wall `wall` with a TV above it."""
    o.put("TV unit", [_b(x0, y0, 0.12, x1, y1, 0.48)], WALNUT, **WOOD_DK)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    L = min(1.45, max(x1 - x0, y1 - y0) - 0.2)
    if wall in "EW":
        xw = x1 - 0.06 if wall == "E" else x0 + 0.01
        tv = _b(xw, cy - L / 2, 0.95, xw + 0.05, cy + L / 2, 0.95 + L * 0.56)
    else:
        yw = y1 - 0.06 if wall == "N" else y0 + 0.01
        tv = _b(cx - L / 2, yw, 0.95, cx + L / 2, yw + 0.05, 0.95 + L * 0.56)
    o.put("Television", [tv], "#111214")


def sideboard(o, x0, y0, x1, y1):
    o.put("Sideboard", [_b(x0, y0, 0.12, x1, y1, 0.82)], WALNUT, **WOOD_DK)


def wc(o, x0, y0, x1, y1, wall):
    """Wall-hung WC: bowl in the rectangle, concealed cistern panel on the wall side."""
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    if wall in "NS":
        yw = y1 if wall == "N" else y0
        s = -1 if wall == "N" else 1
        bowl = _b(cx - 0.18, yw + s * 0.02, 0.22, cx + 0.18, yw + s * 0.56, 0.42)
        panel = _b(cx - 0.30, yw, 0.0, cx + 0.30, yw + s * 0.02, 1.10)
    else:
        xw = x1 if wall == "E" else x0
        s = -1 if wall == "E" else 1
        bowl = _b(xw + s * 0.02, cy - 0.18, 0.22, xw + s * 0.56, cy + 0.18, 0.42)
        panel = _b(xw, cy - 0.30, 0.0, xw + s * 0.02, cy + 0.30, 1.10)
    o.put("WC", [bowl], CERAMIC)
    o.put("WC panel", [panel], "#d9d6d0")


def vanity(o, x0, y0, x1, y1, basins=1):
    o.put("Vanity", [_b(x0, y0, 0.45, x1, y1, 0.82)], WALNUT, **WOOD_DK)
    o.put("Vanity top", [_b(x0, y0, 0.82, x1, y1, 0.86)], CERAMIC)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    bs = []
    for i in range(basins):
        f = (i + 0.5) / basins
        if x1 - x0 >= y1 - y0:
            bs.append(_b(x0 + f * (x1 - x0) - 0.22, cy - 0.16, 0.86, x0 + f * (x1 - x0) + 0.22, cy + 0.16, 0.98))
        else:
            bs.append(_b(cx - 0.16, y0 + f * (y1 - y0) - 0.22, 0.86, cx + 0.16, y0 + f * (y1 - y0) + 0.22, 0.98))
    o.put("Washbasin", bs, CERAMIC)


def bathtub(o, x0, y0, x1, y1):
    o.put("Bathtub", [_b(x0, y0, 0.0, x1, y1, 0.56)], CERAMIC)
    o.put("Bathtub water", [_b(x0 + 0.08, y0 + 0.08, 0.50, x1 - 0.08, y1 - 0.08, 0.565)], "#cfe2e8")


def shower(o, x0, y0, x1, y1):
    o.put("Shower tray", [_b(x0, y0, 0.0, x1, y1, 0.04)], CERAMIC)


# ------------------------------------------------------------------ outdoor sets
def out_lounge(o, x0, y0, x1, y1, back):
    """Low outdoor L-sofa (aluminium frame, light cushions) with a teak coffee table."""
    W, H = x1 - x0, y1 - y0
    d = 0.85
    kw = dict(seat=0.38, top=0.70, color=ALU, name="Outdoor sofa", arms=True)
    if back in "NS":
        yb = (y1 - d, y1) if back == "N" else (y0, y0 + d)
        sofa(o, x0, yb[0], x1, yb[1], back, **kw)
        side_y = (y0, yb[0] - 0.05) if back == "N" else (yb[1] + 0.05, y1)
        if side_y[1] - side_y[0] > 1.0:
            sofa(o, x0, side_y[0], x0 + d, side_y[1], "W", **kw)
        cx, cy = (x0 + d + x1) / 2, (side_y[0] + side_y[1]) / 2
    else:
        xb = (x1 - d, x1) if back == "E" else (x0, x0 + d)
        sofa(o, xb[0], y0, xb[1], y1, back, **kw)
        side_x = (x0, xb[0] - 0.05) if back == "E" else (xb[1] + 0.05, x1)
        if side_x[1] - side_x[0] > 1.0:
            sofa(o, side_x[0], y0, side_x[1], y0 + d, "S", **kw)
        cx, cy = (side_x[0] + side_x[1]) / 2, (y0 + d + y1) / 2
    o.put("Outdoor coffee table", [_b(cx - 0.45, cy - 0.35, 0.28, cx + 0.45, cy + 0.35, 0.33)], TEAK, **TEAK_T)
    o.put("Outdoor coffee table legs", [_b(cx - 0.4, cy - 0.3, 0.0, cx + 0.4, cy + 0.3, 0.28)], ALU)


def out_dining(o, x0, y0, x1, y1, chairs=6):
    dining_set(o, x0, y0, x1, y1, chairs=chairs, top_kw=TEAK_T, color=TEAK, name="Outdoor table", chair_color=ALU, frame=ALU)


def bbq(o, x0, y0, x1, y1):
    """Built-in barbecue: stainless cabinet with the grill hood."""
    o.put("Barbecue", [_b(x0, y0, 0.0, x1, y1, 0.90)], STEEL)
    W, H = x1 - x0, y1 - y0
    if W >= H:
        hood = _b(x0 + 0.1, y0 + 0.05, 0.90, x0 + 0.1 + min(0.8, W - 0.2), y1 - 0.05, 1.18)
    else:
        hood = _b(x0 + 0.05, y0 + 0.1, 0.90, x1 - 0.05, y0 + 0.1 + min(0.8, H - 0.2), 1.18)
    o.put("Barbecue hood", [hood], METAL)


def sunbed(o, x0, y0, x1, y1):
    o.put("Sunbed", [_b(x0, y0, 0.0, x1, y1, 0.30)], TEAK, **TEAK_T)
    o.put("Sunbed cushion", [_b(x0 + 0.03, y0 + 0.03, 0.30, x1 - 0.03, y1 - 0.03, 0.36)], OUT_CUSHION)


# ------------------------------------------------------------------ interior layout (from the furniture layer of the plans)
def _mx(r, X=18.30):
    """Mirror a rectangle to the right-hand flat (the plans are symmetric about x = 9.15)."""
    return (round(X - r[2], 3), r[1], round(X - r[0], 3), r[3])


_MS = {"E": "W", "W": "E", "N": "N", "S": "S"}


def _ground(o, mirror=False):
    R = (lambda r: _mx(r)) if mirror else (lambda r: r)
    S = (lambda s: _MS[s]) if mirror else (lambda s: s)
    # living: L-sofa round a coffee table on a rug, TV console on the wall of the stairwell
    rug(o, *R((3.15, 6.25, 5.65, 8.55)))
    sofa(o, *R((3.10, 6.15, 4.00, 8.65)), S("W"))
    sofa(o, *R((4.00, 7.80, 5.05, 8.65)), "N")
    x, y = R((4.30, 6.70, 4.30, 6.70))[:2]
    coffee_round(o, (R((4.62, 0, 4.62, 0))[0]), 7.05, 0.38)
    media(o, *R((6.52, 5.60, 7.0, 7.50)), S("E"))
    sideboard(o, *R((6.52, 7.65, 7.0, 8.70)))
    # dining
    dining_set(o, *R((0.95, 6.35, 2.40, 8.20)), chairs=6)
    # kitchen: L along the side and back walls, island with stools towards the dining room
    counter(o, *R((0.25, 11.75, 4.10, 12.35)))
    counter(o, *R((0.25, 10.30, 0.85, 11.75)))
    tall_unit(o, *R((0.25, 9.70, 0.85, 10.30)))
    hob(o, *R((2.10, 11.80, 2.10, 12.30))[:1], 12.05)
    island(o, *R((1.80, 9.95, 4.05, 10.85)), "S")
    # bedroom (2) + walk-in wardrobe
    bed_set(o, *R((0.85, 12.45, 3.25, 14.45)), "S")
    wardrobe(o, *R((3.70, 12.45, 5.70, 13.05)))
    wardrobe(o, *R((3.70, 13.70, 5.70, 14.30)))
    # bedroom (1)
    bed_set(o, *R((2.10, 18.00, 4.70, 20.10)), "N", w=1.8)
    wardrobe(o, *R((5.20, 18.40, 6.40, 19.50)))
    # bathroom (1): WC, long vanity
    wc(o, *R((5.55, 15.40, 5.91, 15.92)), "S")
    vanity(o, *R((6.40, 15.50, 6.92, 17.20)), basins=2)
    # bathroom (2): WC, vanity, bathtub? (shower tray)
    wc(o, *R((3.56, 15.40, 3.92, 15.92)), "S")
    vanity(o, *R((2.55, 16.25, 4.00, 16.80)))
    # guest WC by the entrance
    wc(o, *R((7.89, 13.10, 8.25, 13.62)), S("W"))
    vanity(o, *R((8.58, 13.62, 9.02, 14.00)))


def _first(o):
    # left wing: bedrooms of the flat Δ3
    bed_set(o, 0.25, 7.58, 2.25, 9.98, "W")
    wardrobe(o, 0.25, 10.35, 2.55, 10.95)
    bed_set(o, 5.00, 7.58, 7.00, 9.98, "E")
    wardrobe(o, 4.70, 10.35, 7.00, 10.95)
    bed_set(o, 1.96, 14.30, 4.56, 16.40, "S", w=1.8)
    wardrobe(o, 6.40, 14.40, 7.00, 17.40)
    vanity(o, 2.55, 12.95, 3.92, 13.55, basins=2)
    wc(o, 4.04, 12.95, 4.40, 13.47, "S")
    shower(o, 4.65, 12.95, 5.55, 13.75)
    bathtub(o, 1.05, 11.05, 2.47, 11.75)
    wc(o, 1.39, 12.33, 1.75, 12.85, "N")
    # right wing: living, dining, kitchen
    rug(o, 13.60, 8.00, 16.20, 10.40)
    sofa(o, 13.76, 9.76, 15.56, 10.57, "N")
    sofa(o, 16.16, 7.61, 16.96, 9.41, "E")
    coffee_round(o, 14.71, 8.66, 0.40)
    media(o, 11.32, 7.25, 11.80, 9.19, "W")
    sideboard(o, 11.32, 10.20, 11.80, 12.40)
    dining_set(o, 13.69, 11.58, 15.51, 12.99, chairs=6)
    counter(o, 13.30, 16.85, 16.55, 17.45)
    tall_unit(o, 12.70, 16.85, 13.30, 17.45)
    hob(o, 14.90, 17.15)
    island(o, 13.72, 14.85, 15.48, 15.75, "S")
    tall_unit(o, 11.30, 15.90, 11.90, 17.45, h=2.2)
    wc(o, 12.08, 14.69, 12.60, 15.05, "E")
    vanity(o, 11.40, 15.36, 11.86, 15.76)


def _second(o, mirror=False):
    R = (lambda r: _mx(r)) if mirror else (lambda r: r)
    S = (lambda s: _MS[s]) if mirror else (lambda s: s)
    rug(o, *R((3.45, 6.35, 5.75, 8.60)))
    sofa(o, *R((3.55, 6.45, 4.45, 8.45)), S("W"))
    sofa(o, *R((4.45, 7.60, 5.60, 8.45)), "N")
    coffee_round(o, R((5.20, 0, 5.20, 0))[0], 6.95, 0.38)
    media(o, *R((6.50, 6.60, 7.0, 8.50)), S("E"))
    dining_set(o, *R((0.88, 6.45, 2.28, 8.26)), chairs=6)
    counter(o, *R((0.25, 12.25, 3.65, 12.85)))
    hob(o, R((1.90, 0, 1.90, 0))[0], 12.55)
    island(o, *R((1.05, 10.20, 2.80, 11.10)), "S")
    vanity(o, *R((1.75, 13.15, 2.25, 13.62)))
    wc(o, *R((2.62, 13.63, 2.98, 14.15)), "N")
    bed_set(o, *R((1.75, 14.58, 3.75, 17.19)), S("W"))
    wardrobe(o, *R((5.00, 16.20, 6.40, 16.85)))
    shower(o, *R((5.46, 12.95, 6.13, 13.85)))
    vanity(o, *R((5.30, 14.95, 6.70, 15.42)), basins=2)
    wc(o, *R((6.40, 12.95, 6.76, 13.47)), S("E"))


def _attic(o, mirror=False):
    R = (lambda r: _mx(r)) if mirror else (lambda r: r)
    S = (lambda s: _MS[s]) if mirror else (lambda s: s)
    bed_set(o, *R((1.00, 5.95, 3.00, 8.55)), S("W"))
    bed_set(o, *R((4.25, 5.95, 6.25, 8.55)), S("E"))
    wardrobe(o, *R((1.00, 9.15, 2.60, 9.75)), h=1.70)          # low ceiling of the attic
    wardrobe(o, *R((4.70, 9.15, 6.25, 9.75)), h=1.70)
    vanity(o, *R((1.00, 9.89, 2.60, 10.30)), basins=2)
    wc(o, *R((2.07, 11.44, 2.60, 11.80)), S("E"))


def _basement(o):
    for m in (False, True):
        R = (lambda r: _mx(r)) if m else (lambda r: r)
        wc(o, *R((1.75, 15.84, 2.27, 16.20)), "W" if not m else "E")
        vanity(o, *R((4.05, 16.15, 4.50, 16.65)))


# ------------------------------------------------------------------ outdoor placement
def _largest_rect(poly, step=0.1, min_w=0.6):
    """Largest axis-parallel rectangle inside a polygon (raster search)."""
    if poly.is_empty:
        return None
    x0, y0, x1, y1 = poly.bounds
    nx, ny = int((x1 - x0) / step), int((y1 - y0) / step)
    if nx < 2 or ny < 2:
        return None
    from shapely import contains_xy
    xs = x0 + (np.arange(nx) + 0.5) * step
    ys = y0 + (np.arange(ny) + 0.5) * step
    X, Y = np.meshgrid(xs, ys)
    inside = contains_xy(poly, X, Y)
    best, br = 0.0, None
    h = np.zeros(nx, int)
    for j in range(ny):
        h = np.where(inside[j], h + 1, 0)
        stack = []
        for i in range(nx + 1):
            cur = h[i] if i < nx else 0
            start = i
            while stack and stack[-1][1] >= cur:
                s, hh = stack.pop()
                w = (i - s) * step
                H = hh * step
                if w >= min_w and H >= min_w and w * H > best:
                    best = w * H
                    br = (x0 + s * step, y0 + (j - hh + 1) * step, x0 + i * step, y0 + (j + 1) * step)
                start = s
            stack.append((start, cur))
    return br


def _side_to(rect, foot):
    """Side of the rectangle nearest to the building (backs of the sofas / BBQ against the facade)."""
    x0, y0, x1, y1 = rect
    from shapely.geometry import LineString
    sides = {"N": LineString([(x0, y1), (x1, y1)]), "S": LineString([(x0, y0), (x1, y0)]),
             "E": LineString([(x1, y0), (x1, y1)]), "W": LineString([(x0, y0), (x0, y1)])}
    return min(sides, key=lambda k: sides[k].distance(foot.boundary))


def outdoor(o, free, foot, with_bbq=True):
    """Furnish one free outdoor area: lounge set, dining table and barbecue as far as they fit."""
    placed = []
    area = free
    rect = _largest_rect(area)
    if not rect:
        return placed
    x0, y0, x1, y1 = rect
    W, H = x1 - x0, y1 - y0
    side = _side_to(rect, foot)
    used = []
    # 1) lounge set at one end of the largest rectangle
    if min(W, H) >= 2.0 and max(W, H) >= 2.4:
        if W >= H:
            lr = (x0, y0, x0 + min(2.6, W), y1) if side in "NS" else (x0, y0, x0 + min(2.6, W), y1)
            lr = (lr[0], lr[1], lr[2], lr[1] + min(H, 2.4)) if side == "S" else (lr[0], lr[3] - min(H, 2.4), lr[2], lr[3]) if side == "N" else lr
        else:
            lr = (x0, y0, x1, y0 + min(2.6, H))
            lr = (lr[0], lr[1], lr[0] + min(W, 2.4), lr[3]) if side == "W" else (lr[2] - min(W, 2.4), lr[1], lr[2], lr[3]) if side == "E" else lr
        out_lounge(o, *lr, side)
        used.append(sbox(*lr).buffer(0.6, join_style=2))
        placed.append("lounge")
    elif min(W, H) >= 0.75 and max(W, H) >= 2.2:
        # narrow balcony: two sunbeds / chairs with a small table
        if W >= H:
            sunbed(o, x0 + 0.1, y0 + (H - 0.7) / 2, x0 + 2.1, y0 + (H + 0.7) / 2)
            used.append(sbox(x0, y0, x0 + 2.3, y1).buffer(0.4, join_style=2))
        else:
            sunbed(o, x0 + (W - 0.7) / 2, y0 + 0.1, x0 + (W + 0.7) / 2, y0 + 2.1)
            used.append(sbox(x0, y0, x1, y0 + 2.3).buffer(0.4, join_style=2))
        placed.append("sunbed")
    area = area.difference(unary_union(used)) if used else area
    # 2) dining table
    r2 = _largest_rect(area)
    if r2:
        W2, H2 = r2[2] - r2[0], r2[3] - r2[1]
        if min(W2, H2) >= 2.0 and max(W2, H2) >= 2.7:
            cx, cy = (r2[0] + r2[2]) / 2, (r2[1] + r2[3]) / 2
            if W2 >= H2:
                rr = (cx - 1.45, cy - 1.0, cx + 1.45, cy + 1.0)
            else:
                rr = (cx - 1.0, cy - 1.45, cx + 1.0, cy + 1.45)
            out_dining(o, *rr, chairs=6)
            area = area.difference(sbox(*rr).buffer(0.5, join_style=2))
            placed.append("dining6")
        elif min(W2, H2) >= 1.7 and max(W2, H2) >= 2.0:
            cx, cy = (r2[0] + r2[2]) / 2, (r2[1] + r2[3]) / 2
            rr = (cx - 1.0, cy - 0.85, cx + 1.0, cy + 0.85) if W2 >= H2 else (cx - 0.85, cy - 1.0, cx + 0.85, cy + 1.0)
            out_dining(o, *rr, chairs=4)
            area = area.difference(sbox(*rr).buffer(0.5, join_style=2))
            placed.append("dining4")
    # 3) barbecue against the facade or the railing
    if with_bbq:
        r3 = _largest_rect(area, min_w=0.65)
        if r3 and max(r3[2] - r3[0], r3[3] - r3[1]) >= 1.3:
            x0, y0, x1, y1 = r3
            if x1 - x0 >= y1 - y0:
                bb = (x0 + 0.05, y0 + 0.02, x0 + 1.25, y0 + 0.62)
            else:
                bb = (x0 + 0.02, y0 + 0.05, x0 + 0.62, y0 + 1.25)
            bbq(o, *bb)
            placed.append("bbq")
    return placed


def build(add, levels, free_areas: dict, foot: dict) -> dict:
    """All the furniture; returns what was placed outside, per storey."""
    o = _Out(add, "basement", levels["basement"]); _basement(o)
    o = _Out(add, "ground", levels["ground"]); _ground(o); _ground(o, mirror=True)
    o = _Out(add, "first", levels["first"]); _first(o)
    o = _Out(add, "second", levels["second"]); _second(o); _second(o, mirror=True)
    o = _Out(add, "attic", levels["attic"]); _attic(o); _attic(o, mirror=True)
    report = {}
    for st, polys in free_areas.items():
        o = _Out(add, st, levels[st])
        ps = sorted([p for p in polys if p.area >= 3.0], key=lambda g: -g.area)
        # one barbecue per flat: on its largest terrace (the 1st floor is one flat; the other floors have a flat on each side)
        if st == "first":
            grill = {id(ps[0])} if ps else set()
        else:
            grill = set()
            for side in (lambda g: g.centroid.x < 9.15, lambda g: g.centroid.x >= 9.15):
                c = [p for p in ps if side(p) and p.area >= 8.0]
                if c:
                    grill.add(id(c[0]))
        for i, p in enumerate(ps):
            report[f"{st}-{i + 1}"] = outdoor(o, p, foot[st], with_bbq=id(p) in grill)
    return report
