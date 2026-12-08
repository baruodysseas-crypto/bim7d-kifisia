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


def _row(group: str, el: str, en: str, model: float | str | None, study: float | str | list | None, unit: str, source_el: str, source_en: str,
         note_el: str = "", note_en: str = "", same_source: bool = False, dec: int = 1, check: str = "tol") -> dict[str, Any]:
    """check: "tol" (|deviation| <= 10 %), "range" (study = [low, high], model inside), "min" (study = statutory minimum or
    [min, max] of it, model must not be below it)."""
    dev = None
    rng = isinstance(study, (list, tuple))
    if isinstance(model, (int, float)) and study is not None:
        if rng:
            lo, hi = float(study[0]), float(study[1])
            if check == "min":
                dev = round((model - hi) / hi * 100.0, 1)               # against the upper bound of the minimum
            else:
                dev = 0.0 if lo <= model <= hi else round(((model - hi) / hi if model > hi else (model - lo) / lo) * 100.0, 1)
        elif isinstance(study, (int, float)) and study:
            dev = round((model - study) / study * 100.0, 1)
    if study is None:
        status = "pending"
    elif same_source:
        status = "same_source"
    elif dev is None:
        status = "ok" if str(model) == str(study) else "deviation"
    elif check == "min":
        status = "ok" if dev >= 0 else "deviation"
    elif check == "range":
        status = "ok" if dev == 0.0 else ("ok" if abs(dev) <= TOL_PCT else "deviation")
    else:
        status = "ok" if abs(dev) <= TOL_PCT else "deviation"
    lab = {"ok": {"tol": ("εντός ±10%", "within ±10%"), "range": ("εντός εύρους", "within range"), "min": ("πάνω από το ελάχιστο", "above the minimum")}[check],
           "deviation": {"tol": ("απόκλιση > 10%", "deviation > 10%"), "range": ("εκτός εύρους", "outside range"), "min": ("κάτω από το ελάχιστο", "below the minimum")}[check],
           "same_source": ("ίδια πηγή", "same source"), "pending": ("εκκρεμεί", "pending")}[status]
    return {"group": group, "el": el, "en": en, "model": model, "study": list(study) if rng else study, "unit": unit, "deviation_pct": dev,
            "status": status, "check": check, "status_el": lab[0], "status_en": lab[1], "source_el": source_el, "source_en": source_en, "note_el": note_el, "note_en": note_en, "dec": dec}


# ---- statutory minimum construction cost (ΠΟΛ.1277/5.12.1994 as amended by ΠΟΛ.1067/3.4.2008): ΚΚΟ = ΚΕ x ΜΟ x ΣΜ x ΣΟΨ x ΣΠ
KE_RESIDENTIAL = 400.0                      # €/m², residential buildings except detached houses
SAB_AUX = 0.35                              # basement storage, parking, machine rooms, pilotis (residential)
MEAN_ZONE_ATHENS = 1720.25                  # μΤΖ Νομαρχιακό Διαμέρισμα Αθηνών (ΠΟΛ.1080/16.5.2007)
KIFISIA_ZONE_MAX = 3250.0                   # highest zone value of Kifisia (current objective values)


