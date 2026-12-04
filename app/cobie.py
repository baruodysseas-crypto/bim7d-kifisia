"""COBie handover workbook (Construction Operations Building information exchange, COBie 2.4 / BS 1192-4:2014 sheet layout):
the 7D facility-management data of the model as an Excel file that an FM / CAFM system (or the building manager) can load.

Sheets: Instruction, Contact, Facility, Floor, Space, Zone, Type, Component, System, Assembly, Connection, Spare, Resource, Job,
Impact, Document, Attribute, Coordinate, Issue, PickLists.

* Spaces are the units of the table of shares (apartments, storage rooms, parking spaces), the common areas of every storey and
  the exclusive-use open spaces (ΑΧ); Zones group them by use and by owner.
* Components are the maintainable assets: the windows and doors of the 3D model, the glass balustrades, timber cladding and
  planters, and the building systems (lift, fire protection, heating/cooling, plumbing, electrical, roofs, facades, structure).
  ExtIdentifier = the IFC GlobalId of the same element in the IFC4 export, so the two files link.
* Jobs are the maintenance and replacement tasks with their frequency (legal inspections, EN 15459 / ISO 15686 cycles), Resources
  the trades that do them, Impacts the cost, carbon and risk figures of the life-cycle analysis.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
from pathlib import Path
from typing import Any

from . import classification as cls
from .ifc_export import allocate_costs, element_guid, owner_ids, _life

DATA = Path(__file__).parent / "data"
CREATOR = "bim7d@kifisia.local"
EXT = "7D-BIM Lifecycle (bim7d-kifisia)"

COLS = {
    "Contact": ["Email", "CreatedBy", "CreatedOn", "Category", "Company", "Phone", "ExtSystem", "ExtObject", "ExtIdentifier", "Department",
                "OrganizationCode", "GivenName", "FamilyName", "Street", "PostalBox", "Town", "StateRegion", "PostalCode", "Country"],
    "Facility": ["Name", "CreatedBy", "CreatedOn", "Category", "ProjectName", "SiteName", "LinearUnits", "AreaUnits", "VolumeUnits", "CurrencyUnit",
                 "AreaMeasurement", "ExternalSystem", "ExternalProjectObject", "ExternalProjectIdentifier", "ExternalSiteObject",
                 "ExternalSiteIdentifier", "ExternalFacilityObject", "ExternalFacilityIdentifier", "Description", "ProjectDescription",
                 "SiteDescription", "Phase"],
    "Floor": ["Name", "CreatedBy", "CreatedOn", "Category", "ExtSystem", "ExtObject", "ExtIdentifier", "Description", "Elevation", "Height"],
    "Space": ["Name", "CreatedBy", "CreatedOn", "Category", "FloorName", "Description", "ExtSystem", "ExtObject", "ExtIdentifier", "RoomTag",
              "UsableHeight", "GrossArea", "NetArea"],
    "Zone": ["Name", "CreatedBy", "CreatedOn", "Category", "SpaceNames", "ExtSystem", "ExtObject", "ExtIdentifier", "Description"],
    "Type": ["Name", "CreatedBy", "CreatedOn", "Category", "Description", "AssetType", "Manufacturer", "ModelNumber", "WarrantyGuarantorParts",
             "WarrantyDurationParts", "WarrantyGuarantorLabor", "WarrantyDurationLabor", "WarrantyDurationUnit", "ExtSystem", "ExtObject",
             "ExtIdentifier", "ReplacementCost", "ExpectedLife", "DurationUnit", "WarrantyDescription", "NominalLength", "NominalWidth",
             "NominalHeight", "ModelReference", "Shape", "Size", "Color", "Finish", "Grade", "Material", "Constituents", "Features",
             "AccessibilityPerformance", "CodePerformance", "SustainabilityPerformance"],
    "Component": ["Name", "CreatedBy", "CreatedOn", "TypeName", "Space", "Description", "ExtSystem", "ExtObject", "ExtIdentifier", "SerialNumber",
                  "InstallationDate", "WarrantyStartDate", "TagNumber", "BarCode", "AssetIdentifier"],
    "System": ["Name", "CreatedBy", "CreatedOn", "Category", "ComponentNames", "ExtSystem", "ExtObject", "ExtIdentifier", "Description"],
    "Assembly": ["Name", "CreatedBy", "CreatedOn", "SheetName", "ParentName", "ChildNames", "AssemblyType", "ExtSystem", "ExtObject",
                 "ExtIdentifier", "Description"],
    "Connection": ["Name", "CreatedBy", "CreatedOn", "ConnectionType", "SheetName", "RowName1", "RowName2", "RealizingElement", "PortName1",
                   "PortName2", "ExtSystem", "ExtObject", "ExtIdentifier", "Description"],
    "Spare": ["Name", "CreatedBy", "CreatedOn", "Category", "TypeName", "Suppliers", "ExtSystem", "ExtObject", "ExtIdentifier", "Description",
              "SetNumber", "PartNumber"],
    "Resource": ["Name", "CreatedBy", "CreatedOn", "Category", "ExtSystem", "ExtObject", "ExtIdentifier", "Description"],
    "Job": ["Name", "CreatedBy", "CreatedOn", "Category", "Status", "TypeName", "Description", "Duration", "DurationUnit", "Start",
            "TaskStartUnit", "Frequency", "FrequencyUnit", "ExtSystem", "ExtObject", "ExtIdentifier", "TaskNumber", "Priors", "ResourceNames"],
    "Impact": ["Name", "CreatedBy", "CreatedOn", "ImpactType", "ImpactStage", "SheetName", "RowName", "Value", "ImpactUnit", "LeadInTime",
               "Duration", "LeadOutTime", "ExtSystem", "ExtObject", "ExtIdentifier", "Description"],
    "Document": ["Name", "CreatedBy", "CreatedOn", "Category", "ApprovalBy", "Stage", "SheetName", "RowName", "Directory", "File", "ExtSystem",
                 "ExtObject", "ExtIdentifier", "Description", "Reference"],
    "Attribute": ["Name", "CreatedBy", "CreatedOn", "Category", "SheetName", "RowName", "Value", "Unit", "ExtSystem", "ExtObject",
                  "ExtIdentifier", "Description", "AllowedValues"],
    "Coordinate": ["Name", "CreatedBy", "CreatedOn", "Category", "SheetName", "RowName", "CoordinateXAxis", "CoordinateYAxis", "CoordinateZAxis",
                   "ExtSystem", "ExtObject", "ExtIdentifier", "ClockwiseRotation", "ElevationalRotation", "YawRotation"],
    "Issue": ["Name", "CreatedBy", "CreatedOn", "Type", "Risk", "Chance", "Impact", "SheetName1", "RowName1", "SheetName2", "RowName2",
              "Description", "Owner", "Mitigation", "ExtSystem", "ExtObject", "ExtIdentifier"],
}
# COBie colour code of the header cells: required / reference to another sheet / external reference / as specified
REQUIRED = {"Name", "Email", "CreatedBy", "CreatedOn", "Category", "Description"}
REFERENCE = {"CreatedBy", "FloorName", "SpaceNames", "TypeName", "Space", "ComponentNames", "SheetName", "RowName", "ResourceNames", "ParentName",
             "ChildNames", "RowName1", "RowName2", "SheetName1", "SheetName2", "ApprovalBy", "Owner", "Suppliers", "Manufacturer",
             "WarrantyGuarantorParts", "WarrantyGuarantorLabor"}
EXTERNAL = {"ExtSystem", "ExtObject", "ExtIdentifier", "ExternalSystem", "ExternalProjectObject", "ExternalProjectIdentifier", "ExternalSiteObject",
            "ExternalSiteIdentifier", "ExternalFacilityObject", "ExternalFacilityIdentifier"}

# trade that does the jobs of each maintenance component / asset
TRADE = {"elevator": ("Αδειούχος συντηρητής ανελκυστήρων", "Licensed lift technician"),
         "fire_protection": ("Αδειούχος τεχνικός πυροπροστασίας", "Licensed fire-protection technician"),
         "hvac": ("Ψυκτικός / τεχνικός θέρμανσης", "HVAC / heating technician"),
         "plumbing": ("Υδραυλικός", "Plumber"), "electrical": ("Ηλεκτρολόγος", "Electrician"),
         "windows": ("Κατασκευαστής κουφωμάτων αλουμινίου", "Aluminium window installer"),
         "windows_hw": ("Κατασκευαστής κουφωμάτων αλουμινίου", "Aluminium window installer"),
         "roof": ("Συνεργείο στεγανώσεων", "Waterproofing crew"), "etics": ("Συνεργείο θερμοπρόσοψης", "ETICS crew"),
         "facade_paint": ("Ελαιοχρωματιστής", "Painter"), "structure": ("Πολιτικός μηχανικός (επιθεώρηση)", "Civil engineer (inspection)"),
         "interior_fitout": ("Ξυλουργός", "Carpenter"), "railings_pergolas": ("Σιδηρουργός / υαλουργός", "Metal / glazing worker"),
         "timber": ("Ξυλουργός", "Carpenter"), "site": ("Κηπουρός", "Gardener"), "flooring": ("Πλακάς", "Tiler")}


def _h(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()[:8]


def _num(v: float | None, n: int = 2) -> float | str:
    return "n/a" if v is None else round(float(v), n)


def build(project: dict[str, Any], cost_res: dict[str, Any], sch: dict[str, Any], data: dict[str, Any], lang: str = "el") -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    L = (lambda el, en: el) if lang == "el" else (lambda el, en: en)
    now = dt.datetime.now().replace(microsecond=0).isoformat()
    meta = project["meta"]
    loc = meta.get("location") or {}
    perm = meta.get("permit") or {}
    fm = data["fm"]
    lc = data["lifecycle"]
    comps = json.loads((DATA / "maintenance.json").read_text(encoding="utf-8"))["components"]
    comp_by = {c["id"]: c for c in comps}
    sl_cost = {c["id"]: c.get("initial_cost") for c in fm.get("service_life") or []}
    assets = fm.get("assets") or []
    rows: dict[str, list[dict[str, Any]]] = {k: [] for k in COLS}

    def add(sheet: str, **kw: Any) -> dict[str, Any]:
        r = {"CreatedBy": CREATOR, "CreatedOn": now, **kw}
        rows[sheet].append(r)
        return r

    start = dt.date.fromisoformat((project.get("schedule") or {}).get("start_date") or "2023-04-03")
    handover = start + dt.timedelta(weeks=int(sch.get("weeks") or 47))
    week_date = lambda w: (start + dt.timedelta(weeks=int(w))).isoformat()

    # ---------------------------------------------------------------- Contact, Facility
    add("Contact", Email=CREATOR, Category=L("Δημιουργός δεδομένων", "Information author"), Company=EXT, Phone="n/a",
        ExtSystem=EXT, ExtObject="IfcOrganization", ExtIdentifier="bim7d", Department="n/a", OrganizationCode="n/a", GivenName="n/a",
        FamilyName="n/a", Street=loc.get("address", "n/a"), PostalBox="n/a", Town=loc.get("municipality", "n/a"), StateRegion=L("Αττική", "Attica"),
        PostalCode="n/a", Country=L("Ελλάδα", "Greece"))
    fac_name = project.get("name") if lang == "el" else (project.get("name_en") or project.get("name"))
    add("Facility", Name=fac_name, Category=": ".join(cls.BUILDING_CLASS["uniclass"]), ProjectName=fac_name,
        SiteName=loc.get("address", "Site"), LinearUnits="meters", AreaUnits="square meters", VolumeUnits="cubic meters", CurrencyUnit="Euros",
        AreaMeasurement=L("Εμβαδά του πίνακα ποσοστών / της άδειας", "Areas of the table of shares / the permit"), ExternalSystem=EXT,
        ExternalProjectObject="IfcProject", ExternalProjectIdentifier=project["id"], ExternalSiteObject="IfcSite", ExternalSiteIdentifier="site",
        ExternalFacilityObject="IfcBuilding", ExternalFacilityIdentifier="building",
        Description=L(f"Τριώροφη οικοδομή με υπόγειο, οικοδομική άδεια {perm.get('number', '')}", f"Three-storey building with basement, building permit {perm.get('number', '')}"),
        ProjectDescription=L("Παράδοση δεδομένων διαχείρισης εγκαταστάσεων (7D)", "Facility-management (7D) data handover"),
        SiteDescription=loc.get("address", "n/a"), Phase=L("Παράδοση – λειτουργία", "Handover – operation"))

    # ---------------------------------------------------------------- Floor
    floor_name = {}
    for s in project.get("storeys") or []:
        n = s.get(f"name_{lang}") or s["id"]
        floor_name[s["key"]] = floor_name[s["id"]] = n
        add("Floor", Name=n, Category="Floor", ExtSystem=EXT, ExtObject="IfcBuildingStorey", ExtIdentifier=s["id"],
            Description=n, Elevation=s.get("elevation_m", 0.0), Height=s.get("height_m", "n/a"))
    site_floor = L("Περιβάλλων χώρος", "Site")
    add("Floor", Name=site_floor, Category="Site", ExtSystem=EXT, ExtObject="IfcSite", ExtIdentifier="site",
        Description=L("Ακάλυπτος χώρος του οικοπέδου", "Open space of the plot"), Elevation=0.0, Height="n/a")
    roof_floor = L("Δώμα", "Roof")
    add("Floor", Name=roof_floor, Category="Roof", ExtSystem=EXT, ExtObject="IfcBuildingStorey", ExtIdentifier="roof",
        Description=L("Δώμα και στέγες", "Roof and terraces"), Elevation=12.5, Height="n/a")

    # ---------------------------------------------------------------- Space (units of the table of shares, common areas, exclusive uses)
    TYPE_L = {"apartment": ("Διαμέρισμα", "Apartment"), "storage": ("Αποθήκη", "Storage room"), "parking": ("Θέση στάθμευσης", "Parking space")}
    space_of: dict[str, str] = {}
    zones: dict[str, tuple[str, list[str], str]] = {}
    for u in fm.get("properties") or []:
        n = u[f"name_{lang}"] if u.get(f"name_{lang}") else u["id"]
        space_of[u["id"]] = n
        tl = TYPE_L.get(u["type"], (u["type"], u["type"]))
        add("Space", Name=n, Category=": ".join(cls.SPACE_CLASS.get(u["type"], ("n/a", tl[1]))), FloorName=floor_name.get(u["storey"], u["storey"]),
            Description=(n + (f" – {u['note']}" if u.get("note") else "")), ExtSystem=EXT, ExtObject="IfcSpace", ExtIdentifier=u["id"],
            RoomTag=u["id"], UsableHeight="n/a", GrossArea=_num(u.get("total_m2") or u["area_m2"]), NetArea=_num(u["area_m2"]))
        zones.setdefault("use:" + u["type"], (L(f"Χρήση: {tl[0]}", f"Use: {tl[1]}"), [], "Occupancy"))[1].append(n)
        for k, v in (u.get("keys") or {}).items():
            kl = fm["keys"].get(k, [k, k])
            add("Attribute", Name=L(f"Χιλιοστά – {kl[0]}", f"Shares – {kl[1]}"), Category=L("Πίνακας ποσοστών", "Table of shares"),
                SheetName="Space", RowName=n, Value=v, Unit="‰", ExtSystem=EXT, ExtObject="IfcPropertySingleValue", ExtIdentifier=f"{u['id']}.{k}",
                Description=fm.get("source") if lang == "el" else fm.get("source_en"), AllowedValues="n/a")
    common_space = {}
    for c in fm.get("common_areas") or []:
        n = L(f"Κοινόχρηστοι χώροι – {floor_name.get(c['storey'], c['storey'])}", f"Common areas – {floor_name.get(c['storey'], c['storey'])}")
        common_space[c["storey"]] = n
        add("Space", Name=n, Category=": ".join(cls.SPACE_CLASS["common"]), FloorName=floor_name.get(c["storey"], c["storey"]),
            Description=L("Κλιμακοστάσιο, διάδρομοι, ανελκυστήρας, βοηθητικοί χώροι", "Stairwell, corridors, lift, ancillary rooms"),
            ExtSystem=EXT, ExtObject="IfcSpace", ExtIdentifier=f"common-{c['storey']}", RoomTag="K-" + c["storey"], UsableHeight="n/a",
            GrossArea=_num(c["area_m2"]), NetArea=_num(c["area_m2"]))
        zones.setdefault("use:common", (L("Χρήση: κοινόχρηστα", "Use: common parts"), [], "Occupancy"))[1].append(n)
    roof_space = L("Δώμα (κοινόχρηστο)", "Roof (common)")
    add("Space", Name=roof_space, Category=L("Κοινόχρηστος χώρος", "Common area"), FloorName=roof_floor, Description=roof_space, ExtSystem=EXT,
        ExtObject="IfcSpace", ExtIdentifier="common-roof", RoomTag="K-roof", UsableHeight="n/a", GrossArea="n/a", NetArea="n/a")
    zones["use:common"][1].append(roof_space)
    site_space = L("Ακάλυπτος (κοινόχρηστος)", "Open space (common)")
    add("Space", Name=site_space, Category=L("Κοινόχρηστος χώρος", "Common area"), FloorName=site_floor, Description=site_space, ExtSystem=EXT,
        ExtObject="IfcSpace", ExtIdentifier="common-site", RoomTag="K-site", UsableHeight="n/a", GrossArea="n/a", NetArea="n/a")
    zones["use:common"][1].append(site_space)
    eu = fm.get("exclusive_use") or {}
    for a in eu.get("areas") or []:
        n = L(f"Αποκλειστική χρήση {a['id']}", f"Exclusive use {a['id']}")
        space_of[a["id"]] = n
        holder = str(a.get("owner", "")).replace("D", "Δ")
        add("Space", Name=n, Category=": ".join(cls.SPACE_CLASS["exclusive"]), FloorName=site_floor,
            Description=L(f"Κήπος/ακάλυπτος σε αποκλειστική χρήση του {holder}", f"Garden/open space in exclusive use of {a.get('owner', '')}"),
            ExtSystem=EXT, ExtObject="IfcSpace", ExtIdentifier=a["id"], RoomTag=a["id"], UsableHeight="n/a", GrossArea=_num(a["area_m2"]),
            NetArea=_num(a["area_m2"]))
        zones.setdefault("own:" + holder, (L(f"Ιδιοκτησία {holder}", f"Ownership {a.get('owner', '')}"), [], "Ownership"))[1].append(n)
    for u in fm.get("properties") or []:
        if u["type"] == "apartment":
            zones.setdefault("own:" + u["id"], (L(f"Ιδιοκτησία {u['id']}", f"Ownership {u['id'].replace('Δ', 'D')}"), [], "Ownership"))[1].insert(0, space_of[u["id"]])
    for z, (n, sp, cat) in zones.items():
        add("Zone", Name=n, Category=cat, SpaceNames=",".join(sp), ExtSystem=EXT, ExtObject="IfcZone", ExtIdentifier=z,
            Description=n)

    # ---------------------------------------------------------------- Type + Component (model elements)
    alloc, _ = allocate_costs(project, cost_res)
    own = owner_ids(project)
    st_key = {s["id"]: s["key"] for s in project.get("storeys") or []}

    def space_for(e: dict) -> str:
        kind, ids = own.get(e["id"], ("common", []))
        if kind == "apartment":
            return ",".join(space_of.get(i.replace("D", "Δ"), i) for i in ids)
        if kind == "exclusive":
            return space_of.get(ids[0], ids[0])
        key = st_key.get(e.get("storey"))
        if key == "attic":
            key = "second"
        return common_space.get(key, site_space if e.get("storey") is None else roof_space)

    types: dict[str, dict[str, Any]] = {}
    systems: dict[str, tuple[str, list[str]]] = {}

    def type_for(e: dict) -> tuple[str, str, str, str, str]:
        """(type key, name, category, maintenance component id, system key)"""
        k, nm, pr = e["kind"], e.get("name", ""), e.get("props") or {}
        if k == "window":
            wid = pr.get("window_id")
            sz = f"{pr.get('w_m', 0):.2f}×{pr.get('h_m', 0):.2f}".replace(".", ",") if pr.get("w_m") else ""
            if "balcony door" in nm.lower():
                return (f"W{wid}", L(f"Μπαλκονόπορτα W{wid} {sz}", f"Balcony door W{wid} {sz}"), "Doors", "windows", "envelope")
            if wid:
                return (f"W{wid}", L(f"Παράθυρο W{wid} {sz}", f"Window W{wid} {sz}"), "Windows", "windows", "envelope")
            return ("W-other", L("Παράθυρο κλιμακοστασίου / υπογείου", "Stairwell / basement window"), "Windows", "windows", "envelope")
        if k == "door":
            low = nm.lower()
            if "garage" in low:
                return ("D-garage", L("Γκαραζόπορτα (ρολό)", "Garage door (roller shutter)"), "Doors", "timber", "access")
            if "main entrance" in low:
                return ("D-main", L("Κεντρική είσοδος (ξύλινη)", "Main entrance door (timber)"), "Doors", "interior_fitout", "access")
            if "apartment entrance" in low:
                return ("D-apt", L("Πόρτα ασφαλείας διαμερίσματος", "Apartment entrance door"), "Doors", "interior_fitout", "access")
            return ("D-int", L("Εσωτερική πόρτα", "Interior door"), "Doors", "interior_fitout", "access")
        if k == "railing":
            return ("R-glass", L("Γυάλινο κιγκλίδωμα εξώστη", "Glass balcony balustrade"), "Railings", "railings_pergolas", "envelope")
        if k == "pergola":
            low = nm.lower()
            if "planter" in low:
                return ("P-planter", L("Ζαρντινιέρα οπλισμένου σκυροδέματος", "RC planter"), "Furnishings", "timber", "site")
            if "cladding" in low or "louvre" in low:
                return ("P-timber", L("Ξύλινη επένδυση / περσίδες", "Timber cladding / louvres"), "Coverings", "timber", "envelope")
            return ("P-pergola", L("Πέργκολα", "Pergola"), "Structural Elements", "railings_pergolas", "envelope")
        return ("", "", "", "", "")

    for e in project["elements"]:
        tk, tname, cat, comp, sysk = type_for(e)
        if not tk:
            continue
        t = types.setdefault(tk, {"name": tname, "cat": cat, "comp": comp, "els": [], "cost": 0.0, "mat": e.get("material") or "n/a", "pr": e.get("props") or {},
                                  "cls": cls.classify(e)})
        t["els"].append(e)
        t["cost"] += alloc.get(e["id"], {}).get("cost", 0.0)
        systems.setdefault(sysk, (L({"envelope": "Κέλυφος (κουφώματα, κιγκλιδώματα, επενδύσεις)", "access": "Είσοδοι και πόρτες", "site": "Περιβάλλων χώρος"}[sysk],
                                    {"envelope": "Envelope (windows, balustrades, claddings)", "access": "Entrances and doors", "site": "Site"}[sysk]), []))
    item_task = {l["key"]: l.get("task") for l in cost_res["lines"]}
    task_of = {t["id"]: t for t in sch.get("tasks") or []}
    for tk, t in types.items():
        c = comp_by.get(t["comp"], {})
        pr = t["pr"]
        n_el = len(t["els"])
        add("Type", Name=t["name"], Category=": ".join(t["cls"]["uniclass_ss"]), Description=t["name"] + (f" – U={pr['U']} W/m²K" if pr.get("U") else ""),
            AssetType="Fixed", Manufacturer=CREATOR, ModelNumber="n/a", WarrantyGuarantorParts=CREATOR, WarrantyDurationParts="n/a",
            WarrantyGuarantorLabor=CREATOR, WarrantyDurationLabor="n/a", WarrantyDurationUnit="Year", ExtSystem=EXT, ExtObject="IfcTypeObject",
            ExtIdentifier=tk, ReplacementCost=round(t["cost"] / max(1, n_el), 2), ModelReference=" ".join(t["cls"]["omniclass"]), ExpectedLife=c.get("replace_every") or 50, DurationUnit="Year",
            WarrantyDescription=L("Κατά τη σύμβαση κατασκευής", "As per the construction contract"),
            NominalLength="n/a", NominalWidth=pr.get("w_m", "n/a"), NominalHeight=pr.get("h_m", "n/a"), Shape="n/a",
            Size="n/a", Color=pr.get("color", "n/a"), Finish="n/a", Grade="n/a", Material=t["mat"], Constituents="n/a", Features="n/a",
            AccessibilityPerformance="n/a", CodePerformance=(f"U={pr['U']} W/m²K (ΚΕΝΑΚ)" if pr.get("U") else "n/a"),
            SustainabilityPerformance="n/a")
        for e in t["els"]:
            a = alloc.get(e["id"], {"items": []})
            tids = sorted({item_task.get(k) for k in a["items"] if item_task.get(k) is not None})
            end = max((task_of[i]["end_week"] for i in tids if i in task_of), default=sch.get("weeks") or 47)
            add("Component", Name=f"{e['id']} {e['name']}", TypeName=t["name"], Space=space_for(e), Description=e["name"],
                ExtSystem=EXT, ExtObject=e.get("ifc_class") or "IfcBuildingElementProxy", ExtIdentifier=element_guid(e["id"]),
                SerialNumber="n/a", InstallationDate=week_date(end), WarrantyStartDate=handover.isoformat(), TagNumber=cls.classify(e)["code"], BarCode="n/a",
                AssetIdentifier=e["id"])
            add("Attribute", Name="LOD", Category=L("Επίπεδο λεπτομέρειας", "Level of development"), SheetName="Component", RowName=f"{e['id']} {e['name']}",
                Value=t["cls"]["lod"], Unit="n/a", ExtSystem=EXT, ExtObject="IfcPropertySingleValue", ExtIdentifier=f"{e['id']}.lod",
                Description="BIMForum LOD Specification", AllowedValues="100,200,300,350,400,500")
            b = e.get("bbox")
            if b:
                add("Coordinate", Name=f"{e['id']} {e['name']}", Category="point", SheetName="Component", RowName=f"{e['id']} {e['name']}",
                    CoordinateXAxis=round((b[0] + b[3]) / 2, 3), CoordinateYAxis=round((b[1] + b[4]) / 2, 3), CoordinateZAxis=round(b[2], 3),
                    ExtSystem=EXT, ExtObject="IfcCartesianPoint", ExtIdentifier=element_guid(e["id"]), ClockwiseRotation=0, ElevationalRotation=0, YawRotation=0)
            ow = own.get(e["id"], ("common", []))
            add("Attribute", Name=L("Ιδιοκτησία", "Ownership"), Category="7D", SheetName="Component", RowName=f"{e['id']} {e['name']}",
                Value=(L("Κοινόχρηστο", "Common part") if ow[0] == "common" else ", ".join(ow[1]).replace("D", "Δ" if lang == "el" else "D")),
                Unit="n/a", ExtSystem=EXT, ExtObject="IfcPropertySingleValue", ExtIdentifier=f"{e['id']}.owner",
                Description=L("Διηρημένη ιδιοκτησία (κοινόχρηστο / διαμέρισμα / αποκλειστική χρήση)", "Horizontal property (common / apartment / exclusive use)"),
                AllowedValues="n/a")
            add("Attribute", Name=L("Κόστος κατασκευής", "Construction cost"), Category="5D", SheetName="Component", RowName=f"{e['id']} {e['name']}",
                Value=round(alloc.get(e["id"], {}).get("cost", 0.0), 2), Unit="€", ExtSystem=EXT, ExtObject="IfcPropertySingleValue",
                ExtIdentifier=f"{e['id']}.cost", Description=L("Καθαρό, με ΓΕ & ΟΕ, χωρίς ΦΠΑ", "Net, with overheads & profit, excl. VAT"), AllowedValues="n/a")
            systems[{"Windows": "envelope", "Doors": "access" if tk.startswith("D") else "envelope", "Railings": "envelope", "Furnishings": "site",
                     "Coverings": "envelope", "Structural Elements": "envelope"}[t["cat"]]][1].append(f"{e['id']} {e['name']}")

    # ---------------------------------------------------------------- Type + Component (building systems and building parts)
    space_by_storey = {"all": common_space.get("ground", site_space), "basement": common_space.get("basement", site_space), "roof": roof_space,
                       "ground": site_space}
    for a in assets:
        c = comp_by.get(a["component"], {})
        tname = L(a["el"], a["en"])
        cost = sl_cost.get(a["component"])
        ac = cls.ASSET_CLASS.get(a["component"])
        add("Type", Name=tname, Category=(": ".join(ac[1]) if ac else L("Σύστημα κτιρίου", "Building system")), Description=tname, AssetType="Fixed", Manufacturer=CREATOR,
            ModelNumber="n/a", WarrantyGuarantorParts=CREATOR, WarrantyDurationParts="n/a", WarrantyGuarantorLabor=CREATOR,
            WarrantyDurationLabor="n/a", WarrantyDurationUnit="Year", ExtSystem=EXT, ExtObject="IfcTypeObject", ExtIdentifier="asset-" + a["id"],
            ReplacementCost=cost if cost is not None else "n/a", ExpectedLife=c.get("replace_every") or 50, DurationUnit="Year",
            WarrantyDescription=L("Κατά τη σύμβαση κατασκευής", "As per the construction contract"), NominalLength="n/a", NominalWidth="n/a",
            NominalHeight="n/a", ModelReference=(" ".join(ac[2]) if ac else "n/a"), Shape="n/a", Size="n/a", Color="n/a", Finish="n/a", Grade="n/a", Material="n/a",
            Constituents="n/a", Features="n/a", AccessibilityPerformance="n/a", CodePerformance="; ".join(sorted({t['basis'] for t in a['tasks'] if t.get('basis')})) or "n/a",
            SustainabilityPerformance="n/a")
        if a["where"] == "private":
            targets = [(u["id"], space_of[u["id"]]) for u in fm.get("properties") or [] if u["type"] == "apartment"]
        else:
            targets = [("common", space_by_storey.get(a.get("storey"), common_space.get("ground", site_space)))]
        names = []
        for uid, sp in targets:
            n = f"{tname} – {uid}" if uid != "common" else tname
            names.append(n)
            add("Component", Name=n, TypeName=tname, Space=sp, Description=tname, ExtSystem=EXT, ExtObject="IfcDistributionElement" if a["component"] in
                ("elevator", "fire_protection", "hvac", "plumbing", "electrical") else "IfcBuildingElement", ExtIdentifier=f"asset-{a['id']}-{uid}",
                SerialNumber="n/a", InstallationDate=handover.isoformat(), WarrantyStartDate=handover.isoformat(), TagNumber=f"{a['id']}-{uid}",
                BarCode="n/a", AssetIdentifier=f"{a['id']}-{uid}")
        add("System", Name=tname, Category=L("Σύστημα κτιρίου", "Building system"), ComponentNames=",".join(names), ExtSystem=EXT,
            ExtObject="IfcSystem", ExtIdentifier="sys-" + a["id"], Description=tname)
        # jobs: the periodic tasks of the asset (legal inspections) and its replacement cycle
        trade = TRADE.get(a["component"], (L("Τεχνίτης", "Technician"), "Technician"))
        for i, t in enumerate(a["tasks"], 1):
            add("Job", Name=L(t["el"], t["en"]), Category="PM", Status="Not Yet Started", TypeName=tname, Description=L(t["el"], t["en"]) + (f" ({t['basis']})" if t.get("basis") else ""),
                Duration=1, DurationUnit="day", Start=t["every_months"], TaskStartUnit="month", Frequency=t["every_months"], FrequencyUnit="month",
                ExtSystem=EXT, ExtObject="IfcTask", ExtIdentifier=f"job-{a['id']}-{i}", TaskNumber=i, Priors="n/a", ResourceNames=L(*trade))
        if c.get("replace_every"):
            add("Job", Name=L(f"Αντικατάσταση – {c['el']}", f"Replacement – {c['en']}"), Category="Replacement", Status="Not Yet Started", TypeName=tname,
                Description=L(f"Αντικατάσταση {round(100 * c.get('replace_pct', 1))}% κάθε {c['replace_every']} έτη (EN 15459 / ISO 15686)",
                              f"Replace {round(100 * c.get('replace_pct', 1))}% every {c['replace_every']} years (EN 15459 / ISO 15686)"),
                Duration=5, DurationUnit="day", Start=c["replace_every"], TaskStartUnit="year", Frequency=c["replace_every"], FrequencyUnit="year",
                ExtSystem=EXT, ExtObject="IfcTask", ExtIdentifier=f"job-{a['id']}-replace", TaskNumber=len(a["tasks"]) + 1, Priors="n/a", ResourceNames=L(*trade))

    # jobs of the element types (maintenance components of the life-cycle model)
    for tk, t in types.items():
        c = comp_by.get(t["comp"], {})
        trade = TRADE.get(t["comp"], (L("Τεχνίτης", "Technician"), "Technician"))
        add("Job", Name=L(f"Επιθεώρηση – {t['name']}", f"Inspection – {t['name']}"), Category="PM", Status="Not Yet Started", TypeName=t["name"],
            Description=L(f"Ετήσια επιθεώρηση και συντήρηση ({c.get('annual_pct', 0)}% του κόστους/έτος)", f"Annual inspection and maintenance ({c.get('annual_pct', 0)}% of cost per year)"),
            Duration=1, DurationUnit="hour", Start=12, TaskStartUnit="month", Frequency=12, FrequencyUnit="month", ExtSystem=EXT, ExtObject="IfcTask",
            ExtIdentifier=f"job-{tk}-pm", TaskNumber=1, Priors="n/a", ResourceNames=L(*trade))
        if c.get("replace_every"):
            add("Job", Name=L(f"Αντικατάσταση – {t['name']}", f"Replacement – {t['name']}"), Category="Replacement", Status="Not Yet Started",
                TypeName=t["name"], Description=L(f"Αντικατάσταση κάθε {c['replace_every']} έτη ({c['el']})", f"Replace every {c['replace_every']} years ({c['en']})"),
                Duration=1, DurationUnit="day", Start=c["replace_every"], TaskStartUnit="year", Frequency=c["replace_every"], FrequencyUnit="year",
                ExtSystem=EXT, ExtObject="IfcTask", ExtIdentifier=f"job-{tk}-replace", TaskNumber=2, Priors=L(f"Επιθεώρηση – {t['name']}", f"Inspection – {t['name']}"),
                ResourceNames=L(*trade))
        hw = comp_by.get("windows_hw") if t["comp"] == "windows" else None
        if hw:
            add("Job", Name=L(f"Λάστιχα & μηχανισμοί – {t['name']}", f"Seals & hardware – {t['name']}"), Category="Replacement", Status="Not Yet Started",
                TypeName=t["name"], Description=L(f"Αντικατάσταση λάστιχων και μηχανισμών κάθε {hw['replace_every']} έτη", f"Replace seals and hardware every {hw['replace_every']} years"),
                Duration=2, DurationUnit="hour", Start=hw["replace_every"], TaskStartUnit="year", Frequency=hw["replace_every"], FrequencyUnit="year",
                ExtSystem=EXT, ExtObject="IfcTask", ExtIdentifier=f"job-{tk}-hw", TaskNumber=3, Priors="n/a", ResourceNames=L(*trade))
    for sk, (n, cn) in systems.items():
        add("System", Name=n, Category=L("Δομικά στοιχεία", "Building elements"), ComponentNames=",".join(cn), ExtSystem=EXT, ExtObject="IfcGroup",
            ExtIdentifier="sys-" + sk, Description=n)

    # ---------------------------------------------------------------- Resource
    used = sorted({r["ResourceNames"] for r in rows["Job"]})
    for n in used:
        add("Resource", Name=n, Category=L("Τεχνίτης / συνεργείο", "Trade"), ExtSystem=EXT, ExtObject="IfcCrewResource", ExtIdentifier="res-" + _h(n),
            Description=n)

    # ---------------------------------------------------------------- Impact (life-cycle analysis)
    base = lc.get("base") or {}

    def imp(name: str, itype: str, stage: str, value: float | None, unit: str, desc: str) -> None:
        if value is None:
            return
        add("Impact", Name=name, ImpactType=itype, ImpactStage=stage, SheetName="Facility", RowName=fac_name, Value=round(float(value), 2),
            ImpactUnit=unit, LeadInTime="n/a", Duration=fm.get("horizon", 50), LeadOutTime="n/a", ExtSystem=EXT, ExtObject="IfcPropertySingleValue",
            ExtIdentifier="impact-" + name[:20], Description=desc)
    imp(L("Κόστος κατασκευής (καθαρό)", "Construction cost (net)"), "Cost", "Production", cost_res["net"], "€", L("5D – κοστολόγηση από τις ποσότητες του μοντέλου", "5D – costing from the model quantities"))
    imp(L("Κόστος κατασκευής με ΦΠΑ", "Construction cost incl. VAT"), "Cost", "Production", cost_res.get("total_with_vat"), "€", "5D")
    if isinstance(base.get("npv_total"), (int, float)):
        imp(L("Κόστος κύκλου ζωής (παρούσα αξία)", "Life-cycle cost (present value)"), "Cost", "Operation", base["npv_total"], "€",
            L(f"EN 15459 – {base.get('horizon', 50)} έτη", f"EN 15459 – {base.get('horizon', 50)} years"))
    if isinstance(base.get("annual_equivalent"), (int, float)):
        imp(L("Ισοδύναμο ετήσιο κόστος κύκλου ζωής", "Annual equivalent life-cycle cost"), "Cost", "Operation", base["annual_equivalent"], "€/yr", "EN 15459")
    lca = base.get("lca") or {}
    for k, el, en, stage in (("A1_A3_kg", "Ενσωματωμένος άνθρακας A1–A3", "Embodied carbon A1–A3", "Production"),
                             ("A4_A5_kg", "Μεταφορά και κατασκευή A4–A5", "Transport and construction A4–A5", "Installation"),
                             ("B4_kg", "Αντικαταστάσεις B4", "Replacements B4", "Replacement"),
                             ("B6_kg", "Λειτουργική ενέργεια B6", "Operational energy B6", "Operation"),
                             ("C_kg", "Τέλος ζωής C1–C4", "End of life C1–C4", "End of life"),
                             ("total_kg", "Συνολικός άνθρακας κύκλου ζωής A–C", "Whole-life carbon A–C", "Operation")):
        if isinstance(lca.get(k), (int, float)):
            imp(L(el, en), "Carbon", stage, lca[k], "kgCO2e", "EN 15978")
    en_ = data.get("energy") or {}
    cert = en_.get("certificate") or {}
    if cert.get("primary_kwh_m2") is not None:
        imp(L("Πρωτογενής ενέργεια", "Primary energy"), "Energy", "Operation", cert["primary_kwh_m2"], "kWh/m²·yr", L(f"ΚΕΝΑΚ, κατηγορία {cert.get('class', '')}", f"KENAK, class {cert.get('class', '')}"))
    rk = data.get("risk") or {}
    HZ = {"seismic": ("Σεισμός", "Earthquake"), "fire_internal": ("Πυρκαγιά κτιρίου", "Building fire"), "wildfire": ("Δασική πυρκαγιά", "Wildfire"), "flood": ("Πλημμύρα", "Flood")}
    for h, v in (rk.get("hazards") or {}).items():
        imp(L(f"Αναμενόμενη ετήσια ζημιά – {HZ.get(h, (h, h))[0]}", f"Expected annual loss – {HZ.get(h, (h, h))[1]}"), "Cost", "Operation", v, "€/yr", L("7D – κίνδυνοι", "7D – hazards"))
    for c in fm.get("service_life") or []:
        if c.get("initial_cost"):
            add("Impact", Name=L(f"Αρχικό κόστος – {c['el']}", f"Initial cost – {c['en']}"), ImpactType="Cost", ImpactStage="Production", SheetName="Facility",
                RowName=fac_name, Value=c["initial_cost"], ImpactUnit="€", LeadInTime="n/a", Duration=c.get("replace_every") or fm.get("horizon", 50),
                LeadOutTime="n/a", ExtSystem=EXT, ExtObject="IfcPropertySingleValue", ExtIdentifier="impact-" + c["id"],
                Description=L(f"Διάρκεια ζωής {c.get('replace_every') or '—'} έτη", f"Service life {c.get('replace_every') or '—'} years"))

    # ---------------------------------------------------------------- Issue (risks and mitigation)
    mit = {}
    for m in rk.get("mitigations") or []:
        mit.setdefault(m["hazard"], []).append(m)
    for h, v in (rk.get("hazards") or {}).items():
        best = sorted(mit.get(h, []), key=lambda m: -m.get("bcr", 0))[:2]
        add("Issue", Name=L(*HZ.get(h, (h, h))), Type="Risk", Risk="High" if v > 10000 else ("Moderate" if v > 1000 else "Low"),
            Chance="n/a", Impact=f"{round(v)} €/yr", SheetName1="Facility", RowName1=fac_name, SheetName2="n/a", RowName2="n/a",
            Description=L(f"Αναμενόμενη ετήσια ζημιά {round(v)} €", f"Expected annual loss {round(v)} €"), Owner=CREATOR,
            Mitigation="; ".join(f"{L(m['el'], m['en'])} (B/C {m['bcr']})" for m in best) or "n/a", ExtSystem=EXT, ExtObject="IfcApproval", ExtIdentifier="risk-" + h)

    # ---------------------------------------------------------------- Document
    docs = [(L(f"Οικοδομική άδεια {perm.get('number', '')}", f"Building permit {perm.get('number', '')}"), "Permit", "ΤΕΕ e-Άδειες"),
            (L("Αρχιτεκτονικά σχέδια (κατόψεις, τομές, όψεις)", "Architectural drawings (plans, sections, elevations)"), "Drawing", "Αρχιτεκτονικα.dwg"),
            (L("Στατική μελέτη και ξυλότυποι", "Structural design and formwork drawings"), "Specification", "ΣΤΑΤΙΚΑ"),
            (L("Μελέτη ΚΕΝΑΚ", "KENAK energy study"), "Specification", "ΤΕΥΧΟΣ ΚΕΝΑΚ ΠΟΛΥΚΑΤΟΙΚΙΑ.pdf"),
            (L("Χρονοδιάγραμμα εργασιών", "Works schedule"), "Schedule", "ΧΡΟΝΟΔΙΑΓΡΑΜΜΑ ΕΡΓΑΣΙΩΝ.pdf"),
            (L("Πίνακας ποσοστών και δαπανών", "Table of shares and expenses"), "Legal", "properties_kifisia.json"),
            (L("Μοντέλο IFC4", "IFC4 model"), "Model", f"/api/projects/{project['id']}/model.ifc"),
            (L("Μελέτη 7D-BIM (PDF)", "7D-BIM study (PDF)"), "Report", f"/api/projects/{project['id']}/report.pdf")]
    for n, cat, fn in docs:
        add("Document", Name=n, Category=cat, ApprovalBy=CREATOR, Stage=L("Παράδοση", "Handover"), SheetName="Facility", RowName=fac_name,
            Directory="https://github.com/baruodysseas-crypto/bim7d-kifisia", File=fn, ExtSystem=EXT, ExtObject="IfcDocumentInformation",
            ExtIdentifier="doc-" + _h(n), Description=n, Reference=fn)

    # ---------------------------------------------------------------- workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Instruction"
    intro = [
        ("COBie 2.4 – " + fac_name,),
        (L("Παράδοση δεδομένων διαχείρισης εγκαταστάσεων (7D) σε μορφή COBie (BS 1192-4:2014). Δημιουργήθηκε από το εργαλείο 7D-BIM.",
           "Facility-management (7D) data handover in COBie format (BS 1192-4:2014). Generated by the 7D-BIM tool."),),
        (L("Χρώματα επικεφαλίδων: κίτρινο = υποχρεωτικό, πορτοκαλί = αναφορά σε άλλο φύλλο, μωβ = εξωτερική αναφορά (IFC), πράσινο = κατά περίπτωση.",
           "Header colours: yellow = required, orange = reference to another sheet, purple = external reference (IFC), green = as specified."),),
        (L("Component.ExtIdentifier = IfcGlobalId του ίδιου στοιχείου στην εξαγωγή IFC4.", "Component.ExtIdentifier = IfcGlobalId of the same element in the IFC4 export."),),
        (L(f"Ημερομηνία παράδοσης (τέλος 4D): {handover.isoformat()}", f"Handover date (end of 4D): {handover.isoformat()}"),),
        ("",),
        ("Sheet", L("Γραμμές", "Rows")),
    ] + [(k, len(v)) for k, v in rows.items()]
    for r in intro:
        ws.append(list(r))
    ws["A1"].font = Font(bold=True, size=14)
    ws.column_dimensions["A"].width = 120
    fills = {"req": PatternFill("solid", fgColor="FFFF99"), "ref": PatternFill("solid", fgColor="FFCC99"), "ext": PatternFill("solid", fgColor="CC99FF"),
             "opt": PatternFill("solid", fgColor="CCFFCC")}
    for sheet, cols in COLS.items():
        s = wb.create_sheet(sheet)
        s.append(cols)
        for i, c in enumerate(cols, 1):
            cell = s.cell(row=1, column=i)
            cell.font = Font(bold=True)
            cell.fill = fills["ref" if c in REFERENCE else "ext" if c in EXTERNAL else "req" if c in REQUIRED else "opt"]
            cell.alignment = Alignment(vertical="center")
            s.column_dimensions[get_column_letter(i)].width = 34 if c in ("Name", "Description", "TypeName", "Space", "SpaceNames", "ComponentNames", "RowName", "Mitigation") else 16
        for r in rows[sheet]:
            s.append([r.get(c, "n/a") if r.get(c) not in (None, "") else "n/a" for c in cols])
        s.freeze_panes = "B2"
    pk = wb.create_sheet("PickLists")
    pk.append(["Category-Space", "Category-Type", "AssetType", "DurationUnit", "ImpactType", "ImpactStage", "JobType", "ZoneType"])
    pk_vals = [sorted({r["Category"] for r in rows["Space"]}), sorted({r["Category"] for r in rows["Type"]}), ["Fixed", "Moveable"],
               ["day", "hour", "month", "year"], ["Cost", "Carbon", "Energy"], ["Production", "Installation", "Operation", "Replacement", "End of life"],
               ["PM", "Replacement", "Inspection"], sorted({r["Category"] for r in rows["Zone"]})]
    for i in range(max(len(v) for v in pk_vals)):
        pk.append([v[i] if i < len(v) else None for v in pk_vals])
    for c in pk[1]:
        c.font = Font(bold=True)
    bio = io.BytesIO()
    wb.save(bio)
    return bio.getvalue()


def summary(xlsx: bytes) -> dict[str, int]:
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(xlsx), read_only=True)
    return {ws.title: ws.max_row - 1 for ws in wb.worksheets if ws.title not in ("Instruction",)}
