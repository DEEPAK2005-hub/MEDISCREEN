"""Symptom understanding model (runs locally, no outside AI).
Free text -> clauses -> negation filter -> char+word TF-IDF + logistic regression -> topics with probabilities, or an honest 'not covered' / 'unsure'.
Trained by ml/train_symptoms.py on the hand-written knowledge base in ml/symptom_data.py (not patient records)."""
import os, re, random, joblib
HERE = os.path.dirname(os.path.abspath(__file__)); PATH = os.path.join(HERE, "models", "symptoms.joblib")
SPLIT = re.compile(r"[,;.\n]+|\b(?:and|but|also|plus|along with|with|aur|lekin)\b", re.I)
NEG = re.compile(r"\b(no|not|without|nothing|never|nahi|nahin|dont|don't|do not|doesn't|didn't|haven't|hasn't)\b(?!\s+(?:able|coming|going|fall|stop|won|pass|clear|get|sure))", re.I)
NEGW = 4   # a negation word negates the next few words only
DURATION = re.compile(r"(?:for|since|from|last|past|over)?\s*(?:(?:\d+|one|two|three|four|five|six|seven|few)\s*(?:to|or|-)\s*)?(\d+|a|one|two|three|four|five|six|seven|few|several)\s*(day|days|week|weeks|month|months|hour|hours|year|years)\b|\bsince (?:yesterday|morning|last night|last week)\b|\bfrom last night\b", re.I)
SEVERE = re.compile(r"\b(severe|unbearable|very bad|worst|extreme|terrible|cannot|can't|unable)\b", re.I)
WORSE = re.compile(r"\b(getting worse|worsening|increasing|not improving|not better|spreading)\b", re.I)
THR = 0.40
UNC_LO, UNC_HI, UNC_GAP = 0.40, 0.55, 0.12      # top probability inside [LO, HI) and top-2 gap below GAP: the model is torn between two topics
_M = None

GENERIC = {"pain", "ache", "aching", "sore", "painful", "problem", "problems", "issue", "trouble", "hurts", "hurt", "swollen", "swelling", "bad", "a", "the", "is", "very", "some", "little", "bit", "dard", "my"}
NAME = re.compile(r"\b(?:my name is|name is|i am called|myself)\s+[a-z][a-z.'-]+(?:\s+[a-z][a-z.'-]+)?(?=\s+(?:and|i|my|since|from|but)\b|[,.;]|$)", re.I)
def clean(t):
    """Remove 'my name is Deepak' style introductions so a name is never read as a symptom."""
    return re.sub(r"\s+", " ", NAME.sub(" ", t or "")).strip(" ,.;")

def clauses(t):
    out = [c.strip() for c in SPLIT.split(clean(t)) if c and len(c.strip()) > 2]
    return [c for c in out if not all(w in GENERIC for w in c.lower().split())] or out

KEEP = re.compile(r"\b(?:not\s+just|not\s+only|no\s+improvement|not\s+improving|not\s+getting\s+better|no\s+relief|not\s+stopping|not\s+going\s+away|not\s+subsiding|no\s+better)\b", re.I)
def negated(c):
    """True when the clause denies a symptom ('no fever'). Phrases that report a symptom that persists ('not just a mild fever', 'no improvement in chest pain') are NOT negations."""
    if KEEP.search(c or ""): return False
    ws = c.lower().split()
    return any(NEG.fullmatch(w) or NEG.match(w) for w in ws[:NEGW + 1]) and len(ws) <= NEGW + 3 and bool(NEG.search(" ".join(ws[:NEGW + 1])))

def _noise(s, rnd):
    if len(s) < 5 or rnd.random() < .5: return s
    i = rnd.randrange(1, len(s) - 1); k = rnd.random()
    return s[:i] + s[i + 1:] if k < .4 else (s[:i] + s[i] + s[i:] if k < .7 else s[:i - 1] + s[i] + s[i - 1] + s[i + 1:])

