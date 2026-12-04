"""Classification, coding and level of development (LOD) of the model elements.

* Uniclass 2015 (NBS): table EF (elements/functions) and table Ss (systems) for every element, SL (spaces/locations) for spaces,
  En (entities) for the building. Codes from the NBS tables (EF v1.16, Ss v1.25, SL v1.22, En v1.23).
* OmniClass Table 21 – Elements (CSI / NBIMS-US V3 2.4.4.4).
* Element code: <project>-<storey>-<group>-<number>, e.g. KIF-S02-WIN-0090 (project KIF, storey S02 = 1st floor, windows, element E00090).
* LOD (BIMForum Level of Development Specification) per element category, with what each level means for this model and on what
  sources it rests; together with the Level of Information Need of EN 17412-1 (geometry / alphanumeric information / documentation).
"""
from __future__ import annotations

from typing import Any

PROJECT_CODE = "KIF"
CLASS_SOURCES = {
    "uniclass": {"name": "Uniclass 2015", "edition": "NBS, EF v1.16, Ss v1.25, SL v1.22, En v1.23", "location": "https://uniclass.thenbs.com"},
    "omniclass": {"name": "OmniClass Table 21 – Elements", "edition": "CSI 2012 / NBIMS-US V3 2.4.4.4", "location": "https://www.csiresources.org/standards/omniclass"},
}
BUILDING_CLASS = {"uniclass": ("En_45_10_47", "Long-term residential buildings"), "omniclass": ("11-12 21 00", "Multiple-family residence")}

# LOD of each category: level, what is modelled (el/en), source
LOD = {
    "foundation": (300, "Πέδιλα και συνδετήριες δοκοί με πραγματικές διαστάσεις, θέση και στάθμη από τους ξυλοτύπους της στατικής μελέτης.",
                   "Footings and tie beams with true size, position and level from the formwork drawings of the structural design.", "Στατική μελέτη – ξυλότυποι Σ01"),
    "frame": (300, "Υποστυλώματα, τοιχεία, δοκοί και πλάκες με πραγματικές διατομές και θέσεις· χωρίς οπλισμό και λεπτομέρειες κόμβων (LOD 350/400).",
              "Columns, RC walls, beams and slabs with true sections and positions; no reinforcement or joint details (LOD 350/400).", "Στατική μελέτη – ξυλότυποι Σ01–Σ06, DXF τοιχοποιίας"),
    "masonry": (300, "Τοιχοποιία με πραγματικό πάχος και θέση, θερμοπρόσοψη ως ξεχωριστή στρώση, ανοίγματα με ανώφλια.",
                "Masonry with true thickness and position, ETICS as a separate layer, openings with lintels.", "DXF τοιχοποιίας (διορθωμένο), αρχιτεκτονικές κατόψεις"),
    "openings": (300, "Κουφώματα με πραγματικό άνοιγμα, ποδιά, ύψος και συντελεστή U από τον πίνακα κουφωμάτων· γενικό προφίλ πλαισίου.",
                 "Windows and doors with true opening, sill, height and U-value from the window schedule; generic frame profile.", "Πίνακας κουφωμάτων, μελέτη ΚΕΝΑΚ"),
    "stairs": (300, "Κλίμακες με πραγματικά σκαλοπάτια, πλατύσκαλα και στάθμες.", "Stairs with true steps, landings and levels.", "Αρχιτεκτονικά, τομές"),
    "roof": (300, "Πλάκα δώματος/στέγης με πάχος και στάθμες· στεγάνωση και μόνωση ως ιδιότητες, όχι ως στρώσεις.",
             "Roof slab with thickness and levels; waterproofing and insulation as properties, not as layers.", "Τομές, μελέτη ΚΕΝΑΚ"),
    "railings": (200, "Κιγκλιδώματα ως γενικά πάνελ σωστού ύψους και μήκους· χωρίς στηρίξεις.", "Balustrades as generic panels of correct height and length; no fixings.", "Αρχιτεκτονικές όψεις"),
    "timber": (200, "Πέργκολες, ξύλινες επενδύσεις, ζαρντινιέρες σε προσεγγιστική μορφή και θέση.", "Pergolas, timber claddings, planters with approximate shape and position.", "Rhino 3D, φωτορεαλιστικά"),
    "site": (200, "Έδαφος, πλακοστρώσεις, περίφραξη, ράμπα σε προσεγγιστική γεωμετρία· αποκλειστικές χρήσεις από το διάγραμμα.",
             "Terrain, paving, fence, ramp with approximate geometry; exclusive uses from the diagram.", "Τοπογραφικό, διάγραμμα αποκλειστικών χρήσεων, Rhino"),
    "vegetation": (200, "Δέντρα και φυτεύσεις ως ενδεικτικά αντικείμενα (θέση, μέγεθος).", "Trees and planting as indicative objects (position, size).", "Rhino 3D, διάγραμμα φύτευσης"),
    "furniture": (100, "Έπιπλα μόνο για οπτική απόδοση· δεν μετέχουν σε ποσότητες, κόστος ή ελέγχους.", "Furniture for visualisation only; not used in quantities, cost or checks.", "Αρχιτεκτονικές κατόψεις (#ΕΠΙΠΛΑ)"),
    "mep": (100, "Η/Μ εγκαταστάσεις και ανελκυστήρας χωρίς γεωμετρία: μόνο ως δεδομένα (κόστος, διάρκεια ζωής, συντήρηση, COBie).",
            "MEP and lift without geometry: only as data (cost, service life, maintenance, COBie).", "Τεύχη Η/Μ, προϋπολογισμός"),
}
LOD_LABEL = {100: ("Εννοιολογικό – σύμβολο ή μόνο δεδομένα", "Conceptual – symbol or data only"),
             200: ("Προσεγγιστική γεωμετρία (μέγεθος, σχήμα, θέση)", "Approximate geometry (size, shape, location)"),
             300: ("Ακριβής γεωμετρία (πραγματικές διαστάσεις, θέση, προσανατολισμός)", "Precise geometry (true size, shape, location, orientation)"),
             350: ("Ακριβής γεωμετρία με διεπαφές/συνδέσεις", "Precise geometry with interfaces / connections"),
             400: ("Γεωμετρία κατασκευής / κατασκευαστικά σχέδια", "Fabrication geometry / shop drawings")}

