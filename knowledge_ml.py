"""Medical knowledge engine: answers patient questions from NIH-authored answers (MedQuAD, CC BY 4.0) with local ML, no outside AI.
 1. Intent model (TF-IDF + logistic regression, trained on MedQuAD question types + lay phrasings): symptoms / causes / treatment / tests / prevention / outlook / risk / inheritance / information.
 2. Topic retriever: char + word TF-IDF over topic names and synonyms, fused with the text of the topic's answers (for descriptions that do not name the disease).
 3. Abstains when the best match is weak, and always returns the source URL. Information only, never a diagnosis."""
import os, re, joblib, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); KB = os.path.join(HERE, "models", "knowledge.joblib"); IDX = os.path.join(HERE, "models", "knowledge_index.joblib")
INTENT_OF = {"symptoms": "symptoms", "causes": "causes", "genetic changes": "causes", "treatment": "treatment", "exams and tests": "tests", "prevention": "prevention", "outlook": "outlook", "complications": "outlook",
             "susceptibility": "risk", "frequency": "risk", "inheritance": "inheritance", "information": "information", "research": "information", "stages": "information", "considerations": "information", "support groups": "information"}
INTENT_LABEL = {"symptoms": "Symptoms", "causes": "Causes", "treatment": "Treatment", "tests": "Tests and diagnosis", "prevention": "Prevention", "outlook": "Outlook", "risk": "Who gets it", "inheritance": "Inheritance", "information": "Overview"}
LAY = {  # lay phrasings written by hand (not from MedQuAD) so the intent model is not limited to MedQuAD's formulaic questions
 "symptoms": ["what are the symptoms of X", "signs of X", "how do I know if I have X", "what does X feel like", "X symptoms in adults", "early warning signs of X", "my symptoms of X", "what happens in X"],
 "causes": ["what causes X", "why do I get X", "why did I get X", "reason for X", "what is the cause of X", "how does X happen", "is X caused by", "how do people get X"],
 "treatment": ["how is X treated", "treatment for X", "cure for X", "can X be cured", "medicine for X", "how to get rid of X", "what to do for X", "how to manage X", "therapy options for X", "is there a treatment for X"],
 "tests": ["how is X diagnosed", "what tests for X", "how to test for X", "diagnosis of X", "which test confirms X", "how do doctors check for X", "screening for X"],
 "prevention": ["how to prevent X", "can X be prevented", "how to avoid X", "how can I reduce my risk of X", "preventing X"],
 "outlook": ["is X serious", "is X dangerous", "life expectancy with X", "will X go away", "prognosis of X", "can X be fatal", "what are the complications of X", "long term effects of X"],
 "risk": ["who gets X", "am I at risk for X", "how common is X", "risk factors for X", "is X common in children", "who is more likely to have X"],
 "inheritance": ["is X hereditary", "is X genetic", "can X be passed to my children", "does X run in families", "will my baby inherit X"],
 "information": ["what is X", "tell me about X", "X information", "explain X", "what is meant by X", "X in simple words", "I want to know about X", "overview of X"]}
