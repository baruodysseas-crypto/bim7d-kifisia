# Μοντέλο 7D-BIM και ανάλυση κύκλου ζωής κτιρίου

**Διπλωματική εργασία:** «Ανάπτυξη μοντέλου 7D-BIM και ανάλυση κύκλου ζωής κτιριακού έργου»
**Συντάκτης:** Οδυσσέας Μπαρούτης
**Έργο εφαρμογής:** πολυκατοικία κατοικιών, Ποταμού 4, Νέα Κηφισιά

> **Ζωντανή εφαρμογή:** **https://bim7d-kifisia.onrender.com**
> Η πρώτη φόρτωση μπορεί να διαρκέσει έως ένα λεπτό («ξυπνάει» ο διακομιστής).
> Η δημιουργία του PDF της μελέτης (καρτέλα «PDF») διαρκεί περίπου 40 δευτερόλεπτα· μετά το κλικ περιμένετε να κατέβει το αρχείο.

![Το ψηφιακό δίδυμο του κτιρίου](docs/img/model.png)

*English summary [below](#english-summary).*

---

## Με λίγα λόγια

Η εφαρμογή είναι ένα **ψηφιακό δίδυμο** της πολυκατοικίας: ένα τρισδιάστατο μοντέλο όπου κάθε στοιχείο
(κολόνα, δοκός, πλάκα, τοίχος, κούφωμα) «ξέρει» τι υλικό είναι, πόσο κοστίζει, πόσο ζει και πότε θέλει συντήρηση.
Πάνω σε αυτό το μοντέλο απαντά σε ερωτήματα που ενδιαφέρουν τον ιδιοκτήτη, τον διαχειριστή ή τον δημόσιο φορέα
**για όλη τη ζωή του κτιρίου**, όχι μόνο για την κατασκευή:

| Ερώτημα | Πού απαντά |
|---|---|
| Πόσο κοστίζει να χτιστεί και πόσο διαρκεί η κατασκευή; | 4D Χρόνος, 5D Κόστος κατασκευής |
| Πόσο θα κοστίσει στα επόμενα 50 χρόνια (συντήρηση, αντικαταστάσεις, ενέργεια); | 5D Κόστος στον χρόνο |
| Πόση ενέργεια καταναλώνει και ποιο είναι το περιβαλλοντικό του αποτύπωμα; | 6D Ενέργεια & βιωσιμότητα |
| Πόσα πληρώνει κάθε ιδιοκτησία για τη λειτουργία του κτιρίου; | 7D Διαχείριση εγκαταστάσεων |
| Πόσο αντέχει σε σεισμό, φωτιά, πλημμύρα και τι ζημιά να περιμένουμε; | 7D Κίνδυνοι & ανθεκτικότητα |
| Τι λένε τα πραγματικά δεδομένα της περιοχής και της αγοράς σήμερα; | Περιοχή – live δεδομένα, Τιμές |
| Πόσο συμφωνεί το μοντέλο με τις μελέτες της άδειας; | Επαλήθευση ↔ μελέτες |

Όλα τα αποτελέσματα εξάγονται σε **PDF πλήρους μελέτης**, στα Ελληνικά ή στα Αγγλικά.

## Κίνητρο

Η εφαρμογή αναπτύχθηκε ως **διπλωματική εργασία** με τίτλο «Ανάπτυξη μοντέλου 7D-BIM και ανάλυση κύκλου ζωής κτιριακού έργου».
Στόχος είναι να δείξει πώς ένα μοντέλο BIM μπορεί να συνοδεύει ένα κτίριο σε όλη του τη ζωή —από τη μελέτη και την κατασκευή
ως τη χρήση, τη συντήρηση και την αντιμετώπιση κινδύνων— και να δίνει στον ιδιοκτήτη, στον διαχειριστή ή στον δημόσιο φορέα
τεκμηριωμένες απαντήσεις για κόστος, ενέργεια και ασφάλεια. Ως έργο εφαρμογής χρησιμοποιήθηκε πραγματική πολυκατοικία κατοικιών στη Νέα Κηφισιά,
με τα σχέδια της οικοδομικής άδειας, τη στατική μελέτη και το τρισδιάστατο μοντέλο της.

## Οι «διαστάσεις» του BIM

| Διάσταση | Τι σημαίνει | Τι κάνει η εφαρμογή |
|---|---|---|
| **3D** | Γεωμετρία | Μοντέλο από τα σχέδια της άδειας, το καθαρό σχέδιο τοιχοποιίας (DXF), το Rhino και τους ξυλοτύπους της στατικής μελέτης· **εξαγωγή σε IFC4** με τα δεδομένα 4D–7D κάθε στοιχείου |
| **4D** | Χρόνος | Χρονοπρόγραμμα κατασκευής (Gantt, κρίσιμη διαδρομή) και διάρκεια ζωής κάθε στοιχείου |
| **5D** | Κόστος | Προϋπολογισμός με τρέχουσες τιμές αγοράς και κόστος κύκλου ζωής (EN 15459) |
| **6D** | Βιωσιμότητα | Ενεργειακή κλάση (ΚΕΝΑΚ), μέτρα αναβάθμισης, ανθρακικό αποτύπωμα (EN 15978) |
| **7D** | Διαχείριση εγκαταστάσεων & περιουσιακών στοιχείων | Ιδιοκτησίες και επιμερισμός δαπανών, μητρώο εγκαταστάσεων, συντήρηση· διαχείριση κινδύνων (σεισμός, φωτιά, πλημμύρα, αναμενόμενη ετήσια ζημιά, ανθεκτικότητα) |

Μετά την τρίτη διάσταση δεν υπάρχει ενιαίος ορισμός. Η εφαρμογή ακολουθεί την πλειονότητα των επαγγελματιών στην έρευνα των
Charef κ.ά. (2018): 6D = βιωσιμότητα, 7D = διαχείριση εγκαταστάσεων. Οι κίνδυνοι κατά τη λειτουργία ανήκουν στο 7D ως διαχείριση
κινδύνων των περιουσιακών στοιχείων (ISO 55000, ISO 31000). Πλήρεις παραπομπές: [Βιβλιογραφία](#βιβλιογραφία-και-πρότυπα--references).

## Βασικά αποτελέσματα για το κτίριο της Κηφισιάς

| | |
|---|---|
| Κόστος κατασκευής (χωρίς ΦΠΑ) | **≈ 1,62 εκ. €** (≈ 2,0 εκ. € με ΦΠΑ) |
| Διάρκεια κατασκευής | **47 εβδομάδες** |
| Κόστος κύκλου ζωής 50 ετών (παρούσα αξία) | **≈ 2,54 εκ. €**, δηλαδή ≈ 99.000 € τον χρόνο |
| Ενεργειακή κλάση | **Α+** (26 kWh/m² πρωτογενής ενέργεια, έναντι 92 του κτιρίου αναφοράς) |
| Σεισμική αντοχή (από τον πραγματικό οπλισμό) | πρώτη διαρροή στα **0,17 g**, εξάντληση στα **0,33 g**, δηλαδή **1,4 φορές** ο σεισμός σχεδιασμού (0,24 g) |
| Σεισμική επικινδυνότητα της θέσης από 933 ιστορικούς σεισμούς (1900–σήμερα) | σεισμός 475 ετών **0,22 g**, σε συμφωνία με τον αντισεισμικό κανονισμό (0,24 g) |
| Κλίμα της θέσης 1996–2025 | αύξηση θερμοκρασίας **≈ 0,3 °C ανά δεκαετία** |

*Οι τιμές αλλάζουν όταν ανανεώνονται τα live δεδομένα ή οι παραδοχές μέσα στην εφαρμογή.*

## Επαλήθευση: μοντέλο ↔ μελέτες της άδειας

Για να είναι αξιόπιστο ένα εργαλείο, τα αποτελέσματά του πρέπει να συγκρίνονται με τα πραγματικά στοιχεία του έργου.
Η καρτέλα **«Επαλήθευση ↔ μελέτες»** (και το αντίστοιχο κεφάλαιο του PDF) βάζει δίπλα δίπλα το μοντέλο και τις μελέτες της
οικοδομικής άδειας 833237, με την απόκλιση %. Όπου το μοντέλο παίρνει την τιμή από την ίδια τη μελέτη, σημειώνεται
**«ίδια πηγή»**: η ταύτιση είναι εξ ορισμού και δεν μετρά ως επαλήθευση.

<!-- validation:start -->
| | Μέγεθος | Μοντέλο | Μελέτη (πηγή) | Απόκλιση | |
|---|---|---:|---|---:|---|
| 5D | Κόστος κατασκευής (καθαρό, χωρίς ΦΠΑ) | 1 616 116 € | – (Προϋπολογισμός οικοδομικής άδειας 833237) | – | … εκκρεμεί |
| 5D | Ελάχιστο νόμιμο κόστος κατασκευής (ΠΟΛ.1277/1994) | 1 616 116 € | 343 518–496 257 € (ΠΟΛ.1277/1994 όπως τροπ. με ΠΟΛ.1067/2008: ΚΚΟ = ΚΕ × ΜΟ × ΣΜ × ΣΟΨ × ΣΠ) | +225,7% | ✓ πάνω από το ελάχιστο |
| 5D | Κόστος ανά m² έναντι αγοράς (πολυκατοικία, καλή ποιότητα) | 1 584 €/m² | 1 500–2 300 €/m² (AIG Ελλάς: Κατασκευαστικό κόστος οικοδομών σε αξία καινούργιου 2025) | 0,0% | ✓ εντός εύρους |
| 4D | Συνολική διάρκεια κατασκευής | 47 εβδ. | 47 εβδ. (Χρονοδιάγραμμα εργασιών της άδειας (Μάρτιος 2023)) | 0,0% | = ίδια πηγή |
| 4D | Αριθμός εργασιών | 26  | 26 (Χρονοδιάγραμμα εργασιών της άδειας) | 0,0% | = ίδια πηγή |
| 4D | Φέρων οργανισμός (εβδομάδες) | 6 εβδ. | 6 εβδ. (Χρονοδιάγραμμα της άδειας, εργασία 3) | 0,0% | = ίδια πηγή |
| 6D | Ενεργειακή κατηγορία | A+  | A+ (Μελέτη ΚΕΝΑΚ της άδειας (τεύχος)) | – | = ίδια πηγή |
| 6D | Πρωτογενής ενέργεια | 26,2 kWh/m²·έτος | 26,2 kWh/m²·έτος (Μελέτη ΚΕΝΑΚ της άδειας (τεύχος)) | 0,0% | = ίδια πηγή |
| 6D | Ανάγκη θέρμανσης (μοντέλο ISO 13790 χωρίς βαθμονόμηση) | 19,8 kWh/m²·έτος | 8,8 kWh/m²·έτος (Μελέτη ΚΕΝΑΚ της άδειας (τεύχος), πίνακας 7.1 (απαιτούμενα φορτία)) | +125,0% | ! απόκλιση > 10% |
| 6D | Ανάγκη ψύξης (μοντέλο ISO 13790 χωρίς βαθμονόμηση) | 63,3 kWh/m²·έτος | 50,8 kWh/m²·έτος (Μελέτη ΚΕΝΑΚ της άδειας (τεύχος), πίνακας 7.1 (απαιτούμενα φορτία)) | +24,6% | ! απόκλιση > 10% |
| 6D | Μέσος συντελεστής Um του κελύφους | 0,538 W/m²K | 0,540 W/m²K (Μελέτη ΚΕΝΑΚ της άδειας (τεύχος)) | -0,4% | ✓ εντός ±10% |
| 6D | Εμβαδόν κουφωμάτων (από το 3D) | 202,9 m² | 189,0 m² (Μελέτη ΚΕΝΑΚ της άδειας (τεύχος)) | +7,4% | ✓ εντός ±10% |
<!-- validation:end -->

**Γιατί αποκλίνουν:**
- **Κόστος:** ο πραγματικός προϋπολογισμός ή κοστολόγιο του έργου δεν είναι διαθέσιμος, γι' αυτό το κόστος του μοντέλου ελέγχεται με δύο ανεξάρτητα μέτρα:
  (α) το **ελάχιστο νόμιμο κόστος κατασκευής** της ΠΟΛ.1277/1994 (ΠΟΛ.1067/2008), υπολογισμένο από τα εμβαδά της άδειας, που είναι το κατώτατο
  όριο (τιμές 2008, χωρίς αναπροσαρμογή) — το μοντέλο είναι πάνω από αυτό, όπως πρέπει· (β) το **κόστος κατασκευής ανά m² της αγοράς** για
  πολυκατοικίες καλής ποιότητας (AIG Ελλάς, 2025: 1.500–2.300 €/m²) — το μοντέλο (≈1.584 €/m² χωρίς ΦΠΑ, ≈1.964 €/m² με ΦΠΑ) είναι μέσα στο εύρος.
  Όταν βρεθεί ο προϋπολογισμός της άδειας ή η τιμή ζώνης του οικοπέδου, συμπληρώνονται στην καρτέλα και η σύγκριση γίνεται ακριβής.
- **Ανάγκες θέρμανσης και ψύξης:** το ανεξάρτητο μηνιαίο μοντέλο (ISO 13790) θεωρεί συνεχή λειτουργία στους 20 °C / 26 °C σε όλο τον
  θερμαινόμενο χώρο. Ο ΚΕΝΑΚ (ΤΟΤΕΕ 20701-1) χρησιμοποιεί τυποποιημένο ωράριο και πληρότητα, γι' αυτό δίνει μικρότερες ανάγκες.
  Η διαφορά είναι ο συντελεστής βαθμονόμησης που εφαρμόζεται στα αποτελέσματα του 6D, ώστε η κλάση να ταυτίζεται με το πιστοποιητικό.
- **Κουφώματα:** το 3D μετρά όλα τα ανοίγματα των κατόψεων (και του κλιμακοστασίου και του υπογείου), η μελέτη ΚΕΝΑΚ μόνο όσα
  ανήκουν στο κέλυφος των θερμαινόμενων χώρων.

## Το τρισδιάστατο μοντέλο

Το μοντέλο φτιάχνεται από τα σχέδια του έργου και ελέγχεται σαν πραγματική μελέτη:

- **Τοιχοποιία και φέρων οργανισμός από το σχέδιο τοιχοποιίας (DXF):** τοίχοι 25 cm από το layer της τοιχοποιίας,
  κολώνες και τοιχεία από το layer του σκυροδέματος (και η διαγράμμιση των περιμετρικών τοιχείων του υπογείου),
  θερμοπρόσοψη 10 cm έξω από την τοιχοποιία. Κάνναβος 5 cm από τη γωνία του φρεατίου του ανελκυστήρα.
- **Αυτόματοι έλεγχοι:** τοίχοι που μπαίνουν μέσα σε κολώνες, κενά ανάμεσα σε τοίχους και σε τοίχους–σκελετό,
  τοίχοι που δεν φτάνουν στην πλάκα, στοιχεία που «κρέμονται», σκαλοπάτια του περιβάλλοντα χώρου
  (`tools/check_walls.py`, `tools/check_gaps.py`, `tools/check_ground.py`).
- **Λειτουργίες προβολής:** Υλικά, Σκελετός (μόνο τα φέροντα: θεμελίωση, κολώνες, δοκοί, τοιχεία, πλάκες, κλίμακες· με
  ή χωρίς πλάκες), Τύπος, Όροφος, 4D, Ζημιές· απομόνωση ορόφου και τομή σε ύψος.
- **Ρεαλιστική εικόνα:** πραγματικός ουρανός και ήλιος της Κηφισιάς ανά μήνα και ώρα, με τον πραγματικό Βορρά του οικοπέδου
  από το Κτηματολόγιο και το τοπογραφικό (η πρόσοψη βλέπει ΝΝΔ, 210°) (σκιές, φως, αντανακλάσεις),
  ανάγλυφα υλικά (σοβάς, σκυρόδεμα, πλακίδια, ξύλο), νυχτερινή άποψη με τον φωτισμό των όψεων,
  ποιότητα Υψηλή / Χαμηλή, και **φωτορεαλιστική λήψη** της τρέχουσας άποψης (path tracing) σε PNG.
- **Επίπλωση:** τα δωμάτια και οι θέσεις των επίπλων από τις κατόψεις (σαλόνι, τραπεζαρία, κουζίνα, υπνοδωμάτια, μπάνια)
  και εξοπλισμός στα μπαλκόνια και τις ταράτσες (σαλονάκι, τραπέζι, barbecue). Τα έπιπλα είναι μόνο για την εικόνα.

| | |
|---|---|
| **Εσωτερικό με έπιπλα (Β΄ όροφος)** ![](docs/img/model_interior.png) | **Ταράτσα Β΄ ορόφου** ![](docs/img/model_terrace.png) |
| **Σκελετός (φέρων οργανισμός)** ![](docs/img/model_skeleton.png) | **Νυχτερινή άποψη** ![](docs/img/model_night.png) |

## Επίπεδο λεπτομέρειας (LOD) και ταξινόμηση στοιχείων

**Τι LOD είναι το μοντέλο;** Το μοντέλο είναι LOD 300 (BIMForum) για τον φέροντα οργανισμό, την τοιχοποιία, τα κουφώματα, τις κλίμακες και το δώμα, δηλαδή στο επίπεδο της μελέτης για οικοδομική άδεια· LOD 200 για τον περιβάλλοντα χώρο, τα κιγκλιδώματα και τα ξύλινα στοιχεία· LOD 100 για τα έπιπλα (μόνο οπτικά) και τις Η/Μ εγκαταστάσεις (μόνο δεδομένα). Δεν είναι LOD 350/400: δεν έχει οπλισμό, κόμβους ή κατασκευαστικές λεπτομέρειες. Το επίπεδο πληροφορίας (LOI) είναι υψηλό: κάθε στοιχείο έχει υλικό, ποσότητες, κόστος, χρόνο 4D, διάρκεια ζωής, άνθρακα και ιδιοκτησία.

Κάθε στοιχείο έχει **κωδικό** `KIF-<στάθμη>-<ομάδα>-<αριθμός>` (π.χ. `KIF-S02-WIN-0090`: έργο KIF, στάθμη S02 = Α΄ όροφος, κούφωμα, στοιχείο E00090)
και **ταξινόμηση κατά Uniclass 2015** (πίνακες EF στοιχεία/λειτουργίες και Ss συστήματα, NBS) **και OmniClass Πίνακα 21** (στοιχεία).
Οι χώροι ταξινομούνται κατά Uniclass SL και το κτίριο κατά Uniclass En (`En_45_10_47 Long-term residential buildings`).
Οι κωδικοί εμφανίζονται με κλικ σε κάθε στοιχείο του 3D, γράφονται στην εξαγωγή IFC4 (`IfcClassificationReference`, ιδιότητες `LOD`, `ElementCode`)
και στο COBie (Type.Category, Space.Category, Component.TagNumber).

| Κατηγορία | Στοιχεία | LOD | Τι περιέχει | Uniclass 2015 (Ss) | OmniClass 21 |
|---|---:|---|---|---|---|
| Θεμελίωση | 38 | **LOD 300** | Πέδιλα και συνδετήριες δοκοί με πραγματικές διαστάσεις, θέση και στάθμη από τους ξυλοτύπους της στατικής μελέτης. | Ss_20_05_15_70 | 21-01 10 10 30 |
| Φέρων οργανισμός | 238 | **LOD 300** | Υποστυλώματα, τοιχεία, δοκοί και πλάκες με πραγματικές διατομές και θέσεις· χωρίς οπλισμό και λεπτομέρειες κόμβων (LOD 350/400). | Ss_20_20_75_70, Ss_20_30_75_70, Ss_20_60_35_70, Ss_30_12_85_70 | 21-01 20 10 10, 21-02 10 10 10, 21-02 10 10 20, 21-02 10 10 30 |
| Τοιχοποιία & θερμοπρόσοψη | 157 | **LOD 300** | Τοιχοποιία με πραγματικό πάχος και θέση, θερμοπρόσοψη ως ξεχωριστή στρώση, ανοίγματα με ανώφλια. | Ss_20_20_75_70, Ss_25_13_50 | 21-02 20 10 20, 21-03 10 10 10 |
| Κουφώματα & πόρτες | 100 | **LOD 300** | Κουφώματα με πραγματικό άνοιγμα, ποδιά, ύψος και συντελεστή U από τον πίνακα κουφωμάτων· γενικό προφίλ πλαισίου. | Ss_25_30_20_37, Ss_25_30_20_39, Ss_25_30_20_74, Ss_25_30_95_95 | 21-02 20 20 10, 21-02 20 50 10, 21-02 20 50 30, 21-03 10 30 10, 21-03 10 30 20 |
| Κλίμακες & ράμπα | 13 | **LOD 300** | Κλίμακες με πραγματικά σκαλοπάτια, πλατύσκαλα και στάθμες. | Ss_35_10_85_15 | 21-02 10 80 10 |
| Δώμα / στέγες | 5 | **LOD 300** | Πλάκα δώματος/στέγης με πάχος και στάθμες· στεγάνωση και μόνωση ως ιδιότητες, όχι ως στρώσεις. | Ss_30_10_30_70 | 21-02 10 20 20 |
| Κιγκλιδώματα | 6 | **LOD 200** | Κιγκλιδώματα ως γενικά πάνελ σωστού ύψους και μήκους· χωρίς στηρίξεις. | Ss_25_60_05_05 | 21-02 20 80 50 |
| Πέργκολες, επενδύσεις, ζαρντινιέρες | 16 | **LOD 200** | Πέργκολες, ξύλινες επενδύσεις, ζαρντινιέρες σε προσεγγιστική μορφή και θέση. | Ss_25_20_08, Ss_25_50_45, Ss_25_50_45_10, Ss_45_40_28_25 | 21-02 10 20 30, 21-02 20 10 10, 21-02 20 80 10, 21-07 20 60 25 |
| Περιβάλλων χώρος | 59 | **LOD 200** | Έδαφος, πλακοστρώσεις, περίφραξη, ράμπα σε προσεγγιστική γεωμετρία· αποκλειστικές χρήσεις από το διάγραμμα. | Ss_15_10, Ss_20_60_35_50, Ss_25_14, Ss_30_14_90, Ss_40_20_30_28, Ss_45_35_45_90 | 21-07 20 30 10, 21-07 20 60, 21-07 20 60 20, 21-07 20 60 25, 21-07 20 60 60, 21-07 20 80 20 |
| Φύτευση | 79 | **LOD 200** | Δέντρα και φυτεύσεις ως ενδεικτικά αντικείμενα (θέση, μέγεθος). | Ss_45_35_30_62 | 21-07 20 80 30 |
| Έπιπλα | 746 | **LOD 100** | Έπιπλα μόνο για οπτική απόδοση· δεν μετέχουν σε ποσότητες, κόστος ή ελέγχους. | Ss_40_15_35_31, Ss_40_45_70_24 | 21-05 20 10, 21-05 20 50 |
| Η/Μ & ανελκυστήρας | — | **LOD 100** | Η/Μ εγκαταστάσεις και ανελκυστήρας χωρίς γεωμετρία: μόνο ως δεδομένα (κόστος, διάρκεια ζωής, συντήρηση, COBie). | Ss_55_70, Ss_60_40, Ss_70_80, Ss_75_50, Ss_80_50_60_26 | 21-04 |

LOD κατά BIMForum (100 εννοιολογικό, 200 προσεγγιστική γεωμετρία, 300 ακριβής γεωμετρία, 350 με διεπαφές, 400 κατασκευαστικό)·
επίπεδο απαιτούμενης πληροφορίας κατά EN 17412-1 (γεωμετρία, αλφαριθμητική πληροφορία, τεκμηρίωση).

## Εξαγωγή σε ανοιχτό πρότυπο (IFC4)

Το μοντέλο εξάγεται σε **IFC4** (ISO 16739-1), ώστε να ανοίγει σε Revit, ArchiCAD, BIMvision, BlenderBIM, Solibri κ.ά.
(καρτέλα «3D Σχέδια & μοντέλο» → «Εξαγωγή IFC4», ή `GET /api/projects/demo-kifisia/model.ifc?lang=el|en`). Περιέχει:

- τη χωρική δομή Έργο → Οικόπεδο (γεωγραφικό πλάτος/μήκος, αληθής βορράς) → Κτίριο → 5 στάθμες·
- κάθε στοιχείο στην κλάση του (IfcWall, IfcColumn, IfcBeam, IfcSlab, IfcWindow, IfcDoor, IfcStair, IfcRailing …) με γεωμετρία,
  υλικό (IfcMaterial) και ποσότητες (BaseQuantities)·
- σε κάθε στοιχείο το σύνολο ιδιοτήτων **`BIM7D_Lifecycle`**: κόστος κατασκευής του στοιχείου (καθαρό, με γενικά έξοδα και όφελος),
  εργασίες τιμολογίου, διάρκεια ζωής και κύκλοι αντικατάστασης/συντήρησης, εργασία και εβδομάδες του 4D, ενσωματωμένος άνθρακας,
  **ιδιοκτησία** (κοινόχρηστο, διαμέρισμα Δ1–Δ5, αποκλειστική χρήση ΑΧ), και `Pset_ServiceLife`·
- κάθε ιδιοκτησία ως ζώνη (**IfcZone**), για φιλτράρισμα ανά ιδιοκτήτη·
- στο κτίριο τα στοιχεία της άδειας και τα κόστη που δεν ανήκουν σε ένα στοιχείο (εκσκαφές, Η/Μ, ανελκυστήρας, κουζίνες …).
  Άθροισμα στοιχείων + κόστη κτιρίου = καθαρό κόστος κατασκευής.

**Έλεγχος σε ανεξάρτητο πρόγραμμα:** το αρχείο ανοίχτηκε με το **web-ifc** (That Open Company), μια διαφορετική μηχανή ανάγνωσης IFC
από αυτή που το έγραψε (ifcopenshell), και διαβάστηκαν σωστά η γεωμετρία, οι 5 στάθμες, τα στοιχεία (92 τοίχοι, 101 υποστυλώματα,
196 δοκοί, 11 πλάκες, 58 κουφώματα, 42 πόρτες), οι 14 ζώνες ιδιοκτησίας και οι ταξινομήσεις. Ο έλεγχος σχήματος IFC4
(ifcopenshell.validate) δεν βγάζει κανένα σφάλμα.

| Κούφωμα W14 (Δ2) | Υποστύλωμα K21 (κοινόχρηστο) |
|---|---|
| ![IFC4 σε web-ifc: κούφωμα με τις ιδιότητες BIM7D_Lifecycle](docs/img/ifc_window.jpg) | ![IFC4 σε web-ifc: υποστύλωμα με ταξινόμηση Uniclass/OmniClass](docs/img/ifc_column.jpg) |

Ο κανόνας ιδιοκτησίας ακολουθεί τη διηρημένη ιδιοκτησία: φέρων οργανισμός, όψεις, δώμα, κλιμακοστάσιο, υπόγειο και ακάλυπτος
είναι κοινόχρηστα· κουφώματα, εσωτερικοί τοίχοι, κάγκελα εξωστών, ζαρντινιέρες και έπιπλα ανήκουν στο διαμέρισμα όπου βρίσκονται.

## Παράδοση δεδομένων διαχείρισης (COBie)

Το 7D δεν μένει μέσα στην εφαρμογή: παραδίδεται ως Excel κατά το διεθνές πρότυπο **COBie 2.4** (BS 1192-4:2014), που φορτώνεται σε
σύστημα διαχείρισης εγκαταστάσεων (CAFM) ή το χρησιμοποιεί απευθείας ο διαχειριστής της πολυκατοικίας
(καρτέλα «7D Διαχείριση εγκαταστάσεων» → «COBie», ή `GET /api/projects/demo-kifisia/cobie.xlsx?lang=el|en`).

| Φύλλο | Περιεχόμενο |
|---|---|
| Floor, Space | 5 στάθμες, δώμα, περιβάλλων χώρος· χώροι = οι ιδιοκτησίες του πίνακα ποσοστών (Δ1–Δ5, αποθήκες, θέσεις στάθμευσης), τα κοινόχρηστα κάθε ορόφου και οι αποκλειστικές χρήσεις ΑΧ1–ΑΧ6 |
| Zone | ζώνες χρήσης και ζώνες ιδιοκτησίας (διαμέρισμα + οι αποκλειστικές του χρήσεις) |
| Type, Component | κουφώματα (τύποι W του πίνακα κουφωμάτων, με U), πόρτες, κιγκλιδώματα, επενδύσεις, ζαρντινιέρες και τα συστήματα του κτιρίου (ανελκυστήρας, πυροπροστασία, θέρμανση-ψύξη, ύδρευση-αποχέτευση, ηλεκτρολογικά, δώμα, όψεις, φέρων οργανισμός)· κόστος αντικατάστασης, διάρκεια ζωής, ημερομηνία εγκατάστασης από το 4D, χώρος/ιδιοκτησία |
| System | ομάδες εξοπλισμού ανά σύστημα |
| Job, Resource | εργασίες συντήρησης με συχνότητα (νόμιμοι έλεγχοι ανελκυστήρα και πυροπροστασίας, ετήσιες επιθεωρήσεις, κύκλοι αντικατάστασης EN 15459 / ISO 15686) και το συνεργείο που τις κάνει |
| Impact, Issue | κόστος κατασκευής και κύκλου ζωής, άνθρακας ανά στάδιο EN 15978, πρωτογενής ενέργεια, αναμενόμενη ετήσια ζημιά ανά κίνδυνο με τα μέτρα μείωσης |
| Document, Attribute, Coordinate | άδεια, σχέδια, μελέτες, IFC, PDF· χιλιοστά κάθε ιδιοκτησίας, ιδιοκτησία και κόστος κάθε στοιχείου· θέση κάθε στοιχείου |

Κάθε εξοπλισμός του Component έχει ως `ExtIdentifier` το **IfcGlobalId** του ίδιου στοιχείου στην εξαγωγή IFC4, άρα τα δύο αρχεία συνδέονται.

## Live δεδομένα

Η εφαρμογή δεν βασίζεται μόνο σε σταθερές παραδοχές. Όταν ανοίγει, φέρνει αυτόματα δεδομένα από δημόσιες υπηρεσίες:

- **Κτηματολόγιο:** το γεωτεμάχιο του έργου (ΚΑΕΚ, εμβαδόν, όρια, δήμος).
- **Σεισμοί:** όλοι οι σεισμοί άνω των 4 Ρίχτερ σε ακτίνα 150 km από το 1900 (USGS). Από αυτούς υπολογίζεται
  πόσο συχνά αναμένεται κάθε ένταση σεισμού στη θέση του κτιρίου.
- **Κλίμα:** ο καιρός των τελευταίων 30 ετών (Open-Meteo / ERA5): βαθμοημέρες θέρμανσης και ψύξης, καύσωνες, τάσεις.
- **Τιμές υλικών:** χάλυβας, αλουμίνιο, χαλκός, πετρέλαιο (χρηματιστηριακές τιμές) και δείκτης κόστους κατασκευής της Eurostat.
  Από το ιστορικό 10 ετών εκτιμάται πώς θα κινηθούν οι τιμές στο μέλλον.

![Ιστορικό σεισμών και σεισμική επικινδυνότητα της θέσης](docs/img/site_seismic.png)

## Σεισμική αντοχή από τον πραγματικό οπλισμό

Ο φέρων οργανισμός (υποστυλώματα, δοκοί, τοιχώματα) διαβάστηκε από τους **ξυλοτύπους της στατικής μελέτης**
(Σ.01–Σ.06) με τις πραγματικές διατομές και τον οπλισμό τους. Η αντοχή στον σεισμό υπολογίζεται από τα σίδερα κάθε στοιχείου:
καμπτική και διατμητική αντοχή, έλεγχος κόμβων (ισχυρά υποστυλώματα – ασθενείς δοκοί) και μηχανισμός ορόφου.
Τα αποτελέσματα τροφοδοτούν τα σενάρια ζημιάς και την αναμενόμενη ετήσια ζημιά του 7D.

**Σύγκριση με ελληνικές καμπύλες τρωτότητας.** Οι ίδιοι σεισμοί υπολογίζονται και με τις καμπύλες της υβριδικής μεθόδου του ΑΠΘ
(Kappos et al., 2006), που προέρχονται από δεδομένα βλαβών ελληνικών κτιρίων, για τον τύπο **RC4.2MH** (διπλό σύστημα πλαισίων–τοιχωμάτων
με κανονικές τοιχοπληρώσεις, μέσου ύψους, υψηλός κανονισμός· παράμετροι από το SYNER-G, Kaynia 2013). Μπορούν να επιλεγούν και ως κύριο μοντέλο
(«Κατηγορία αντισεισμικού κανονισμού»).

| Σενάριο | Μέσος βαθμός βλάβης: κτίριο / ελληνικές | P(βλάβη ≥ 3) | P(κατάρρευση) | Ζημιά |
|---|---|---|---|---|
| Μικρός (Ms 5,0 @15 km) | 0,20 / 0,59 | 2,5% / 0,3% | 0,4% / 0,0% | 24.867 € / 17.587 € |
| Μέτριος (Ms 6,0 @10 km) | 1,68 / 1,52 | 31,2% / 8,3% | 12,0% / 0,0% | 289.259 € / 75.810 € |
| Μεγάλος (Ms 6,8 @5 km) | 4,14 / 2,64 | 85,2% / 51,9% | 64,2% / 2,3% | 974.463 € / 275.983 € |

Ο μέσος βαθμός βλάβης των δύο μοντέλων είναι κοντά για μικρό και μέτριο σεισμό (1,68 έναντι 1,52), όμως το μοντέλο του ίδιου του κτιρίου
δίνει πολύ μεγαλύτερη πιθανότητα βαριάς βλάβης και κατάρρευσης, άρα και ζημιά 3–4 φορές μεγαλύτερη. Ο λόγος είναι ότι το κτίριο έχει
σχεδιαστεί οριακά (χρησιμοποίηση ≈ 1,0), ενώ οι ελληνικές καμπύλες δίνουν τον μέσο όρο του τύπου, με την υπεραντοχή των συνήθων κτιρίων.
Η διαφορά είναι η αβεβαιότητα του μοντέλου τρωτότητας· οι ζημιές του 7D δίνονται με το δυσμενέστερο (του κτιρίου) και οι ελληνικές καμπύλες
ως κάτω όριο.

![Σενάρια κινδύνων](docs/img/hazards.png)

## Εικόνες από την εφαρμογή

| | |
|---|---|
| **Κόστος κύκλου ζωής (5D)** ![](docs/img/lifecycle.png) | **Ενέργεια & βιωσιμότητα (6D)** ![](docs/img/energy.png) |
| **Διαχείριση εγκαταστάσεων (7D)** ![](docs/img/fm.png) | **Κόστος κατασκευής (5D)** ![](docs/img/cost.png) |
| **Χρονοπρόγραμμα (4D)** ![](docs/img/schedule.png) | **Κλίμα της θέσης** ![](docs/img/site_climate.png) |
| **Τιμές υλικών** ![](docs/img/prices.png) | **Προμέτρηση** ![](docs/img/quantities.png) |

## Περιορισμοί

- Οι εκτιμήσεις κινδύνων είναι **επιπέδου προμελέτης** (screening): δίνουν τάξη μεγέθους και σύγκριση μέτρων.
  Δεν αντικαθιστούν στατικό έλεγχο (ΚΑΝ.ΕΠΕ.), μελέτη πυροπροστασίας ή υδραυλική μελέτη.
- Η σεισμική ζημιά εξαρτάται έντονα από το μοντέλο τρωτότητας: με τις ελληνικές καμπύλες (Kappos et al., 2006) η ζημιά του μεγάλου σεισμού
  είναι περίπου το 1/3 από αυτή του μοντέλου του κτιρίου (βλ. «Σεισμική αντοχή»).
- Η κίνηση στα βίντεο ζημιών είναι σχηματική. Οι τιμές ζημιάς προκύπτουν από τα μοντέλα της καρτέλας «Κίνδυνοι».
- Τα live δεδομένα εξαρτώνται από τη διαθεσιμότητα των δημόσιων υπηρεσιών. Χωρίς σύνδεση χρησιμοποιείται η τελευταία λήψη.
- Δεν καταχωρούνται ονόματα ιδιοκτητών.

---

## Για τεχνικούς

### Εκτέλεση στον υπολογιστή

1. Εγκατάσταση Python 3.11+ από python.org (με «Add python.exe to PATH»).
2. Windows: διπλό κλικ στο **`start.bat`**. Linux/macOS: `./start.sh`.
3. Ανοίγει ο browser στο `http://127.0.0.1:8000`.

### Εκτέλεση με Docker

Με εγκατεστημένο το [Docker Desktop](https://www.docker.com/products/docker-desktop/), από τον φάκελο του repository:

```
docker compose up --build
```

και άνοιγμα του `http://localhost:8000`. Είναι η ίδια εικόνα (image) που τρέχει και η online έκδοση, οπότε τα αποτελέσματα
είναι ίδια σε κάθε υπολογιστή. Τα δεδομένα του έργου διατηρούνται στον τόμο `bim7d-projects` μεταξύ επανεκκινήσεων.

### Online εγκατάσταση (Render)

Το repository περιέχει `Dockerfile` και `render.yaml`. Στο Render: **New → Blueprint → επιλογή αυτού του repository**,
**Apply**. Προαιρετικά, με τη μεταβλητή `BIM7D_ACCESS_PASSWORD` η εφαρμογή ζητά κωδικό. Κάθε νέα αλλαγή στο GitHub ενημερώνει αυτόματα την εφαρμογή.

### Τεχνολογίες

Python (FastAPI, NumPy, SciPy, Shapely, trimesh, manifold3d, ezdxf, PyMuPDF, matplotlib, ReportLab) για τους υπολογισμούς,
three.js (με three-gpu-pathtracer για τη φωτορεαλιστική λήψη) για το 3D και Chart.js για τα διαγράμματα. Τεστ: `pip install -r requirements-dev.txt && pytest`.

### Δομή

| Φάκελος | Περιεχόμενο |
|---|---|
| `app/` | Υπολογισμοί και API (κόστος, χρόνος, ενέργεια, κίνδυνοι, live δεδομένα, PDF) |
| `app/data/` | Δεδομένα του έργου: τιμολόγιο, υλικά, σκελετός από τη στατική μελέτη και το Rhino, σχέδιο τοιχοποιίας, ιδιοκτησίες |
| `web/` | Περιβάλλον χρήστη |
| `tools/` | Σενάρια εξαγωγής δεδομένων (ξυλότυποι στατικής μελέτης, σχέδιο τοιχοποιίας DXF, 3D από Rhino) και έλεγχοι του μοντέλου |
| `tests/` | Αυτόματοι έλεγχοι με καταγεγραμμένα πραγματικά δεδομένα |
| `docs/MANUAL.md` | Αναλυτικό εγχειρίδιο και μεθοδολογία |

## English summary

**Thesis:** “Development of a 7D-BIM model and life-cycle analysis of a building project” — Odysseas Baroutis.
**Case study:** a residential building with a basement (Potamou 4, Nea Kifisia, Athens), built from the permit drawings,
the structural study and the project's 3D model. **Live application:** https://bim7d-kifisia.onrender.com
(the first load may take about a minute while the free server wakes up).

The application is a **digital twin** of the building: every element of the 3D model (column, beam, slab, wall, window)
carries its material, quantities, cost, service life and maintenance. On this model it answers, for the whole life of the
building:

| Dimension | What the application does |
|---|---|
| **3D** | **IFC4 export** (ISO 16739-1) with the 4D–7D data of every element (cost, service life, 4D task, embodied carbon, ownership), opens in Revit, ArchiCAD, BIMvision; model from the permit drawings, the corrected walls drawing (DXF: masonry, RC columns/walls, external insulation), the Rhino model and the formwork drawings; automatic checks (walls into columns, gaps, floating elements); frame view; realistic view with the sun of Kifisia (true north from the cadastre), photoreal capture (path tracing), furnished flats and terraces |
| **4D** | Construction schedule (Gantt, critical path, 47 weeks) and service life / replacement cycles of the elements |
| **5D** | Construction cost from the public works price book with live market indices (≈ €1.62 M excl. VAT) and 50-year life-cycle cost (EN 15459, ≈ €2.54 M present value) |
| **6D** | Energy class (KENAK, A+), retrofit measures, carbon footprint (EN 15978) |
| **7D** | Facility management: units and their shares (permille), split of operating costs, asset register and maintenance; risk management (earthquake from the real reinforcement, fire, wildfire, flood, expected annual loss) |

Live data: cadastre parcel, earthquake history (USGS, since 1900), 30-year climate (Open-Meteo/ERA5), material prices
(steel, aluminium, copper, oil) and the Eurostat construction cost index. All results export to a full **PDF study** in Greek
or English. The dimensions beyond 3D follow Charef et al. (2018): 6D = sustainability, 7D = facility management; operational
risks are treated as asset risk management under 7D (ISO 55000, ISO 31000).

**Validation:** the tab "Validation ↔ studies" compares the model with the real documents of the permit (budget, works
schedule, KENAK energy study) with the deviation %, and marks the values that the model takes from the study itself
("same source"). **LOD and classification:** LOD 300 (BIMForum) for structure, masonry, openings, stairs and roof, LOD 200 for site and timber elements, LOD 100 for furniture and MEP; every element has a code (KIF-<storey>-<group>-<number>) and Uniclass 2015 (EF, Ss) and OmniClass 21 classification, also written to the IFC4 and COBie exports. **COBie export:** the 7D data are handed over as a COBie 2.4 workbook (spaces, zones, types, components, systems, maintenance jobs, impacts, documents), linked to the IFC4 export through the IfcGlobalId. Full references (APA 7): [References](#βιβλιογραφία-και-πρότυπα--references).

Run locally: `start.bat` (Windows) / `./start.sh`, or `docker compose up --build`, then open `http://localhost:8000`.
Licence: GNU GPL v3.

<!-- refs:start -->
## Βιβλιογραφία και πρότυπα / References

Όλες οι πηγές που χρησιμοποιεί το εργαλείο, με τη χρήση τους στο μοντέλο (στυλ APA 7). The sources used by the tool and what each is used for (APA 7 style).

*Οι παραπομπές ελέγχθηκαν σε πηγές του διαδικτύου στις 07.12.2026 (εκδότης, τόμος, σελίδες, DOI, αριθμοί ΦΕΚ και αποφάσεων). / References checked against online sources on 2026-12-07 (publisher, volume, pages, DOI, Government Gazette and decision numbers).*

### BIM και διαστάσεις του / BIM and its dimensions

- Charef, R., Alaka, H., & Emmitt, S. (2018). Beyond the third dimension of BIM: A systematic review of literature and assessment of professional views. Journal of Building Engineering, 19, 242–257. <https://doi.org/10.1016/j.jobe.2018.04.028> — *ορισμός διαστάσεων 4D–7D / definition of the 4D–7D dimensions*
- ISO. (2018). ISO 19650-1:2018 Organization and digitization of information about buildings and civil engineering works, including building information modelling (BIM) – Information management using building information modelling – Part 1: Concepts and principles. International Organization for Standardization. — *διαχείριση πληροφορίας BIM / BIM information management*
- ISO. (2018). ISO 16739-1:2018 Industry Foundation Classes (IFC) for data sharing in the construction and facility management industries – Part 1: Data schema. International Organization for Standardization. — *IFC (ταξινόμηση στοιχείων) / IFC (element classes)*
- BSI. (2014). BS 1192-4:2014 Collaborative production of information – Part 4: Fulfilling employer's information exchange requirements using COBie – Code of practice. British Standards Institution. Αντικαταστάθηκε από το BS EN ISO 19650-4:2022 / superseded by BS EN ISO 19650-4:2022. — *παράδοση δεδομένων διαχείρισης COBie / COBie facility-management handover*
- BIMForum. (2023). Level of Development (LOD) Specification, Part I – Version 2023 (10th anniversary edition). BIMForum. <https://bimforum.org/lod> — *επίπεδο λεπτομέρειας (LOD) στοιχείων / level of development (LOD) of elements*
- CEN. (2020). EN 17412-1:2020 Building Information Modelling – Level of Information Need – Part 1: Concepts and principles. European Committee for Standardization. — *επίπεδο απαιτούμενης πληροφορίας / level of information need*
- NBS. (2015–2025). Uniclass 2015 classification tables (EF – Elements/functions, Ss – Systems, SL – Spaces/locations, En – Entities). NBS Enterprises. <https://uniclass.thenbs.com> — *ταξινόμηση στοιχείων, συστημάτων και χώρων / classification of elements, systems and spaces*
- Construction Specifications Institute. (2012). OmniClass Construction Classification System – Table 21: Elements. CSI / CSC (NBIMS-US V3 2.4.4.4). — *ταξινόμηση στοιχείων (Πίνακας 21) / classification of elements (Table 21)*

### 5D – Κόστος και κόστος κύκλου ζωής / 5D – Cost and life-cycle cost

- CEN. (2017). EN 15459-1:2017 Energy performance of buildings – Economic evaluation procedure for energy systems in buildings – Part 1: Calculation procedures. European Committee for Standardization. — *κόστος κύκλου ζωής, προεξόφληση / life-cycle cost, discounting*
- ISO. (2017). ISO 15686-5:2017 Buildings and constructed assets – Service life planning – Part 5: Life-cycle costing. International Organization for Standardization. — *κοστολόγηση κύκλου ζωής / life-cycle costing*
- ISO. (2011). ISO 15686-1:2011 Buildings and constructed assets – Service life planning – Part 1: General principles and framework. International Organization for Standardization. — *διάρκεια ζωής δομικών στοιχείων / service life of components*
- Υπουργείο Ανάπτυξης, Ανταγωνιστικότητας, Υποδομών, Μεταφορών και Δικτύων. (2013). Αναπροσαρμογή και συμπλήρωση Ενιαίων Τιμολογίων Έργων Οδοποιίας, Υδραυλικών, Λιμενικών, Οικοδομικών (ΝΕΤ ΟΙΚ), Πρασίνου και Η/Μ εργασιών (Απόφαση Δ11γ/ο/9/7/07.02.2013, ΦΕΚ Β΄ 363/19.02.2013· διορθώσεις Δ11γ/ο/3/20/20.03.2013, ΦΕΚ Β΄ 639/20.03.2013). — *τιμολόγιο βάσης εργασιών / base price book of the work items*
- ΕΛΣΤΑΤ – Ελληνική Στατιστική Αρχή. (2026). Δείκτης τιμών υλικών κατασκευής νέων κτιρίων κατοικιών (μηνιαία έρευνα). <https://www.statistics.gr> — *δείκτες τιμών υλικών / material price indices*
- Υπουργεία Οικονομικών και ΠΕΧΩΔΕ. (1994). Καθορισμός … της διαδικασίας προσδιορισμού του ελαχίστου κόστους κατασκευής οικοδομών (Κ.Υ.Α. 1137140/2439/Α0012/ΠΟΛ.1277/5.12.1994), όπως τροποποιήθηκε με την ΠΟΛ.1067/3.4.2008 (1039715/631/Α0012). — *ελάχιστο νόμιμο κόστος κατασκευής (επαλήθευση κόστους) / statutory minimum construction cost (cost validation)*
- Υπουργείο Οικονομίας και Οικονομικών. (2007). Κοινοποίηση μέσων τιμών ζωνών για τον προσδιορισμό του ελάχιστου κόστους κατασκευής των οικοδομών (ΠΟΛ.1080/16.5.2007). — *μέση τιμή ζώνης μΤΖ (συντελεστής ΣΠ) / mean zone value μΤΖ (coefficient ΣΠ)*
- AIG Ελλάς. (2025). Κατασκευαστικό κόστος οικοδομών σε αξία καινούργιου 2025 (πίνακας €/m² ανά είδος κτιρίου και ποιότητα κατασκευής). <https://www.aig.com.gr> — *κόστος κατασκευής ανά m² της αγοράς (επαλήθευση κόστους) / market construction cost per m² (cost validation)*

### 6D – Ενέργεια και βιωσιμότητα / 6D – Energy and sustainability

- ISO. (2008). ISO 13790:2008 Energy performance of buildings – Calculation of energy use for space heating and cooling. International Organization for Standardization. (Αντικαταστάθηκε από ISO 52016-1:2017 / superseded by ISO 52016-1:2017.) — *μηνιαίο ενεργειακό ισοζύγιο / monthly energy balance*
- ISO. (2017). ISO 52000-1:2017 Energy performance of buildings – Overarching EPB assessment – Part 1: General framework and procedures. International Organization for Standardization. — *πλαίσιο ενεργειακής απόδοσης / energy performance framework*
- Υπουργοί Οικονομικών και Περιβάλλοντος και Ενέργειας. (2017). Έγκριση Κανονισμού Ενεργειακής Απόδοσης Κτιρίων – ΚΕΝΑΚ (Κ.Υ.Α. ΔΕΠΕΑ/οικ.178581/30.06.2017, ΦΕΚ Β΄ 2367/12.07.2017), όπως τροποποιήθηκε με την ΔΕΠΕΑ/οικ.170472 (ΦΕΚ Β΄ 181/26.01.2018). — *ενεργειακή κατάταξη / energy class*
- ΤΕΕ – Τεχνικό Επιμελητήριο Ελλάδας. (2017). Τ.Ο.Τ.Ε.Ε. 20701-1/2017: Αναλυτικές εθνικές προδιαγραφές παραμέτρων για τον υπολογισμό της ενεργειακής απόδοσης κτιρίων και την έκδοση του πιστοποιητικού ενεργειακής απόδοσης (Α΄ έκδοση). Εγκρίθηκε με την Υ.Α. ΔΕΠΕΑ/οικ.182365 (ΦΕΚ Β΄ 4003/17.11.2017). — *παράμετροι υπολογισμού ΚΕΝΑΚ / KENAK calculation parameters*
- CEN. (2011). EN 15978:2011 Sustainability of construction works – Assessment of environmental performance of buildings – Calculation method. European Committee for Standardization. — *αποτύπωμα άνθρακα κύκλου ζωής (στάδια A–D) / whole-life carbon (stages A–D)*
- Jones, C., & Hammond, G. (2019). Inventory of Carbon and Energy (ICE) database, version 3.0. Circular Ecology. <https://circularecology.com/embodied-carbon-footprint-database.html> — *συντελεστές ενσωματωμένου άνθρακα / embodied-carbon factors*
- Hersbach, H., Bell, B., Berrisford, P., et al. (2020). The ERA5 global reanalysis. Quarterly Journal of the Royal Meteorological Society, 146(730), 1999–2049. <https://doi.org/10.1002/qj.3803> — *ιστορικό κλίματος της θέσης (Open-Meteo) / climate history of the site (Open-Meteo)*

### 7D – Διαχείριση εγκαταστάσεων, περιουσιακών στοιχείων και κινδύνων / 7D – Facility, asset and risk management

- ISO. (2024). ISO 55000:2024 Asset management – Vocabulary, overview and principles. International Organization for Standardization. — *διαχείριση περιουσιακών στοιχείων / asset management*
- ISO. (2018). ISO 41001:2018 Facility management – Management systems – Requirements with guidance for use. International Organization for Standardization. — *διαχείριση εγκαταστάσεων / facility management*
- ISO. (2018). ISO 31000:2018 Risk management – Guidelines. International Organization for Standardization. — *διαχείριση κινδύνων / risk management*

### 7D – Σεισμός, φωτιά, πλημμύρα / 7D – Earthquake, fire, flood

- Ambraseys, N. N., Simpson, K. A., & Bommer, J. J. (1996). Prediction of horizontal response spectra in Europe. Earthquake Engineering & Structural Dynamics, 25(4), 371–400. <https://doi.org/10.1002/(SICI)1096-9845(199604)25:4%3C371::AID-EQE550%3E3.0.CO;2-A> — *φασματικές επιταχύνσεις από Ms και απόσταση / spectral accelerations from Ms and distance*
- Wald, D. J., Quitoriano, V., Heaton, T. H., & Kanamori, H. (1999). Relationships between peak ground acceleration, peak ground velocity, and Modified Mercalli Intensity in California. Earthquake Spectra, 15(3), 557–564. <https://doi.org/10.1193/1.1586058> — *PGA → ένταση MMI / PGA → MMI intensity*
- Lagomarsino, S., & Giovinazzi, S. (2006). Macroseismic and mechanical models for the vulnerability and damage assessment of current buildings. Bulletin of Earthquake Engineering, 4(4), 415–443. <https://doi.org/10.1007/s10518-006-9024-z> — *καμπύλες τρωτότητας, βαθμοί βλάβης / vulnerability curves, damage grades*
- Kappos, A. J., Panagopoulos, G., Panagiotopoulos, C., & Penelis, G. (2006). A hybrid method for the vulnerability assessment of R/C and URM buildings. Bulletin of Earthquake Engineering, 4(4), 391–413. <https://doi.org/10.1007/s10518-006-9023-0> — *ελληνικές καμπύλες τρωτότητας ΟΣ (υβριδική μέθοδος ΑΠΘ) / Greek RC fragility curves (AUTh hybrid method)*
- Kaynia, A. M. (Ed.). (2013). Guidelines for deriving seismic fragility functions of elements at risk: Buildings, lifelines, transportation networks and critical facilities (SYNER-G Reference Report 4, EUR 25880 EN). Publications Office of the European Union. <https://doi.org/10.2788/19605> — *παράμετροι καμπυλών τύπου RC4.2MH / curve parameters of typology RC4.2MH*
- CEN. (2004). EN 1998-1:2004 Eurocode 8: Design of structures for earthquake resistance – Part 1: General rules, seismic actions and rules for buildings. European Committee for Standardization. — *φάσμα σχεδιασμού, σεισμική δράση / design spectrum, seismic action*
- CEN. (2005). EN 1998-3:2005 Eurocode 8: Design of structures for earthquake resistance – Part 3: Assessment and retrofitting of buildings. European Committee for Standardization. — *αποτίμηση υφιστάμενων κτιρίων / assessment of existing buildings*
- Υπουργείο ΠΕΧΩΔΕ / ΟΑΣΠ. (2000). Ελληνικός Αντισεισμικός Κανονισμός ΕΑΚ 2000 (Υ.Α. Δ17α/141/3/ΦΝ 275/15.12.1999, ΦΕΚ Β΄ 2184/20.12.1999), με τις τροποποιήσεις του 2003 (ΦΕΚ Β΄ 781/18.06.2003 και Β΄ 1154/12.08.2003, αναθεώρηση του χάρτη σεισμικής επικινδυνότητας). — *σεισμικές ζώνες, κανονισμός σχεδιασμού του κτιρίου / seismic zones, design code of the building*
- Υπουργείο Κλιματικής Κρίσης και Πολιτικής Προστασίας / ΟΑΣΠ. (2022). Κανονισμός Επεμβάσεων σε κτίρια από οπλισμένο σκυρόδεμα (ΚΑΝ.ΕΠΕ.), 3η αναθεώρηση (Υ.Α. ΥΠ 449, ΦΕΚ Β΄ 3197/22.06.2022). — *αποτίμηση φέρουσας ικανότητας / capacity assessment*
- CEN. (2002). EN 1990:2002 Eurocode – Basis of structural design. European Committee for Standardization. — *συνδυασμοί δράσεων / load combinations*
- CEN. (2002). EN 1991-1-2:2002 Eurocode 1: Actions on structures – Part 1-2: General actions – Actions on structures exposed to fire. European Committee for Standardization. — *παραμετρική πυρκαγιά, ισοδύναμη διάρκεια / parametric fire, equivalent time*
- CEN. (2004). EN 1992-1-2:2004 Eurocode 2: Design of concrete structures – Part 1-2: General rules – Structural fire design. European Committee for Standardization. — *πυραντίσταση στοιχείων σκυροδέματος / fire resistance of concrete members*
- ISO. (1999). ISO 834-1:1999 Fire-resistance tests – Elements of building construction – Part 1: General requirements. International Organization for Standardization. — *πρότυπη καμπύλη πυρκαγιάς / standard fire curve*
- Byram, G. M. (1959). Combustion of forest fuels. In K. P. Davis (Ed.), Forest fire: Control and use (pp. 61–89). McGraw-Hill. — *μήκος φλόγας δασικής πυρκαγιάς / wildfire flame length*
- Standards Australia. (2018). AS 3959:2018 Construction of buildings in bushfire-prone areas. Standards Australia. — *κατηγορίες έκθεσης BAL σε δασική πυρκαγιά / BAL exposure levels to wildfire*
- Huizinga, J., de Moel, H., & Szewczyk, W. (2017). Global flood depth-damage functions: Methodology and the database with guidelines (JRC Technical Report EUR 28552 EN). Publications Office of the European Union. <https://doi.org/10.2760/16510> — *καμπύλες βάθους–ζημιάς πλημμύρας (JRC) / flood depth–damage curves (JRC)*

### Δεδομένα του έργου και ανοιχτά δεδομένα / Project data and open data

- ΥΔΟΜ Δήμου Κηφισιάς. (2023). Οικοδομική άδεια 833237/18.10.2023: Ανέγερση νέας τριώροφης οικοδομής με υπόγειο, οδός Ποταμού 4, Νέα Κηφισιά (αρχιτεκτονικά, στατική μελέτη, μελέτη ΚΕΝΑΚ, χρονοδιάγραμμα εργασιών). ΤΕΕ e-Άδειες. — *σχέδια, εμβαδά, χρονοδιάγραμμα, μελέτες / drawings, areas, schedule, studies*
- U.S. Geological Survey. (2026). Earthquake Catalog (ComCat), FDSN event web service. <https://earthquake.usgs.gov/fdsnws/event/1/> — *κατάλογος ιστορικών σεισμών / catalogue of historical earthquakes*
- Eurostat. (2026). Construction producer prices or costs, new residential buildings – quarterly data (sts_copi_q). <https://ec.europa.eu/eurostat> — *δείκτης κόστους κατασκευής / construction cost index*

<!-- refs:end -->

## Άδεια

Copyright © 2026 Οδυσσέας Μπαρούτης.

Το λογισμικό διατίθεται με την άδεια **GNU General Public License v3.0** (βλ. [`LICENSE`](LICENSE)).
Μπορείτε να το χρησιμοποιήσετε, να το μελετήσετε, να το τροποποιήσετε και να το διανείμετε,
με την προϋπόθεση ότι κάθε παράγωγο έργο διατίθεται επίσης ανοιχτό με την ίδια άδεια.
Οι άδειες των βιβλιοθηκών τρίτων αναφέρονται στο [`THIRD_PARTY.md`](THIRD_PARTY.md).

```
7D-BIM Lifecycle Tool
Copyright (C) 2026 Odysseas Baroutis

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
```

Τα δεδομένα του έργου της Κηφισιάς (στοιχεία από τα σχέδια, τη στατική μελέτη και τον πίνακα ποσοστών) δημοσιεύονται με την έγκριση
του τεχνικού γραφείου, ως παράδειγμα εφαρμογής της διπλωματικής εργασίας. Δεν περιλαμβάνονται προσωπικά δεδομένα (ονόματα ιδιοκτητών).
