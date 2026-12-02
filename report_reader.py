"""Universal lab-report reader: any text-based PDF -> tests, values, printed reference ranges, High/Low flags, plain-language meaning.
Flags use ONLY the range printed on the report (units and ranges differ between labs). Scanned images need OCR and are not supported."""
import re, pymupdf

# (display name, aliases, what it measures, if high, if low)
D = [
 ("Hemoglobin", ["hemoglobin", "haemoglobin", "hb"], "Carries oxygen in red blood cells.", "Can occur with dehydration, smoking, living at altitude or some blood conditions.", "Low levels mean anaemia. Common causes are iron or vitamin deficiency, blood loss or long-term illness."),
 ("Red blood cell count", ["rbc count", "total rbc", "red blood cell count", "red blood cells", "rbc"], "The number of red blood cells.", "Can occur with dehydration or low oxygen levels.", "Often goes together with anaemia."),
 ("White blood cell count", ["total leucocyte count", "total leukocyte count", "white blood cell count", "wbc count", "leucocyte count", "total wbc count", "total count", "tlc", "wbc"], "White cells help fight infection.", "Often seen with infection or inflammation, and after stress or some medicines.", "Can follow viral infections or some medicines. Persistently low counts need review."),
 ("Platelet count", ["platelet count", "platelets", "plt"], "Platelets help blood to clot.", "Can occur after infection, with inflammation or iron deficiency.", "Can occur with viral infections such as dengue or with some medicines. A doctor should review low counts promptly."),
 ("Packed cell volume (hematocrit)", ["packed cell volume", "hematocrit", "haematocrit", "pcv", "hct"], "The share of blood made up of red cells.", "Can occur with dehydration.", "Often goes together with anaemia."),
 ("MCV", ["mcv", "mean corpuscular volume"], "Average size of red blood cells.", "Large cells can go with vitamin B12 or folate deficiency.", "Small cells often go with iron deficiency or thalassaemia trait."),
 ("MCH", ["mch"], "Average haemoglobin in each red cell.", "Can go with large red cells.", "Often goes with iron deficiency."),
 ("MCHC", ["mchc"], "Haemoglobin concentration in red cells.", "Rarely significant on its own.", "Often goes with iron deficiency."),
 ("Neutrophils", ["neutrophils", "neutrophil"], "A white cell type that fights bacteria.", "Often rises with bacterial infection or stress.", "Can follow viral infection or some medicines."),
 ("Lymphocytes", ["lymphocytes", "lymphocyte"], "A white cell type that fights viruses.", "Often rises with viral infections.", "Can occur with stress, steroids or some infections."),
 ("Eosinophils", ["eosinophils", "eosinophil"], "A white cell type linked to allergy and parasites.", "Often seen with allergy, asthma or parasite infection.", "Usually not significant."),
 ("ESR", ["esr", "erythrocyte sedimentation rate"], "A general marker of inflammation.", "Non-specific; rises with infection, inflammation and anaemia.", "Usually not significant."),
 ("CRP", ["c-reactive protein", "crp"], "A marker of inflammation or infection.", "Suggests inflammation or infection; the cause needs clinical review.", "Usually not significant."),
 ("Fasting blood glucose", ["fasting blood sugar", "fasting glucose", "glucose fasting", "blood sugar fasting", "fbs", "fbg"], "Blood sugar after at least 8 hours without food.", "Persistently high values can point to prediabetes or diabetes, which needs confirmation by a doctor.", "Low values can cause shakiness or sweating and need review."),
 ("Post-meal / random glucose", ["post prandial", "postprandial", "pp blood sugar", "random blood sugar", "random glucose", "blood glucose", "ppbs", "rbs", "glucose"], "Blood sugar after a meal or at a random time.", "High values can point to diabetes, which needs confirmation by a doctor.", "Low values can cause shakiness or sweating and need review."),
 ("HbA1c", ["hba1c", "glycosylated hemoglobin", "glycated haemoglobin", "glycated hemoglobin"], "Average blood sugar over about 3 months.", "Higher values suggest raised average blood sugar; diagnosis needs a doctor.", "Rarely significant on its own."),
 ("Creatinine", ["serum creatinine", "creatinine"], "A waste product filtered by the kidneys.", "Can mean the kidneys are filtering less, or dehydration; a doctor will usually repeat it and check eGFR.", "Can occur with low muscle mass; usually not a concern."),
 ("Urea", ["blood urea", "urea"], "A waste product from protein breakdown, cleared by the kidneys.", "Can go with dehydration, high protein intake or reduced kidney function.", "Can occur with low protein intake or liver disease."),
 ("Blood urea nitrogen (BUN)", ["blood urea nitrogen", "bun"], "Urea measured as nitrogen.", "Can go with dehydration or reduced kidney function.", "Usually not significant."),
 ("Uric acid", ["uric acid"], "A waste product that can form crystals in joints.", "Can be linked to gout or kidney stones.", "Usually not significant."),
 ("eGFR", ["egfr", "estimated gfr", "glomerular filtration rate"], "An estimate of how well the kidneys filter blood.", "Usually not a concern.", "Lower values mean reduced kidney filtering; it needs repeat testing and review."),
 ("Sodium", ["sodium", "na+"], "A salt that balances body fluids.", "Often dehydration.", "Can occur with some medicines, fluid overload or illness; needs review if very low."),
 ("Potassium", ["potassium", "k+"], "A mineral important for heart and muscles.", "High potassium can affect heart rhythm; a doctor should review it promptly.", "Low potassium can cause weakness or cramps; it needs review."),
 ("Chloride", ["chloride", "cl-"], "A salt that helps balance body fluids.", "Often goes with dehydration.", "Can follow vomiting or some medicines."),
 ("Calcium", ["serum calcium", "calcium"], "A mineral for bones, nerves and muscles.", "Can be linked to vitamin D, parathyroid or other conditions.", "Can be linked to low vitamin D or albumin."),
 ("Total cholesterol", ["total cholesterol", "cholesterol"], "All cholesterol in the blood.", "Raises long-term heart and blood vessel risk.", "Usually not a concern."),
 ("LDL cholesterol", ["ldl cholesterol", "ldl"], "Often called 'bad' cholesterol.", "Raises long-term heart and blood vessel risk.", "Usually not a concern."),
 ("HDL cholesterol", ["hdl cholesterol", "hdl"], "Often called 'good' cholesterol.", "Higher HDL is generally protective.", "Low HDL is linked with higher heart risk."),
 ("Triglycerides", ["triglycerides", "triglyceride"], "A type of fat in the blood.", "Raised by sugary or fatty food, alcohol and diabetes; raises heart risk.", "Usually not a concern."),
 ("VLDL cholesterol", ["vldl cholesterol", "vldl"], "A fat-carrying particle linked to triglycerides.", "Often goes with high triglycerides.", "Usually not a concern."),
 ("ALT (SGPT)", ["alt (sgpt)", "alt", "sgpt", "alanine aminotransferase"], "A liver enzyme.", "Can rise with fatty liver, hepatitis, alcohol or some medicines.", "Usually not significant."),
 ("AST (SGOT)", ["ast (sgot)", "ast", "sgot", "aspartate aminotransferase"], "An enzyme found in liver and muscle.", "Can rise with liver conditions, alcohol or muscle injury.", "Usually not significant."),
 ("Alkaline phosphatase", ["alkaline phosphatase", "alp"], "An enzyme from liver and bone.", "Can be linked to liver, bile duct or bone conditions.", "Usually not significant."),
 ("GGT", ["gamma gt", "ggt"], "A liver and bile duct enzyme.", "Often rises with alcohol, fatty liver or some medicines.", "Usually not significant."),
 ("Total bilirubin", ["total bilirubin", "bilirubin"], "A yellow pigment processed by the liver.", "High levels can cause jaundice and need review.", "Usually not significant."),
 ("Albumin", ["serum albumin", "albumin"], "A main blood protein made by the liver.", "Often dehydration.", "Can go with liver or kidney disease, or poor nutrition."),
 ("Total protein", ["total protein"], "All proteins in the blood.", "Often dehydration or chronic inflammation.", "Can go with liver or kidney disease, or poor nutrition."),
 ("TSH", ["tsh", "thyroid stimulating hormone"], "Signals the thyroid gland.", "High TSH often means an underactive thyroid.", "Low TSH often means an overactive thyroid."),
 ("Free T3", ["free t3", "ft3", "t3"], "An active thyroid hormone.", "Can go with an overactive thyroid.", "Can go with an underactive thyroid."),
 ("Free T4", ["free t4", "ft4", "t4"], "The main thyroid hormone.", "Can go with an overactive thyroid.", "Can go with an underactive thyroid."),
 ("Vitamin D", ["25-oh vitamin d", "vitamin d", "25 hydroxy vitamin d"], "Needed for bones and muscles.", "Very high levels usually come from excess supplements.", "Low vitamin D is common and can affect bones and muscles."),
 ("Vitamin B12", ["vitamin b12", "b12", "cyanocobalamin"], "Needed for nerves and red blood cells.", "Usually not a concern.", "Low levels can cause tiredness, tingling and anaemia."),
 ("Ferritin", ["ferritin"], "Reflects the body's iron stores.", "Can rise with inflammation or iron overload.", "Low ferritin means low iron stores."),
 ("Serum iron", ["serum iron", "iron"], "Iron circulating in the blood.", "Can follow iron supplements.", "Often goes with iron deficiency."),
]
ALIAS = sorted([(a, i) for i, d in enumerate(D) for a in d[1]], key=lambda x: -len(x[0]))
ALIAS_RX = [(re.compile(r"(?<![a-z0-9])" + re.escape(a) + r"(?![a-z0-9])", re.I), i) for a, i in ALIAS]
ROW = re.compile(r"^\s*([A-Za-z][A-Za-z0-9 ()/%.,'&+\-]*?)\s*[:\-]?\s+([<>]?\s?\d[\d,]*\.?\d*)\s*(.*)$")
RANGE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:-|\u2013|to)\s*(\d+(?:\.\d+)?)", re.I)
ONE = re.compile(r"([<>\u2264\u2265])\s*=?\s*(\d+(?:\.\d+)?)")
UNIT = re.compile(r"^((?:10\^?\d+\s*/\s*)?[A-Za-z\u00b5%/][A-Za-z0-9\u00b5%/\.\^\*]*)")
FLAG = re.compile(r"(?:^|\s)(H|L|HIGH|LOW|High|Low)\s*\*?\s*$")
SKIP = re.compile(r"^(page|age|sex|gender|date|time|sample|patient|ref|phone|mobile|id|report|barcode|reg|lab|dr|collected|received|registered)\b", re.I)

