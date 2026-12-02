"""Prescription understanding: medicine knowledge, timing decoder (1-0-1, BD, after food...), likely-reason inference, plain-language rendering.
General information only. Timings are taken from the prescription itself, never invented. Unknown medicines are never explained from guesswork."""
import re, difflib, html as _h

def M(key, disp, aliases, cat, purpose, note="", caution="", ingr=None):
    return dict(key=key, name=disp, aliases=[a.lower() for a in aliases], ingredients=ingr or [key], cat=cat, purpose=purpose, note=note, caution=caution)

NSAID_CAUTION = "Not suitable for everyone, for example people with kidney problems, stomach ulcers or asthma, or in pregnancy. Make sure your doctor knows your history."
AB_NOTE = "Take the full course your doctor wrote, even if you feel better, unless your doctor tells you to stop."
AB_CAUT = "Tell your doctor straight away if you get a rash, swelling of the face or lips, or trouble breathing."
BP_CAUT = "Do not stop blood pressure medicines suddenly, even if you feel fine."
DM_CAUT = "Do not stop or change diabetes medicines without asking your doctor."
LOW_SUGAR = "Can cause low blood sugar (shakiness, sweating, confusion), especially if you skip meals. Tell your doctor if it happens."
DROWSY = "May cause drowsiness. Take care when driving or using machines."
FOOD_NSAID = "Usually taken with or after food to reduce stomach upset."

