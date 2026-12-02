"""Runtime for the trained ML entity linkers (models/linkers.joblib, built by ml/train_linkers.py).
Hybrid decision: LogReg char-n-gram probability >= 0.5 -> accept; otherwise a strict fuzzy match (>= 0.85); otherwise 'unsure'.
Returns (canonical_name | None, confidence 0-1, route) and NEVER guesses below the thresholds: unsure items are shown to the user for confirmation."""
import os, re, difflib, joblib
HERE = os.path.dirname(os.path.abspath(__file__)); _M = None
ML_THR = 0.5; AUTO_THR = 0.8          # >= AUTO_THR counts as 'confident'; between ML_THR and AUTO_THR is shown as 'please confirm'

def _models():
    global _M
    if _M is None:
        p = os.path.join(HERE, "models", "linkers.joblib")
        _M = joblib.load(p) if os.path.exists(p) else {}
    return _M

def available(): return bool(_models())

def _clean_test(s): return re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9)]+$", "", s or "").strip()

RULES = {"test": dict(thr=0.5, margin=0.15, fuzzy=0.85, sim=0.50), "drug": dict(thr=0.8, margin=0.25, fuzzy=0.90, sim=0.62)}   # drugs are stricter: look-alike names are dangerous

def link(kind, text, lexicon):
    """kind 'test'|'drug'. lexicon: dict alias->canonical used for the fuzzy fallback. -> (canonical|None, conf, route)"""
    rl = RULES[kind]
    t = _clean_test(text) if kind == "test" else (text or "")
    if len(t.strip()) < 2: return None, 0.0, "empty"
    m = _models().get(kind)
    if m is not None:
        P = m.predict_proba([t])[0]; order = P.argsort()[::-1]; i = int(order[0]); c, p = m.classes_[i], float(P[i]); p2 = float(P[order[1]]) if len(order) > 1 else 0.0
        if p >= rl["thr"] and (p - p2) >= rl["margin"]:
            if c == "OTHER": return None, p, "ml-other"
            # out-of-distribution guard: a closed-set classifier can be confidently wrong on unseen words, so the text must ALSO look like a known name of that class
            low = re.sub(r"[^a-z0-9+ ]", "", t.lower()).strip(); sim = max((difflib.SequenceMatcher(None, low, a).ratio() for a, cn in lexicon.items() if cn == c), default=0.0)
            if sim >= rl["sim"]: return c, p, "ml"
    low = re.sub(r"[^a-z0-9+ ]", "", t.lower()).strip(); b = difflib.get_close_matches(low, list(lexicon), n=1, cutoff=rl["fuzzy"])
    if b: return lexicon[b[0]], difflib.SequenceMatcher(None, low, b[0]).ratio(), "fuzzy"
    return None, (float(P[i]) if m is not None else 0.0), "unsure"

def confidence_label(conf, route):
    if route in ("unsure", "empty"): return "unsure"
    return "confident" if (conf >= AUTO_THR) else "confirm"
