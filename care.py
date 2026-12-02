"""Report understanding: severity, body areas, questions, appointment-aware advice, food guides. Rule-based and transparent.
Home care here NEVER names medicines or herbal products; it is lifestyle, food and safety advice only."""
import datetime as dt

# ---------- which body area each test belongs to ----------
AREAS = {
 "kidney": ["Creatinine", "Urea", "Blood urea nitrogen (BUN)", "eGFR", "Uric acid", "Potassium", "Sodium"],
 "anaemia": ["Hemoglobin", "Red blood cell count", "Packed cell volume (hematocrit)", "MCV", "MCH", "MCHC", "Ferritin", "Serum iron"],
 "infection": ["White blood cell count", "Neutrophils", "Lymphocytes", "Eosinophils", "ESR", "CRP"],
 "sugar": ["Fasting blood glucose", "Post-meal / random glucose", "HbA1c"],
 "heart": ["Total cholesterol", "LDL cholesterol", "HDL cholesterol", "Triglycerides", "VLDL cholesterol"],
 "liver": ["ALT (SGPT)", "AST (SGOT)", "Alkaline phosphatase", "GGT", "Total bilirubin", "Albumin", "Total protein"],
 "thyroid": ["TSH", "Free T3", "Free T4"],
 "vitamins": ["Vitamin D", "Vitamin B12", "Calcium"],
 "platelets": ["Platelet count"],
}
TEST_AREA = {n: a for a, names in AREAS.items() for n in names}
ORGAN_AREA = {"Kidney": "kidney", "Heart": "heart", "Diabetes": "sugar"}

# (display name, unit fragments that must match, critical-low, critical-high). Skipped when the unit is unclear.
CRIT = [("Hemoglobin", ["g/dl", "gm/dl", "g%", "gm%"], 7.0, None), ("Potassium", ["meq/l", "mmol/l"], 3.0, 6.0), ("Sodium", ["meq/l", "mmol/l"], 125, 155),
        ("Fasting blood glucose", ["mg/dl"], 54, 300), ("Post-meal / random glucose", ["mg/dl"], 54, 300), ("Creatinine", ["mg/dl"], None, 3.0), ("Platelet count", ["/cumm", "/\u00b5l", "/ul", "/mm3", "/cmm"], 50000, None)]

def _critical(r):
    u = (r.get("unit") or "").lower().replace(" ", "")
    for name, frags, lo, hi in CRIT:
        if r["name"] == name and any(f in u for f in frags):
            if lo is not None and r["value"] <= lo: return True
            if hi is not None and r["value"] >= hi: return True
    return False

def level(r):
    if r["status"] not in ("High", "Low"): return None
    if _critical(r): return "critical"
    if r["status"] == "High" and r.get("hi"): dev = (r["value"] - r["hi"]) / r["hi"]
    elif r["status"] == "Low" and r.get("lo"): dev = (r["lo"] - r["value"]) / r["lo"]
    else: dev = 0.15 if (r.get("hi") or r.get("lo")) else 1.0
    return "slight" if dev < 0.10 else "moderate" if dev < 0.30 else "marked"

HEAD = {
 "SAFE": ("Good news", "Everything I could check looks healthy.", "You do not need to see a doctor because of this report. A regular check-up once a year is a good habit.", "#1F7A4D", "#EAF6EF", "#A9D6BC"),
 "WATCH": ("Mostly fine, with a few things to keep an eye on", "Most results look fine. A few are slightly outside the usual range, which is common and often easy to manage.", "A routine visit to your doctor in the next 2 to 4 weeks is sensible. There is no need to worry.", "#165E83", "#E8F1F6", "#B5D0E0"),
 "DOCTOR_SOON": ("A few results need a doctor's attention", "Some results are clearly outside the usual range. Looking at them early gives you the most options, and many of these are very manageable.", "Please see a doctor within about a week, or sooner if you feel unwell.", "#B7791F", "#FFF7E8", "#E8C98A"),
 "URGENT": ("One result needs prompt attention", "I want to be clear and calm: one value is far enough from the usual range that a doctor should look at it soon.", "Please contact a doctor today. If you cannot reach one, or you feel very unwell, go to the nearest hospital or call 112.", "#C4352B", "#FDECEA", "#F1B8B2"),
 "UNKNOWN": ("I need a doctor's help to read this one", "This report did not show reference ranges next to the values, so I cannot tell whether anything is high or low.", "Please show this report to a doctor, who can read it against the right ranges.", "#165E83", "#E8F1F6", "#B5D0E0")}