KB = [
 M("paracetamol", "Paracetamol", ["paracetamol", "acetaminophen", "dolo", "crocin", "calpol", "pacimol", "metacin", "paracip"], "pain_fever", "Eases pain and brings down fever.", "Take only as written. Cold and flu tablets can also contain paracetamol, so do not add extra on your own."),
 M("ibuprofen", "Ibuprofen", ["ibuprofen", "brufen", "ibugesic"], "pain_fever", "Eases pain, swelling and fever.", FOOD_NSAID, NSAID_CAUTION),
 M("combiflam", "Ibuprofen + paracetamol", ["combiflam"], "pain_fever", "A combination of two pain and fever medicines.", FOOD_NSAID, NSAID_CAUTION, ["ibuprofen", "paracetamol"]),
 M("diclofenac", "Diclofenac", ["diclofenac", "voveran", "dynapar"], "pain_fever", "Eases pain and inflammation, for example in joints and muscles.", FOOD_NSAID, NSAID_CAUTION),
 M("aceclofenac", "Aceclofenac", ["aceclofenac", "zerodol", "hifenac"], "pain_fever", "Eases pain and inflammation, for example in joints and muscles.", FOOD_NSAID, NSAID_CAUTION),
 M("aceclofenac+paracetamol", "Aceclofenac + paracetamol", ["zerodol-p", "zerodol p", "hifenac-p", "aceclofenac paracetamol"], "pain_fever", "A combination of two pain medicines.", FOOD_NSAID, NSAID_CAUTION, ["aceclofenac", "paracetamol"]),
 M("amoxicillin", "Amoxicillin", ["amoxicillin", "amoxycillin", "mox", "novamox"], "antibiotic", "An antibiotic that treats bacterial infections.", AB_NOTE, AB_CAUT),
 M("amoxicillin+clavulanate", "Amoxicillin + clavulanic acid", ["augmentin", "clavam", "moxclav", "amoxyclav", "amoxicillin clavulanate", "amox clav"], "antibiotic", "A stronger antibiotic combination for bacterial infections.", AB_NOTE, AB_CAUT, ["amoxicillin", "clavulanic acid"]),
 M("azithromycin", "Azithromycin", ["azithromycin", "azithral", "azee", "zithromax"], "antibiotic", "An antibiotic for infections such as throat, chest and skin infections.", AB_NOTE, AB_CAUT),
 M("cefixime", "Cefixime", ["cefixime", "taxim-o", "taxim o", "zifi", "mahacef"], "antibiotic", "An antibiotic for bacterial infections, for example of the throat, chest or urine.", AB_NOTE, AB_CAUT),
 M("ciprofloxacin", "Ciprofloxacin", ["ciprofloxacin", "ciplox", "cifran"], "antibiotic", "An antibiotic for bacterial infections, for example of the urine or stomach.", AB_NOTE, "Stop and call your doctor if you notice tendon pain, a rash or swelling."),
 M("doxycycline", "Doxycycline", ["doxycycline", "doxy-1", "doxy 1", "doxt", "doxy1"], "antibiotic", "An antibiotic for several kinds of infection.", "Take with a full glass of water. " + AB_NOTE, "Can make skin more sensitive to sunlight."),
 M("metronidazole", "Metronidazole", ["metronidazole", "flagyl", "metrogyl"], "antibiotic", "An antibiotic for some stomach, gum and other infections.", "Avoid alcohol during the course and for a few days after, as it can cause severe nausea. " + AB_NOTE, AB_CAUT),
 M("cetirizine", "Cetirizine", ["cetirizine", "cetzine", "okacet", "alerid", "cetrizine"], "allergy", "Eases allergy symptoms such as sneezing, runny nose and itching.", "", DROWSY),
 M("levocetirizine", "Levocetirizine", ["levocetirizine", "levocet", "xyzal", "vozet"], "allergy", "Eases allergy symptoms such as sneezing, runny nose and itching.", "", DROWSY),
 M("fexofenadine", "Fexofenadine", ["fexofenadine", "allegra", "fexova"], "allergy", "Eases allergy symptoms such as sneezing, runny nose and itching."),
 M("chlorpheniramine", "Chlorpheniramine", ["chlorpheniramine", "cpm"], "allergy", "Eases allergy and cold symptoms such as sneezing and runny nose.", "", DROWSY),
 M("montelukast", "Montelukast", ["montelukast", "montair", "montek"], "allergy", "Helps prevent allergy and asthma symptoms.", "", "Tell your doctor if you notice mood changes or sleep problems."),
 M("montelukast+levocetirizine", "Montelukast + levocetirizine", ["montek-lc", "montair-lc", "montek lc", "montelukast levocetirizine"], "allergy", "A combination for allergy symptoms and a blocked or runny nose.", "", DROWSY, ["montelukast", "levocetirizine"]),
 M("ambroxol", "Ambroxol", ["ambroxol", "ambrodil", "mucolite"], "cough", "Thins mucus so it is easier to cough up."),
 M("ambroxol+salbutamol", "Ambroxol + salbutamol", ["ambrodil-s", "ambrodil s"], "cough", "Thins mucus and opens the airways to ease cough and wheeze.", "", "Can cause a fast heartbeat or shaky hands.", ["ambroxol", "salbutamol"]),
 M("salbutamol", "Salbutamol", ["salbutamol", "albuterol", "asthalin", "ventolin", "levosalbutamol", "levolin"], "airways", "Opens the airways to ease wheezing and breathlessness.", "", "Can cause a fast heartbeat or shaky hands. Get urgent help if breathlessness is not relieved."),
 M("pantoprazole", "Pantoprazole", ["pantoprazole", "pantocid", "pantop", "pan", "pan 40", "pan40"], "acid", "Reduces stomach acid to ease acidity and protect the stomach.", "Usually taken before a meal, often before breakfast."),
 M("pantoprazole+domperidone", "Pantoprazole + domperidone", ["pan-d", "pan d", "pantop-d", "pantocid-d"], "acid", "Reduces stomach acid and eases nausea and bloating.", "Usually taken before a meal, often before breakfast.", "", ["pantoprazole", "domperidone"]),
 M("omeprazole", "Omeprazole", ["omeprazole", "omez", "ocid"], "acid", "Reduces stomach acid to ease acidity and protect the stomach.", "Usually taken before a meal, often before breakfast."),
 M("esomeprazole", "Esomeprazole", ["esomeprazole", "nexpro", "sompraz"], "acid", "Reduces stomach acid to ease acidity and protect the stomach.", "Usually taken before a meal, often before breakfast."),
 M("rabeprazole", "Rabeprazole", ["rabeprazole", "razo", "rablet", "rabium"], "acid", "Reduces stomach acid to ease acidity and protect the stomach.", "Usually taken before a meal, often before breakfast."),
 M("domperidone", "Domperidone", ["domperidone", "domstal"], "nausea", "Eases nausea, vomiting and bloating.", "Often taken before meals."),
 M("ondansetron", "Ondansetron", ["ondansetron", "ondem", "emeset", "zofer"], "nausea", "Prevents and eases nausea and vomiting."),
 M("antacid", "Antacid", ["digene", "gelusil", "antacid"], "acid", "Quickly neutralises stomach acid to ease heartburn and indigestion."),
 M("ors", "Oral rehydration salts (ORS)", ["ors", "electral", "oral rehydration"], "rehydration", "Replaces the water and salts lost through loose motions or vomiting.", "Mix exactly as the packet says and sip often."),
 M("zinc", "Zinc", ["zinc", "zinc sulphate"], "rehydration", "Helps recovery from loose motions, especially in children."),
 M("probiotic", "Probiotic", ["probiotic", "vizylac", "sporlac", "econorm", "bifilac"], "probiotic", "Friendly bacteria that support the gut, often given with antibiotics or for loose motions."),
 M("albendazole", "Albendazole", ["albendazole", "zentel", "bandy"], "worms", "Treats worm infections in the gut.", "Often taken with food."),
 M("metformin", "Metformin", ["metformin", "glycomet", "gluformin", "obimet", "glucophage"], "diabetes", "Helps control blood sugar in type 2 diabetes.", "Usually taken with or after meals to reduce stomach upset.", DM_CAUT),
 M("glimepiride", "Glimepiride", ["glimepiride", "amaryl", "glimy", "zoryl"], "diabetes", "Helps the body release insulin to lower blood sugar.", "Usually taken with breakfast or the first main meal.", LOW_SUGAR + " " + DM_CAUT),
 M("gliclazide", "Gliclazide", ["gliclazide", "reclide", "diamicron"], "diabetes", "Helps the body release insulin to lower blood sugar.", "Usually taken with breakfast or the first main meal.", LOW_SUGAR + " " + DM_CAUT),
 M("sitagliptin", "Sitagliptin", ["sitagliptin", "januvia", "zita"], "diabetes", "Helps control blood sugar, especially after meals.", "", DM_CAUT),
 M("vildagliptin", "Vildagliptin", ["vildagliptin", "galvus", "jalra"], "diabetes", "Helps control blood sugar, especially after meals.", "", DM_CAUT),
 M("dapagliflozin", "Dapagliflozin", ["dapagliflozin", "forxiga", "oxra"], "diabetes", "Helps the kidneys remove extra sugar through urine.", "", "Drink enough water and keep the genital area clean. Tell your doctor if you are ill and cannot eat or drink. " + DM_CAUT),
 M("empagliflozin", "Empagliflozin", ["empagliflozin", "jardiance"], "diabetes", "Helps the kidneys remove extra sugar through urine.", "", "Drink enough water and keep the genital area clean. Tell your doctor if you are ill and cannot eat or drink. " + DM_CAUT),
 M("amlodipine", "Amlodipine", ["amlodipine", "amlong", "norvasc", "stamlo", "amlopres"], "bp", "Lowers blood pressure.", "Usually taken once a day at the same time.", BP_CAUT + " Ankle swelling can occur; tell your doctor if it troubles you."),
 M("telmisartan", "Telmisartan", ["telmisartan", "telma", "telmikind"], "bp", "Lowers blood pressure and protects the heart and kidneys.", "Usually taken once a day at the same time.", BP_CAUT),
 M("losartan", "Losartan", ["losartan", "losar", "repace", "losacar"], "bp", "Lowers blood pressure and protects the heart and kidneys.", "Usually taken once a day at the same time.", BP_CAUT),
 M("olmesartan", "Olmesartan", ["olmesartan", "olmezest", "olsar"], "bp", "Lowers blood pressure.", "Usually taken once a day at the same time.", BP_CAUT),
 M("atenolol", "Atenolol", ["atenolol", "aten", "tenormin"], "bp", "Lowers blood pressure and slows the heart rate.", "", BP_CAUT),
 M("metoprolol", "Metoprolol", ["metoprolol", "metolar", "betaloc", "met xl"], "bp", "Lowers blood pressure and slows the heart rate.", "", BP_CAUT),
 M("ramipril", "Ramipril", ["ramipril", "cardace", "ramistar"], "bp", "Lowers blood pressure and protects the heart and kidneys.", "", BP_CAUT + " A dry cough can occur; tell your doctor if it troubles you."),
 M("hydrochlorothiazide", "Hydrochlorothiazide", ["hydrochlorothiazide", "hctz", "aquazide"], "bp", "A water tablet that helps lower blood pressure.", "Often taken in the morning so it does not disturb sleep.", BP_CAUT + " Tell your doctor if you feel weak, dizzy or get cramps."),
 M("chlorthalidone", "Chlorthalidone", ["chlorthalidone", "thalitone"], "bp", "A water tablet that helps lower blood pressure.", "Often taken in the morning so it does not disturb sleep.", BP_CAUT + " Tell your doctor if you feel weak, dizzy or get cramps."),
 M("atorvastatin", "Atorvastatin", ["atorvastatin", "atorva", "lipitor", "storvas", "tonact"], "cholesterol", "Lowers cholesterol to protect the heart and blood vessels.", "", "Tell your doctor if you have unexplained muscle pain or weakness, or dark urine."),
 M("rosuvastatin", "Rosuvastatin", ["rosuvastatin", "rosuvas", "crestor", "rosulip"], "cholesterol", "Lowers cholesterol to protect the heart and blood vessels.", "", "Tell your doctor if you have unexplained muscle pain or weakness, or dark urine."),
 M("aspirin", "Aspirin (low dose)", ["aspirin", "ecosprin"], "bloodthinner", "Helps prevent blood clots.", "Usually taken after food.", "Do not stop it without asking your doctor. Tell any doctor or dentist that you take it."),
 M("clopidogrel", "Clopidogrel", ["clopidogrel", "plavix", "clopilet", "deplatt"], "bloodthinner", "Helps prevent blood clots.", "", "Do not stop it without asking your doctor. Tell any doctor or dentist that you take it."),
 M("levothyroxine", "Levothyroxine", ["levothyroxine", "thyronorm", "eltroxin", "thyrox", "euthyrox"], "thyroid", "Replaces thyroid hormone when the thyroid is underactive.", "Usually taken on an empty stomach in the morning, about 30 to 60 minutes before breakfast.", "Take it regularly at the same time. Do not stop without asking your doctor."),
 M("prednisolone", "Prednisolone", ["prednisolone", "wysolone", "omnacortil"], "steroid", "A steroid that reduces inflammation and allergic reactions.", "Usually taken with or after food.", "If taken for more than a few days, do not stop suddenly unless your doctor says so."),
 M("calcium+d3", "Calcium + vitamin D3", ["shelcal", "calcimax", "calcium d3", "calcium vitamin d3"], "vitamin", "Supports bones and teeth.", "Usually taken after food."),
 M("vitamin d3", "Vitamin D3", ["cholecalciferol", "vitamin d3", "vitamin d", "uprise-d3", "uprise d3", "d-rise", "calcirol"], "vitamin", "Supports bone and muscle health when vitamin D is low.", "Often taken with a meal that contains some fat."),
 M("vitamin b12", "Vitamin B12", ["methylcobalamin", "mecobalamin", "vitamin b12", "nurokind", "cobalamin"], "vitamin", "Supports nerves and blood cells when B12 is low."),
 M("neurobion", "B-vitamin combination", ["neurobion"], "vitamin", "A combination of B vitamins that supports the nerves.", "", "", ["vitamin b1", "vitamin b6", "vitamin b12"]),
 M("multivitamin", "Multivitamin", ["becosules", "zincovit", "supradyn", "multivitamin", "b complex", "b-complex"], "vitamin", "Vitamins and minerals to support general health."),
 M("iron", "Iron", ["ferrous ascorbate", "ferrous sulphate", "orofer", "orofer-xt", "autrin", "fefol", "iron"], "vitamin", "Replaces iron to treat or prevent low haemoglobin (anaemia).", "May turn stools dark. Vitamin C foods help absorption, while tea and coffee can reduce it.", "May cause constipation or an upset stomach."),
 M("folic acid", "Folic acid", ["folic acid", "folvite", "folate"], "vitamin", "Supports the making of blood cells."),
]
ALIAS = {}
for e in KB:
    for a in e["aliases"]: ALIAS.setdefault(a, e)