STOP = set("""a an the of for to in on at by with from and or but if is are was were be been being am do does did done have has had having i me my mine we our you your he she it they them his her its their this that these those what whats which who whom whose how why when where can could should would will shall may might must about information please help tell know knowing want need like just also very much many any some more most other such no not nor only own same so than too s t don doesn didn isn aren wasn weren won wouldn couldn shouldn there here out up down off over under again further then once get got getting go going gone make made take took doctor doctors dr hello hi dear thanks thank regards sir madam hospital patient patients im ive id ill""".split())
INTENT_WORDS = set("""symptom symptoms sign signs cause causes caused treatment treatments treat treated cure cured therapy medicine medication diagnosis diagnose diagnosed test tests testing screening prevent prevention prevented avoid risk risks factor factors common serious dangerous prognosis outlook complications complication hereditary genetic inherited inherit family overview explain mean meant meaning feel happen happens affect affects affected effect effects long term life expectancy live living lived""".split())
LAY_MORE = {"causes": ["can X cause Y", "does X cause Y", "can X lead to Y", "is X linked to Y", "is X related to Y", "can X give you Y", "how is X transmitted", "how does X spread", "can X spread through contact", "what is the relationship between X and Y"], "tests": ["can a scan detect X", "can X be detected by a test", "where can I get tested for X", "what kind of doctor should I see for X", "which specialist treats X", "how do I find out if I have X", "how to confirm X", "blood test for X", "is there a test for X"], "prevention": ["how to stop X from happening", "how to protect myself from X", "is there a vaccine for X", "ways to lower the chance of X"], "treatment": ["is it safe to use X for Y", "can X be used to treat Y", "is X effective for Y", "what to take for X", "should I have surgery for X", "what is the best way to treat X", "how effective is surgery for X", "home remedies for X", "what can my doctor prescribe for X", "is it harmful to use X"], "outlook": ["how long does X last", "will I recover from X", "what happens if X is not treated", "are there long term effects of X", "can X come back"], "risk": ["is X more common in women", "what are the chances of passing X to my child", "likelihood that a person with X", "can children get X", "how many people have X"], "inheritance": ["how is X inherited", "what is the chance my child will have X", "is X an inherited disease", "can I pass X to my kids"], "information": ["what is X and how does it affect the body", "how does X work", "what are the types of X", "is X an autoimmune disease", "define X", "what is the difference between X and Y"], "symptoms": ["how do symptoms of X differ", "is there always fever with X", "what are the signs and symptoms of X", "does X cause pain", "what does X look like", "what are the warning signs of X"]}
for _k, _v in LAY_MORE.items(): LAY[_k] += _v
_K = None
def tokens(t): return re.findall(r"[a-z0-9']+", (t or "").lower())
def content(q):
    return " ".join(w for w in tokens(q) if w not in STOP and w not in INTENT_WORDS and len(w) > 1)
def mask(q, focus):
    f = re.escape(focus.lower()) if focus else None
    return re.sub(f, "X", q.lower()) if f else q.lower()

def build():
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    kb = joblib.load(KB); docs, pairs = kb["docs"], kb["pairs"]
    # --- intent model: MedQuAD questions with the topic name masked + lay phrasings
    X = [mask(p["q"], docs[p["doc"]]["focus"]) for p in pairs]; y = [INTENT_OF.get(p["qtype"], "information") for p in pairs]
    for lab, ts in LAY.items():
        for t in ts: X += [t.replace("X", "x")] * 12; y += [lab] * 12
    intent = make_pipeline(TfidfVectorizer(ngram_range=(1, 3), sublinear_tf=True, min_df=2), LogisticRegression(C=8, max_iter=2000, class_weight="balanced")).fit(X, y)
    # --- topic names and body text
    names, owner = [], []
    for i, d in enumerate(docs):
        seen = set()
        for n in [d["focus"]] + d["syn"]:
            k = re.sub(r"\W+", " ", n.lower()).strip()
            if k and k not in seen: seen.add(k); names.append(k); owner.append(i)
    char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1, dtype=np.float32).fit(names); Nc = char.transform(names)
    word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, dtype=np.float32).fit(names); Nw = word.transform(names)
    body_txt = [""] * len(docs)
    for p in pairs: body_txt[p["doc"]] += " " + p["a"][:900]
    body = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=2, max_df=0.3, stop_words="english", dtype=np.float32, max_features=250000).fit(body_txt); B = body.transform(body_txt)
    by_doc = {}
    for j, p in enumerate(pairs): by_doc.setdefault(p["doc"], []).append(j)
    obj = dict(intent=intent, char=char, Nc=Nc, word=word, Nw=Nw, owner=np.array(owner), names=names, body=body, B=B, by_doc=by_doc)
    joblib.dump(obj, IDX, compress=("xz", 3)); return obj

def load():
    global _K
    if _K is None:
        kb = joblib.load(KB); idx = joblib.load(IDX); _K = dict(kb=kb, **idx)
    return _K
def available(): return os.path.exists(KB) and os.path.exists(IDX)

