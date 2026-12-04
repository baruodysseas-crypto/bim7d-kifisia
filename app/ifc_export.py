"""IFC4 export of the 7D-BIM model (ISO 16739-1), so that it opens in Revit, ArchiCAD, BIMvision, BlenderBIM, Solibri ...

* Spatial structure: IfcProject > IfcSite (latitude/longitude, true north) > IfcBuilding > IfcBuildingStorey (one per storey).
* Every element of the model becomes an IfcElement of its class (IfcWall, IfcColumn, IfcBeam, IfcSlab, IfcWindow, IfcDoor, ...)
  with its geometry (IfcTriangulatedFaceSet, the same solids as the 3D view), its IfcMaterial and base quantities.
* The 4D-7D data of each element go to the property set ``BIM7D_Lifecycle``:
  material, construction cost allocated to the element (net, with overheads), the price-book items it carries, service life and
  maintenance cycle (EN 15459 / ISO 15686), construction task and weeks of the 4D schedule, embodied carbon (A1-A3),
  ownership (common part, apartment, exclusive use of the open space) - and ``Pset_ServiceLife`` / ``Pset_EnvironmentalImpactIndicators``-style values.
* Each property (apartments D1-D5, common parts) is an IfcZone grouping its elements, so viewers can filter by owner.
* Building-level costs that belong to no single element (excavation, MEP, lift, kitchens, cleaning ...) are listed on the IfcBuilding.
"""
from __future__ import annotations

import math
import time
import uuid
from pathlib import Path
from typing import Any

import numpy as np

# price-book items carried by each kind of element (the rest are building-level costs); measure used to share an item
_STRUCT = ["concrete_struct", "formwork_struct", "rebar_struct"]
_MASONRY_EXT = ["masonry_ext", "etics", "plaster_rough", "plaster_fine", "skim_coat", "painting"]
_MASONRY_INT = ["masonry_int", "plaster_rough", "plaster_fine", "skim_coat", "painting"]

LIFE_EN1990 = 50          # design working life of the structure (EN 1990, category 4: buildings)

OWN_COMMON = ("Κοινόχρηστο", "Common part")


def _items_of(e: dict) -> tuple[list[str], str]:
    k, mat, nm = e["kind"], (e.get("material") or ""), e.get("name", "").lower()
    if k == "footing":
        return ["concrete_found", "formwork_found", "rebar_found"], "volume"
    if k in ("column", "beam", "stair", "slab"):
        if "frame" in nm and k in ("column", "beam"):
            return ["balcony_frames"], "volume"
        items = list(_STRUCT)
        if k == "slab" and "floor slab" in nm:
            items += ["floor_fill", "flooring"]
        return items, "volume"
    if k == "roof":
        return _STRUCT + ["roof_waterproof"], "volume"
    if k == "wall":
        if mat == "concrete":
            return (["ramp_walls"] if "ramp" in nm else _STRUCT), "volume"
        return (_MASONRY_INT if "internal" in nm else _MASONRY_EXT), "face"
    if k == "window":
        return ["windows"], "area"
    if k == "door":
        if "garage" in nm:
            return ["garage_door"], "count"
        if "entrance" in nm:
            return ["door_frames"], "count"
        return ["interior_doors"], "count"
    if k == "railing":
        return ["railings"], "length"
    if k == "pergola":
        if "planter" in nm:
            return ["planters"], "volume"
        if "cladding" in nm or "louvre" in nm:
            return ["wood_cladding"], "area"
        return ["pergolas"], "area"
    if k == "fence":
        return ["fence"], "length"
    if k == "vegetation":
        return ["trees", "hedges"], "count"
    if k == "site":
        return ["paving", "landscape_works"], "area"
    return [], "count"


def _measure(e: dict, how: str) -> float:
    q = e.get("qty") or {}
    if how == "volume":
        return float(q.get("volume_m3") or 0.0)
    if how == "face":
        return float(q.get("face_area_m2") or q.get("area_m2") or 0.0)
    if how == "area":
        return float(q.get("face_area_m2") or q.get("area_m2") or q.get("plan_area_m2") or q.get("surface_m2") or 0.0) or 1.0
    if how == "length":
        return float(q.get("length_m") or 0.0) or 1.0
    return 1.0