LONG_ALIASES = [a for a in ALIAS if len(a) >= 6]

FORM = re.compile(r"^(tab|tablet|tabs|cap|capsule|caps|syp|syrup|inj|injection|oint|ointment|drops?|susp|suspension|gel|cream|sachet|inh|inhaler)\b\.?\s*", re.I)
STRENGTH = re.compile(r"\b\d+(\.\d+)?\s*(mg|mcg|µg|g|ml|iu|%)\b", re.I)

def clean_name(raw):
    s = (raw or "").lower().strip(); form = None
    m = FORM.match(s)
    if m: form = m.group(1).lower(); s = s[m.end():]
    s = STRENGTH.sub(" ", s); s = re.sub(r"[^a-z0-9+\- ]", " ", s); s = re.sub(r"\b\d+\b", " ", s); s = re.sub(r"\s+", " ", s).strip(" -+")
    return s, form

def identify(raw):
    """-> (entry or None, 'exact'|'approximate'|'none')"""
    s, _ = clean_name(raw)
    if not s: return None, "none"
    if s in ALIAS: return ALIAS[s], "exact"
    toks = s.split()
    for n in (3, 2, 1):                                       # try phrases inside the name, longest first
        for i in range(len(toks) - n + 1):
            ph = " ".join(toks[i:i + n])
            if ph in ALIAS and (len(ph) > 3 or ph == s): return ALIAS[ph], "exact"
    if len(s) >= 6:
        best = difflib.get_close_matches(s, LONG_ALIASES, n=2, cutoff=0.86)
        if best and (len(best) == 1 or ALIAS[best[0]] is ALIAS[best[1]]): return ALIAS[best[0]], "approximate"
    try:                                                      # trained ML linker (strict thresholds: p>=0.8, margin>=0.25); otherwise stay unknown
        import linkers
        if linkers.available():
            c, conf, route = linkers.link("drug", s, {a: e["name"] for a, e in ALIAS.items()})
            if c: return next(e for e in KB if e["name"] == c), "approximate"
    except Exception: pass
    return None, "none"

