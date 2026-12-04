// 7D – facility and asset management: properties (table of shares), allocation of the running costs, asset register, maintenance calendar.
import { S, T, api, h, fmt, eur, toast, chart, ax, canvasBox, kpi, numInput, spinner, download, PAL } from "./util.js";

const TYPE = { apartment: ["Διαμέρισμα", "Apartment"], storage: ["Αποθήκη", "Storage"], parking: ["Θέση στάθμευσης", "Parking space"], common: ["Κοινόχρηστο", "Common"] };
const STOREY = { basement: ["Υπόγειο", "Basement"], ground: ["Ισόγειο", "Ground floor"], first: ["1ος όροφος", "1st floor"], second: ["2ος όροφος", "2nd floor"], attic: ["Σοφίτα", "Attic"], all: ["Όλο το κτίριο", "Whole building"] };
const CAT = [["maintenance", "Συντήρηση & επιθεωρήσεις", "Maintenance & inspections"], ["replacement", "Αντικαταστάσεις", "Replacements"], ["energy", "Ενέργεια", "Energy"],
  ["insurance", "Ασφάλιστρα", "Insurance"], ["cleaning", "Καθαριότητα", "Cleaning"], ["measures", "Ενεργειακές αναβαθμίσεις", "Energy upgrades"]];
const TARGET = { private: ["Ιδιωτικό (ανά εμβαδόν διαμερίσματος)", "Private (by apartment area)"], private_energy: ["Ενέργεια διαμερίσματος (ανά εμβαδόν)", "Apartment energy (by area)"],
  exclusive: ["Αποκλειστικές χρήσεις ΑΧ (ο δικαιούχος, ανά εμβαδόν ΑΧ)", "Exclusive uses (the holder, by area)"] };
const OWNER_COL = ["#2f6db3", "#c2622d", "#3f8f4e", "#8a4fb0", "#b8a03a", "#2a9d9d"];

// plan of the plot with the exclusive-use areas coloured by holder (SVG, local frame of the model: x east, y back from the street)
function exclusivePlan(ex) {
  const NS = "http://www.w3.org/2000/svg", P = ex.plan || {};
  const all = [...(P.plot || []), ...ex.areas.flatMap((a) => a.poly)];
  const xs = all.map((p) => p[0]), ys = all.map((p) => p[1]);
  const x0 = Math.min(...xs) - 1, x1 = Math.max(...xs) + 1, y0 = Math.min(...ys) - 1, y1 = Math.max(...ys) + 1;
  const sc = 14, W = (x1 - x0) * sc, Hh = (y1 - y0) * sc;
  const X = (x) => ((x - x0) * sc).toFixed(1), Y = (y) => ((y1 - y) * sc).toFixed(1);
  const el = (tag, at, txt) => { const e = document.createElementNS(NS, tag); for (const [k, v] of Object.entries(at)) e.setAttribute(k, v); if (txt != null) e.textContent = txt; return e; };
  const pts = (q) => q.map((p) => `${X(p[0])},${Y(p[1])}`).join(" ");
  const svg = el("svg", { viewBox: `0 0 ${W.toFixed(0)} ${Hh.toFixed(0)}`, width: "100%", style: "max-height:520px;display:block" });
  if (P.plot) svg.append(el("polygon", { points: pts(P.plot), fill: "#f3f2ee", stroke: "#555", "stroke-width": 1.5 }));
  const owners = [...new Set(ex.areas.map((a) => a.owner))];
  for (const a of ex.areas) {
    const c = OWNER_COL[owners.indexOf(a.owner) % OWNER_COL.length];
    svg.append(el("polygon", { points: pts(a.poly), fill: c, "fill-opacity": 0.28, stroke: c, "stroke-width": 1.6 }));
  }
  if (P.building) svg.append(el("polygon", { points: pts(P.building), fill: "#d9d4cc", stroke: "#444", "stroke-width": 1.2 }));
  for (const a of ex.areas) {
    const [cx, cy] = a.label || [a.poly.reduce((s, p) => s + p[0], 0) / a.poly.length, a.poly.reduce((s, p) => s + p[1], 0) / a.poly.length];
    const g = el("g", { transform: `translate(${X(cx)},${Y(cy)})${a.upright ? " rotate(-90)" : ""}` });
    g.append(el("text", { x: 0, y: -2, "text-anchor": "middle", "font-size": 12, "font-weight": 700, fill: "#222" }, a.id),
      el("text", { x: 0, y: 11, "text-anchor": "middle", "font-size": 10, fill: "#333" }, `${a.owner} · ${fmt(a.area_m2, 2)} m²`));
    svg.append(g);
  }
  if (P.building) { const b = P.building; const cx = b.reduce((s, p) => s + p[0], 0) / b.length, cy = b.reduce((s, p) => s + p[1], 0) / b.length;
    svg.append(el("text", { x: X(cx), y: Y(cy), "text-anchor": "middle", "font-size": 11, fill: "#444" }, T("Κτίριο (ισόγειο)", "Building (ground floor)"))); }
  svg.append(el("text", { x: X((x0 + x1) / 2), y: (Hh - 4).toFixed(0), "text-anchor": "middle", "font-size": 11, fill: "#666" }, T("οδός Ποταμού", "Potamou street")));
  const leg = h("div", { class: "row", style: { gap: "12px", flexWrap: "wrap", marginTop: "6px" } },
    owners.map((o, i) => h("span", { class: "small" }, h("span", { style: { display: "inline-block", width: "12px", height: "12px", background: OWNER_COL[i % OWNER_COL.length], opacity: 0.6, marginRight: "4px", verticalAlign: "middle" } }), o)));
  return h("div", {}, svg, leg);
}
const L2 = (pair) => (pair ? pair[S.lang === "el" ? 0 : 1] : "");