def known(name):
    if re.search(r"\burine\b|\burinary\b|\bur\b", name, re.I): return None          # e.g. urine albumin is not serum albumin
    for rx, i in ALIAS_RX:
        if rx.search(name): return D[i]
    return None

PUA = re.compile(r"[\uf020-\uf0ff]")
def fix_pua(s):
    """'Print to PDF' files from Windows store letters as private-use codes (U+F041 for 'A'); map them back to normal characters."""
    return PUA.sub(lambda m: chr(ord(m.group()) - 0xF000), s or "")

def rows_from_pdf(b):
    out = []
    with pymupdf.open(stream=b, filetype="pdf") as doc:
        for pg in doc:
            ws = sorted(pg.get_text("words"), key=lambda w: ((w[1] + w[3]) / 2, w[0])); rows, cur, cy = [], [], None
            for w in ws:
                yc = (w[1] + w[3]) / 2
                if cy is None or abs(yc - cy) <= 3.5: cur.append(w); cy = yc if cy is None else (cy + yc) / 2
                else: rows.append(cur); cur, cy = [w], yc
            if cur: rows.append(cur)
            for r in rows:
                r = sorted(r, key=lambda w: w[0]); s = fix_pua(r[0][4])
                for p, w in zip(r, r[1:]): s += ("   " if w[0] - p[2] > 14 else " ") + fix_pua(w[4])
                out.append(s)
    return out

