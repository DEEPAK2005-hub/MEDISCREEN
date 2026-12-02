"""Lab-report PDF -> structured values. Regex per feature alias, organ router with confidence, patient metadata."""
import re, pymupdf
from schema import ORGANS, KEYWORDS

NUM = r"(-?\d[\d,]*\.?\d*)"
POS = {"yes","present","abnormal","poor","positive"}; NEG = {"no","absent","notpresent","not present","normal","good","negative"}

def pdf_text(file_bytes):
    with pymupdf.open(stream=file_bytes, filetype="pdf") as d: return "\n".join(p.get_text() for p in d)

def route_organ(text):
    t = text.lower(); scores = {}
    for organ, groups in KEYWORDS.items():
        scores[organ] = sum(w for w, kws in groups.items() for k in kws if k in t)
    ranked = sorted(scores.items(), key=lambda kv: -kv[1]); top, second = ranked[0], ranked[1]
    confident = top[1] >= 3 and top[1] >= second[1] + 2
    return top[0], scores, confident

def _alias_rx(alias):
    a = re.escape(alias).replace(r"\ ", r"\s+")
    guard = r"(?<!urine\s)" if alias in ("glucose","sugar","blood glucose") else ""
    return rf"(?i){guard}\b{a}\b\s*(?:\([^)]*\))?\s*[:=\-]?\s*"

def extract(text, organ):
    schema = ORGANS[organ]["schema"]; t = re.sub(r"[ \t]+", " ", text); found = {}
    for f, spec in schema.items():
        for alias in sorted(spec["aliases"], key=len, reverse=True):
            pre = _alias_rx(alias)
            if spec["kind"] == "num":
                if f in ("bp","blood_pressure","resting_bp") and (m := re.search(pre + r"(\d{2,3})\s*/\s*(\d{2,3})", t)):
                    found[f] = float(m.group(1 if f == "resting_bp" else 2)); break      # systolic for heart, diastolic otherwise
                if (m := re.search(pre + NUM, t)):
                    found[f] = float(m.group(1).replace(",", "")); break
            elif spec["kind"] == "bin":
                if (m := re.search(pre + r"([a-z ]{2,12})", t)):
                    w = m.group(1).strip().lower().split("\n")[0]
                    if w in POS or w.split()[0] in POS: found[f] = 1.0; break
                    if w in NEG or w.split()[0] in NEG: found[f] = 0.0; break
                if f == "fasting_sugar" and (m := re.search(r"(?i)fasting\s+(?:blood\s+)?(?:sugar|glucose)\s*[:=\-]?\s*" + NUM, t)):
                    found[f] = 1.0 if float(m.group(1)) > 120 else 0.0; break
    if "sex" in schema:
        if (m := re.search(r"(?i)(?:sex|gender)\s*[:=\-]?\s*(male|female)\b", t)) or (m := re.search(r"(?i)\d+\s*y\w*\s*/\s*(male|female)\b", t)):
            found["sex"] = 1.0 if m.group(1).lower() == "male" else 0.0
    if "age" in schema and "age" not in found and (m := re.search(r"(?i)\bage\b\s*(?:/\s*gender)?\s*[:=\-]?\s*(\d{1,3})", t)): found["age"] = float(m.group(1))
    if "age" in schema and (m := re.search(r"(?i)\bage\b\s*(?:/\s*gender)?\s*[:=\-]?\s*(\d{1,3})", t)): found["age"] = float(m.group(1))
    return {k: v for k, v in found.items() if 0 <= v <= 1e5 or k == "oldpeak"}

def meta(text):
    g = lambda rx: (m.group(1).strip() if (m := re.search(rx, text, re.I)) else None)
    return dict(name=g(r"Patient Name\s*:?\s*\n?\s*([A-Za-z .]+)") or "Not found", sample_id=g(r"Sample ID\s*:?\s*\n?\s*([\w\-]+)") or "Not found")

def parse_report(file_bytes):
    text = pdf_text(file_bytes); organ, scores, confident = route_organ(text)
    return dict(text=text, organ=organ, scores=scores, router_confident=confident, values=extract(text, organ), meta=meta(text))