# ---------------- timing decoder ----------------
FR = r"(?:\d+(?:\.\d+)?|½|¼|\d/\d)"
PAT = re.compile(rf"({FR})\s*[-–]\s*({FR})\s*[-–]\s*({FR})(?:\s*[-–]\s*({FR}))?")
def _num(x):
    return {"½": 0.5, "¼": 0.25}.get(x) or (float(x.split("/")[0]) / float(x.split("/")[1]) if "/" in x else float(x))
FOODS = [(r"before (food|meals?)|\bb/?f\b|\bac\b|\ba\.c\b", "before food"), (r"before breakfast", "before breakfast"), (r"after (food|meals?)|\ba/?f\b|\bpc\b|\bp\.c\b", "after food"),
         (r"with (food|meals?)", "with food"), (r"empty stomach", "on an empty stomach")]
SLOTS3 = ["Morning", "Afternoon", "Night"]; SLOTS4 = ["Morning", "Afternoon", "Evening", "Night"]
PHRASE = {"Morning": "in the morning", "Afternoon": "in the afternoon", "Evening": "in the evening", "Night": "at night", "Bedtime": "at bedtime"}

def decode(freq="", dose="", duration="", instr="", form=None):
    t = " ".join(x for x in (freq, dose, instr) if x).lower().replace("\u2013", "-")
    out = dict(slots=[], per_day=None, only_if_needed=False, food=None, duration=None, ok=False)
    unit = "tablet" if form in (None, "tab", "tabs", "tablet") else "capsule" if form and form.startswith("cap") else "dose"
    m = PAT.search(t)
    if m:
        vals = [_num(g) for g in m.groups() if g]; names = SLOTS4 if len(vals) == 4 else SLOTS3
        out["slots"] = [(n, v) for n, v in zip(names, vals) if v > 0]; out["per_day"] = len(out["slots"]); out["_pat"] = True
    else:
        if re.search(r"\b(sos|prn|if needed|when needed|when required|as needed)\b", t): out["only_if_needed"] = True
        elif re.search(r"\b(qid|q\.i\.d|four times|4 times)\b", t): out["per_day"] = 4; out["slots"] = [(n, 1) for n in SLOTS4]
        elif re.search(r"\b(tds|tid|t\.d\.s|thrice|three times|3 times)\b", t): out["per_day"] = 3; out["slots"] = [(n, 1) for n in SLOTS3]
        elif re.search(r"\b(bd|bid|b\.d|twice|two times|2 times)\b", t): out["per_day"] = 2; out["slots"] = [("Morning", 1), ("Night", 1)]
        elif re.search(r"\b(hs|h\.s|bedtime|at night|night)\b", t): out["per_day"] = 1; out["slots"] = [("Bedtime" if re.search(r"hs|bedtime", t) else "Night", 1)]
        elif re.search(r"\b(od|qd|o\.d|once|1 time|daily|every day)\b", t): out["per_day"] = 1
        elif re.search(r"\bmorning\b", t): out["per_day"] = 1; out["slots"] = [("Morning", 1)]
    for rx, label in FOODS:
        if re.search(rx, t): out["food"] = label; break
    d = " ".join(x for x in (duration, t) if x)
    dm = re.search(r"(?:x|for|×)?\s*(\d+)\s*(days?|d|weeks?|wk|months?)\b", d) or re.search(r"(\d+)\s*/\s*7", d)
    if dm:
        n = dm.group(1); u = dm.group(2) if dm.lastindex and dm.lastindex >= 2 else "days"
        out["duration"] = f"{n} " + ("days" if u.startswith("d") else "weeks" if u.startswith("w") else "months") if n != "1" else f"1 " + ("day" if u.startswith("d") else "week" if u.startswith("w") else "month")
    out["ok"] = bool(out["slots"] or out["per_day"] or out["only_if_needed"])
    out["unit"] = unit; out["plain"] = _plain(out, dose); return out

