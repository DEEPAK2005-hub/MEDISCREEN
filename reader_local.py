"""Local report reader (no outside AI): image/scan -> OCR lines -> ML test-name linking -> number recovery -> rows for report_reader/care.
Every row carries `check` = why the user should confirm it (low OCR confidence, uncertain name, implausible vs printed range)."""
import re
import report_reader as RR, linkers
import ocr_local as O

# physiologically possible values per test (union of intervals covers the usual unit conventions); used to catch OCR digit/decimal errors
PLAUS = {"Hemoglobin": [(2, 25)], "Red blood cell count": [(1, 9)], "White blood cell count": [(0.3, 200), (300, 200000)], "Platelet count": [(0.1, 12), (10, 1500), (10000, 1500000)],
 "Packed cell volume (hematocrit)": [(10, 70)], "MCV": [(50, 150)], "MCH": [(10, 50)], "MCHC": [(20, 45)], "Neutrophils": [(0, 100)], "Lymphocytes": [(0, 100)], "Eosinophils": [(0, 50)], "ESR": [(0, 150)],
 "CRP": [(0, 500)], "Fasting blood glucose": [(20, 1000)], "Post-meal / random glucose": [(20, 1000)], "HbA1c": [(3, 20)], "Creatinine": [(0.1, 25)], "Urea": [(3, 400)], "Blood urea nitrogen (BUN)": [(2, 200)],
 "Uric acid": [(0.5, 20)], "eGFR": [(1, 200)], "Sodium": [(100, 180)], "Potassium": [(1.5, 9)], "Chloride": [(70, 130)], "Calcium": [(4, 16)], "Total cholesterol": [(50, 600)], "LDL cholesterol": [(10, 500)],
 "HDL cholesterol": [(5, 150)], "Triglycerides": [(20, 3000)], "VLDL cholesterol": [(2, 200)], "ALT (SGPT)": [(1, 5000)], "AST (SGOT)": [(1, 5000)], "Alkaline phosphatase": [(10, 3000)], "GGT": [(1, 3000)],
 "Total bilirubin": [(0.05, 40)], "Albumin": [(1, 7)], "Total protein": [(2, 12)], "TSH": [(0.001, 150)], "Free T3": [(0.3, 20)], "Free T4": [(0.1, 10)], "Vitamin D": [(1, 200)], "Vitamin B12": [(50, 3000)],
 "Ferritin": [(1, 5000)], "Serum iron": [(5, 500)]}
def plausible(name, v): return any(a <= v <= b for a, b in PLAUS.get(name, [(-1e18, 1e18)]))
def repair_decimal(name, v):
    """Lost decimal points are the commonest OCR error (789 for 78.9). Returns the only plausible /10 or /100 reading, else None."""
    c = [v / d for d in (10, 100) if plausible(name, v / d)]
    return c[0] if len(c) == 1 else None

_LEX = None
def lexicon():
    global _LEX
    if _LEX is None: _LEX = {a: RR.D[i][0] for a, i in RR.ALIAS}
    return _LEX

NUM = re.compile(r"[<>]?\s?\d[\d,]*\.?\d*")
def _split(line):
    """name = leading words up to the first number; rest = everything after."""
    m = NUM.search(line)
    if not m: return line.strip(), ""
    return line[:m.start()].strip(" :-.|"), line[m.start():].strip()

def _refine_rest(img, line, name_words):
    """Re-read the right-hand side of a row with a digits-only whitelist (recovers values the full-page pass garbled)."""
    if img is None or not line.get("words"): return ""
    ws = line["words"]; x0 = ws[min(name_words, len(ws) - 1)]["x"] - 6 if name_words < len(ws) else max(w["x"] + w["w"] for w in ws)
    return O.reocr_digits(img, x0, min(w["y"] for w in ws), max(w["y"] + w["h"] for w in ws))

def rows_from_ocr(res):
    rows, seen = [], set(); lex = lexicon(); img = res.get("_img")
    for ln in res["lines"]:
        text = ln["text"]; name, rest = _split(text)
        if len(re.sub(r"[^A-Za-z]", "", name)) < 2: continue
        canon, conf, route = linkers.link("test", name, lex)
        if canon is None: continue                                    # not a test we know: ignored, never guessed
        nameN = len(name.split()); num_ws = [w for w in ln.get("words", []) if re.search(r"\d", w["text"])]
        if not num_ws and conf < 0.9: continue                       # header-like line with no number: not a result row
        low_num = (not num_ws) or min((w["conf"] for w in num_ws), default=0) < 0.75
        if low_num:
            alt = _refine_rest(img, ln, nameN)
            if alt and NUM.search(alt): rest = alt + (" " + RR.RANGE.search(rest).group(0) if RR.RANGE.search(rest) and not RR.RANGE.search(alt) else "")
        # build a clean row text using a known alias so printed range / flag logic in report_reader is reused
        alias = next(a for a, c in lex.items() if c == canon)
        r = RR.parse_row(f"{alias} {rest}")
        if r is None or canon in seen: continue
        why = []
        if not plausible(canon, r["value"]):
            fixed = repair_decimal(canon, r["value"])
            if fixed is not None: why.append(f"decimal point may be missing: read {r['value']:g}, using {fixed:g}"); r = RR.make_row(r["raw"], fixed, r["unit"], r["lo"], r["hi"], "")
            else: why.append(f"value {r['value']:g} is not possible for {canon} (OCR error): excluded until you fix it"); r["exclude"] = True
        if r.get("exclude") and canon in seen: continue
        if not r.get("exclude"): seen.add(canon)
        if linkers.confidence_label(conf, route) != "confident": why.append(f"test name read as '{name}' (match {conf*100:.0f}%)")
        if low_num: why.append("number was hard to read")
        if r["hi"] is not None and r["value"] > 10 * r["hi"]: why.append("value is far above the printed range (possible misread)")
        if r["lo"] and r["value"] < r["lo"] / 10: why.append("value is far below the printed range (possible misread)")
        r.update(ocr_name=name, link_conf=round(conf, 3), link_route=route, check="; ".join(why)); rows.append(r)
    return rows

def read_report_file(data, name=""):
    """-> dict(rows, text, mean_conf, legible, note, source)"""
    if (name or "").lower().endswith(".pdf") or data[:4] == b"%PDF":
        try:
            rows = RR.read_pdf(data); text = RR.pdf_text(data)
        except Exception: rows, text = [], ""
        if rows: return dict(rows=rows, text=text, mean_conf=1.0, legible=True, note="", source="pdf")      # text layer gave results; otherwise fall through to OCR of the page images
        import ocr_local
        pages = ocr_local.read_pdf_pages(data)                       # every page is read (a lab report is often several pages), then the rows are merged
        if not pages: return dict(rows=[], text="", mean_conf=0.0, legible=False, note="No readable page in this PDF.", source="ocr")
        rows, seen = [], set()
        for pg in pages:
            for r in (rows_from_ocr(pg) if pg["lines"] else []):
                if r["name"] not in seen: seen.add(r["name"]); rows.append(r)
        text = "\n".join(p["text"] for p in pages); mean = sum(p["mean_conf"] for p in pages) / len(pages); leg = all(p["legible"] for p in pages)
        return dict(rows=rows, text=text, mean_conf=mean, legible=leg, note="" if (rows or leg) else O.HAND_NOTE, source="ocr")
    res = O.read_image(data)
    rows = rows_from_ocr(res) if res["lines"] else []
    return dict(rows=rows, text=res["text"], mean_conf=res["mean_conf"], legible=res["legible"], note=res["note"], source="ocr")