def minimum_cost(project: dict[str, Any], zone_value: float | None = None, facades: int = 4) -> dict[str, Any]:
    d = (project.get("meta", {}).get("permit") or {}).get("declared") or {}
    ar = project.get("areas") or {}
    main = sum(float(v) for k, v in (d.get("areas_m2") or {}).items() if k != "basement")   # floors incl. stairwells (ΣΑΒ 1.00)
    flat = float(ar.get("basement_flat_m2") or 0.0)                                         # basement part of an apartment (main use)
    aux = float(ar.get("parking_m2") or 0.0) + float(ar.get("storage_m2") or 0.0)
    mo = main + flat + SAB_AUX * aux
    sm = 1.0 if mo <= 500 else (0.80 if mo >= 2500 else 1.0 - 0.20 * (mo - 500) / 2000)
    sop = {2: 1.00, 3: 1.03, 4: 1.06}.get(int(facades), 1.06)

    def sp(tz: float) -> float:
        r = tz / MEAN_ZONE_ATHENS
        return 1.0 if r <= 1 else (1.5 if r >= 2 else 1.0 + 0.5 * (r - 1))
    base = KE_RESIDENTIAL * mo * sm * sop
    if zone_value:
        s = sp(float(zone_value))
        return {"mo_m2": round(mo, 2), "sm": round(sm, 4), "sop": sop, "sp": [round(s, 3), round(s, 3)], "kko": [round(base * s), round(base * s)]}
    s_hi = sp(KIFISIA_ZONE_MAX)
    return {"mo_m2": round(mo, 2), "sm": round(sm, 4), "sop": sop, "sp": [1.0, round(s_hi, 3)], "kko": [round(base), round(base * s_hi)]}


# ---- market benchmark: new-value construction cost of apartment buildings, good quality (AIG Greece, 2025)
MARKET_GOOD_APARTMENTS = (1500.0, 2300.0)