GROUP = {"footing": "FND", "column": "COL", "beam": "BEA", "slab": "SLB", "roof": "ROF", "wall": "WAL", "window": "WIN", "door": "DOR", "stair": "STR",
         "railing": "RAL", "pergola": "PRG", "furniture": "FUR", "site": "SIT", "vegetation": "VEG", "fence": "FEN"}


def classify(e: dict[str, Any]) -> dict[str, Any]:
    """Uniclass EF + Ss, OmniClass 21, LOD category of one element."""
    k, nm, mat = e["kind"], e.get("name", "").lower(), (e.get("material") or "")
    st = e.get("storey") or ""
    below = st == "S00"
    if k == "footing":
        r = (("EF_20_05_30", "Foundations"), ("Ss_20_05_15_70", "Reinforced concrete pad and strip foundation systems"),
             ("21-01 10 10 30", "Column Foundations"), "foundation")
    elif k == "column":
        r = (("EF_20_10_30", "Framed structures"), ("Ss_20_30_75_70", "Reinforced concrete column systems"), ("21-02 10 10 10", "Floor Structural Frame"), "frame")
    elif k == "beam":
        if "lintel" in nm:
            r = (("EF_25_10", "Walls"), ("Ss_20_20_75_70", "Reinforced concrete beam systems"), ("21-02 20 10 20", "Exterior Wall Construction"), "masonry")
        else:
            r = (("EF_20_10_30", "Framed structures"), ("Ss_20_20_75_70", "Reinforced concrete beam systems"), ("21-02 10 10 10", "Floor Structural Frame"), "frame")
    elif k == "slab":
        if "balcon" in nm or "cantilever" in nm:
            r = (("EF_30_20", "Floors"), ("Ss_30_12_85_70", "Reinforced concrete deck systems"), ("21-02 10 10 30", "Balcony Floor Construction"), "frame")
        else:
            r = (("EF_30_20", "Floors"), ("Ss_30_12_85_70", "Reinforced concrete deck systems"), ("21-02 10 10 20", "Floor Decks, Slabs, and Toppings"), "frame")
    elif k == "roof":
        r = (("EF_30_10", "Roofs"), ("Ss_30_10_30_70", "Reinforced concrete roof framing systems"), ("21-02 10 20 20", "Roof Decks, Slabs, and Sheathing"), "roof")
    elif k == "wall":
        if mat == "concrete":
            if below or "retaining" in nm or "basement" in nm:
                r = (("EF_25_10_28", "External walls below ground"), ("Ss_20_60_35_70", "Reinforced concrete retaining wall systems"),
                     ("21-01 20 10 10", "Subgrade Enclosure Wall Construction"), "frame")
            else:
                r = (("EF_20_10_30", "Framed structures"), ("Ss_25_11_16_70", "Reinforced concrete wall structure systems"),
                     ("21-02 20 10 20", "Exterior Wall Construction"), "frame")
        elif "retaining" in nm:
            r = (("EF_25_10_28", "External walls below ground"), ("Ss_20_60_35_50", "Masonry retaining wall systems"),
                 ("21-07 20 60 60", "Retaining Walls"), "site")
        elif "fill" in nm:
            r = (("EF_15_10", "Groundworks and earthworks"), ("Ss_15_10", "Groundworks and earthworks systems"), ("21-07 20 60", "Site Development"), "site")
        elif "fountain" in nm:
            r = (("EF_40_30", "Furnishings"), ("Ss_40_20_30_28", "External furniture systems"), ("21-07 20 60 25", "Site Furnishings"), "site")
        elif "internal" in nm or "stairwell" in nm or "between loggias" in nm or "lift shaft" in nm:
            r = (("EF_25_10_40", "Internal walls"), ("Ss_25_13_50", "Masonry wall systems"), ("21-03 10 10 10", "Interior Fixed Partitions"), "masonry")
        elif "etics" in nm or "insulation" in nm:
            r = (("EF_25_10_25", "External walls"), ("Ss_25_45_72_28", "External wall insulation systems"), ("21-02 20 10 10", "Exterior Wall Veneer"), "masonry")
        elif "fence" in nm:
            r = (("EF_25_55", "Barriers"), ("Ss_25_14_55", "Monolithic fence systems"), ("21-07 20 60 20", "Fences and Gates"), "site")
        else:
            r = (("EF_25_10_25", "External walls"), ("Ss_25_13_50", "Masonry wall systems"), ("21-02 20 10 20", "Exterior Wall Construction"), "masonry")
    elif k == "window":
        r = (("EF_25_30", "Doors and windows"), ("Ss_25_30_95_95", "Window systems"), ("21-02 20 20 10", "Exterior Operating Windows"), "openings")
    elif k == "door":
        if "garage" in nm:
            r = (("EF_25_30", "Doors and windows"), ("Ss_25_30_20_74", "Roller shutter doorset systems"), ("21-02 20 50 30", "Exterior Oversize Doors"), "openings")
        elif "main entrance" in nm:
            r = (("EF_25_30", "Doors and windows"), ("Ss_25_30_20_39", "Hinged doorset systems"), ("21-02 20 50 10", "Exterior Entrance Doors"), "openings")
        elif "apartment entrance" in nm:
            r = (("EF_25_30", "Doors and windows"), ("Ss_25_30_20_37", "High-security doorset systems"), ("21-03 10 30 20", "Interior Entrance Doors"), "openings")
        else:
            r = (("EF_25_30", "Doors and windows"), ("Ss_25_30_20_39", "Hinged doorset systems"), ("21-03 10 30 10", "Interior Swinging Doors"), "openings")
    elif k == "stair":
        if "ramp" in nm:
            r = (("EF_35_20_30", "External ramps"), ("Ss_35_10_85_15", "Concrete stair or ramp systems"), ("21-02 10 10 50", "Ramps"), "stairs")
        else:
            r = (("EF_35_10_40", "Internal stairs"), ("Ss_35_10_85_15", "Concrete stair or ramp systems"), ("21-02 10 80 10", "Stair Construction"), "stairs")
    elif k == "railing":
        r = (("EF_25_55", "Barriers"), ("Ss_25_60_05_05", "Balustrade and guarding systems"), ("21-02 20 80 50", "Balcony Walls and Railings"), "railings")
    elif k == "pergola":
        if "planter" in nm:
            r = (("EF_40_30", "Furnishings"), ("Ss_45_40_28_25", "External planter systems"), ("21-07 20 60 25", "Site Furnishings"), "timber")
        elif "cladding" in nm:
            r = (("EF_25_10_25", "External walls"), ("Ss_25_20_08", "Board cladding systems"), ("21-02 20 10 10", "Exterior Wall Veneer"), "timber")
        elif "louvre" in nm or "canopy" in nm or "eaves" in nm:
            r = (("EF_25_10_25", "External walls"), ("Ss_25_50_45", "Louvre and shading systems"), ("21-02 20 80 10", "Exterior Fixed Grilles and Screens"), "timber")
        else:
            r = (("EF_30_10", "Roofs"), ("Ss_25_50_45_10", "Canopy systems"), ("21-02 10 20 30", "Canopy Construction"), "timber")
    elif k == "fence":
        r = (("EF_25_55", "Barriers"), ("Ss_25_14", "Fence systems"), ("21-07 20 60 20", "Fences and Gates"), "site")
    elif k == "vegetation":
        r = (("EF_45_90", "Tree, shrub and herbaceous plant elements"), ("Ss_45_35_30_62", "Pit-planted tree and shrub systems"), ("21-07 20 80 30", "Plants"), "vegetation")
    elif k == "site":
        if "lawn" in nm or "grass" in nm or "planting" in nm:
            r = (("EF_45_20", "Grass and meadow elements"), ("Ss_45_35_45_90", "Turf planting systems"), ("21-07 20 80 20", "Turf and Grasses"), "site")
        elif "paving" in nm or "path" in nm:
            r = (("EF_30_60_60", "Pedestrian paving"), ("Ss_30_14_90", "Unit paving systems"), ("21-07 20 30 10", "Pedestrian Pavement"), "site")
        else:
            r = (("EF_15_10", "Groundworks and earthworks"), ("Ss_15_10", "Groundworks and earthworks systems"), ("21-07 20 60", "Site Development"), "site")
    elif k == "furniture":
        if "kitchen" in nm or "counter" in nm or "island" in nm:
            r = (("EF_40_30", "Furnishings"), ("Ss_40_45_70_24", "Domestic kitchen FF&E systems"), ("21-05 20 10", "Fixed Furnishings"), "furniture")
        else:
            r = (("EF_40_30", "Furnishings"), ("Ss_40_15_35_31", "Free-standing furniture systems"), ("21-05 20 50", "Movable Furnishings"), "furniture")
    else:
        r = (("EF_40_40", "Equipment"), ("Ss_40_15", "General fittings, furnishings and equipment (FF&E) systems"), ("21-05 10", "Equipment"), "site")
    ef, ss, om, cat = r
    lod = LOD[cat][0]
    num = "".join(ch for ch in e["id"] if ch.isdigit())[-4:].zfill(4)
    code = f"{PROJECT_CODE}-{st or 'SITE'}-{GROUP.get(k, 'GEN')}-{num}"
    return {"code": code, "uniclass_ef": ef, "uniclass_ss": ss, "omniclass": om, "lod": lod, "lod_category": cat}