def analyze(rows, organ=None):
    """rows: report_reader rows. organ: optional dict(key, title, band, probability) from the risk model."""
    flags = []
    for r in rows:
        lv = level(r)
        if lv: flags.append(dict(r=r, level=lv, area=TEST_AREA.get(r["name"], "general")))
    order = {"critical": 0, "marked": 1, "moderate": 2, "slight": 3}; flags.sort(key=lambda f: order[f["level"]])
    n_ok = sum(r["status"] == "Normal" for r in rows); n_na = sum(r["status"] == "Unknown" for r in rows)
    if any(f["level"] == "critical" for f in flags): sev = "URGENT"
    elif any(f["level"] == "marked" for f in flags) or len(flags) >= 3: sev = "DOCTOR_SOON"
    elif flags: sev = "WATCH"
    elif n_ok: sev = "SAFE"
    else: sev = "UNKNOWN"
    if organ:
        if organ["band"] == "HIGH" and sev in ("SAFE", "WATCH", "UNKNOWN"): sev = "DOCTOR_SOON"
        elif organ["band"] == "ELEVATED" and sev in ("SAFE", "UNKNOWN"): sev = "WATCH"
    areas = []
    for f in flags:
        if f["area"] not in areas: areas.append(f["area"])
    if organ and ORGAN_AREA.get(organ["key"]) and ORGAN_AREA[organ["key"]] not in areas and organ["band"] in ("HIGH", "ELEVATED"): areas.append(ORGAN_AREA[organ["key"]])
    return dict(n=len(rows), n_ok=n_ok, n_na=n_na, flags=flags, severity=sev, areas=areas, organ=organ, good=[r["name"] for r in rows if r["status"] == "Normal"])

# ---------- per-area guidance ----------
def D(title, symptoms, foods, plate, habits, watch, questions):
    return dict(title=title, symptoms=symptoms, foods=foods, plate=plate, habits=habits, watch=watch, questions=questions)