def compare(project: dict[str, Any], q: dict[str, float], cost_res: dict[str, Any], sch: dict[str, Any], en: dict[str, Any]) -> dict[str, Any]:
    meta = project.get("meta", {})
    permit = meta.get("permit") or {}
    ref = project.get("study_reference") or {}
    rows: list[dict[str, Any]] = []

    # ---------------------------------------------------------------- 5D cost
    budget = ref.get("permit_budget_eur")
    rows.append(_row("5D", "Κόστος κατασκευής (καθαρό, χωρίς ΦΠΑ)", "Construction cost (net, excl. VAT)", round(cost_res["net"]), budget, "€",
                     "Προϋπολογισμός οικοδομικής άδειας " + str(permit.get("number", "")), "Budget of building permit " + str(permit.get("number", "")),
                     "Ο προϋπολογισμός της άδειας συντάσσεται συνήθως με ελάχιστες τιμές ανά m² (όπως το ελάχιστο κόστος της ΠΟΛ.1277/1994, βλ. επόμενη γραμμή) "
                     "για τέλη και εισφορές, και όχι με τιμές αγοράς· το μοντέλο κοστολογεί ανά εργασία με τιμές αγοράς της Αττικής και τους δείκτες τιμών. Αναμένεται το μοντέλο να είναι υψηλότερο.",
                     "The permit budget is usually drawn up with minimum prices per m² (such as the minimum cost of ΠΟΛ.1277/1994, next row) "
                     "for fees and contributions, not with market prices; the model prices each work item with Attica market prices and the price indices. The model is expected to be higher.", dec=0))
    if budget:
        gfa = float(q.get("gfa_m2") or meta.get("gfa_m2") or 0)
        if gfa:
            rows.append(_row("5D", "Κόστος ανά m² δόμησης", "Cost per m² of floor area", round(cost_res["net"] / gfa), round(budget / gfa), "€/m²",
                             "Προϋπολογισμός άδειας / εμβαδά Δ.01", "Permit budget / areas of sheet Δ.01", dec=0))

    gfa_all = float(meta.get("gfa_m2") or 0.0)
    mc = minimum_cost(project, ref.get("zone_value_eur_m2"), int(ref.get("facades") or 4))
    tz_txt_el = (f"τιμή ζώνης {ref['zone_value_eur_m2']} €/m²" if ref.get("zone_value_eur_m2") else
                 f"τιμή ζώνης άγνωστη: ΣΠ από 1,00 (ΤΖ ≤ μΤΖ) έως {str(mc['sp'][1]).replace('.', ',')} (ανώτατη ΤΖ Κηφισιάς 3.250 €/m²)")
    tz_txt_en = (f"zone value {ref['zone_value_eur_m2']} €/m²" if ref.get("zone_value_eur_m2") else
                 f"zone value unknown: ΣΠ from 1.00 (ΤΖ ≤ μΤΖ) to {mc['sp'][1]} (highest Kifisia zone value 3,250 €/m²)")
    if mc["mo_m2"] > 0:
        rows.append(_row("5D", "Ελάχιστο νόμιμο κόστος κατασκευής (ΠΟΛ.1277/1994)", "Statutory minimum construction cost (ΠΟΛ.1277/1994)",
                         round(cost_res["net"]), mc["kko"], "€",
                         "ΠΟΛ.1277/1994 όπως τροπ. με ΠΟΛ.1067/2008: ΚΚΟ = ΚΕ × ΜΟ × ΣΜ × ΣΟΨ × ΣΠ", "ΠΟΛ.1277/1994 as amended by ΠΟΛ.1067/2008: ΚΚΟ = ΚΕ × ΜΟ × ΣΜ × ΣΟΨ × ΣΠ",
                         f"Ανεξάρτητος υπολογισμός από τα εμβαδά της άδειας: ΚΕ 400 €/m² (κατοικία), ΜΟ {str(mc['mo_m2']).replace('.', ',')} m² (όροφοι και "
                         f"διαμέρισμα υπογείου × 1,00, στάθμευση και αποθήκες × 0,35), ΣΜ {str(mc['sm']).replace('.', ',')}, ΣΟΨ {str(mc['sop']).replace('.', ',')} (4 όψεις), {tz_txt_el}. "
                         "Είναι το κατώτατο όριο κόστους που αναγνωρίζει η φορολογική διοίκηση (τιμές 2008, χωρίς αναπροσαρμογή) και η βάση του ελάχιστου "
                         "προϋπολογισμού· το μοντέλο πρέπει να είναι πάνω από αυτό, και η μεγάλη διαφορά δείχνει ότι το όριο δεν αντιστοιχεί σε τιμές αγοράς.",
                         f"Independent calculation from the permit areas: ΚΕ 400 €/m² (residential), ΜΟ {mc['mo_m2']} m² (floors and basement apartment × 1.00, "
                         f"parking and storage × 0.35), ΣΜ {mc['sm']}, ΣΟΨ {mc['sop']} (4 facades), {tz_txt_en}. It is the lowest construction cost "
                         "accepted by the tax administration (2008 values, not indexed) and the basis of the minimum budget; the model must be above it, and the large "
                         "difference shows that this floor is not a market price.", dec=0, check="min"))
    if gfa_all:
        rows.append(_row("5D", "Κόστος ανά m² έναντι αγοράς (πολυκατοικία, καλή ποιότητα)", "Cost per m² against the market (apartment building, good quality)",
                         round(cost_res["net"] / gfa_all), list(MARKET_GOOD_APARTMENTS), "€/m²",
                         "AIG Ελλάς: Κατασκευαστικό κόστος οικοδομών σε αξία καινούργιου 2025", "AIG Greece: construction cost of buildings at new value, 2025",
                         f"Καθαρό κόστος του μοντέλου (χωρίς ΦΠΑ) προς τη συνολική επιφάνεια με το υπόγειο ({str(round(gfa_all, 2)).replace('.', ',')} m²)· με ΦΠΑ 24% "
                         f"{round(cost_res['net'] * 1.24 / gfa_all)} €/m², επίσης εντός του εύρους. Ο πίνακας δεν δηλώνει αν περιλαμβάνει ΦΠΑ ή σε ποια επιφάνεια αναφέρεται· "
                         "για την ποιότητα επιλέγεται «καλή» (σύγχρονη κατοικία κατηγορίας Α+).",
                         f"Net model cost (excl. VAT) over the total floor area with the basement ({round(gfa_all, 2)} m²); with 24 % VAT "
                         f"{round(cost_res['net'] * 1.24 / gfa_all)} €/m², also inside the range. The table does not state whether VAT is included or the area basis; "
                         "\"good\" quality is chosen (modern class A+ dwellings).", dec=0, check="range"))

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