def _amt(v, unit):
    n = f"{v:g}" if v != 0.5 else "half"
    return f"{n} {unit}" + ("s" if (v > 1 and unit != "dose") else "")

def _plain(o, dose):
    if not o["ok"]: return "The timing is not clearly written. Please ask your pharmacist or doctor how to take it."
    unit = o["unit"]
    if o["only_if_needed"]: s = "Take only when needed, as your doctor wrote"
    elif o.get("_pat") and o["slots"]:
        parts = [f"{_amt(v, unit)} {PHRASE[n]}" for n, v in o["slots"]]; s = "Take " + (parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1])
    elif len(o["slots"]) == 1: s = "Take it " + PHRASE[o["slots"][0][0]]
    elif o["per_day"] == 1: s = "Take it once a day, at the same time each day"
    elif o["per_day"] == 2: s = "Take it twice a day, about 12 hours apart"
    elif o["per_day"] == 3: s = "Take it three times a day, spread through the day"
    elif o["per_day"] == 4: s = "Take it four times a day, spread through the day"
    elif o["slots"]: s = "Take it " + PHRASE[o["slots"][0][0]]
    else: s = "Take it as your doctor wrote"
    if dose and not o["only_if_needed"]: s += f" (dose written: {dose})"
    if o["food"]: s += f", {o['food']}"
    if o["duration"]: s += f", for {o['duration']}"
    return s + "."

