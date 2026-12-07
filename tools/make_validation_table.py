"""Writes the "model <-> study" table of README.md (between <!-- validation:start --> and <!-- validation:end -->) from the
same computation as the "Validation" tab of the application (app/validation.py).

    python tools/make_validation_table.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

STATUS = {"ok": "✓ εντός ±10%", "same_source": "= ίδια πηγή", "deviation": "! απόκλιση", "pending": "… εκκρεμεί"}


def _n(v, d):
    if isinstance(v, list):
        return _n(v[0], d) if v[0] == v[1] else _n(v[0], d) + "–" + _n(v[1], d)
    if not isinstance(v, (int, float)):
        return "–" if v is None else str(v)
    s = f"{v:,.{d}f}"
    return s.replace(",", " ").replace(".", ",")


def table() -> str:
    from app import analysis, store
    from app.main import get_project
    store.ensure_demo()
    p = get_project("demo-kifisia")
    ps = store.price_state()
    q = analysis.quantities_of(p)["quantities"]
    c = analysis.cost_of(p, ps, q)
    sch = analysis.schedule_of(p, c)
    en = analysis.energy_of(p, q, ps)
    val = analysis.validation_of(p, q, c, sch, en)
    out = ["| | Μέγεθος | Μοντέλο | Μελέτη (πηγή) | Απόκλιση | |", "|---|---|---:|---|---:|---|"]
    for x in val["rows"]:
        dev = "–" if x["deviation_pct"] is None else ("+" if x["deviation_pct"] > 0 else "") + _n(x["deviation_pct"], 1) + "%"
        study = _n(x["study"], x["dec"]) + (" " + x["unit"] if x["study"] is not None and x["unit"] else "")
        out.append(f"| {x['group']} | {x['el']} | {_n(x['model'], x['dec'])} {x['unit']} | {study} ({x['source_el']}) | {dev} | {STATUS[x['status']][0]} {x['status_el']} |")
    return "\n".join(out)


def main() -> None:
    f = ROOT / "README.md"
    s = f.read_text(encoding="utf-8")
    t = table()
    s = re.sub(r"<!-- validation:start -->.*?<!-- validation:end -->", lambda _m: "<!-- validation:start -->\n" + t + "\n<!-- validation:end -->", s, flags=re.S)
    f.write_text(s, encoding="utf-8")
    print(t)


if __name__ == "__main__":
    main()
