"""Model vs. study: the results of the 7D-BIM model against the real documents of the permit (budget, works schedule,
KENAK energy study). One table "model <-> study, deviation %" with the source of every reference value and an honest status:

* ``same_source``  the model takes this value from the study itself (e.g. the 4D Gantt is the permit schedule, the energy
                   class is calibrated to the KENAK certificate): agreement is by construction, not a proof of accuracy;
* ``ok``           independent model value within +-10 % of the study;
* ``deviation``    independent model value off by more than 10 %: the note explains why;
* ``pending``      the reference value has not been entered yet.
"""
from __future__ import annotations

from typing import Any

from . import energy, schedule

TOL_PCT = 10.0


def _row(group: str, el: str, en: str, model: float | str | None, study: float | str | None, unit: str, source_el: str, source_en: str,
         note_el: str = "", note_en: str = "", same_source: bool = False, dec: int = 1) -> dict[str, Any]:
    dev = None
    if isinstance(model, (int, float)) and isinstance(study, (int, float)) and study:
        dev = round((model - study) / study * 100.0, 1)
    if study is None:
        status = "pending"
    elif same_source:
        status = "same_source"
    elif dev is None:
        status = "ok" if str(model) == str(study) else "deviation"
    else:
        status = "ok" if abs(dev) <= TOL_PCT else "deviation"
    return {"group": group, "el": el, "en": en, "model": model, "study": study, "unit": unit, "deviation_pct": dev, "status": status,
            "source_el": source_el, "source_en": source_en, "note_el": note_el, "note_en": note_en, "dec": dec}