SPACE_CLASS = {"apartment": ("SL_45_10", "Living spaces"), "storage": ("SL_90_50_84", "Storage rooms"), "parking": ("SL_80_45_40", "Indoor vehicle parking spaces"),
               "common": ("SL_90_10", "Circulation spaces"), "exclusive": ("SL_45_10", "Living spaces")}

# the systems of the building that are data-only (no geometry), with their classification
ASSET_CLASS = {"elevator": (("EF_80_50", "Lifts"), ("Ss_80_50_60_26", "Electric passenger and goods-passenger lift systems"), ("21-04 10 10 10", "Elevators")),
               "fire_protection": (("EF_75_50", "Safety and protection"), ("Ss_75_50", "Safety and protection systems"), ("21-04 40 30", "Fire Protection Specialties")),
               "hvac": (("EF_60_40", "Space heating and cooling"), ("Ss_60_40", "Space heating and cooling systems"), ("21-04 30 20", "Heating Systems")),
               "plumbing": (("EF_55_70", "Water supply"), ("Ss_55_70", "Water distribution and supply systems"), ("21-04 20 10", "Domestic Water Distribution")),
               "electrical": (("EF_70_80", "Lighting"), ("Ss_70_80", "Lighting systems"), ("21-04 50 40", "Lighting")),
               "roof": (("EF_30_10", "Roofs"), ("Ss_30_40_30", "Flat roof covering systems"), ("21-02 30 10 50", "Low-Slope Roofing")),
               "etics": (("EF_25_10_25", "External walls"), ("Ss_25_45_72_28", "External wall insulation systems"), ("21-02 20 10 10", "Exterior Wall Veneer")),
               "structure": (("EF_20_10_30", "Framed structures"), ("Ss_20_10", "Structural frame systems"), ("21-02 10 10 10", "Floor Structural Frame")),
               "windows": (("EF_25_30", "Doors and windows"), ("Ss_25_30_95_95", "Window systems"), ("21-02 20 20 10", "Exterior Operating Windows")),
               "site": (("EF_45_90", "Tree, shrub and herbaceous plant elements"), ("Ss_45_35_30_62", "Pit-planted tree and shrub systems"), ("21-07 20 80", "Landscaping")),
               "timber": (("EF_25_10_25", "External walls"), ("Ss_25_20_08", "Board cladding systems"), ("21-02 20 10 10", "Exterior Wall Veneer"))}