# ---------------- doctor-written diagnosis abbreviations ----------------
DX = {"urti": "upper respiratory tract infection (a cold, sore throat or similar infection)", "lrti": "lower respiratory tract infection (a chest infection)", "uti": "urinary tract infection",
      "age": "acute gastroenteritis (a stomach infection with loose motions or vomiting)", "gerd": "acid reflux", "htn": "high blood pressure", "dm": "diabetes", "t2dm": "type 2 diabetes", "ckd": "chronic kidney disease",
      "ihd": "heart disease caused by narrowed heart arteries", "cad": "coronary artery disease", "copd": "chronic lung disease", "puo": "fever of unclear cause", "viral fever": "a fever caused by a virus", "ba": "bronchial asthma",
      "av": "allergic or viral illness", "lbp": "lower back pain", "fever": "fever"}
def explain_dx(text):
    t = (text or "").strip()
    if not t: return ""
    parts = [DX.get(w.strip().lower().rstrip(".")) or w.strip() for w in re.split(r"[,;/&+]|\band\b", t) if w.strip()]
    return ", ".join(parts)

# ---------------- build the explained plan ----------------
def analyse(meds):
    """meds: list of dicts {name, strength, form, dose, frequency, duration, instructions, confidence}. -> list of dicts with identification + timing."""
    out = []
    for m in meds:
        entry, how = identify(m.get("name", "")); _, form = clean_name(m.get("name", ""))
        if entry is None:                                           # the AI may have offered other readings of unclear handwriting
            for alt in (m.get("alternatives") or []):
                e2, h2 = identify(alt)
                if e2: entry, how = e2, "approximate"; break
        timing = decode(m.get("frequency", ""), m.get("dose", ""), m.get("duration", ""), m.get("instructions", ""), m.get("form") or form)
        out.append(dict(m, entry=entry, match=how, timing=timing, low=(m.get("confidence") == "low")))
    return out