def spans(q, maxlen=4, cap=400):
    w = [x for x in tokens(q) if x not in STOP and x not in INTENT_WORDS and len(x) > 1]; out = []
    for n in range(1, maxlen + 1):
        for i in range(len(w) - n + 1): out.append(" ".join(w[i:i + n]))
    return list(dict.fromkeys(out))[:cap] or [" ".join(tokens(q))]

def topic_scores(q, K=None, wn=0.8, wb=0.2, wword=0.35, long_boost=0.04):
    """Name evidence = best-matching short span of the question against topic names (so long messages still work); body evidence = answer-text similarity."""
    K = K or load(); sp = spans(q)
    S = (K["Nc"] @ K["char"].transform(sp).T).toarray() * (1 - wword) + (K["Nw"] @ K["word"].transform(sp).T).toarray() * wword   # names x spans
    S = S * (1 + long_boost * np.array([min(len(x.split()), 3) - 1 for x in sp]))                                                       # slight preference for multi-word spans
    best_sp = S.argmax(1); sc = S.max(1)
    name = np.zeros(len(K["kb"]["docs"]), dtype=np.float32); np.maximum.at(name, K["owner"], sc)
    body = (K["B"] @ K["body"].transform([q]).T).toarray().ravel()
    topic_span = None
    return name, body, wn * np.minimum(name, 1.0) + wb * np.minimum(body * 3, 1.0)

def best_span(q, K=None):
    K = K or load(); sp = spans(q); S = (K["Nc"] @ K["char"].transform(sp).T).toarray(); j = S.max(0).argmax(); return sp[j]

TAU = 0.42   # below this fused score the engine says it does not know (tuned in ml/eval_knowledge.py)
def intent_of(q, K=None, mask_topic=True):
    K = K or load(); m = K["intent"]
    qq = q.lower()
    if mask_topic:                                    # hide the disease name, as in training, so the model reads only the question wording
        try: sp = best_span(q, K); qq = re.sub(re.escape(sp), " x ", qq) if sp else qq
        except Exception: pass
    p = m.predict_proba([qq[:600]])[0]; o = p.argsort()[::-1]
    return m.classes_[o[0]], float(p[o[0]]), [(m.classes_[i], float(p[i])) for i in o[:3]]

def intents_of(q, K=None, thr=0.25):
    """Questions often ask two things ('what is X and how is it treated'): return every intent above thr, at most 2."""
    top, p, t3 = intent_of(q, K); return [a for a, b in t3 if b >= thr][:2] or [top]

def answer(q, k=3, K=None, tau=None):
    """-> dict(status ok|unsure, intent, topics=[(doc, score)], best=dict(topic, intent, question, answer, url, source, score))"""
    K = K or load(); docs, pairs = K["kb"]["docs"], K["kb"]["pairs"]; it, ip, top3 = intent_of(q, K)
    name, body, fused = topic_scores(q, K); order = fused.argsort()[::-1][:k]
    tau = TAU if tau is None else tau; out = dict(intent=it, intent_p=ip, intents=top3, topics=[(int(i), float(fused[i]), float(name[i]), float(body[i])) for i in order])
    if fused[order[0]] < tau: out["status"] = "unsure"; return out
    d = int(order[0]); cand = K["by_doc"].get(d, [])
    pick = next((j for j in cand if INTENT_OF.get(pairs[j]["qtype"], "information") == it), None)
    if pick is None: pick = next((j for j in cand if pairs[j]["qtype"] == "information"), cand[0] if cand else None)
    if pick is None: out["status"] = "unsure"; return out
    p = pairs[pick]; dd = docs[d]; out["status"] = "ok"
    out["best"] = dict(topic=dd["focus"], intent=INTENT_OF.get(p["qtype"], "information"), matched_intent=INTENT_OF.get(p["qtype"], "information") == it, question=p["q"], answer=p["a"], url=dd["url"], source=dd["source"], score=float(fused[d]),
                       other=[(INTENT_OF.get(pairs[j]["qtype"], "information"), pairs[j]["q"]) for j in cand if j != pick][:6])
    return out