PRE = ["", "", "I have ", "i am having ", "since 2 days ", "my son has ", "suffering from ", "feeling ", "I think I have ", "doctor I have ", "problem: ", "for a week now ", "my mother has ", "from yesterday "]
POST = ["", "", " since yesterday", " for 3 days", " since morning", " lately", " these days", " and it is getting worse", " please help"]

def build(seeds, seed=0):
    rnd = random.Random(seed); X, y = [], []
    for lab, ph in seeds.items():
        for p in ph:
            for _ in range(8):
                s = rnd.choice(PRE) + p + rnd.choice(POST)
                X.append(_noise(s.lower(), rnd)); y.append(lab)
    return X, y

def make():
    from sklearn.pipeline import make_pipeline, make_union
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    return make_pipeline(make_union(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True, min_df=1),
                                    TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True)),
                         LogisticRegression(C=20, max_iter=2000, class_weight="balanced"))

try:                                                    # cached once per server when running under Streamlit; plain function in CLI scripts
    import streamlit as _st
    _cache = _st.cache_resource(show_spinner=False)
except Exception:
    _cache = lambda f: f
@_cache
def _load(path): return joblib.load(path)

def model():
    global _M
    if _M is None: _M = _load(PATH)
    return _M

def available(): return os.path.exists(PATH)

def predict(texts, m=None):
    m = m or model(); P = m.predict_proba(texts); return m.classes_, P

def analyze(text, m=None, whole_only=False, use_negation=True):
    """-> dict(topics=[(key, prob)], other='not_covered'|'non_health'|'unsure'|None, clauses=[...], duration, severe, worse)"""
    m = m or model(); t = clean((text or "").strip()) or (text or "").strip()
    cl = [t] if whole_only else (clauses(t) or [t]); rows = []
    for c in cl:
        if use_negation and not whole_only and negated(c): rows.append(dict(text=c, negated=True, top=None, p=0.0, probs={})); continue
        cls, P = predict([c.lower()], m); p = P[0]; o = p.argsort()[::-1]
        rows.append(dict(text=c, negated=False, top=cls[o[0]], p=float(p[o[0]]), probs={cls[i]: float(p[i]) for i in o[:3]}))
    topics, others, unsure, torn = {}, [], False, []
    for r in rows:
        if r["negated"]: continue
        if r["p"] < THR: unsure = True; continue
        ps = sorted(r["probs"].items(), key=lambda kv: -kv[1])
        if len(ps) > 1 and UNC_LO <= ps[0][1] < UNC_HI and ps[0][1] - ps[1][1] < UNC_GAP and ps[0][0] not in ("non_health",): torn.append((r["text"], ps[0][0], ps[1][0]))
        if r["top"] in ("not_covered", "non_health"): others.append(r["top"]); continue
        topics[r["top"]] = max(topics.get(r["top"], 0), r["p"])
    if not whole_only and len(rows) > 1:               # also look at the whole sentence once (catches phrases split by the clause rule)
        cls, P = predict([t.lower()], m); i = P[0].argmax()
        if P[0][i] >= .6 and cls[i] not in ("not_covered", "non_health") and cls[i] not in topics and not any(r["negated"] and r["top"] == cls[i] for r in rows) and not NEG.search(t): topics[cls[i]] = float(P[0][i])
    if len(topics) > 1:                                  # weak side-fragments ("my whole body is shaking") must not add topics next to a confident one
        best = max(topics.values()); topics = {k: v for k, v in topics.items() if v >= 0.55 or v == best}
    other = None
    if not topics:
        other = "non_health" if "non_health" in others and "not_covered" not in others else ("not_covered" if "not_covered" in others else ("unsure" if unsure or not rows else None))
    return dict(topics=sorted(topics.items(), key=lambda kv: -kv[1]), other=other, clauses=rows,
                uncertain=bool(torn), torn=torn, duration=(DURATION.search(t).group(0).strip() if DURATION.search(t) else ""), severe=bool(SEVERE.search(t)), worse=bool(WORSE.search(t)))