def duplicates(items):
    seen, dup = {}, []
    for it in items:
        if it["entry"]:
            for ing in it["entry"]["ingredients"]: seen.setdefault(ing, []).append(it["entry"]["name"])
    for ing, names in seen.items():
        if len(set(names)) > 1: dup.append((ing, sorted(set(names))))
    return dup

CATS = {"antibiotic": "an infection caused by bacteria", "pain_fever": "pain or fever", "allergy": "an allergy or cold symptoms", "cough": "cough or chest congestion", "airways": "wheezing or breathing difficulty",
        "acid": "acidity or stomach irritation", "nausea": "nausea or vomiting", "rehydration": "loose motions or dehydration", "diabetes": "diabetes (high blood sugar)", "bp": "high blood pressure",
        "cholesterol": "high cholesterol", "bloodthinner": "heart or blood-clot protection", "thyroid": "a thyroid condition", "steroid": "inflammation or a strong allergic reaction", "vitamin": "a vitamin or mineral shortage or weakness",
        "worms": "a worm infection", "probiotic": "gut health"}
TOPIC = {"antibiotic": "fever", "pain_fever": "fever", "allergy": "cold_cough", "cough": "cold_cough", "airways": "cold_cough", "acid": "acidity", "nausea": "diarrhea", "rehydration": "diarrhea", "diabetes": "diabetes_concern",
         "bp": "bp_concern", "vitamin": "fatigue"}