def allocate_costs(project: dict, cost_res: dict) -> tuple[dict[str, dict], list[dict]]:
    """Construction cost (net, incl. overheads) of every element: each price-book item is shared among the elements that carry it,
    in proportion to their volume / face area / length / count. Returns (per element, building-level lines)."""
    mult = cost_res["net"] / cost_res["direct"] if cost_res.get("direct") else 1.0
    lines = {l["key"]: l for l in cost_res["lines"]}
    carriers: dict[str, list[tuple[str, float]]] = {}
    meta: dict[str, dict] = {}
    for e in project["elements"]:
        items, how = _items_of(e)
        meta[e["id"]] = {"items": [], "cost": 0.0, "frac": {}}
        m = _measure(e, how)
        for k in items:
            if k in lines and m > 0:
                carriers.setdefault(k, []).append((e["id"], m))
    for k, lst in carriers.items():
        tot = sum(m for _, m in lst)
        val = lines[k]["total"] * mult
        for eid, m in lst:
            meta[eid]["cost"] += val * m / tot
            meta[eid]["items"].append(k)
            meta[eid]["frac"][k] = m / tot
    building = [{"key": k, "el": l["el"], "en": l["en"], "cost": round(l["total"] * mult, 2)} for k, l in lines.items() if k not in carriers and l["total"]]
    return meta, building


def _life(items: list[str], comps: list[dict]) -> dict[str, Any]:
    """Service life and maintenance of an element from the life-cycle components of its price-book items."""
    out = {"life": None, "component": "", "annual_pct": None, "cycles": []}
    for c in comps:
        if any(k in c["items"] for k in items):
            if c["id"] == "structure":
                out["life"] = out["life"] or LIFE_EN1990
            elif c.get("replace_every"):
                out["cycles"].append(f"{c.get('el', c['id'])}: {c['replace_every']} έτη / years ({round(100 * c.get('replace_pct', 1.0))}%)")
            if not out["component"]:
                out["component"] = c.get("el", c["id"])
                out["annual_pct"] = c.get("annual_pct")
                if c.get("replace_every") and c.get("replace_pct", 1.0) >= 0.99:
                    out["life"] = c["replace_every"]
    if out["life"] is None and items:
        out["life"] = LIFE_EN1990
    return out


def owner_ids(project: dict) -> dict[str, tuple[str, list[str]]]:
    """Ownership of every element (Greek horizontal property): frame, facades, roof, stairs, basement and site are common parts;
    windows, doors, internal walls, balcony railings, planters and furniture belong to the apartment they are in (by storey and side);
    open-space elements of an exclusive use (ΑΧ) carry its holder. Returns {element id: (kind, ids)} with kind
    "common" (ids []), "apartment" (ids of apartments) or "exclusive" ([ΑΧ id, holder apartment id])."""
    els = project["elements"]
    st_key = {s["id"]: s["key"] for s in project.get("storeys") or []}
    fx = [e["bbox"] for e in els if e["kind"] == "footing" and e.get("bbox")]
    xc = (min(b[0] for b in fx) + max(b[3] for b in fx)) / 2 if fx else 0.0
    # the private stair of D4 tells on which side D4 is; D1 is west (its garden is the west one, exclusive-use diagram)
    d4_west = True
    for e in els:
        if e["kind"] == "stair" and "Δ4" in e.get("name", "") and e.get("bbox"):
            d4_west = (e["bbox"][0] + e["bbox"][3]) / 2 < xc
    by_storey = {"ground": ("D1", "D2"), "first": ("D3", "D3"), "second": ("D4", "D5") if d4_west else ("D5", "D4"),
                 "attic": ("D4", "D5") if d4_west else ("D5", "D4")}
    private = {"window", "door", "railing", "pergola", "furniture"}
    out: dict[str, tuple[str, list[str]]] = {}
    for e in els:
        pr = e.get("props") or {}
        nm = e.get("name", "").lower()
        if pr.get("owner"):
            out[e["id"]] = ("exclusive", [str(pr.get("exclusive_use", "")), str(pr["owner"])])
            continue
        key = st_key.get(e.get("storey"))
        is_private = e["kind"] in private or (e["kind"] == "wall" and "internal" in nm) or (e["kind"] == "stair" and "private" in nm)
        if not is_private or key not in by_storey or "entrance door (timber)" in nm or "entrance side light" in nm or "garage" in nm:
            out[e["id"]] = ("common", [])
            continue
        w, east = by_storey[key]
        b = e.get("bbox")
        if w == east or not b or b[3] <= xc + 0.05:
            ids = [w]
        elif b[0] >= xc - 0.05:
            ids = [east]
        else:
            ids = [w, east]
        out[e["id"]] = ("apartment", ids)
    return out