function cobieCard() {
  const msg = h("span", { class: "small mutedt" });
  const go = (lang) => async (ev) => {
    ev.target.disabled = true; msg.replaceChildren(spinner(), " " + T("Δημιουργία COBie…", "Building COBie…"));
    try { const r = await fetch(`/api/projects/${S.pid}/cobie.xlsx?lang=${lang}`); if (!r.ok) throw new Error(r.statusText); const b = await r.blob(); download(b, `${S.pid}_COBie_${lang}.xlsx`); msg.textContent = "✓ " + T("Το αρχείο κατέβηκε", "File downloaded"); }
    catch (e) { msg.textContent = "✗ " + e.message; }
    ev.target.disabled = false;
  };
  return h("div", { class: "card" }, h("h2", {}, T("Παράδοση δεδομένων διαχείρισης: COBie", "Facility-management handover: COBie")),
    h("p", { class: "small" }, T("Το 7D παραδίδεται έξω από την εφαρμογή ως αρχείο Excel κατά το διεθνές πρότυπο COBie 2.4 (BS 1192-4:2014), που φορτώνεται σε σύστημα διαχείρισης εγκαταστάσεων (CAFM) ή το χρησιμοποιεί απευθείας ο διαχειριστής: όροφοι, χώροι (ιδιοκτησίες του πίνακα ποσοστών, κοινόχρηστα, αποκλειστικές χρήσεις), ζώνες χρήσης και ιδιοκτησίας, τύποι και εξοπλισμός με κόστος αντικατάστασης και διάρκεια ζωής, συστήματα, εργασίες συντήρησης με συχνότητα και συνεργείο, επιπτώσεις (κόστος, άνθρακας, κίνδυνοι), έγγραφα και χιλιοστά. Κάθε εξοπλισμός συνδέεται με το ίδιο στοιχείο της εξαγωγής IFC4 (IfcGlobalId).",
      "7D is handed over outside the application as an Excel file to the international COBie 2.4 standard (BS 1192-4:2014), which loads into a facility-management (CAFM) system or is used directly by the building manager: floors, spaces (units of the table of shares, common parts, exclusive uses), use and ownership zones, types and equipment with replacement cost and service life, systems, maintenance jobs with frequency and trade, impacts (cost, carbon, risks), documents and shares. Every component links to the same element of the IFC4 export (IfcGlobalId).")),
    h("div", { class: "row" }, h("button", { class: "btn", onclick: go("el") }, "⬇ COBie (ελληνικά)"), h("button", { class: "btn", onclick: go("en") }, "⬇ COBie (English)"), msg));
}

