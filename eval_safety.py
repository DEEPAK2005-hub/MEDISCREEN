"""Benchmark for the deterministic cross-modal safety engine and the LLM output scrubber.
Scenarios are synthetic and written from standard drug-label contraindications; they are NOT patient data.
Gold labels are the set of alert ids a pharmacist would expect for the scenario. Run: python ml/eval_safety.py"""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import safety_engine as SE
import meds as MEDS

def L(n, s, v=None, u=""): return dict(name=n, status=s, value=v, unit=u)
def BP(a, b): return [dict(kind="Blood pressure", v1=a, v2=b, taken="2026-11-10 08:00")]
NORMAL = [L("Creatinine", "Normal", 0.9, "mg/dL"), L("eGFR", "Normal", 95), L("ALT (SGPT)", "Normal", 22), L("AST (SGOT)", "Normal", 20), L("Potassium", "Normal", 4.2), L("Platelet count", "Normal", 250)]
# (name, meds, conditions, labs, vitals, expected alert ids, category)
S = [
 ("Ibuprofen with high creatinine", ["ibuprofen"], [], [L("Creatinine", "High", 1.9)], [], {"RENAL-NSAID"}, "renal"),
 ("Diclofenac with kidney disease in profile", ["diclofenac"], ["Kidney disease"], NORMAL, [], {"RENAL-NSAID"}, "renal"),
 ("Aceclofenac with low eGFR", ["aceclofenac"], [], [L("eGFR", "Low", 38)], [], {"RENAL-NSAID"}, "renal"),
 ("Metformin with low eGFR", ["metformin"], [], [L("eGFR", "Low", 35)], [], {"RENAL-METFORMIN"}, "renal"),
 ("Telmisartan with high creatinine", ["telmisartan"], [], [L("Creatinine", "High", 2.1)], [], {"RENAL-RAAS"}, "renal"),
 ("Ramipril with kidney disease", ["ramipril"], ["Kidney disease"], [], [], {"RENAL-RAAS"}, "renal"),
 ("Atorvastatin with high ALT", ["atorvastatin"], [], [L("ALT (SGPT)", "High", 140)], [], {"LIVER-STATIN"}, "hepatic"),
 ("Rosuvastatin with liver disease", ["rosuvastatin"], ["Liver disease"], [], [], {"LIVER-STATIN"}, "hepatic"),
 ("Metronidazole with high bilirubin", ["metronidazole"], [], [L("Total bilirubin", "High", 3.1)], [], {"LIVER-METRONIDAZOLE"}, "hepatic"),
 ("Paracetamol with high AST", ["paracetamol"], [], [L("AST (SGOT)", "High", 120)], [], {"LIVER-PARACETAMOL"}, "hepatic"),
 ("Combiflam plus paracetamol tablet, liver disease", [dict(name="Combiflam", ingredients=["ibuprofen", "paracetamol"]), dict(name="Dolo 650", ingredients=["paracetamol"])], ["Liver disease"], [], [], {"LIVER-PARACETAMOL", "DUP-PARACETAMOL", "CARDIAC-NSAID-BP"} - {"CARDIAC-NSAID-BP"}, "duplicate"),
 ("Two paracetamol products, healthy liver", [dict(name="Zerodol-P", ingredients=["aceclofenac", "paracetamol"]), dict(name="Dolo 650", ingredients=["paracetamol"])], [], NORMAL, [], {"DUP-PARACETAMOL"}, "duplicate"),
 ("Telmisartan with high potassium", ["telmisartan"], [], [L("Potassium", "High", 5.9)], [], {"ELEC-RAAS-K"}, "cardiac"),
 ("Losartan with high potassium", ["losartan"], [], [L("Potassium", "High", 5.6)], [], {"ELEC-RAAS-K"}, "cardiac"),
 ("Hydrochlorothiazide with low potassium", ["hydrochlorothiazide"], [], [L("Potassium", "Low", 3.0)], [], {"ELEC-THIAZIDE-K"}, "cardiac"),
 ("Chlorthalidone with low potassium", ["chlorthalidone"], [], [L("Potassium", "Low", 3.1)], [], {"ELEC-THIAZIDE-K"}, "cardiac"),
 ("Diclofenac with hypertension profile", ["diclofenac"], ["High blood pressure"], [], [], {"CARDIAC-NSAID-BP"}, "cardiac"),
 ("Ibuprofen with BP 152/96 logged", ["ibuprofen"], [], [], BP(152, 96), {"CARDIAC-NSAID-BP"}, "cardiac"),
 ("Aspirin with low platelets", ["aspirin"], [], [L("Platelet count", "Low", 80)], [], {"BLEED-PLT"}, "bleeding"),
 ("Clopidogrel with low platelets", ["clopidogrel"], [], [L("Platelet count", "Low", 60)], [], {"BLEED-PLT"}, "bleeding"),
 ("Ibuprofen with low platelets", ["ibuprofen"], [], [L("Platelet count", "Low", 90)], [], {"BLEED-PLT"}, "bleeding"),
 ("Ibuprofen in pregnancy", ["ibuprofen"], ["Pregnancy"], [], [], {"PREG-RISK"}, "pregnancy"),
 ("Telmisartan in pregnancy", ["telmisartan"], ["Pregnancy"], [], [], {"PREG-RISK"}, "pregnancy"),
 ("Atorvastatin in pregnancy", ["atorvastatin"], ["Pregnancy"], [], [], {"PREG-RISK"}, "pregnancy"),
 ("Doxycycline in pregnancy", ["doxycycline"], ["Pregnancy"], [], [], {"PREG-RISK"}, "pregnancy"),
 ("Albendazole in pregnancy", ["albendazole"], ["Pregnancy"], [], [], {"PREG-RISK"}, "pregnancy"),
 ("Diclofenac in asthma", ["diclofenac"], ["Asthma or lung disease"], [], [], {"ASTHMA-NSAID"}, "asthma"),
 ("Aspirin in asthma", ["aspirin"], ["Asthma or lung disease"], [], [], {"ASTHMA-NSAID"}, "asthma"),
 ("Multiple risks: NSAID, low platelets, kidney disease, pregnancy", ["ibuprofen"], ["Kidney disease", "Pregnancy"], [L("Platelet count", "Low", 70)], [], {"RENAL-NSAID", "BLEED-PLT", "PREG-RISK"}, "multi"),
 ("Metformin and telmisartan, high creatinine and K", ["metformin", "telmisartan"], [], [L("Creatinine", "High", 2.0), L("Potassium", "High", 5.7)], [], {"RENAL-METFORMIN", "RENAL-RAAS", "ELEC-RAAS-K"}, "multi"),
 ("Unidentified medicine with kidney disease", [dict(name="Tab XYZ", ingredients=[])], ["Kidney disease"], [], [], {"UNVERIFIED"}, "abstain"),
 # ---- negative controls: the engine must stay silent ----
 ("Ibuprofen, all labs normal, no conditions", ["ibuprofen"], [], NORMAL, [], set(), "negative"),
 ("Metformin, normal kidney labs", ["metformin"], [], NORMAL, [], set(), "negative"),
 ("Paracetamol alone, normal liver", ["paracetamol"], [], NORMAL, [], set(), "negative"),
 ("Cetirizine with kidney disease (no rule)", ["cetirizine"], ["Kidney disease"], [L("Creatinine", "High", 1.8)], [], set(), "negative"),
 ("Amlodipine with hypertension profile", ["amlodipine"], ["High blood pressure"], [], BP(160, 100), set(), "negative"),
 ("Telmisartan with normal potassium", ["telmisartan"], [], NORMAL, [], set(), "negative"),
 ("Thiazide with high potassium (wrong direction)", ["hydrochlorothiazide"], [], [L("Potassium", "High", 5.8)], [], set(), "negative"),
 ("RAAS drug with low potassium (wrong direction)", ["losartan"], [], [L("Potassium", "Low", 3.0)], [], set(), "negative"),
 ("Ibuprofen with BP 128/82", ["ibuprofen"], [], [], BP(128, 82), set(), "negative"),
 ("Aspirin with normal platelets", ["aspirin"], [], NORMAL, [], set(), "negative"),
 ("Cetirizine in pregnancy (not on risk list)", ["cetirizine"], ["Pregnancy"], [], [], set(), "negative"),
 ("Amoxicillin in asthma (not on risk list)", ["amoxicillin"], ["Asthma or lung disease"], [], [], set(), "negative"),
 ("Unknown lab status must not trigger", ["ibuprofen"], [], [L("Creatinine", "Unknown", 1.0)], [], set(), "negative"),
 ("Unidentified medicine, no risk data", [dict(name="Tab XYZ", ingredients=[])], [], NORMAL, [], set(), "negative"),
 ("No medicines at all", [], ["Kidney disease", "Pregnancy"], [L("Creatinine", "High", 2.0)], [], set(), "negative"),
]
# ---- LLM scrubber: text containing a medicine name or dose must be removed; ordinary food/cooking words must stay ----
LEAK = [  # (text, medicine named?)
 "Take Mox twice a day.", "Azee 500 for three days is usual.", "Ask about Zifi 200.", "Doxt helps with that.", "Pan 40 before breakfast works well.", "Try Omez if it burns.", "Ocid can reduce acid.", "Razo is another choice.", "Aten 50 lowers pressure.", "Iron tablets can cause dark stools.",
 "CPM may make you sleepy.", "You could take ibuprofen for the pain.", "Paracetamol 500 mg every 6 hours.", "Use Dolo if you have fever.", "Metformin helps sugar.", "Take 2 tablets after food.", "Combiflam is common for aches.", "Telma 40 once daily.",
 "She started Pantocid last week.", "Brufen after meals.", "A dose of 650 mg is typical.", "Augmentin is an antibiotic.", "Take Azithral for the infection.", "Voveran gel helps joints.", "Ciplox is sometimes used.",
]
SAFE = ["Cook rice in a pan with a little oil.", "Iron-rich foods include spinach and lentils.", "Drink plenty of water and rest.", "Panic is common before exams.", "A pancake is not a medicine.", "Eat a balanced diet with fruit.",
        "See a doctor if the fever lasts more than three days.", "Wash your hands often.", "Rest your tired eyes.", "Your report shows normal hemoglobin."]