def likely_reasons(items):
    cats = []
    for it in items:
        if it["entry"] and it["entry"]["cat"] not in cats: cats.append(it["entry"]["cat"])
    return [CATS[c] for c in cats if c in CATS and c not in ("probiotic",)], [c for c in cats]

def schedule(items):
    """Daily timetable: slot -> list of medicine names; plus rows for once-daily, as-needed and unclear."""
    rows = {s: [] for s in SLOTS4 + ["Bedtime"]}; extra = {"Once a day, same time": [], "Only when needed": [], "Timing unclear": []}
    for it in items:
        label = (it["entry"]["name"] if it["entry"] else it.get("name") or "Medicine"); tm = it["timing"]
        if it["low"] and not it["entry"]: extra["Timing unclear"].append(label); continue
        if tm["only_if_needed"]: extra["Only when needed"].append(label)
        elif tm["slots"]:
            for n, _ in tm["slots"]: rows[n].append(label)
        elif tm["per_day"] == 1: extra["Once a day, same time"].append(label)
        else: extra["Timing unclear"].append(label)
    return {k: v for k, v in rows.items() if v}, {k: v for k, v in extra.items() if v}

# ---------------- typed input ----------------
STOP = re.compile(rf"{FR}\s*[-–]\s*{FR}\s*[-–]\s*{FR}|\b(od|bd|bid|tds|tid|qid|hs|sos|prn|after|before|with|x\s*\d|for\s+\d|\d+\s*(days?|d|weeks?))\b", re.I)
def parse_typed(text):
    meds = []
    for line in (text or "").splitlines():
        line = line.strip(" -•*\t")
        if len(line) < 2: continue
        m = STOP.search(line); idx = m.start() if m and m.start() > 0 else len(line)
        name, rest = line[:idx].strip(" ,:-"), line[idx:].strip()
        meds.append(dict(name=name or line, strength="", form="", dose="", frequency=rest, duration="", instructions=rest, confidence="high"))
    return meds


SAMPLE_RX = dict(patient_name="Sample patient", doctor_name="Dr. Sample", date="", diagnosis="URTI", legible=True, notes="Drink plenty of warm fluids and rest. Review after 5 days if not better.",
    medicines=[dict(name="Tab Azithral 500", strength="500 mg", form="tab", dose="", frequency="1-0-0", duration="3 days", instructions="after food", confidence="high"),
               dict(name="Tab Dolo 650", strength="650 mg", form="tab", dose="", frequency="SOS", duration="", instructions="if fever or body pain", confidence="high"),
               dict(name="Tab Cetzine 10", strength="10 mg", form="tab", dose="", frequency="0-0-1", duration="5 days", instructions="", confidence="high"),
               dict(name="Tab Pan-D", strength="", form="tab", dose="", frequency="1-0-0", duration="5 days", instructions="before breakfast", confidence="medium"),
               dict(name="Syp Ambrodil-S", strength="", form="syp", dose="5 ml", frequency="1-1-1", duration="5 days", instructions="after food", confidence="medium")])


RX_LINE = re.compile(r"^\s*(?:\d+[.)]\s*)?(tab|tablet|cap|capsule|syp|syrup|inj|injection|oint|ointment|drops?|susp|gel|cream|sachet|inh)\b", re.I)
def lines_from_raw(raw):
    """If the AI gave readable lines but no medicine list, find the medicine lines ourselves."""
    return parse_typed("\n".join(re.sub(r"^\s*\d+[.)]\s*", "", l) for l in (raw or "").splitlines() if RX_LINE.match(l)))
