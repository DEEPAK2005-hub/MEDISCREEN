"""Deterministic cross-modal medication safety engine. No LLM, no network, no randomness.

Joins four data streams that are otherwise separate silos:
  profile conditions  +  lab biomarkers  +  prescribed ingredients  +  vital logs
and returns alerts {id, severity, title, medicine, trigger_source, explanation, action}.

Design rules
  * An alert needs BOTH a drug match and a trigger. No trigger data means no alert (the engine never guesses).
  * Unidentified medicines are never assumed safe: if the patient has any risk trigger, they get a 'cannot verify' alert.
  * Text is fixed and reviewed; it never gives a dose and never tells the patient to start, stop or change a medicine.
    The action is always to confirm with the prescriber or pharmacist.
Every rule is plain data in RULES, so the rule list can be printed and reviewed by a clinician.
"""
import re

NSAIDS = {"ibuprofen", "diclofenac", "aceclofenac"}
RAAS = {"telmisartan", "losartan", "olmesartan", "ramipril"}              # ACE inhibitors and ARBs: raise potassium, reduce kidney blood flow
THIAZIDES = {"hydrochlorothiazide", "chlorthalidone"}                      # lower potassium
STATINS = {"atorvastatin", "rosuvastatin"}
ANTIPLATELETS = {"aspirin", "clopidogrel"}
PREG_RISK = NSAIDS | RAAS | STATINS | {"doxycycline", "ciprofloxacin", "albendazole"}
LIVER_CLEARED = STATINS | {"metronidazole"}

KIDNEY, LIVER, HEART, HTN, PREG, ASTHMA = "Kidney disease", "Liver disease", "Heart disease", "High blood pressure", "Pregnancy", "Asthma or lung disease"
LAB_ALIAS = {"alt": "ALT (SGPT)", "sgpt": "ALT (SGPT)", "ast": "AST (SGOT)", "sgot": "AST (SGOT)", "platelets": "Platelet count", "platelet": "Platelet count",
             "serum creatinine": "Creatinine", "egfr": "eGFR", "k": "Potassium", "bilirubin": "Total bilirubin"}

# ---------------- input normalisation ----------------
def _canon_lab(n):
    n = (n or "").strip(); return LAB_ALIAS.get(n.lower(), n)

def lab_map(rows):
    """rows: dicts with name, status ('High'/'Low'/'Normal'/'Unknown'), optional value, unit. -> {canonical name: row}. Later rows for the same test do not override earlier ones."""
    out = {}
    for r in rows or []:
        n = _canon_lab(r.get("name")); st = (r.get("status") or "Unknown").title()
        if n and n not in out and st in ("High", "Low", "Normal", "Unknown"): out[n] = dict(r, name=n, status=st)
    return out

def meds_norm(meds):
    """meds: strings (ingredient) or dicts {name, ingredients|entry}. -> list of dict(name, ingredients(set), known)."""
    out = []
    for m in meds or []:
        if isinstance(m, str): out.append(dict(name=m, ingredients={m.lower()}, known=True)); continue
        ing = m.get("ingredients") or (m.get("entry") or {}).get("ingredients") or []
        name = (m.get("entry") or {}).get("name") or m.get("name") or m.get("identified") or m.get("written") or "Medicine"
        out.append(dict(name=name, ingredients={str(i).lower() for i in ing}, known=bool(ing)))
    return out

def latest_bp(vitals):
    """vitals: db.list_vitals rows (newest first). -> (sys, dia, date) of the latest BP or None."""
    for v in vitals or []:
        if v.get("kind") == "Blood pressure" and v.get("v1") and v.get("v2"): return float(v["v1"]), float(v["v2"]), str(v.get("taken", ""))[:10]
    return None

# ---------------- rule registry ----------------
# trigger names used below are evaluated by TRIGGERS; each returns a human-readable source string or "" when it is not met.
def _cond(c): return lambda cx: ("Profile: " + c) if c in cx["conditions"] else ""
def _lab(n, s): return lambda cx: (f"Lab report: {n} {s}" + (f" ({format(cx['labs'][n]['value'], 'g')} {cx['labs'][n].get('unit', '')})".replace(" )", ")") if cx["labs"][n].get("value") is not None else "")) if n in cx["labs"] and cx["labs"][n]["status"] == s else ""
def _bp(cx):
    b = cx["bp"]; return f"Vitals: BP {b[0]:g}/{b[1]:g} on {b[2]}" if b and (b[0] >= 140 or b[1] >= 90) else ""