def compare(project: dict[str, Any], q: dict[str, float], cost_res: dict[str, Any], sch: dict[str, Any], en: dict[str, Any]) -> dict[str, Any]:
    meta = project.get("meta", {})
    permit = meta.get("permit") or {}
    ref = project.get("study_reference") or {}
    rows: list[dict[str, Any]] = []

    # ---------------------------------------------------------------- 5D cost
    budget = ref.get("permit_budget_eur")
    rows.append(_row("5D", "Κόστος κατασκευής (καθαρό, χωρίς ΦΠΑ)", "Construction cost (net, excl. VAT)", round(cost_res["net"]), budget, "€",
                     "Προϋπολογισμός οικοδομικής άδειας " + str(permit.get("number", "")), "Budget of building permit " + str(permit.get("number", "")),
                     "Ο προϋπολογισμός της άδειας υπολογίζεται κατά κανόνα με τις ελάχιστες τιμές ανά m² του ΤΕΕ (για τέλη και εισφορές) και όχι με "
                     "τιμές αγοράς· το μοντέλο κοστολογεί ανά εργασία με το τιμολόγιο ΝΕΤ ΟΙΚ και τον δείκτη τιμών. Αναμένεται το μοντέλο να είναι υψηλότερο.",
                     "The permit budget normally uses the minimum unit prices per m² of the Technical Chamber (for fees and contributions), not market "
                     "prices; the model prices each work item with the NET OIK price book and the price index. The model is expected to be higher.", dec=0))
    if budget:
        gfa = float(q.get("gfa_m2") or meta.get("gfa_m2") or 0)
        if gfa:
            rows.append(_row("5D", "Κόστος ανά m² δόμησης", "Cost per m² of floor area", round(cost_res["net"] / gfa), round(budget / gfa), "€/m²",
                             "Προϋπολογισμός άδειας / εμβαδά Δ.01", "Permit budget / areas of sheet Δ.01", dec=0))

    # ---------------------------------------------------------------- 4D time
    sched_ref = project.get("schedule", {})
    tasks = schedule.tasks_from_project(project)
    rows.append(_row("4D", "Συνολική διάρκεια κατασκευής", "Total construction time", sch["weeks"], int(ref.get("schedule_weeks") or sched_ref.get("weeks") or 47),
                     "εβδ.", "Χρονοδιάγραμμα εργασιών της άδειας (Μάρτιος 2023)", "Works schedule of the permit (March 2023)",
                     "Το 4D του μοντέλου είναι το ίδιο το χρονοδιάγραμμα της άδειας, συνδεδεμένο με τα στοιχεία του 3D· η ταύτιση είναι εξ ορισμού. "
                     "Η διακύμανση της διάρκειας και του κόστους μελετάται με Monte Carlo στο 5D.",
                     "The 4D of the model is the permit schedule itself, linked to the 3D elements; agreement is by construction. "
                     "The spread of duration and cost is studied with Monte Carlo in 5D.", same_source=True, dec=0))
    rows.append(_row("4D", "Αριθμός εργασιών", "Number of tasks", len(tasks), int(ref.get("schedule_tasks") or 26), "",
                     "Χρονοδιάγραμμα εργασιών της άδειας", "Works schedule of the permit", same_source=True, dec=0))
    frame = next((t for t in tasks if t["id"] == 3), None)
    if frame:
        rows.append(_row("4D", "Φέρων οργανισμός (εβδομάδες)", "Structural frame (weeks)", frame["weeks"], 6, "εβδ.",
                         "Χρονοδιάγραμμα της άδειας, εργασία 3", "Permit schedule, task 3", same_source=True, dec=0))

    # ---------------------------------------------------------------- 6D energy
    base = energy.default_baseline(project)
    cert = base["certificate"]
    studycert = en.get("certificate") or {}
    raw = energy.monthly_balance(base)
    kref = ref.get("kenak") or {"heating_need_kwh_m2": 8.8, "cooling_need_kwh_m2": 50.8, "class": "A+", "primary_kwh_m2": 26.2, "Um": 0.540}
    src_el, src_en = "Μελέτη ΚΕΝΑΚ της άδειας (τεύχος)", "KENAK energy study of the permit"
    rows.append(_row("6D", "Ενεργειακή κατηγορία", "Energy class", studycert.get("class", cert["class"]), kref["class"], "", src_el, src_en,
                     "Το ενεργειακό μοντέλο βαθμονομείται στο πιστοποιητικό της μελέτης (κατάσταση «όπως πιστοποιήθηκε»), ώστε οι αναβαθμίσεις να "
                     "μετρώνται από την ίδια βάση.", "The energy model is calibrated to the certificate of the study (\"as certified\"), so that "
                     "upgrades are measured from the same baseline.", same_source=True))
    rows.append(_row("6D", "Πρωτογενής ενέργεια", "Primary energy", round(studycert.get("primary_kwh_m2", cert["primary_kwh_m2"]), 1), kref["primary_kwh_m2"],
                     "kWh/m²·έτος", src_el, src_en, same_source=True))
    rows.append(_row("6D", "Ανάγκη θέρμανσης (μοντέλο ISO 13790 χωρίς βαθμονόμηση)", "Heating need (ISO 13790 model, uncalibrated)",
                     round(raw["heating_kwh_m2"], 1), kref["heating_need_kwh_m2"], "kWh/m²·έτος", src_el + ", πίνακας 7.1 (απαιτούμενα φορτία)",
                     src_en + ", table 7.1 (required loads)",
                     "Το ανεξάρτητο μηνιαίο μοντέλο θεωρεί συνεχή θέρμανση στους 20 °C σε όλο τον θερμαινόμενο χώρο· ο ΚΕΝΑΚ (ΤΟΤΕΕ 20701-1) "
                     "χρησιμοποιεί τυποποιημένο ωράριο λειτουργίας και πληρότητα, γι' αυτό δίνει μικρότερη ανάγκη. Η διαφορά διορθώνεται με "
                     "τον συντελεστή βαθμονόμησης που εφαρμόζεται στα αποτελέσματα του 6D.",
                     "The independent monthly model assumes continuous heating to 20 °C in the whole conditioned space; KENAK (TOTEE 20701-1) "
                     "uses standard operating hours and occupancy, hence a lower need. The difference is the calibration factor applied to the 6D results."))
    rows.append(_row("6D", "Ανάγκη ψύξης (μοντέλο ISO 13790 χωρίς βαθμονόμηση)", "Cooling need (ISO 13790 model, uncalibrated)",
                     round(raw["cooling_kwh_m2"], 1), kref["cooling_need_kwh_m2"], "kWh/m²·έτος", src_el + ", πίνακας 7.1 (απαιτούμενα φορτία)",
                     src_en + ", table 7.1 (required loads)",
                     "Συνεχής λειτουργία στους 26 °C και μηνιαία (όχι ωριαία) σκίαση από τους προβόλους και τις πέργκολες.",
                     "Continuous operation at 26 °C and monthly (not hourly) shading by the overhangs and pergolas."))
    env = base["envelope"]
    a_tot = env["walls"]["A"] + env["roof"]["A"] + env["windows"]["A"]
    um = (env["walls"]["A"] * env["walls"]["U"] + env["roof"]["A"] * env["roof"]["U"] + env["windows"]["A"] * env["windows"]["U"]
          + env["thermal_bridges_WK"]) / a_tot
    rows.append(_row("6D", "Μέσος συντελεστής Um του κελύφους", "Mean envelope U-value Um", round(um, 3), kref["Um"], "W/m²K", src_el, src_en,
                     "Υπολογίζεται από τα εμβαδά και τους συντελεστές U του κελύφους μαζί με τις θερμογέφυρες· έλεγχος συνέπειας των δεδομένων.",
                     "Computed from the envelope areas and U-values together with the thermal bridges; a consistency check of the data.", dec=3))
    win3d = q.get("window_area_m2")
    if win3d:
        rows.append(_row("6D", "Εμβαδόν κουφωμάτων (από το 3D)", "Window area (from the 3D)", round(win3d, 1), env["windows"]["A"], "m²", src_el, src_en,
                         "Το 3D μετρά τα ανοίγματα των κατόψεων (με τα κουφώματα του κλιμακοστασίου και του υπογείου)· η μελέτη ΚΕΝΑΚ μόνο όσα "
                         "ανήκουν στο κέλυφος των θερμαινόμενων χώρων.",
                         "The 3D measures the openings of the plans (including the stairwell and basement ones); the KENAK study only those "
                         "in the envelope of the heated spaces."))

    counts = {s: sum(1 for r in rows if r["status"] == s) for s in ("ok", "same_source", "deviation", "pending")}
    return {"rows": rows, "tolerance_pct": TOL_PCT, "counts": counts}