G, A, B, C = "#1F7A4D", "#B7791F", "#165E83", "#D2603F"
GUIDE = {
 "kidney": D("Kidney health", [("Swelling in the feet, legs or face", 0), ("Passing less urine than usual", 0), ("Foamy or dark urine", 0), ("Feeling tired or weak", 0), ("Nausea or poor appetite", 0), ("Itchy skin", 0),
        ("Passing almost no urine", 1), ("Severe breathlessness", 1), ("Confusion or hard to wake", 1)],
        [("Fresh vegetables", 4), ("Rice, roti and millets", 3), ("Fruit in sensible portions", 3), ("Dal, eggs or curd (portion as your doctor advises)", 2), ("Pickles, papad and chips", 1), ("Salty packaged and fast food", 1), ("Colas and packaged juices", 1)],
        [("Vegetables", 40, G), ("Grains", 30, A), ("Protein", 20, B), ("Fruit", 10, C)],
        ["Cook with little salt and avoid adding extra at the table.", "Drink to thirst, and ask your doctor how much fluid is right for you.", "Do not take any tablets, tonics or herbal products on your own, as some can strain the kidneys.", "Keep blood pressure and blood sugar in check, and walk for about 30 minutes if you feel well."],
        ["You pass much less urine than usual", "Swelling that is getting worse", "Breathlessness, nausea that will not settle, or confusion"],
        ["What is causing my kidney results, and are they likely to change?", "Do I need to repeat the test or have a urine test or scan?", "How much water, salt and protein is right for me?"]),
 "anaemia": D("Blood count", [("Feeling tired or weak", 0), ("Dizziness", 0), ("Looking pale", 0), ("Breathless on stairs or walking", 0), ("Heart racing", 0), ("Heavy periods or any bleeding", 0), ("Fainting", 1), ("Chest pain", 1), ("Black or bloody stools", 1)],
        [("Leafy greens like palak and methi", 4), ("Dal, chickpeas and sprouts", 4), ("Dates, raisins and a little jaggery", 3), ("Citrus fruit, amla or guava with meals", 3), ("Eggs, curd or lean meat if you eat them", 3), ("Tea or coffee with meals", 1), ("Fried and processed snacks", 1)],
        [("Vegetables and greens", 40, G), ("Grains", 25, A), ("Dal and protein", 25, B), ("Fruit", 10, C)],
        ["Pair iron-rich foods with a vitamin C food, such as lemon or guava.", "Have tea and coffee between meals, not with them.", "Rest when you feel tired and build up activity slowly."],
        ["Fainting, chest pain or severe breathlessness", "Black or bloody stools, or very heavy bleeding", "A very fast heartbeat that does not settle"],
        ["Why is my blood count low, and could there be a hidden cause?", "Do I need more tests, such as iron or vitamin levels?", "Which foods or changes will help most?"]),
 "infection": D("Infection or inflammation", [("Fever", 0), ("Cough or sore throat", 0), ("Burning while passing urine", 0), ("Body aches", 0), ("Loose motions", 0), ("Breathing difficulty", 1), ("Stiff neck with fever", 1), ("Confusion", 1)],
        [("Water and clear soups", 4), ("Light home-cooked food like khichdi", 4), ("Fresh fruit", 3), ("Curd or buttermilk", 3), ("Oily and spicy food", 1), ("Cold drinks and ice cream while unwell", 1)],
        [("Vegetables", 35, G), ("Grains", 35, A), ("Protein", 20, B), ("Fruit", 10, C)],
        ["Rest well and sleep early.", "Sip fluids through the day, unless your doctor has asked you to limit them.", "Wash hands often and avoid crowded places while unwell."],
        ["Fever for more than 3 days", "Breathing difficulty or chest pain", "Severe headache with a stiff neck, or confusion"],
        ["What is likely causing the infection or inflammation?", "Should any test be repeated after I recover?", "When can I return to work or school?"]),
 "sugar": D("Blood sugar", [("Feeling very thirsty", 0), ("Passing urine often", 0), ("Blurred vision", 0), ("Feeling tired", 0), ("Losing weight without trying", 0), ("Tingling in the feet", 0), ("Wounds that heal slowly", 0), ("Vomiting with drowsiness or confusion", 1)],
        [("Vegetables, especially leafy", 4), ("Millets, brown rice and whole wheat", 3), ("Dal, beans and sprouts", 3), ("A small handful of nuts", 2), ("Whole fruit in small portions", 2), ("Sweets and sugary drinks", 1), ("White bread, maida and bakery items", 1), ("Fruit juice and fried snacks", 1)],
        [("Vegetables", 40, G), ("Whole grains", 25, A), ("Dal and protein", 25, B), ("Fruit", 10, C)],
        ["Walk for 30 minutes on most days, even in short bursts after meals.", "Eat at regular times and do not skip meals.", "Sleep 7 to 8 hours and keep your weight steady.", "Check your feet daily for cuts or sores."],
        ["Extreme thirst with frequent urination", "Vomiting, drowsiness or confusion", "A foot wound that is not healing"],
        ["Do I have diabetes or pre-diabetes, and is a repeat test needed?", "What target should I aim for?", "Which foods and how much activity will help me most?"]),
 "heart": D("Heart and cholesterol", [("Chest discomfort when walking or climbing", 0), ("Breathless on exertion", 0), ("Heart racing or skipping", 0), ("Dizziness", 0), ("Swelling in the legs", 0), ("Chest pain or pressure now", 1), ("Severe breathlessness", 1), ("Fainting", 1)],
        [("Vegetables and salads", 4), ("Oats, whole grains and dal", 4), ("Fruit", 3), ("A small handful of nuts", 3), ("Fish or lean protein", 2), ("Fried food and bakery items", 1), ("Ghee, butter and vanaspati in excess", 1), ("Red or processed meat", 1)],
        [("Vegetables", 40, G), ("Whole grains", 30, A), ("Protein", 20, B), ("Fruit", 10, C)],
        ["Walk briskly for 30 minutes on most days.", "Cut back on fried food and use little oil.", "Avoid smoking and limit alcohol.", "Keep your weight and blood pressure in a healthy range."],
        ["Chest pain or pressure, especially with sweating", "Severe breathlessness", "Fainting"],
        ["What is my heart risk and what should my cholesterol target be?", "Do I need an ECG or other heart tests?", "How can food and exercise lower my numbers?"]),
 "liver": D("Liver health", [("Yellow eyes or skin", 0), ("Dark urine or pale stools", 0), ("Nausea or poor appetite", 0), ("Itchy skin", 0), ("Pain in the upper right belly", 0), ("Swollen belly", 0), ("Vomiting blood", 1), ("Confusion or extreme drowsiness", 1)],
        [("Vegetables and fruit", 4), ("Home-cooked, lightly oiled meals", 4), ("Plenty of water", 4), ("Whole grains", 3), ("Alcohol", 1), ("Fried and oily food", 1), ("Sweets and sugary drinks", 1), ("Herbal or home preparations unless your doctor agrees", 1)],
        [("Vegetables", 40, G), ("Whole grains", 30, A), ("Protein", 20, B), ("Fruit", 10, C)],
        ["Avoid alcohol completely until your doctor has reviewed these results.", "Do not start herbal products or tablets on your own, as some can harm the liver.", "Keep a healthy weight and stay active."],
        ["Yellowing of the eyes or skin", "Vomiting blood or black stools", "Confusion or severe belly pain"],
        ["What is causing the liver results, and is it fatty liver?", "Do I need an ultrasound or more tests?", "Which foods and habits matter most?"]),
 "thyroid": D("Thyroid", [("Feeling tired or sluggish", 0), ("Weight change without trying", 0), ("Feeling very cold or very hot", 0), ("Hair fall or dry skin", 0), ("Constipation", 0), ("Racing heart or trembling", 0)],
        [("Balanced home-cooked meals", 4), ("Vegetables and fruit", 4), ("Dal and protein", 3), ("Iodised salt in normal amounts", 3), ("Crash diets", 1)],
        [("Vegetables", 35, G), ("Grains", 30, A), ("Protein", 25, B), ("Fruit", 10, C)],
        ["Keep regular sleep and meal times.", "Stay active; gentle exercise helps energy and mood.", "Avoid crash diets."],
        ["A very fast heartbeat with sweating and trembling", "Severe tiredness with confusion"],
        ["Is my thyroid under or overactive, and does it need treatment?", "When should the test be repeated?", "Could my thyroid explain how I feel?"]),
 "vitamins": D("Vitamins and minerals", [("Bone or muscle aches", 0), ("Tingling or numbness", 0), ("Feeling tired", 0), ("Mouth ulcers", 0), ("Muscle cramps", 0)],
        [("Milk, curd and paneer", 3), ("Ragi, sesame and leafy greens", 3), ("Eggs, fish or fortified foods if you eat them", 3), ("Sprouts and dal", 3), ("Colas and packaged drinks", 1)],
        [("Vegetables", 35, G), ("Grains", 25, A), ("Dairy and protein", 30, B), ("Fruit", 10, C)],
        ["Get 15 to 20 minutes of morning sunlight on your arms and face, if your doctor agrees.", "Do not start supplements on your own. Ask your doctor which one and how much.", "Include a dairy or fortified food every day."],
        ["Numbness that is spreading", "New weakness or falls", "Bone pain after a minor injury"],
        ["How low is my level and how long will it take to correct?", "Do I need a supplement, and for how long?", "Which foods and sunlight habits will help?"]),
 "platelets": D("Platelets and bleeding", [("Nosebleeds or bleeding gums", 0), ("Easy bruising", 0), ("Fever with a rash", 0), ("Heavy periods", 0), ("Bleeding that will not stop", 1), ("Black stools", 1), ("Severe headache", 1)],
        [("Water and clear soups", 4), ("Fresh fruit and vegetables", 4), ("Light home-cooked meals", 4), ("Alcohol", 1)],
        [("Vegetables", 35, G), ("Grains", 35, A), ("Protein", 20, B), ("Fruit", 10, C)],
        ["Rest and avoid rough activity or contact sports until a doctor has advised you.", "Avoid taking tablets for pain on your own and ask a doctor first.", "Use a soft toothbrush and shave carefully."],
        ["Bleeding that will not stop", "Black stools or vomiting blood", "A severe headache"],
        ["Why is my platelet count off, and could it be a recent infection?", "When should I repeat the test?", "What should I avoid in the meantime?"]),
 "general": D("General health", [("Feeling unwell in a way that worries me", 0), ("Tiredness that is not improving", 0), ("Unplanned weight loss", 0), ("Chest pain or severe breathlessness", 1)],
        [("Vegetables and fruit", 4), ("Whole grains and dal", 4), ("Curd, milk or paneer", 3), ("Nuts and seeds", 2), ("Sweets and sugary drinks", 1), ("Fried and packaged snacks", 1)],
        [("Vegetables", 40, G), ("Grains", 30, A), ("Protein", 20, B), ("Fruit", 10, C)],
        ["Eat a colourful, home-cooked plate and drink water through the day.", "Move for 30 minutes on most days.", "Sleep 7 to 8 hours and keep regular check-ups."],
        ["Chest pain, severe breathlessness or fainting"], ["Is there anything else I should have checked?", "When should I repeat these tests?"]),
}