TRIGGERS = {
    "kidney_profile": _cond(KIDNEY), "creat_high": _lab("Creatinine", "High"), "egfr_low": _lab("eGFR", "Low"),
    "liver_profile": _cond(LIVER), "alt_high": _lab("ALT (SGPT)", "High"), "ast_high": _lab("AST (SGOT)", "High"), "bili_high": _lab("Total bilirubin", "High"),
    "k_high": _lab("Potassium", "High"), "k_low": _lab("Potassium", "Low"), "heart_profile": _cond(HEART), "htn_profile": _cond(HTN), "bp_high": _bp,
    "plt_low": _lab("Platelet count", "Low"), "preg_profile": _cond(PREG), "asthma_profile": _cond(ASTHMA)}
RENAL = ("kidney_profile", "creat_high", "egfr_low"); LIVERT = ("liver_profile", "alt_high", "ast_high", "bili_high"); CARDIAC = ("heart_profile", "htn_profile", "bp_high")

RULES = [
 dict(id="RENAL-NSAID", sev="HIGH", drugs=NSAIDS, any=RENAL, title="Pain medicine and kidney health",
      why="This is an anti-inflammatory pain medicine (NSAID). It can reduce blood flow to the kidneys and make kidney problems worse.", act="Do not start or continue it until your doctor or pharmacist has confirmed it is safe for your kidneys."),
 dict(id="RENAL-METFORMIN", sev="HIGH", drugs={"metformin"}, any=("creat_high", "egfr_low", "kidney_profile"), title="Diabetes medicine and kidney health",
      why="Metformin is cleared by the kidneys. When kidney function is reduced, the dose often has to be changed or the medicine avoided.", act="Ask your doctor or pharmacist to review the kidney result against this medicine before the next dose."),
 dict(id="RENAL-RAAS", sev="MODERATE", drugs=RAAS, any=RENAL, title="Blood pressure medicine and kidney health",
      why="This type of blood pressure medicine (ACE inhibitor or ARB) can change kidney function and potassium levels, so it needs regular kidney and potassium checks.", act="Ask your doctor or pharmacist whether your kidney and potassium tests need review. Do not stop it on your own."),
 dict(id="LIVER-STATIN", sev="MODERATE", drugs=STATINS, any=LIVERT, title="Cholesterol medicine and liver health",
      why="Statins are processed by the liver and can raise liver tests. Your liver markers or history are already a concern.", act="Ask your doctor to confirm this medicine is right for you with your liver results."),
 dict(id="LIVER-METRONIDAZOLE", sev="MODERATE", drugs={"metronidazole"}, any=LIVERT, title="Antibiotic and liver health",
      why="Metronidazole is broken down by the liver. Reduced liver function can make the medicine build up.", act="Ask your doctor or pharmacist to confirm it is suitable with your liver results."),
 dict(id="LIVER-PARACETAMOL", sev="MODERATE", drugs={"paracetamol"}, any=LIVERT, title="Paracetamol and liver health",
      why="Paracetamol is processed by the liver, and many cold, pain and fever tablets contain it too. With raised liver markers the safe total amount may be lower.", act="Check every medicine label for paracetamol and ask your doctor or pharmacist how much is safe for you."),
 dict(id="ELEC-RAAS-K", sev="HIGH", drugs=RAAS, any=("k_high",), title="Blood pressure medicine and high potassium",
      why="This medicine can raise potassium, and your potassium is already high. Very high potassium can affect the heart rhythm.", act="Contact your doctor today to review this result and medicine. Do not change it on your own."),
 dict(id="ELEC-THIAZIDE-K", sev="HIGH", drugs=THIAZIDES, any=("k_low",), title="Water tablet and low potassium",
      why="This water tablet (thiazide diuretic) can lower potassium, and your potassium is already low.", act="Contact your doctor today to review this result and medicine. Do not change it on your own."),
 dict(id="CARDIAC-NSAID-BP", sev="MODERATE", drugs=NSAIDS, any=CARDIAC, title="Pain medicine and blood pressure or heart health",
      why="NSAID pain medicines can raise blood pressure and hold back salt and water, which matters with high blood pressure or heart disease.", act="Ask your doctor or pharmacist whether this pain medicine is suitable for you."),
 dict(id="BLEED-PLT", sev="HIGH", drugs=ANTIPLATELETS | NSAIDS, any=("plt_low",), title="Bleeding risk with a low platelet count",
      why="This medicine makes bleeding more likely, and your platelet count is low. Platelets help blood to clot.", act="Please speak to your doctor before taking it, today if possible. Seek care at once for black stools, vomiting blood or bleeding that does not stop."),
 dict(id="PREG-RISK", sev="HIGH", drugs=PREG_RISK, any=("preg_profile",), title="Medicine and pregnancy",
      why="Some medicines can harm a developing baby. This one is on the list that needs a doctor's approval during pregnancy.", act="Confirm with your doctor or pharmacist before taking it. Tell them you are pregnant."),
 dict(id="ASTHMA-NSAID", sev="MODERATE", drugs=NSAIDS | {"aspirin"}, any=("asthma_profile",), title="Pain medicine and asthma",
      why="Aspirin and NSAID pain medicines can trigger wheezing or an asthma attack in some people with asthma or lung disease.", act="Ask your doctor or pharmacist before taking it. Stop and get help if you become wheezy or breathless."),
]
RISK_TRIGGERS = set(RENAL + LIVERT + ("k_high", "k_low", "plt_low", "preg_profile", "asthma_profile", "heart_profile", "htn_profile", "bp_high"))
SEV_ORDER = {"HIGH": 0, "MODERATE": 1}

