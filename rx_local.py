"""Local prescription reader (no outside AI): OCR -> medicine lines -> ML medicine linking (strict thresholds) -> editable list.
Handwriting is detected and refused honestly: Tesseract is trained on printed text. Unknown medicines are kept as typed text and are NEVER explained from guesswork."""
import re
import ocr_local as O, linkers, meds as D

_LEX = None
def lexicon():
    global _LEX
    if _LEX is None: _LEX = {a: e["name"] for a, e in D.ALIAS.items()}
    return _LEX

DX = re.compile(r"\b(?:dx|diagnosis|c/o|complaint)s?\s*[:\-]\s*(.+)", re.I)
ADV = re.compile(r"\b(?:advice|adv|note)s?\s*[:\-]\s*(.+)", re.I)
PRE = re.compile(r"^\s*(?:\d{1,2}\s*[.)]|[-•*])\s*")

def _is_med_line(text):
    t = PRE.sub("", text)
    if D.RX_LINE.match(t): return True
    if D.STOP.search(t) and re.search(r"[A-Za-z]{3,}", t):
        head = D.clean_name(re.split(D.STOP.pattern, t, maxsplit=1, flags=re.I)[0])[0]
        c, conf, route = linkers.link("drug", head, lexicon()); return c is not None
    return False

def read_prescription_file(data, name=""):
    """-> dict(patient_name, doctor_name, date, diagnosis, medicines, notes, legible, raw_text, note, mean_conf)"""
    pages = O.read_pdf_pages(data) if ((name or "").lower().endswith(".pdf") or data[:4] == b"%PDF") else [O.read_image(data)]
    lines = [l for p in pages for l in p["lines"]]; text = "\n".join(l["text"] for l in lines)
    mean = sum(p["mean_conf"] for p in pages) / max(1, len(pages)); legible = all(p["legible"] for p in pages) if pages else False
    dx = next((m.group(1).strip() for l in lines if (m := DX.search(l["text"]))), ""); notes = " ".join(m.group(1).strip() for l in lines if (m := ADV.search(l["text"])))
    meds = []
    for l in lines:
        t = l["text"].strip()
        if not t or not _is_med_line(t): continue
        parsed = D.parse_typed(PRE.sub("", t))
        if not parsed: continue                       # a line like "1. -" leaves nothing to parse
        m = parsed[0]; ent, how = D.identify(m["name"])
        m["confidence"] = "high" if (how == "exact" and l["conf"] >= 0.75) else "medium" if how in ("exact", "approximate") else "low"
        m["ocr_conf"] = round(l["conf"], 2); meds.append(m)
    note = O.HAND_NOTE if (not legible and not meds) else ""
    return dict(patient_name="", doctor_name="", date="", diagnosis=dx, medicines=meds, notes=notes, legible=legible, raw_text=text, note=note, mean_conf=mean)