def guide_for(areas): return [(a, GUIDE[a]) for a in (areas[:2] or ["general"])]

def foods_for(area, an):
    foods = list(GUIDE[area]["foods"])
    if area == "kidney" and any(f["r"]["name"] == "Potassium" and f["r"]["status"] == "High" for f in an["flags"]):
        foods.append(("Large amounts of banana, orange, tomato, potato or coconut water (your potassium was high)", 1))
    return foods

def symptom_options(areas):
    seen, out = set(), []
    for a, g in guide_for(areas):
        for label, urgent in g["symptoms"]:
            if label not in seen: seen.add(label); out.append((label, bool(urgent)))
    return out

def questions_for(an):
    q = []
    for f in an["flags"][:3]:
        q.append(f"Why is my {f['r']['name'].lower()} {'high' if f['r']['status'] == 'High' else 'low'} ({f['r']['value']:g} {f['r']['unit']}), and what could be causing it?".replace("  ", " "))
    for a, g in guide_for(an["areas"]): q += g["questions"][:2]
    q.append("When should I come back for a follow-up?")
    seen, out = set(), []
    for x in q:
        if x not in seen: seen.add(x); out.append(x)
    return out[:8]

def timeline(sev, ap, today=None):
    today = today or dt.date.today(); st = ap.get("status", "none"); d = ap.get("date"); fu = ap.get("followup"); L, prep = [], []
    n = (d - today).days if (st == "booked" and d) else None
    if st == "booked" and n is not None and n < 0: st = "seen"; d = ap["date"]
    if sev == "URGENT":
        L.append("Please contact a doctor today. If you cannot reach one, or you feel very unwell, go to the nearest hospital or call 112.")
        if st == "booked" and n and n > 0: L.append(f"Please do not wait for your appointment on {d:%d %b %Y}. Ask the clinic for an earlier slot, or go to a clinic or emergency department today.")
        if st == "seen": L.append("Tell the doctor you saw about this result today, or return for a review.")
    elif sev == "DOCTOR_SOON":
        if st == "none": L.append("Please book a visit with a doctor within the next few days, about a week at the most.")
        elif st == "booked":
            if n == 0: L.append("Your appointment is today. Please take this report with you.")
            elif n <= 7: L.append(f"Your appointment is in {n} day{'s' if n != 1 else ''}. That timing suits these results.")
            else: L.append(f"Your appointment is in {n} days. Because some results need attention, ask the clinic whether an earlier slot is possible, and do not wait if you feel worse.")
        else:
            L.append("You have already seen a doctor, which is the right step. Please follow the plan your doctor gave you.")
            since = (today - d).days if d else None
            if since is not None and since > 14 and not fu: L.append(f"It has been {since} days since your visit. If you have no follow-up booked, consider arranging one.")
    elif sev == "WATCH":
        if st == "none": L.append("A routine visit in the next 2 to 4 weeks is sensible. There is no need to hurry.")
        elif st == "booked": L.append("Please keep your appointment and show this report to the doctor.")
        else: L.append("Great that you have seen a doctor. Keep following their advice and keep your follow-ups.")
    elif sev == "SAFE":
        L.append({"none": "You do not need to see a doctor because of this report. A regular check-up once a year is a good habit.", "booked": "You can keep your appointment and share this report. It is good news to show.", "seen": "Wonderful. Keep following your doctor's advice."}[st])
    else:
        L.append("Please show this report to a doctor so it can be read against the right ranges.")
    if fu:
        m = (fu - today).days
        L.append(f"Your follow-up is in {m} day{'s' if m != 1 else ''} ({fu:%d %b %Y}). Use the checklist below to prepare." if m >= 0 else "Your follow-up date has passed. Please consider booking a new one.")
    if st == "booked" or (fu and (fu - today).days >= 0):
        prep = ["Bring this report and any earlier reports.", "Write down your symptoms and when they started.", "Make a list of all medicines and supplements you take, with their names.", "Bring the questions listed below.", "Ask whether you need to fast or avoid anything before any new test."]
    return L, prep