def owners(project: dict) -> dict[str, tuple[str, str]]:
    """Ownership label (el, en) of every element, see owner_ids."""
    apts = {a["id"]: a for a in project.get("apartments") or []}
    name = lambda i: (apts.get(i, {}).get("name_el", i), apts.get(i, {}).get("name_en", i))
    out = {}
    for eid, (kind, ids) in owner_ids(project).items():
        if kind == "common":
            out[eid] = OWN_COMMON
        elif kind == "exclusive":
            out[eid] = (f"Αποκλειστική χρήση {ids[0]} – {ids[1].replace('D', 'Δ')}", f"Exclusive use {ids[0]} – {ids[1]}")
        else:
            out[eid] = (" / ".join(name(i)[0] for i in ids), " / ".join(name(i)[1] for i in ids))
    return out


def element_guid(eid: str) -> str:
    """Stable IFC GlobalId of an element (the same in every export, so that the COBie sheet links to the IFC)."""
    return _compress(uuid.uuid5(uuid.NAMESPACE_URL, "bim7d-kifisia/" + eid).hex)


_B64 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"


def _compress(g: str) -> str:
    """128-bit hex -> 22-character IFC GlobalId (the same algorithm as ifcopenshell.guid.compress)."""
    bs = [int(g[i:i + 2], 16) for i in range(0, 32, 2)]

    def b64(v: int, n: int = 4) -> str:
        return "".join(_B64[(v // 64 ** i) % 64] for i in range(n))[::-1]
    return b64(bs[0], 2) + "".join(b64((bs[i] << 16) + (bs[i + 1] << 8) + bs[i + 2]) for i in range(1, 16, 3))


def _guid() -> str:
    import ifcopenshell.guid
    return ifcopenshell.guid.compress(uuid.uuid4().hex)


IFC_CLASS_FIX = {"IfcSite": "IfcGeographicElement"}        # the site pieces are terrain, not extra IfcSite objects


def export(project: dict, glb: Path, out: Path, cost_res: dict, schedule_res: dict, life_comps: list[dict], materials: dict, lang: str = "el") -> dict[str, Any]:
    import ifcopenshell
    import ifcopenshell.api.aggregate
    import ifcopenshell.api.context
    import ifcopenshell.api.group
    import ifcopenshell.api.material
    import ifcopenshell.api.project
    import ifcopenshell.api.pset
    import ifcopenshell.api.root
    import ifcopenshell.api.spatial
    import ifcopenshell.api.unit
    import trimesh

    L = (lambda el, en: el) if lang == "el" else (lambda el, en: en)
    meta = project["meta"]
    f = ifcopenshell.api.project.create_file(version="IFC4")
    proj = ifcopenshell.api.root.create_entity(f, ifc_class="IfcProject", name=project.get("name") or project["id"])
    import ifcopenshell.api.unit as _u
    units = [_u.add_si_unit(f, unit_type="LENGTHUNIT"), _u.add_si_unit(f, unit_type="AREAUNIT"), _u.add_si_unit(f, unit_type="VOLUMEUNIT"),
             _u.add_si_unit(f, unit_type="PLANEANGLEUNIT"), f.createIfcMonetaryUnit("EUR")]
    ifcopenshell.api.unit.assign_unit(f, units=units)                       # metre, m², m³, radian, euro
    model_ctx = ifcopenshell.api.context.add_context(f, context_type="Model")
    body = ifcopenshell.api.context.add_context(f, context_type="Model", context_identifier="Body", target_view="MODEL_VIEW", parent=model_ctx)
    # true north: the model +y axis points to bearing 30 deg (cadastre), so north is (-sin30, cos30) in model axes
    rot = math.radians(float(meta.get("north_bearing_deg", 30.1)))
    model_ctx.TrueNorth = f.createIfcDirection((-math.sin(rot), math.cos(rot)))

    site = ifcopenshell.api.root.create_entity(f, ifc_class="IfcSite", name=L("Οικόπεδο", "Site"))
    loc = meta.get("location") or {}

    def dms(v: float) -> tuple[int, int, int, int]:
        s = -1 if v < 0 else 1
        v = abs(v)
        d = int(v); m = int((v - d) * 60); sec = (v - d - m / 60) * 3600
        return (s * d, s * m, s * int(sec), s * int(round((sec - int(sec)) * 1e6)))
    if loc.get("lat") is not None:
        site.RefLatitude, site.RefLongitude = dms(float(loc["lat"])), dms(float(loc["lon"]))
        site.RefElevation = float(loc.get("altitude_m") or 0.0)
    site.LandTitleNumber = str((meta.get("permit") or {}).get("number", "")) or None
    bldg = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuilding", name=project.get("name") or "Building")
    addr = loc.get("address")
    if addr:
        bldg.BuildingAddress = f.createIfcPostalAddress(None, None, None, None, [addr], None, loc.get("municipality"), None, None, "GR")
    ifcopenshell.api.aggregate.assign_object(f, products=[site], relating_object=proj)
    ifcopenshell.api.aggregate.assign_object(f, products=[bldg], relating_object=site)
    origin = f.createIfcAxis2Placement3D(f.createIfcCartesianPoint((0.0, 0.0, 0.0)))
    site.ObjectPlacement = f.createIfcLocalPlacement(None, origin)
    bldg.ObjectPlacement = f.createIfcLocalPlacement(site.ObjectPlacement, origin)
    storeys = {}
    for s in project.get("storeys") or []:
        st = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingStorey", name=s.get(f"name_{lang}") or s["id"])
        st.Elevation = float(s.get("elevation_m") or 0.0)
        st.ObjectPlacement = f.createIfcLocalPlacement(bldg.ObjectPlacement, origin)   # geometry is in model coordinates
        ifcopenshell.api.aggregate.assign_object(f, products=[st], relating_object=bldg)
        storeys[s["id"]] = st

    # project / building data
    perm = meta.get("permit") or {}
    ifcopenshell.api.pset.edit_pset(f, pset=ifcopenshell.api.pset.add_pset(f, product=bldg, name="BIM7D_Project"), properties={
        "PermitNumber": str(perm.get("number", "")), "PermitDate": str(perm.get("date", "")), "PermitAuthority": str(perm.get("authority", "")),
        "GrossFloorArea_m2": float(meta.get("gfa_m2") or 0.0), "ConstructionCostNet_EUR": round(cost_res["net"], 2),
        "ConstructionCostWithVAT_EUR": round(cost_res["total_with_vat"], 2), "PriceBase": str(cost_res.get("base_period", "")),
        "ConstructionWeeks": int(schedule_res.get("weeks") or 0), "Generator": "7D-BIM Lifecycle (bim7d-kifisia)"})

    alloc, building_lines = allocate_costs(project, cost_res)
    ifcopenshell.api.pset.edit_pset(f, pset=ifcopenshell.api.pset.add_pset(f, product=bldg, name="BIM7D_BuildingLevelCosts"), properties={
        (l["en"][:60] or l["key"]): l["cost"] for l in building_lines})
    task_of = {}
    for t in schedule_res.get("tasks") or []:
        task_of[t["id"]] = t
    from . import schedule as _sch
    item_task = {l["key"]: l.get("task") for l in cost_res["lines"]}
    own = owners(project)
    lines_by_key = {l["key"]: l for l in cost_res["lines"]}
    co2_up = 1 + float((materials or {}).get("uplift_A4_A5_pct", 0.0)) / 100.0
    co2 = (materials or {}).get("items", {})
    mats: dict[str, Any] = {}
    zones: dict[str, list] = {}

    # geometry: the meshes of the 3D view (one node per element, Y-up -> back to Z-up)
    scene = trimesh.load(str(glb), force="scene")
    Rinv = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
    geo: dict[str, Any] = {}
    for node in scene.graph.nodes_geometry:
        T, g = scene.graph[node]
        m = scene.geometry[g]
        v = trimesh.transform_points(m.vertices, Rinv @ T)
        geo[node] = (np.round(v, 4), m.faces)

    from . import classification as _cls
    cls_src = {k: f.createIfcClassification(v["name"].split(" ")[0] if k == "uniclass" else "CSI", v["edition"], None, v["name"], None, v["location"], None)
               for k, v in _cls.CLASS_SOURCES.items()}
    refs: dict[tuple[str, str], Any] = {}
    ref_objs: dict[tuple[str, str], list] = {}

    def classify_obj(obj: Any, src: str, code: str, title: str) -> None:
        key = (src, code)
        if key not in refs:
            refs[key] = f.createIfcClassificationReference(None, code, title, cls_src[src], None, None)
        ref_objs.setdefault(key, []).append(obj)
    classify_obj(bldg, "uniclass", *_cls.BUILDING_CLASS["uniclass"])
    classify_obj(bldg, "omniclass", *_cls.BUILDING_CLASS["omniclass"])

    n_el = 0
    for e in project["elements"]:
        if e["id"] not in geo:
            continue
        cls = IFC_CLASS_FIX.get(e.get("ifc_class") or "IfcBuildingElementProxy", e.get("ifc_class") or "IfcBuildingElementProxy")
        try:
            el = ifcopenshell.api.root.create_entity(f, ifc_class=cls, name=e.get("name") or e["id"])
        except Exception:
            el = ifcopenshell.api.root.create_entity(f, ifc_class="IfcBuildingElementProxy", name=e.get("name") or e["id"])
        el.Tag = e["id"]
        el.GlobalId = element_guid(e["id"])
        el.ObjectPlacement = f.createIfcLocalPlacement((storeys.get(e.get("storey")) or bldg).ObjectPlacement, origin)
        v, fc = geo[e["id"]]
        pts = f.createIfcCartesianPointList3D([tuple(map(float, p)) for p in v])
        tfs = f.createIfcTriangulatedFaceSet(pts, None, True, [tuple(int(i) + 1 for i in t) for t in fc], None)
        col = ((e.get("props") or {}).get("color") or "#c0c0c0").lstrip("#")
        rgb = f.createIfcColourRgb(None, int(col[0:2], 16) / 255, int(col[2:4], 16) / 255, int(col[4:6], 16) / 255)
        transp = 0.7 if e["kind"] == "window" else 0.0
        style = f.createIfcSurfaceStyle(None, "BOTH", [f.createIfcSurfaceStyleShading(rgb, transp)])
        f.createIfcStyledItem(tfs, [style], None)
        rep = f.createIfcShapeRepresentation(body, "Body", "Tessellation", [tfs])
        el.Representation = f.createIfcProductDefinitionShape(None, None, [rep])
        if e.get("storey") in storeys:
            ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=storeys[e["storey"]])
        else:
            ifcopenshell.api.spatial.assign_container(f, products=[el], relating_structure=site)
        mname = e.get("material") or "unknown"
        if mname not in mats:
            mats[mname] = ifcopenshell.api.material.add_material(f, name=mname, category=mname)
        ifcopenshell.api.material.assign_material(f, products=[el], type="IfcMaterial", material=mats[mname])

        cl = _cls.classify(e)
        classify_obj(el, "uniclass", *cl["uniclass_ss"])
        classify_obj(el, "uniclass", *cl["uniclass_ef"])
        classify_obj(el, "omniclass", *cl["omniclass"])
        a = alloc.get(e["id"], {"items": [], "cost": 0.0, "frac": {}})
        lf = _life(a["items"], life_comps)
        tasks = sorted({item_task.get(k) for k in a["items"] if item_task.get(k) is not None})
        link_tasks = [tid for tid, ln in _sch.TASK_LINKS.items() if e["kind"] in ln.get("kinds", [])]
        tids = link_tasks or tasks
        ts = [task_of[t] for t in tids if t in task_of]
        o_el, o_en = own.get(e["id"], OWN_COMMON)
        q = e.get("qty") or {}
        kg = sum(fr * lines_by_key[k]["qty"] * float(co2.get(k, {}).get("kg", 0.0)) for k, fr in a["frac"].items()) * co2_up
        props = {
            "ElementId": e["id"], "ElementCode": cl["code"], "Kind": e["kind"], "Material": mname,
            "LOD": cl["lod"], "LOD_Basis": "BIMForum LOD Specification; EN 17412-1 level of information need",
            "Uniclass2015_Ss": " ".join(cl["uniclass_ss"]), "Uniclass2015_EF": " ".join(cl["uniclass_ef"]), "OmniClass21": " ".join(cl["omniclass"]),
            "ConstructionCost_EUR": round(a["cost"], 2),
            "CostItems": ", ".join(a["items"]) or L("κόστος σε επίπεδο κτιρίου", "building-level cost"),
            "ServiceLife_years": int(lf["life"]) if lf["life"] else None,
            "MaintenanceComponent": lf["component"] or None,
            "AnnualMaintenance_pctOfCost": lf["annual_pct"],
            "ReplacementCycles": "; ".join(lf["cycles"]) or None,
            "EmbodiedCarbon_A1A5_kgCO2e": round(kg, 1) if kg else None,
            "Ownership": L(o_el, o_en), "Ownership_el": o_el, "Ownership_en": o_en,
            "ConstructionTask": " / ".join(t["name"] for t in ts) or None,
            "ConstructionStartWeek": min((t["start_week"] for t in ts), default=None),
            "ConstructionEndWeek": max((t["end_week"] for t in ts), default=None),
        }
        ifcopenshell.api.pset.edit_pset(f, pset=ifcopenshell.api.pset.add_pset(f, product=el, name="BIM7D_Lifecycle"),
                                        properties={k: v for k, v in props.items() if v is not None})
        if lf["life"]:
            ifcopenshell.api.pset.edit_pset(f, pset=ifcopenshell.api.pset.add_pset(f, product=el, name="Pset_ServiceLife"),
                                            properties={"ServiceLifeDuration": f"P{int(lf['life'])}Y"})
        # base quantities
        qs = []
        if q.get("volume_m3"):
            qs.append(f.createIfcQuantityVolume("NetVolume", None, None, float(q["volume_m3"]), None))
        ar = q.get("face_area_m2") or q.get("area_m2") or q.get("plan_area_m2")
        if ar:
            qs.append(f.createIfcQuantityArea("NetArea", None, None, float(ar), None))
        if q.get("length_m"):
            qs.append(f.createIfcQuantityLength("Length", None, None, float(q["length_m"]), None))
        if q.get("height_m"):
            qs.append(f.createIfcQuantityLength("Height", None, None, float(q["height_m"]), None))
        if qs:
            eq = f.createIfcElementQuantity(_guid(), None, "BaseQuantities", None, "BIM7D", qs)
            f.createIfcRelDefinesByProperties(_guid(), None, None, None, [el], eq)
        zones.setdefault(L(o_el, o_en), []).append(el)
        n_el += 1

    for key, objs in ref_objs.items():
        f.createIfcRelAssociatesClassification(_guid(), None, None, None, objs, refs[key])
    # one IfcZone per owner (apartment, common parts, exclusive uses)
    for zname, prods in zones.items():
        z = ifcopenshell.api.root.create_entity(f, ifc_class="IfcZone", name=zname)
        z.ObjectType = "Ownership"
        f.createIfcRelAssignsToGroup(_guid(), None, None, None, prods, None, z)
    f.header.file_name.name = out.name
    f.header.file_name.organization = ("7D-BIM Lifecycle",)
    out.parent.mkdir(parents=True, exist_ok=True)
    f.write(str(out))
    return {"elements": n_el, "zones": len(zones), "materials": len(mats), "bytes": out.stat().st_size,
            "allocated_cost": round(sum(a["cost"] for a in alloc.values()), 2), "building_level_cost": round(sum(l["cost"] for l in building_lines), 2)}