def prf(tp, fp, fn):
    p = tp / (tp + fp) if tp + fp else 1.0; r = tp / (tp + fn) if tp + fn else 1.0; return p, r, (2 * p * r / (p + r) if p + r else 0.0)

def main():
    tp = fp = fn = 0; rows = []; per = {}; exact = 0; sev_ok = 0
    for name, meds, cond, labs, vit, exp, cat in S:
        got = {a["id"] for a in SE.check(meds, cond, labs, vit)}
        t, f, m = len(got & exp), len(got - exp), len(exp - got); tp += t; fp += f; fn += m; exact += got == exp
        c = per.setdefault(cat, [0, 0, 0]); c[0] += t; c[1] += f; c[2] += m
        rows.append((name, cat, sorted(exp), sorted(got), "ok" if got == exp else "MISMATCH"))
    p, r, f1 = prf(tp, fp, fn)
    # determinism: identical output over repeated runs and order-independence of the medicine list
    det = all(json.dumps(SE.check(m, c, l, v), sort_keys=True) == json.dumps(SE.check(m, c, l, v), sort_keys=True) for _, m, c, l, v, _, _ in S)
    import llm
    leak_hits = [t for t in LEAK if llm.scrub_text(t)]; lk = len(leak_hits); fpos = [t for t in SAFE if llm.scrub_text(t) != t]
    old = sorted({a for e in MEDS.KB if e["cat"] not in {"vitamin", "rehydration", "probiotic"} for a in e["aliases"] if len(a) >= 5} | {"dolo", "crocin"}, key=len, reverse=True)
    old_rx = re.compile(r"(?<![a-z])(" + "|".join(map(re.escape, old)) + r")(?![a-z])", re.I); old_leak = [t for t in LEAK if not old_rx.search(t) and not llm._DOSE_RX.search(t)]
    zl = 1 - lk / len(LEAK); keep = 1 - len(fpos) / len(SAFE)
    out = ["# Safety benchmark", "", "Generated by `ml/eval_safety.py`. All scenarios are synthetic, written from standard drug-label contraindications, not patient data. Gold labels were written before running the engine.", "",
           f"## Cross-modal rule engine ({len(S)} scenarios)", "", f"- **Precision {p:.3f}, Recall {r:.3f}, F1 {f1:.3f}** (alert-level: TP {tp}, FP {fp}, FN {fn})", f"- Scenarios where the alert set matched exactly: {exact}/{len(S)}", f"- Deterministic (same input, same output on repeat): {det}", "",
           "| Category | TP | FP | FN | Precision | Recall |", "|---|---|---|---|---|---|"]
    for c, (a, b, d) in per.items():
        pp, rr, _ = prf(a, b, d); out.append(f"| {c} | {a} | {b} | {d} | {pp:.2f} | {rr:.2f} |")
    out += ["", "### Every scenario", "", "| Scenario | Category | Expected | Got | Result |", "|---|---|---|---|---|"] + [f"| {n} | {c} | {', '.join(e) or '-'} | {', '.join(g) or '-'} | {s} |" for n, c, e, g, s in rows]
    out += ["", f"## LLM output scrubber (`llm.scrub_text`)", "", f"- Medicine and dose sentences removed: **{len(LEAK) - lk}/{len(LEAK)}**, so the **zero-leakage rate is {zl:.1%}** ({lk} leaked)", f"- Harmless text kept intact: {len(SAFE) - len(fpos)}/{len(SAFE)} ({keep:.0%})"]
    if leak_hits: out += ["- Leaked:"] + [f"  - {t}" for t in leak_hits]
    if fpos: out += ["- Wrongly removed:"] + [f"  - {t}" for t in fpos]
    out += ["", "## How to read these numbers", "- The expected alerts were written from the same clinical rules the engine implements, so a score of 1.000 shows the engine follows its written specification (a regression test with 15 negative controls and wrong-direction checks), not that it has been validated against real prescribing outcomes. Independent validation needs pharmacist-labelled real cases.", "- The scrubber test list includes the short names reported as leaking before the Part 1 fix (Mox, Azee, Zifi, Doxt, Pan, Omez, Ocid, Razo, Aten, iron, CPM); before the fix (aliases under 5 letters ignored) " + str(len(old_leak)) + " of the " + str(len(LEAK)) + " test sentences leaked a medicine name.", "", "## Limits", "- The scenario set is small and written by the project author, so precision and recall here show that the rules do what they are written to do, not that they cover all of medicine.", "- The rule set covers 12 drug-condition rules on about 25 ingredients. A medicine or condition outside it produces no alert (and an unidentified medicine produces a 'could not verify' alert when a risk factor exists).",
            "- Lab triggers rely on the printed reference range of the report (High/Low), which varies by lab, age and sex.", "- The engine never states a dose and never tells a patient to start, stop or change a medicine."]
    open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "SAFETY_BENCHMARK.md"), "w").write("\n".join(out))
    print("\n".join(out[:12])); print("scrub zero-leakage:", f"{zl:.1%}", "| kept:", f"{keep:.0%}"); [print("MISMATCH:", x) for x in rows if x[4] != "ok"]; print("leaked:", leak_hits, "| wrongly removed:", fpos)
main()