def build_plan(an, urgent_symptoms, ap, today=None):
    sev = "URGENT" if urgent_symptoms else an["severity"]
    steps, prep = timeline(sev, ap, today)
    if urgent_symptoms: steps.insert(0, "You told me about a symptom that can be serious. Please call 112 or go to the nearest hospital now, and do not wait for an appointment.")
    habits = []; watch = []
    for a, g in guide_for(an["areas"]):
        habits += g["habits"]; watch += g["watch"]
    habits += ["Do not start any new tablets, tonics or herbal products on your own while you wait.", "Keep a simple diary of how you feel, to share with your doctor."]
    dedupe = lambda xs: list(dict.fromkeys(xs)); ai = an.get("ai"); qs = questions_for(an)
    if ai: habits = ai["lifestyle"][:6] + habits; watch = ai["warn"] + watch; qs = ai["questions"] + qs
    return dict(severity=sev, steps=steps, prep=prep, habits=dedupe(habits)[:9], watch=dedupe(watch)[:6], questions=dedupe(qs)[:8])


ORDER = {"UNKNOWN": 0, "SAFE": 1, "WATCH": 2, "DOCTOR_SOON": 3, "URGENT": 4}
AI_SEV = {"safe": "SAFE", "watch": "WATCH", "doctor_soon": "DOCTOR_SOON", "urgent": "URGENT"}

def make_analysis(rows, text=""):
    return analyze(rows)

def merge_ai(an, ai):
    """Attach the AI's plain-language reading. The AI can raise the level but never lower what the rules found."""
    an = dict(an); an["ai"] = ai
    if ai:
        a = AI_SEV.get(ai["overall"], "WATCH")
        an["severity"] = a if an["severity"] == "UNKNOWN" else max(an["severity"], a, key=ORDER.get)
    return an
