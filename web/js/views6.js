// Model <-> study: the model's cost, time and energy against the real documents of the permit, deviation %.
import { S, T, api, h, fmt, kpi, numInput, field } from "./util.js";

const STATUS = {
  ok: ["#1baf7a", "✓", "Εντός ±10%", "Within ±10%"],
  same_source: ["#2a78d6", "=", "Ίδια πηγή (εξ ορισμού)", "Same source (by construction)"],
  deviation: ["#eda100", "!", "Απόκλιση > 10% – βλ. εξήγηση", "Deviation > 10% – see note"],
  pending: ["#8a8a85", "…", "Εκκρεμεί τιμή μελέτης", "Study value pending"],
};
const chip = (s) => h("span", { class: "chip", style: { background: STATUS[s][0] }, title: T(STATUS[s][2], STATUS[s][3]) }, STATUS[s][1] + " " + T(STATUS[s][2], STATUS[s][3]));
const val = (v, d) => (Array.isArray(v) ? (v[0] === v[1] ? fmt(v[0], d) : fmt(v[0], d) + " – " + fmt(v[1], d)) : typeof v === "number" ? fmt(v, d) : v ?? "–");

export async function validationView(root) {
  const [r, so] = await Promise.all([api(`/projects/${S.pid}/validation`), api(`/projects/${S.pid}/settings`)]);
  const c = r.counts;
  root.append(h("h1", {}, T("Επαλήθευση: μοντέλο ↔ μελέτες της άδειας", "Validation: model ↔ permit studies")),
    h("p", { class: "lead" }, T("Τα αποτελέσματα του 7D-BIM συγκρίνονται με τα πραγματικά στοιχεία του έργου: τον προϋπολογισμό της οικοδομικής άδειας, το χρονοδιάγραμμα εργασιών και τη μελέτη ΚΕΝΑΚ. Για κάθε μέγεθος φαίνεται η πηγή, η απόκλιση % και, όπου είναι μεγάλη, η αιτία. Όπου το μοντέλο παίρνει την τιμή από την ίδια τη μελέτη, η ταύτιση σημειώνεται ως «ίδια πηγή» και δεν μετρά ως επαλήθευση.",
      "The 7D-BIM results are compared with the real data of the project: the budget of the building permit, the works schedule and the KENAK energy study. Each figure shows its source, the deviation % and, where it is large, the cause. Where the model takes the value from the study itself, the agreement is marked \"same source\" and does not count as a validation.")),
    h("div", { class: "grid g4" }, kpi(String(c.ok), T("Ανεξάρτητοι έλεγχοι που συμφωνούν", "Independent checks that agree")), kpi(String(c.deviation), T("Αποκλίσεις > 10% (με εξήγηση)", "Deviations > 10% (explained)")),
      kpi(String(c.same_source), T("Τιμές από την ίδια τη μελέτη", "Values taken from the study")), kpi(String(c.pending), T("Εκκρεμούν", "Pending"))));
  const groups = { "5D": T("5D Κόστος", "5D Cost"), "4D": T("4D Χρόνος", "4D Time"), "6D": T("6D Ενέργεια", "6D Energy") };
  const body = [];
  for (const g of Object.keys(groups)) {
    const rows = r.rows.filter((x) => x.group === g);
    if (!rows.length) continue;
    body.push(h("tr", {}, h("td", { colspan: 6, style: { fontWeight: 700, background: "#f3f2ee" } }, groups[g])));
    for (const x of rows) {
      const dev = x.deviation_pct === null ? "–" : (x.deviation_pct > 0 ? "+" : "") + fmt(x.deviation_pct, 1) + "%";
      body.push(h("tr", {}, h("td", {}, T(x.el, x.en), h("div", { class: "small mutedt" }, T(x.source_el, x.source_en))),
        h("td", { class: "n" }, h("b", {}, val(x.model, x.dec)), " ", h("span", { class: "mutedt" }, x.unit)),
        h("td", { class: "n" }, val(x.study, x.dec), " ", h("span", { class: "mutedt" }, x.study === null ? "" : x.unit)),
        h("td", { class: "n" }, h("b", {}, dev)), h("td", {}, h("span", { class: "chip", style: { background: STATUS[x.status][0] } }, STATUS[x.status][1] + " " + T(x.status_el, x.status_en))),
        h("td", { class: "small" }, T(x.note_el, x.note_en))));
    }
  }
  root.append(h("div", { class: "card" }, h("div", {}, h("table", {},
    h("thead", {}, h("tr", {}, h("th", {}, T("Μέγεθος / πηγή μελέτης", "Figure / study source")), h("th", { class: "n" }, T("Μοντέλο", "Model")), h("th", { class: "n" }, T("Μελέτη", "Study")),
      h("th", { class: "n" }, T("Απόκλιση", "Deviation")), h("th", {}, T("Κατάσταση", "Status")), h("th", {}, T("Εξήγηση", "Explanation")))),
    h("tbody", {}, body)))));
  const ref = (so.settings.study_reference ||= {});
  const save = async (k, v) => { await api(`/projects/${S.pid}/settings`, { method: "PATCH", body: { study_reference: { [k]: v } } }); window.render(); };
  root.append(h("div", { class: "card" }, h("h2", {}, T("Τιμές μελέτης", "Study values")),
    h("p", { class: "small mutedt" }, T("Συμπληρώστε ή διορθώστε την τιμή της μελέτης· κενό = τιμή του έργου.", "Enter or correct a study value; empty = the project's value.")),
    h("div", { class: "grid g4" }, field(T("Προϋπολογισμός άδειας (€)", "Permit budget (€)"), numInput(ref.permit_budget_eur ?? null, (v) => save("permit_budget_eur", v), { step: "any" })),
      field(T("Τιμή ζώνης οικοπέδου ΤΖ (€/m²)", "Zone value of the plot ΤΖ (€/m²)"), numInput(ref.zone_value_eur_m2 ?? null, (v) => save("zone_value_eur_m2", v), { step: "any" })))));
}