UNIT_END = re.compile(r"(?:mg/d?l|g/d?l|mg/l|u/l|iu/l|miu/l|mmol/l|ng/d?l|ng/ml|pg/ml|\u00b5?iu/ml|meq/l|/cumm|/\u00b5l|%|fl|pg)\s*$", re.I)

def parse_row(line):
    m = ROW.match(line)
    if not m: return None
    name, val, rest = m.group(1).strip(" :-"), m.group(2).replace(" ", "").replace(",", ""), m.group(3).strip()
    if len(name) < 2 or SKIP.match(name): return None
    if UNIT_END.search(name): return None                      # 'GLUCOSE mg/dL 70 - 100': the unit comes before the number, so this is a pending test showing only its reference limit, not a result
    try: v = float(val.lstrip("<>"))
    except ValueError: return None
    lo = hi = None; op = ""
    rm = RANGE.search(rest)
    if rm: lo, hi = float(rm.group(1)), float(rm.group(2))
    elif (om := ONE.search(rest)): op, lim = om.group(1), float(om.group(2)); lo, hi = (lim, None) if op in (">", "\u2265") else (None, lim)
    if lo is not None and hi is not None and hi <= lo: lo = hi = None          # unusable range such as '0 - 0'
    kn = known(name)
    if kn is None and lo is None and hi is None: return None
    um = UNIT.match(rest); unit = um.group(1) if um and not RANGE.fullmatch(um.group(1)) else ""
    fm = FLAG.search(rest); printed = {"H": "High", "HIGH": "High", "High": "High", "L": "Low", "LOW": "Low", "Low": "Low"}.get(fm.group(1)) if fm else None
    if val[0] in "<>": status = printed or "Unknown"
    elif lo is not None and v < lo: status = "Low"
    elif hi is not None and v > hi: status = "High"
    elif lo is not None or hi is not None: status = "Normal"
    else: status = printed or "Unknown"
    if op in ("<", "\u2264") and hi is not None and v > hi and op == "<": status = "High"
    return dict(raw=name, name=kn[0] if kn else name, value=v, unit=unit, lo=lo, hi=hi, status=status, known=kn)