export async function fmView(root) {
  root.append(h("h1", {}, T("Διαχείριση εγκαταστάσεων και περιουσιακών στοιχείων (7D)", "Facility and asset management (7D)")),
    h("p", { class: "lead" }, T("Οι ιδιοκτησίες του κτιρίου από τη σύσταση οριζόντιας ιδιοκτησίας (πίνακας ποσοστών), το μητρώο εγκαταστάσεων με τις περιοδικές εργασίες τους, το ημερολόγιο συντήρησης και ο επιμερισμός του κόστους λειτουργίας του 5D σε κάθε ιδιοκτησία: τα κοινόχρηστα με τα χιλιοστά κάθε στήλης του πίνακα, τα ιδιωτικά με το εμβαδόν κάθε διαμερίσματος.",
      "The properties of the building from the deed of horizontal ownership (table of shares), the asset register with its periodic tasks, the maintenance calendar and the allocation of the 5D running costs to each property: common costs by the shares of each column of the table, private costs by the area of each apartment.")));
  root.append(cobieCard());
  const out = h("div", {}, spinner());
  root.append(out);
  let f;
  try { f = await api(`/projects/${S.pid}/fm`); } catch (e) { out.replaceChildren(h("div", { class: "warnbox" }, e.message)); return; }
  const keys = Object.keys(f.keys), KL = (k) => L2(f.keys[k]) || L2(TARGET[k]) || k;
  const props = f.properties, apts = props.filter((p) => p.type === "apartment");
  const bldAvg = props.reduce((s, p) => s + p.avg_annual_total, 0);
  const cnt = (t) => props.filter((p) => p.type === t).length;
  const allOk = f.checks.every((c) => c.ok);
  const aptArea = apts.reduce((s, p) => s + (p.total_m2 || p.area_m2 || 0), 0);

  const kp = h("div", { class: "grid g4" },
    kpi(fmt(props.length), T("Αυτοτελείς ιδιοκτησίες", "Independent properties"), `${cnt("apartment")} ${T("διαμερίσματα", "apartments")} · ${cnt("storage")} ${T("αποθήκες", "storage rooms")} · ${cnt("parking")} ${T("θέσεις στάθμευσης", "parking spaces")}`),
    kpi(allOk ? "✓ 1000‰" : "⚠", T("Έλεγχος χιλιοστών", "Shares check"), allOk ? T("όλες οι στήλες αθροίζουν 1000", "every column adds up to 1000") : f.checks.filter((c) => !c.ok).map((c) => `${KL(c.key)} ${fmt(c.sum, 1)}`).join(" · ")),
    kpi(eur(bldAvg), T("Μέσο ετήσιο κόστος λειτουργίας κτιρίου", "Average annual running cost of the building"), `${f.horizon} ${T("έτη", "years")} · ${T("χωρίς την κατασκευή", "excl. construction")}`),
    kpi(fmt(apts.reduce((s, p) => s + p.avg_annual_total, 0) / (aptArea || 1), 1) + " €/m²", T("Διαμερίσματα: κόστος ανά m² και έτος", "Apartments: cost per m² and year"), T("μέσος όρος, όλες οι κατηγορίες", "average, all categories")));
  const parts = [kp];
  if (f.estimated) parts.push(h("div", { class: "warnbox" }, T("Δεν έχει δοθεί πίνακας ποσοστών· τα χιλιοστά εκτιμώνται από τα εμβαδά των διαμερισμάτων. Περάστε τα χιλιοστά της σύστασης στον πίνακα παρακάτω.", "No table of shares given; shares are estimated from the apartment areas. Enter the shares of the deed in the table below.")));

  // ---- properties (table of shares), editable
  const edit = JSON.parse(JSON.stringify(props.map((p) => ({ id: p.id, name_el: p.name_el, name_en: p.name_en, type: p.type, storey: p.storey, area_m2: p.area_m2, total_m2: p.total_m2, volume_m3: p.volume_m3, note: p.note, keys: p.keys }))));
  const sumRow = h("tr", { style: { fontWeight: 700 } });
  const drawSums = () => sumRow.replaceChildren(h("td", { colspan: 4 }, T("Σύνολο", "Total")), h("td", { class: "n" }, fmt(edit.reduce((s, p) => s + (p.total_m2 || p.area_m2 || 0), 0), 2)),
    ...keys.map((k) => { const s = edit.reduce((a, p) => a + Number(p.keys[k] || 0), 0); return h("td", { class: "n", style: { color: Math.abs(s - 1000) < 0.5 ? "#1a7f37" : "#b42318" } }, fmt(s, 0)); }));
  drawSums();
  const save = async (btn) => { btn.disabled = true; try { const r = await api(`/projects/${S.pid}/fm/properties`, { method: "PUT", body: { properties: edit, common_areas: f.common_areas } }); toast(r.checks.every((c) => c.ok) ? T("Ο πίνακας αποθηκεύτηκε", "Table saved") : T("Αποθηκεύτηκε, αλλά κάποια στήλη δεν αθροίζει 1000", "Saved, but a column does not add up to 1000"), !r.checks.every((c) => c.ok)); window.go("fm"); } catch (e) { toast(e.message, true); btn.disabled = false; } };
  parts.push(h("div", { class: "card" }, h("h2", {}, T("Ιδιοκτησίες και πίνακας ποσοστών (σύσταση οριζόντιας ιδιοκτησίας)", "Properties and table of shares (deed of horizontal ownership)")),
    h("p", { class: "small mutedt" }, (S.lang === "el" ? f.source : f.source_en) || ""),
    h("div", { class: "scroll", style: { maxHeight: "460px" } }, h("table", { class: "small" },
      h("thead", {}, h("tr", {}, h("th", {}, T("Κωδ.", "Code")), h("th", {}, T("Ιδιοκτησία", "Property")), h("th", {}, T("Είδος", "Type")), h("th", {}, T("Όροφος", "Storey")), h("th", { class: "n" }, "m²"), ...keys.map((k) => h("th", { class: "n" }, KL(k) + " ‰")))),
      h("tbody", {}, edit.map((p) => h("tr", {}, h("td", {}, p.id), h("td", {}, S.lang === "el" ? p.name_el : p.name_en, p.note ? h("div", { class: "small mutedt" }, p.note) : null), h("td", {}, L2(TYPE[p.type])), h("td", {}, L2(STOREY[p.storey]) || p.storey || ""),
        h("td", { class: "n" }, fmt(p.total_m2 || p.area_m2, 2)), ...keys.map((k) => h("td", { class: "n" }, numInput(p.keys[k], (v) => { p.keys[k] = v; drawSums(); }, { w: "58px", step: 1 }))))), sumRow))),
    f.common_areas.length ? h("p", { class: "small mutedt" }, T("Κοινόχρηστοι χώροι: ", "Common areas: ") + f.common_areas.map((c) => `${L2(STOREY[c.storey]) || c.storey} ${fmt(c.area_m2, 2)} m²`).join(" · ") + ` (${T("σύνολο", "total")} ${fmt(f.common_areas.reduce((s, c) => s + c.area_m2, 0), 2)} m²)`) : null,
    h("div", { class: "row end", style: { marginTop: "8px" } }, h("span", { class: "small mutedt", style: { marginRight: "auto" } }, T("Τα ονόματα των ιδιοκτητών δεν καταχωρούνται.", "Owners' names are not stored.")), h("button", { class: "btn", onclick: (e) => save(e.target) }, T("Αποθήκευση πίνακα", "Save table")))));

  // ---- exclusive uses of the open space (ΑΧ): who holds which part of the garden, and what its upkeep costs
  const ex = f.exclusive_use;
  if (ex) {
    parts.push(h("div", { class: "card" }, h("h2", {}, T("Αποκλειστικές χρήσεις του ακάλυπτου (ΑΧ1–ΑΧ6)", "Exclusive uses of the open space (ΑΧ1–ΑΧ6)")),
      h("p", { class: "small mutedt" }, (S.lang === "el" ? ex.source : ex.source_en) || ""),
      h("div", { class: "grid g2" }, exclusivePlan(ex),
        h("div", {}, h("table", { class: "small" },
          h("thead", {}, h("tr", {}, h("th", {}, T("Χώρος", "Area")), h("th", { class: "n" }, "m²"), h("th", {}, T("Κορυφές", "Vertices")), h("th", {}, T("Δικαιούχος", "Holder")), h("th", { class: "n" }, T("Συντήρηση €/έτος", "Upkeep €/year")))),
          h("tbody", {}, ex.areas.map((a) => h("tr", {}, h("td", {}, a.id), h("td", { class: "n" }, fmt(a.area_m2, 2)), h("td", { class: "small" }, a.vertices), h("td", {}, (S.lang === "el" ? a.owner_name_el : a.owner_name_en) || a.owner), h("td", { class: "n" }, fmt(a.avg_annual)))),
            h("tr", { style: { fontWeight: 700 } }, h("td", {}, T("Σύνολο", "Total")), h("td", { class: "n" }, fmt(ex.total_m2, 2)), h("td", {}), h("td", {}), h("td", { class: "n" }, fmt(ex.areas.reduce((s, a) => s + a.avg_annual, 0)))))),
          h("p", { class: "small" }, T(`Οι ΑΧ καλύπτουν ${fmt(ex.total_m2, 2)} m² από τα ${fmt(ex.open_area_m2, 2)} m² του ακάλυπτου (${fmt(ex.share_of_garden * 100, 1)}%). Η συντήρηση του κήπου επιμερίζεται ανάλογα: το ${fmt(ex.share_of_garden * 100, 1)}% στον δικαιούχο κάθε ΑΧ (ανά εμβαδόν της) και το υπόλοιπο ${fmt((1 - ex.share_of_garden) * 100, 1)}% σε όλους, με τη στήλη «Κήπος ισογείου» του πίνακα ποσοστών.`,
            `The exclusive uses cover ${fmt(ex.total_m2, 2)} m² of the ${fmt(ex.open_area_m2, 2)} m² open space (${fmt(ex.share_of_garden * 100, 1)}%). The garden upkeep is split accordingly: ${fmt(ex.share_of_garden * 100, 1)}% to the holder of each area (by its area) and the remaining ${fmt((1 - ex.share_of_garden) * 100, 1)}% to all, by the «ground-floor garden» column of the table of shares.`)),
          ex.owners_note ? h("p", { class: "small mutedt" }, ex.owners_note) : null,
          h("p", { class: "small mutedt" }, T("Στο 3D: τα όρια των ΑΧ κλείνουν με τα ίδια μαύρα κάγκελα των αυλών· κάθε γκαζόν φέρει τον κωδικό της ΑΧ και τον δικαιούχο (κλικ πάνω του).", "In 3D: the borders between exclusive uses are closed with the same black slat fences as the front gardens; each lawn carries its area code and holder (click on it)."))))));
  }

  // ---- allocation of running costs per property
  const catTot = (p, k) => p.avg_annual[k] || 0;
  parts.push(h("div", { class: "card" }, h("h2", {}, T("Επιμερισμός κόστους λειτουργίας ανά ιδιοκτησία (μέσος όρος ανά έτος)", "Running cost per property (yearly average)")),
    h("div", { class: "scroll" }, h("table", { class: "small" },
      h("thead", {}, h("tr", {}, h("th", {}, T("Ιδιοκτησία", "Property")), ...CAT.map((c) => h("th", { class: "n" }, S.lang === "el" ? c[1] : c[2])), h("th", { class: "n" }, T("Σύνολο €/έτος", "Total €/year")), h("th", { class: "n" }, "€/m²·" + T("έτος", "y")), h("th", { class: "n" }, T("1ο έτος", "Year 1")), h("th", { class: "n" }, T(`Παρούσα αξία ${f.horizon} ετών`, `${f.horizon}-year present value`)), h("th", { class: "n" }, T("Ετήσια αναμενόμενη ζημιά", "Expected annual loss")))),
      h("tbody", {}, props.map((p) => h("tr", {}, h("td", {}, `${p.id} · ${S.lang === "el" ? p.name_el : p.name_en}`), ...CAT.map(([k]) => h("td", { class: "n" }, fmt(catTot(p, k)))), h("td", { class: "n", style: { fontWeight: 700 } }, fmt(p.avg_annual_total)), h("td", { class: "n" }, fmt(p.eur_per_m2_year, 1)), h("td", { class: "n" }, fmt(p.year1_total)), h("td", { class: "n" }, fmt(p.pv_total)), h("td", { class: "n" }, fmt(p.risk_eal)))),
        h("tr", { style: { fontWeight: 700 } }, h("td", {}, T("Σύνολο κτιρίου", "Building total")), ...CAT.map(([k]) => h("td", { class: "n" }, fmt(props.reduce((s, p) => s + catTot(p, k), 0)))), h("td", { class: "n" }, fmt(bldAvg)), h("td", {}), h("td", { class: "n" }, fmt(props.reduce((s, p) => s + p.year1_total, 0))), h("td", { class: "n" }, fmt(props.reduce((s, p) => s + p.pv_total, 0))), h("td", { class: "n" }, fmt(props.reduce((s, p) => s + p.risk_eal, 0))))))),
    h("p", { class: "small mutedt" }, T(`Έλεγχος: το σύνολο που επιμερίζεται στις ιδιοκτησίες (${eur(f.reconciliation.allocated_total)}) ισούται με το κόστος λειτουργίας του 5D στα ${f.horizon} έτη (${eur(f.reconciliation.building_running_total)}). Η ετήσια αναμενόμενη ζημιά από σεισμό, φωτιά και πλημμύρα (καρτέλα «7D Κίνδυνοι & ανθεκτικότητα») μοιράζεται με τα χιλιοστά οικοπέδου και δεν προστίθεται στο σύνολο. Το ${fmt(f.common_energy_pct)}% της ενέργειας θεωρείται κοινόχρηστο (φωτισμός, ανελκυστήρας).`,
      `Check: the total allocated to the properties (${eur(f.reconciliation.allocated_total)}) equals the 5D running cost over ${f.horizon} years (${eur(f.reconciliation.building_running_total)}). The expected annual loss from earthquake, fire and flood ("7D Risk & resilience") is split by plot shares and is not added to the total. ${fmt(f.common_energy_pct)}% of the energy is taken as common (lighting, lift).`)),
    canvasBox("chFm")));

  // ---- who pays what: average year by key of the table
  const bt = Object.entries(f.by_target_avg).sort((a, b) => b[1] - a[1]);
  parts.push(h("div", { class: "grid g2" },
    h("div", { class: "card" }, h("h2", {}, T("Κοινόχρηστα και ιδιωτικά: μέσο έτος ανά κλειδί επιμερισμού", "Common and private: average year by allocation key")),
      h("table", { class: "small" }, h("tbody", {}, bt.map(([k, v]) => h("tr", {}, h("td", {}, KL(k)), h("td", { class: "n" }, eur(v))))))),
    h("div", { class: "card" }, h("h2", {}, T("Κόστος ανά m² και έτος", "Cost per m² and year")), canvasBox("chFm2", "short"))));

  // ---- asset register
  parts.push(h("div", { class: "card" }, h("h2", {}, T("Μητρώο εγκαταστάσεων και περιοδικές εργασίες", "Asset register and periodic tasks")),
    h("div", { class: "scroll" }, h("table", { class: "small" },
      h("thead", {}, h("tr", {}, h("th", {}, T("Εγκατάσταση", "Asset")), h("th", {}, T("Θέση", "Location")), h("th", {}, T("Περιοδικές εργασίες", "Periodic tasks")), h("th", { class: "n" }, T("Αξία", "Value")), h("th", { class: "n" }, T("Συντήρηση €/έτος", "Upkeep €/y")), h("th", { class: "n" }, T("Αντικατάσταση (έτη)", "Replace (years)")), h("th", {}, T("Ποιος πληρώνει", "Who pays")))),
      h("tbody", {}, f.assets.map((a) => h("tr", {}, h("td", {}, S.lang === "el" ? a.el : a.en), h("td", {}, (a.where === "common" ? T("Κοινόχρηστο", "Common") : T("Ιδιοκτησίες", "Properties")) + (a.storey ? " · " + (L2(STOREY[a.storey]) || a.storey) : "")),
        h("td", {}, (a.tasks || []).map((t) => h("div", {}, `${S.lang === "el" ? t.el : t.en} – ${t.every_months >= 12 ? T(`κάθε ${fmt(t.every_months / 12, t.every_months % 12 ? 1 : 0)} έτη`, `every ${fmt(t.every_months / 12, t.every_months % 12 ? 1 : 0)} y`) : T(`κάθε ${t.every_months} μήνες`, `every ${t.every_months} months`)}`, t.basis ? h("span", { class: "mutedt" }, ` (${t.basis})`) : null))),
        h("td", { class: "n" }, eur(a.initial_cost)), h("td", { class: "n" }, fmt(a.annual_maintenance)), h("td", { class: "n" }, a.replace_every ?? "–"),
        h("td", {}, Object.entries(a.allocation || {}).map(([k, v]) => `${KL(k)} ${fmt(v * 100)}%`).join(" · "))))))),
    h("p", { class: "small mutedt" }, T("Οι συχνότητες είναι ενδεικτικές· οι νομοθετικές αναφορές δίνονται για έλεγχο από τον διαχειριστή του κτιρίου. Η αξία και η συντήρηση προέρχονται από το 5D.", "Frequencies are indicative; the legal references are given for the building manager to check. Value and upkeep come from 5D."))));

  // ---- maintenance calendar
  const H = f.horizon, cal = f.calendar;
  const yrs = Array.from({ length: H }, (_, i) => i + 1);
  const shown = cal.filter((e) => e.year <= 30);
  parts.push(h("div", { class: "card" }, h("h2", {}, T("Ημερολόγιο επεμβάσεων: αντικαταστάσεις και επιθεωρήσεις", "Works calendar: replacements and inspections")), canvasBox("chCal", "short"),
    h("div", { class: "scroll", style: { maxHeight: "360px" } }, h("table", { class: "small" },
      h("thead", {}, h("tr", {}, h("th", { class: "n" }, T("Έτος", "Year")), h("th", {}, T("Στοιχείο", "Component")), h("th", {}, T("Εργασία", "Work")), h("th", { class: "n" }, T("Κόστος", "Cost")), h("th", {}, T("Ποιος πληρώνει", "Who pays")))),
      h("tbody", {}, shown.map((e) => h("tr", {}, h("td", { class: "n" }, e.year), h("td", {}, S.lang === "el" ? e.el : e.en), h("td", {}, e.action === "replacement" ? T("Αντικατάσταση", "Replacement") : T("Επιθεώρηση", "Inspection")), h("td", { class: "n" }, eur(e.cost)),
        h("td", {}, Object.entries(e.allocation || {}).map(([k, v]) => `${KL(k)} ${fmt(v * 100)}%`).join(" · "))))))),
    h("p", { class: "small mutedt" }, T(`Εμφανίζονται τα πρώτα 30 έτη (${shown.length} από ${cal.length} επεμβάσεις στα ${H} έτη). Τα κόστη είναι σε σημερινές τιμές.`, `First 30 years shown (${shown.length} of ${cal.length} works over ${H} years). Costs at today's prices.`))));

  out.replaceChildren(...parts);
  const show = props.filter((p) => p.type === "apartment" || p.avg_annual_total > 0);
  chart("chFm", { type: "bar", data: { labels: show.map((p) => p.id), datasets: CAT.map(([k, el, en], i) => ({ label: S.lang === "el" ? el : en, data: show.map((p) => Math.round(catTot(p, k))), backgroundColor: PAL[i], borderRadius: 2 })) },
    options: { scales: { x: { stacked: true, grid: { display: false } }, y: Object.assign(ax(T("€/έτος", "€/year")), { stacked: true }) } } });
  chart("chFm2", { type: "bar", data: { labels: show.map((p) => p.id), datasets: [{ data: show.map((p) => p.eur_per_m2_year), backgroundColor: show.map((p) => (p.type === "apartment" ? PAL[0] : PAL[6])), borderRadius: 3 }] },
    options: { plugins: { legend: { display: false } }, scales: { x: { grid: { display: false } }, y: ax("€/m²·" + T("έτος", "y")) } } });
  const perYear = (act) => yrs.map((y) => Math.round(cal.filter((e) => e.year === y && e.action === act).reduce((s, e) => s + e.cost, 0) / 1000));
  chart("chCal", { type: "bar", data: { labels: yrs, datasets: [{ label: T("Αντικαταστάσεις", "Replacements"), data: perYear("replacement"), backgroundColor: PAL[3] }, { label: T("Επιθεωρήσεις", "Inspections"), data: perYear("inspection"), backgroundColor: PAL[2] }] },
    options: { scales: { x: Object.assign({ grid: { display: false } }, { stacked: true, title: { display: true, text: T("έτος λειτουργίας", "year in use") } }), y: Object.assign(ax("k€"), { stacked: true }) } } });
}