def _context(conditions, labs, vitals):
    return dict(conditions=set(conditions or []), labs=lab_map(labs) if not isinstance(labs, dict) else labs, bp=latest_bp(vitals))

def check(meds, conditions=(), labs=(), vitals=()):
    """-> list of alerts sorted HIGH first. Pure function of its inputs."""
    cx = _context(conditions, labs, vitals); ms = meds_norm(meds); out = []; seen = set()
    fired = {k: v for k, v in ((k, f(cx)) for k, f in TRIGGERS.items()) if v}
    for m in ms:
        for r in RULES:
            hit = m["ingredients"] & r["drugs"]
            srcs = [fired[k] for k in r["any"] if k in fired]
            if hit and srcs and (r["id"], m["name"]) not in seen:
                seen.add((r["id"], m["name"]))
                out.append(dict(id=r["id"], severity=r["sev"], title=r["title"], medicine=m["name"], trigger_source="; ".join(srcs), explanation=r["why"], action=r["act"]))
    # duplicate ingredients across different products (e.g. two paracetamol-containing tablets)
    count = {}
    for m in ms:
        for i in m["ingredients"]: count.setdefault(i, []).append(m["name"])
    for ing, names in count.items():
        if len(set(names)) > 1 and ing == "paracetamol":
            liver = [fired[k] for k in LIVERT if k in fired]
            out.append(dict(id="DUP-PARACETAMOL", severity="HIGH" if liver else "MODERATE", title="More than one product contains paracetamol", medicine=" + ".join(sorted(set(names))),
                            trigger_source=("; ".join(liver)) if liver else "Prescription: duplicate ingredient", explanation="Taking two products that each contain paracetamol can add up to more than the safe daily amount" + (", which matters more with raised liver markers." if liver else "."),
                            action="Ask your pharmacist how to take these safely together. Do not add any other paracetamol, cold or flu tablet on your own."))
    unknown = [m["name"] for m in ms if not m["known"]]
    if unknown and fired:
        out.append(dict(id="UNVERIFIED", severity="MODERATE", title="Some medicines could not be checked", medicine=", ".join(unknown), trigger_source="; ".join(sorted(set(fired.values())))[:300],
                        explanation="I could not identify these medicines, so I cannot tell whether they suit your health conditions or results. I do not guess.", action="Show the prescription to your pharmacist and ask them to check each medicine against your conditions and results."))
    out.sort(key=lambda a: (SEV_ORDER.get(a["severity"], 9), a["id"], a["medicine"])); return out

def summary(alerts):
    h = sum(a["severity"] == "HIGH" for a in alerts); m = len(alerts) - h
    return dict(high=h, moderate=m, total=len(alerts), status=("HIGH" if h else "MODERATE" if m else "CLEAR"))

# ---------------- loaders for stored data (the db module is passed in, so this file has no hidden dependencies) ----------------
def labs_from_saved(db, uid):
    """Latest saved report that stored per-test results. -> list of lab dicts (possibly empty)."""
    for rec in db.list_records(uid, kinds=["analysis", "report"], limit=20):
        d = (db.get_record(uid, rec["id"]) or {}).get("data", {})
        if d.get("labs"): return [dict(x, _saved=rec["created"][:10]) for x in d["labs"]]
    return []

def meds_from_saved(db, uid):
    for rec in db.list_records(uid, kinds=["prescription"], limit=10):
        d = (db.get_record(uid, rec["id"]) or {}).get("data", {}); ms = d.get("medicines") or []
        if ms:
            out = []
            for m in ms:
                ing = m.get("ingredients")
                if ing is None and m.get("identified"):                       # older records stored only the identified name
                    import meds as _m; e, _ = _m.identify(m["identified"]); ing = (e or {}).get("ingredients", [])
                out.append(dict(name=m.get("identified") or m.get("written") or "Medicine", ingredients=ing or []))
            return out
    return []

def labs_rows(rows):
    """Compact, storable form of a report's rows."""
    return [dict(name=r["name"], value=r["value"], unit=r.get("unit", ""), status=r.get("status", "Unknown"), lo=r.get("lo"), hi=r.get("hi")) for r in rows if r.get("name")][:60]