def summary(project: dict[str, Any], lang: str = "el") -> dict[str, Any]:
    """LOD and classification table by element category (for the UI, the PDF and the README)."""
    L = (lambda el, en: el) if lang == "el" else (lambda el, en: en)
    rows: dict[str, dict[str, Any]] = {}
    for e in project["elements"]:
        c = classify(e)
        r = rows.setdefault(c["lod_category"], {"category": c["lod_category"], "count": 0, "kinds": set(), "uniclass": set(), "omniclass": set(), "lod": c["lod"]})
        r["count"] += 1
        r["kinds"].add(e.get("ifc_class") or e["kind"])
        r["uniclass"].add(c["uniclass_ss"][0])
        r["omniclass"].add(c["omniclass"][0])
    rows["mep"] = {"category": "mep", "count": 0, "kinds": {"(data only)"}, "uniclass": {v[1][0] for v in ASSET_CLASS.values() if v[1][0].startswith(("Ss_80", "Ss_75", "Ss_60", "Ss_55", "Ss_70"))},
                   "omniclass": {"21-04"}, "lod": 100}
    order = ["foundation", "frame", "masonry", "openings", "stairs", "roof", "railings", "timber", "site", "vegetation", "furniture", "mep"]
    names = {"foundation": ("Θεμελίωση", "Foundations"), "frame": ("Φέρων οργανισμός", "Structural frame"), "masonry": ("Τοιχοποιία & θερμοπρόσοψη", "Masonry & ETICS"),
             "openings": ("Κουφώματα & πόρτες", "Windows & doors"), "stairs": ("Κλίμακες & ράμπα", "Stairs & ramp"), "roof": ("Δώμα / στέγες", "Roofs"),
             "railings": ("Κιγκλιδώματα", "Balustrades"), "timber": ("Πέργκολες, επενδύσεις, ζαρντινιέρες", "Pergolas, claddings, planters"),
             "site": ("Περιβάλλων χώρος", "Site"), "vegetation": ("Φύτευση", "Planting"), "furniture": ("Έπιπλα", "Furniture"), "mep": ("Η/Μ & ανελκυστήρας", "MEP & lift")}
    out = []
    for k in order:
        if k not in rows:
            continue
        r = rows[k]
        lv, el, en, src = LOD[k]
        out.append({"category": k, "name": L(*names[k]), "count": r["count"], "ifc": ", ".join(sorted(r["kinds"])), "uniclass": ", ".join(sorted(r["uniclass"])),
                    "omniclass": ", ".join(sorted(r["omniclass"])), "lod": lv, "lod_label": L(*LOD_LABEL[lv]), "what": L(el, en), "source": src})
    geo = [r for r in out if r["category"] not in ("furniture", "mep")]
    n = sum(r["count"] for r in geo)
    share300 = sum(r["count"] for r in geo if r["lod"] >= 300) / n if n else 0
    return {"rows": out, "overall": 300, "share_lod300_pct": round(100 * share300, 1), "sources": CLASS_SOURCES, "building": BUILDING_CLASS,
            "statement": L("Το μοντέλο είναι LOD 300 (BIMForum) για τον φέροντα οργανισμό, την τοιχοποιία, τα κουφώματα, τις κλίμακες και το δώμα, "
                           "δηλαδή στο επίπεδο της μελέτης για οικοδομική άδεια· LOD 200 για τον περιβάλλοντα χώρο, τα κιγκλιδώματα και τα ξύλινα στοιχεία· "
                           "LOD 100 για τα έπιπλα (μόνο οπτικά) και τις Η/Μ εγκαταστάσεις (μόνο δεδομένα). Δεν είναι LOD 350/400: δεν έχει οπλισμό, "
                           "κόμβους ή κατασκευαστικές λεπτομέρειες. Το επίπεδο πληροφορίας (LOI) είναι υψηλό: κάθε στοιχείο έχει υλικό, ποσότητες, κόστος, "
                           "χρόνο 4D, διάρκεια ζωής, άνθρακα και ιδιοκτησία.",
                           "The model is LOD 300 (BIMForum) for the structure, masonry, windows and doors, stairs and roof, i.e. at the level of the "
                           "building-permit design; LOD 200 for the site, balustrades and timber elements; LOD 100 for furniture (visual only) and MEP (data only). "
                           "It is not LOD 350/400: no reinforcement, joints or fabrication details. The level of information (LOI) is high: every element "
                           "has material, quantities, cost, 4D time, service life, carbon and ownership.")}
