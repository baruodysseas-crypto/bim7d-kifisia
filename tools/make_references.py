"""Writes the "Βιβλιογραφία / References" section of README.md from app/data/references.json (one source for the README
and the PDF study). The section sits between the markers <!-- refs:start --> and <!-- refs:end -->.

    python tools/make_references.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def markdown() -> str:
    data = json.loads((ROOT / "app/data/references.json").read_text(encoding="utf-8"))
    out = ["<!-- refs:start -->", "## Βιβλιογραφία και πρότυπα / References", "",
           "Όλες οι πηγές που χρησιμοποιεί το εργαλείο, με τη χρήση τους στο μοντέλο (στυλ APA 7). "
           "The sources used by the tool and what each is used for (APA 7 style).", ""]
    if data.get("_verified"):
        out += ["*" + data["_verified"] + "*", ""]
    for g in data["groups"]:
        out += [f"### {g['el']} / {g['en']}", ""]
        for it in g["items"]:
            txt = re.sub(r"(https?://\S+)", r"<\1>", it["text"])
            out.append(f"- {txt} — *{it['used_el']} / {it['used_en']}*")
        out.append("")
    out.append("<!-- refs:end -->")
    return "\n".join(out)


def main() -> None:
    f = ROOT / "README.md"
    s = f.read_text(encoding="utf-8")
    block = markdown()
    if "<!-- refs:start -->" in s:
        s = re.sub(r"<!-- refs:start -->.*?<!-- refs:end -->", lambda _m: block, s, flags=re.S)
    else:
        s = s.replace("## Άδεια\n", block + "\n\n## Άδεια\n", 1)
    f.write_text(s, encoding="utf-8")
    print("README references:", sum(len(g["items"]) for g in json.loads((ROOT / "app/data/references.json").read_text(encoding="utf-8"))["groups"]))


if __name__ == "__main__":
    main()