def read_pdf(b):
    seen, rows = set(), []
    for line in rows_from_pdf(b):
        r = parse_row(line)
        if r and r["name"] not in seen: seen.add(r["name"]); rows.append(r)
    return rows

def meaning(r):
    k = r["known"]
    if not k: return ""
    if r["status"] == "High": return k[3]
    if r["status"] == "Low": return k[4]
    return ""


def make_row(raw, value, unit="", lo=None, hi=None, flag=""):
    """Row from values read by AI (scanned reports/photos). Same status logic as parse_row."""
    if lo is not None and hi is not None and hi <= lo: lo = hi = None
    kn = known(raw); printed = {"H": "High", "L": "Low"}.get((flag or "").upper())
    if lo is not None and value < lo: status = "Low"
    elif hi is not None and value > hi: status = "High"
    elif lo is not None or hi is not None: status = "Normal"
    else: status = printed or "Unknown"
    return dict(raw=raw, name=kn[0] if kn else raw, value=float(value), unit=unit or "", lo=lo, hi=hi, status=status, known=kn)


def pdf_text(b):
    """Plain text of a PDF with table rows kept together (best for the AI to read)."""
    try: t = "\n".join(rows_from_pdf(b))
    except Exception: t = ""
    if t.strip(): return t
    with pymupdf.open(stream=b, filetype="pdf") as d: return fix_pua("\n".join(p.get_text() for p in d))
