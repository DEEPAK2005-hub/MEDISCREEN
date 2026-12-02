import warnings; warnings.filterwarnings("ignore")
import datetime as dt, json, hashlib, re, time
import pandas as pd, streamlit as st
import entry, portal, safety_engine as SE, guide as G, report_reader as RR, db, ui, llm, care, views, docs as RP, meds as D, reader_local as LR, rx_local as RXL, chat_dock, linkers
from ui import LANGS, RTL, icon, range_bar, translator, translation_error, to_english, guide_card, reader_html, steps, PULSE, _esc, logo_art, marquee

st.set_page_config(page_title="MediScreen", page_icon=None, layout="centered", initial_sidebar_state="auto")
db.init(); ui.inject_css()

PAGES = ["Home", "Symptoms", "Reports and prescriptions", "My health", "Account"]
KIND = {"symptom": "Symptom", "report": "Lab report", "screening": "Earlier risk check", "analysis": "Report analysis", "prescription": "Prescription"}
CONDITIONS = ["Diabetes", "High blood pressure", "Kidney disease", "Heart disease", "Thyroid disorder", "Liver disease", "Cancer or on chemotherapy", "Pregnancy", "Asthma or lung disease", "Weak immune system"]
TIPS = ["Aim for about 150 minutes of moderate activity a week. A brisk daily walk counts.", "Most adults need 7 to 9 hours of sleep. A regular bedtime helps.",
        "Cutting back on salt and packaged food helps keep blood pressure in a healthy range.", "A short walk after meals can help keep blood sugar steadier.",
        "Fill half your plate with vegetables and add pulses for protein and fibre.", "Wash your hands with soap for 20 seconds, especially before eating.",
        "When stressed, try breathing in for 4 counts and out for 6, a few times.", "Regular check-ups can catch problems early, even when you feel well.",
        "Drink water through the day, unless your doctor has asked you to limit fluids.", "Keep your screening reports together so any doctor can see your history."]

# ---------------- session / account helpers ----------------
def me(): return st.session_state.get("user")
def is_guest(): return bool(me() and me().get("guest"))
def uid(): u = me(); return None if (not u or u.get("guest")) else u["id"]
def profile(): return (me() or {}).get("profile", {})
def safety_alerts(items=None):
    """Cross-modal check. items: analysed medicines (meds.analyse output); when None the current or latest saved prescription is used. Lab rows come from the current session report, else the latest saved one."""
    rp = st.session_state.get("rp"); labs = list(rp["rows"]) if rp else (SE.labs_from_saved(db, uid()) if uid() else [])
    if items is None:
        rx = st.session_state.get("rx")
        items = D.analyse(rx_final(rx)) if rx else (SE.meds_from_saved(db, uid()) if uid() else [])
    vit = db.list_vitals(uid(), limit=20) if uid() else []
    return SE.check(items, profile().get("conditions", []), labs, vit)

def lang_index(): l = profile().get("language", "English"); return list(LANGS).index(l) if l in LANGS else 0
def goto_page(p): st.session_state["nav"] = p
def set_stage(s): st.session_state["stage"] = s
def as_guest(): st.session_state["user"] = {"id": None, "name": "Guest", "guest": True, "profile": {}}

def google_diag():
    """'' when Google sign-in is fully set up, else a plain-language reason (shown to the project owner, never a server error)."""
    try: a = st.secrets["auth"]
    except Exception: return ""                       # not configured at all: the button is simply hidden
    need = ["redirect_uri", "cookie_secret", "client_id", "client_secret", "server_metadata_url"]
    miss = [k for k in need if not str(a.get(k, "")).strip()]
    if miss: return "secrets.toml [auth] is missing: " + ", ".join(miss)
    if any("PASTE_" in str(a.get(k, "")) for k in need): return "secrets.toml [auth] still contains the PASTE_... placeholders from the example file"
    try: import authlib
    except Exception: return "the Authlib library is not installed (run: pip install Authlib)"
    return ""

def google_ready():
    try: return bool(st.secrets["auth"]["client_id"]) and google_diag() == ""
    except Exception: return False

def start_google():
    try: st.login()
    except Exception as e: st.session_state["g_err"] = "Google sign-in could not start (" + str(e)[:90] + "). Please use email and password."

def sync_google():
    if me() or not google_ready(): return
    try:
        u = st.user
        if getattr(u, "is_logged_in", False):
            row = db.google_user(u.get("email"), u.get("name"))
            if row: st.session_state["user"] = row
    except Exception: pass

def to_auth(mode, role="patient"):
    """Open the sign-in / sign-up screen directly (works from the welcome page and from guest mode)."""
    st.session_state.pop("user", None); st.session_state.pop("pending", None)
    st.session_state["auth_mode"] = mode; st.session_state["auth_role"] = role; st.session_state["stage"] = "auth"
    st.session_state["auth_mode_radio"] = "Create account" if mode == "signup" else "Sign in"; st.session_state["auth_role_radio"] = "Doctor" if role == "doctor" else "Patient"

def sign_out():
    google = bool(me() and me().get("provider") == "google")
    for k in list(st.session_state.keys()): del st.session_state[k]          # nothing from this account stays in the browser session
    if google:
        try: st.logout()
        except Exception: pass


# ---------------- welcome page (first thing visitors see) ----------------
def welcome_screen():
    c1, _, c3 = st.columns([4, 3, 2], vertical_alignment="center")
    c1.markdown(f'<div class="brand">{PULSE} MediScreen</div>', unsafe_allow_html=True)
    c3.button("Sign in", key="w_signin", on_click=to_auth, args=("signin",), width="stretch")
    l, r = st.columns([6, 5], gap="large", vertical_alignment="center")
    with l:
        st.markdown('<div class="hero rise"><h1>Health answers you can understand.</h1></div>'
                    '<div class="rot rise d1"><span>Ask about a symptom, safely.</span><span>Make sense of any medical report.</span><span>Understand your prescription.</span><span>Keep your readings private.</span></div>'
                    '<div class="hero rise d2"><p>Describe how you feel, upload a report or a prescription, and get clear next steps in your own language. We check for emergencies first, and never replace your doctor.</p></div>', unsafe_allow_html=True)
        b1, b2 = st.columns(2)
        b1.button("Create free account", key="w_start", type="primary", on_click=to_auth, args=("signup",), width="stretch")
        b2.button("Try without an account", key="w_guest", on_click=as_guest, width="stretch")
    with r: st.markdown(logo_art(), unsafe_allow_html=True)
    st.markdown(marquee(), unsafe_allow_html=True)
    st.markdown("### What you can do")
    feats = [("symptom", "Ask about a symptom", "Safe, clear next steps, and when to see a doctor."), ("report", "Understand any report", "Lab tests, scans or discharge papers in plain words."),
             ("doc", "Read a prescription", "Handwriting read, each medicine and its timing explained."), ("log", "Track your readings", "Blood pressure, sugar and weight over time.")]
    st.markdown('<div class="feat">' + "".join(f'<div class="tile rise d{i + 1}">{icon(ic, 36)}<h3>{t}</h3><p>{x}</p></div>' for i, (ic, t, x) in enumerate(feats)) + "</div>", unsafe_allow_html=True)
    st.markdown("### Built to be trusted")
    st.markdown('<div class="trust"><div><h4>Safety first</h4><p>Emergency warning signs are checked before any advice, and medicines or doses are never suggested.</p></div>'
                '<div><h4>Your data stays yours</h4><p>History is private to your account, protected by two-step verification. Download or delete it any time, or use the app as a guest.</p></div>'
                '<div><h4>Honest about limits</h4><p>MediScreen is a screening and guidance aid. It does not diagnose, and a doctor makes the decision.</p></div></div>', unsafe_allow_html=True)
    st.markdown('<div class="em"><b>Emergency?</b> Call 112 (emergency) or 108 (ambulance) now.</div><p class="fine">MediScreen is a student research prototype.</p>', unsafe_allow_html=True)

# ---------------- sign-in screen ----------------
def finish_login(u):
    """Password was right. If the account has two-step verification, the person is NOT signed in until the code is checked."""
    if u.get("twofa"): st.session_state["pending"] = u
    else: st.session_state["user"] = u

def cancel_pending(): st.session_state.pop("pending", None)

def twofa_screen():
    u = st.session_state["pending"]
    h1, _, h3 = st.columns([4, 3, 2], vertical_alignment="center")
    h1.markdown(f'<div class="brand">{PULSE} MediScreen</div>', unsafe_allow_html=True)
    h3.button("Cancel", key="tf_cancel", on_click=cancel_pending, width="stretch")
    _, mid, _ = st.columns([1, 3, 1])
    with mid:
        st.markdown(f'<div class="otp"><h3>Two-step verification</h3><p>Open your authenticator app and enter the 6-digit code shown for <b>MediScreen</b> ({_esc(u["email"])}).</p></div>', unsafe_allow_html=True)
        with st.form("otp_form", border=False):
            code = st.text_input("6-digit code", max_chars=12, placeholder="123456", key="otp_code")
            go = st.form_submit_button("Verify and sign in", type="primary", width="stretch")
        if go:
            ok, msg = db.twofa_verify(u["id"], code)
            if ok: st.session_state.pop("pending", None); st.session_state["user"] = db.get_user(u["id"]); st.rerun()
            else: st.error(msg)
        st.caption("Lost your phone? Type one of your backup codes in the box instead. Each backup code works once.")

def auth_screen():
    role = st.session_state.get("auth_role", "patient"); doc = role == "doctor"
    R = entry.auth_layout(role)
    with R:
        if st.session_state.get("notice"): st.info(st.session_state.pop("notice"))
        a, b = st.columns([3, 2], vertical_alignment="center")
        a.markdown(f'<div class="lg" style="margin:0">{PULSE} MediScreen</div>', unsafe_allow_html=True)
        b.button("Switch portal", key="a_back", on_click=set_stage, args=("welcome",), width="stretch")
        signup = st.session_state.get("auth_mode") == "signup"
        st.markdown(f'<span class="chip2">{"Doctor portal" if doc else "Patient portal"}</span><h1>{"Create your account" if signup else "Get started with MediScreen"}</h1><p class="sub">{("Register with your medical council number." if doc else "Create a free account to keep your history private.") if signup else ("Sign in to your doctor account." if doc else "Sign in to your patient account.")}</p>', unsafe_allow_html=True)
        if not signup:
            if google_ready() and not doc: st.button("Continue with Google", key="g_btn", on_click=start_google, width="stretch"); st.markdown('<div class="divider">or use your email</div>', unsafe_allow_html=True)
            with st.form("login", border=False):
                em = st.text_input("Email", placeholder="you@example.com"); pw = st.text_input("Password", type="password", placeholder="Your password")
                go = st.form_submit_button("Sign in", type="primary", width="stretch")
            if go:
                u, msg = db.verify_login(em, pw)
                if u and (u.get("role") == "doctor") != doc: st.error("This account belongs to the " + ("doctor" if u.get("role") == "doctor" else "patient") + " portal. Use Switch portal and sign in there.")
                elif u: finish_login(u); st.rerun()
                else: st.error(msg)
            st.caption("Forgot your password? Password reset needs an email service, which this prototype does not have yet. Create a new account or ask the project team.")
            st.button("New here? Create an account", key="a_to_su", on_click=lambda: st.session_state.update(auth_mode="signup"), width="stretch")
        else:
            if google_ready() and not doc: st.button("Sign up with Google", key="g_btn2", on_click=start_google, width="stretch"); st.markdown('<div class="divider">or use your email</div>', unsafe_allow_html=True)
            with st.form("signup", border=False):
                nm = st.text_input("Your full name" if not doc else "Your full name (as on your registration)"); em2 = st.text_input("Email", key="su_email")
                reg = st.text_input("Medical council registration number", key="su_reg", placeholder="e.g. KMC-12345") if doc else ""
                p1 = st.text_input("Password (10+ characters, upper and lower case, number, symbol)", type="password", key="su_p1"); p2 = st.text_input("Confirm password", type="password", key="su_p2")
                ok = st.checkbox("I understand my history is stored under my account and I can delete it at any time.")
                mk = st.form_submit_button("Create account", type="primary", width="stretch")
            if mk:
                if p1 != p2: st.error("The two passwords do not match.")
                elif db.password_problems(p1, em2, nm): st.error("Your password needs: " + ", ".join(db.password_problems(p1, em2, nm)) + ".")
                elif not ok: st.error("Please tick the box to continue.")
                else:
                    u, msg = db.create_user(em2, nm, p1, role, reg)
                    if u: finish_login(u); st.rerun()
                    else: st.error(msg)
            st.button("Already have an account? Sign in", key="a_to_si", on_click=lambda: st.session_state.update(auth_mode="signin"), width="stretch")
        if st.session_state.get("g_err"): st.error(st.session_state.pop("g_err"))
        if not doc and google_diag(): st.caption("Google sign-in is switched off: " + google_diag() + ". See GOOGLE_LOGIN_SETUP.md.")
        if not doc: st.button("Try without an account", key="a_guest", on_click=as_guest, width="stretch")
        st.markdown('<p class="fine">Two-step verification can be turned on in Account after signing in. MediScreen is a student research prototype and does not diagnose. Emergency: 112 or 108.</p>', unsafe_allow_html=True)

# ---------------- AI assistance (one switch for the whole app) ----------------
def ai_on(): return llm.available()      # AI switches itself on whenever a key/model is configured; it is only called for questions the reviewed guidance cannot cover

def sidebar():
    u = me(); sub = "Guest: nothing is saved" if is_guest() else u.get("email", "")
    st.sidebar.markdown(f'<div class="brand" style="padding-bottom:.5rem">{PULSE} MediScreen</div><div class="side-user"><b>{_esc(u["name"])}</b><small>{_esc(sub)}</small></div>', unsafe_allow_html=True)
    st.sidebar.radio("Menu", PAGES, key="nav", label_visibility="collapsed")
    st.sidebar.write("")
    if not llm.available():
        with st.sidebar.expander("Connect the AI doctor (project owner)", expanded=False):
            st.caption("Paste a free Gemini API key (aistudio.google.com) once. After that the AI answers automatically whenever a question needs it. Patients never have to switch anything on.")
            k = st.text_input("Gemini API key", type="password", key="gem_key_in", placeholder="AIza...")
            if k and k.strip() != st.session_state.get("user_gemini_key"): st.session_state["user_gemini_key"] = k.strip(); st.rerun()
    if is_guest(): st.sidebar.button("Create account / Sign in", on_click=to_auth, args=("signup",), width="stretch")
    else: st.sidebar.button("Sign out", on_click=sign_out, width="stretch")
    st.sidebar.caption("Guidance only, not a diagnosis. Emergency: call 112 or 108.")

def get_t(code): return translator(code)

def guest_note():
    if is_guest(): st.markdown('<div class="note" style="margin-bottom:1rem">You are using MediScreen as a guest, so nothing is saved. Create an account from the menu to keep your history.</div>', unsafe_allow_html=True)

def save(kind, title, summary, data, blob=None):
    if uid(): return db.add_record(uid(), kind, title, summary, data, blob)

# ---------------- health readings ----------------
def vital_flag(kind, v1, v2=None, ctx=""):
    if kind == "Blood pressure":
        if v1 >= 180 or v2 >= 120: return "Very high", "c-high", "If you also have chest pain, severe headache, vision changes or breathlessness, call 112. Otherwise contact a doctor today."
        if v1 >= 140 or v2 >= 90: return "High", "c-high", "Rest for 5 minutes and measure again. If it stays this high, see a doctor soon."
        if v1 >= 130 or v2 >= 80: return "Raised", "c-low", "A little above the ideal. Lifestyle changes help; mention it at your next check-up."
        if v1 < 90 or v2 < 60: return "Low", "c-low", "If you feel dizzy or faint, sit down, drink some water and see a doctor."
        return "Normal", "c-ok", "Within the usual range."
    if kind == "Blood sugar":
        hi, mid = (126, 100) if ctx == "Fasting" else (200, 140)
        if v1 < 70: return "Low", "c-high", "Low sugar can be serious. If you feel shaky, sweaty or confused, have a sugary drink or glucose and get help."
        if v1 >= hi: return "High", "c-high", "Repeat the test. If it stays high, see a doctor soon. One reading does not confirm diabetes."
        if v1 >= mid: return "Raised", "c-low", "Above the usual range. Discuss it with your doctor, especially if it repeats."
        return "Normal", "c-ok", "Within the usual range."
    h = profile().get("height")
    if h: bmi = v1 / ((h / 100) ** 2); return f"BMI {bmi:.1f}", "c-na", "BMI is only a rough guide. Ask your doctor what is right for you."
    return "Logged", "c-na", "Add your height in Account to see BMI."

def fmt_vital(r):
    if r["kind"] == "Blood pressure": return f'{r["v1"]:.0f}/{r["v2"]:.0f} mmHg'
    if r["kind"] == "Blood sugar": return f'{r["v1"]:g} mg/dL' + (f' ({r["context"]})' if r["context"] else "")
    return f'{r["v1"]:g} kg'

# ================= HOME =================
def _kpi(label, value, note="", cls="", spark_html=""):
    return f'<div class="kpi {cls}"><small>{_esc(label)}</small><b>{_esc(value)}</b>{("<i>" + _esc(note) + "</i>") if note else ""}{spark_html}</div>'

def _med_timeline():
    """Today's Morning / Afternoon / Night pills from the prescription in this session, else the latest saved one."""
    slots = {"Morning": [], "Afternoon": [], "Night": []}; extra = []; src = ""
    rx = st.session_state.get("rx")
    try:
        if rx:
            sched, ex = D.schedule(D.analyse(rx_final(rx))); src = "From the prescription you just opened"
            for k, v in sched.items(): slots["Morning" if k in ("Morning", "Breakfast") else "Afternoon" if k in ("Afternoon", "Lunch") else "Night"].extend(v)
            extra = [n for v in ex.values() for n in v]
        elif uid():
            for rec in db.list_records(uid(), kinds=["prescription"], limit=1):
                d = (db.get_record(uid(), rec["id"]) or {}).get("data", {}); src = "From your latest saved prescription (" + rec["created"][:10] + ")"
                for m in d.get("medicines", []):
                    nm = m.get("identified") or m.get("written") or "Medicine"
                    if m.get("slots"): [slots["Morning" if s in ("Morning", "Breakfast") else "Afternoon" if s in ("Afternoon", "Lunch") else "Night"].append(nm) for s in m["slots"]]
                    else: extra.append(nm)
    except Exception: return ""
    if not any(slots.values()) and not extra: return ""
    cells = "".join(f'<div><h5>{k}</h5>' + ("".join(f"<span>&#128138; {_esc(x)}</span>" for x in dict.fromkeys(v)) or '<span style="color:#8AA0AD">Nothing</span>') + "</div>" for k, v in slots.items())
    return f'<h3>Today\'s medicine timeline</h3><div class="fine">{_esc(src)}. This is a summary of what the prescription says, not medical advice.</div><div class="pillt">{cells}</div>' + (f'<div class="fine">Other: {_esc(", ".join(dict.fromkeys(extra)))}</div>' if extra else "")

def home():
    u = me(); h = dt.datetime.now().hour; greet = "Good morning" if h < 12 else "Good afternoon" if h < 17 else "Good evening"
    st.markdown(f'<div class="greet"><small>{dt.date.today().strftime("%A, %d %B")}</small><h1>{greet}, {_esc(u["name"].split()[0])}.</h1><p>What would you like to do today?</p></div>', unsafe_allow_html=True)
    st.markdown('<div class="em"><b>Emergency?</b> Call 112 (emergency) or 108 (ambulance) now. Do not wait for this app.</div>', unsafe_allow_html=True)
    if not is_guest():
        # ---- health snapshot bar ----
        allv = db.list_vitals(uid(), limit=60); by = lambda k: [v for v in allv if v["kind"] == k]
        bp, bs, wt = by("Blood pressure"), by("Blood sugar"), by("Weight"); cards = []
        if bp:
            s, d = bp[0]["v1"], bp[0]["v2"]; hi = s >= 140 or d >= 90
            cards.append(_kpi("Blood pressure", f"{s:.0f}/{d:.0f}", "Above the usual range" if hi else "Within the usual range", "mod" if hi else "safe", ui.spark([v["v1"] for v in reversed(bp)], color="#D6403A" if hi else "#009FC2")))
        else: cards.append(_kpi("Blood pressure", "No reading", "Log one in My health"))
        if bs: cards.append(_kpi("Blood sugar", f'{bs[0]["v1"]:g} mg/dL', bs[0]["context"] or "", "", ui.spark([v["v1"] for v in reversed(bs)], color="#0A6CD1")))
        else: cards.append(_kpi("Blood sugar", "No reading", "Log one in My health"))
        if wt:
            hgt = profile().get("height"); note = f'BMI {wt[0]["v1"] / ((hgt / 100) ** 2):.1f}' if hgt else "Add height in Account for BMI"; cards.append(_kpi("Weight", f'{wt[0]["v1"]:g} kg', note, "", ui.spark([v["v1"] for v in reversed(wt)], color="#0FB5A6")))
        else: cards.append(_kpi("Weight", "No reading", "Log one in My health"))
        try: al = safety_alerts(); sm = SE.summary(al)
        except Exception: al, sm = [], dict(high=0, moderate=0, status="CLEAR")
        has_data = bool(st.session_state.get("rp") or SE.labs_from_saved(db, uid()) or st.session_state.get("rx") or SE.meds_from_saved(db, uid()))
        if sm["status"] == "CLEAR": cards.append(_kpi("Active safety status", "0 alerts" if has_data else "Nothing to check", "Profile, results and medicines agree" if has_data else "Add a report and a prescription", "safe"))
        else: cards.append(_kpi("Active safety status", f'{sm["high"] + sm["moderate"]} check{"s" if sm["high"] + sm["moderate"] != 1 else ""} needed', "Medicine and result check", "high" if sm["high"] else "mod"))
        st.markdown('<div class="kpis">' + "".join(cards) + "</div>", unsafe_allow_html=True)
        if al:
            with st.expander(f'See the {len(al)} safety check{"s" if len(al) != 1 else ""}', expanded=sm["high"] > 0): st.markdown(views.safety_cards(al, lambda s: s), unsafe_allow_html=True)
    # ---- quick actions ----
    tiles = [("symptom", "Symptom triage", "Describe how you feel or ask any health question.", ("Symptoms",), "Describe a symptom", "#009FC2"), ("report", "Report explainer", "Lab results: what is in range and what to ask your doctor.", ("open", "report"), "Upload a report", "#2F6FDB"),
             ("doc", "Prescription decoder", "Each medicine, when to take it, and a safety check against your profile.", ("open", "rx"), "Upload a prescription", "#8A5CD6"), ("log", "Vital logger", "Blood pressure, sugar and weight over time.", ("My health",), "Add a reading", "#17A673")]
    st.markdown("### Quick actions")
    for row in (tiles[:2], tiles[2:]):
        for c, (ic, title, text, target, btn, col) in zip(st.columns(2), row):
            with c:
                st.markdown(f'<div class="qa" style="--c:{col}">{icon(ic, 34)}<h3>{title}</h3><p>{text}</p></div>', unsafe_allow_html=True)
                if target[0] == "open": st.button(btn, key="tile_" + ic, on_click=open_mode, args=(target[1],), width="stretch")
                else: st.button(btn, key="tile_" + ic, on_click=goto_page, args=(target[0],), width="stretch")
    if is_guest(): guest_note(); st.markdown(f'<div class="tip">{TIPS[dt.date.today().toordinal() % len(TIPS)]}</div>', unsafe_allow_html=True); return
    tl = _med_timeline()
    if tl: st.markdown(tl, unsafe_allow_html=True)
    st.markdown("### Recent activity")
    rows = db.list_records(uid(), limit=5)
    if not rows: st.markdown('<div class="note">Nothing here yet. Your symptom questions, reports and prescriptions will appear here, visible only to you.</div>', unsafe_allow_html=True)
    for r in rows: st.markdown(f'<div class="act"><span class="kind">{KIND.get(r["kind"], r["kind"])}</span><b>{_esc(r["title"])}</b><small>{_esc(r["created"])}</small></div>', unsafe_allow_html=True)
    if rows: st.button("See all history", on_click=goto_page, args=("My health",))
    st.markdown("### Tip for today"); st.markdown(f'<div class="tip">{TIPS[dt.date.today().toordinal() % len(TIPS)]}</div>', unsafe_allow_html=True)

# ================= SYMPTOMS =================
def guide_profile():
    p = profile(); out = {"conditions": p.get("conditions", [])}
    if p.get("age"): out["age"] = p["age"]
    if p.get("sex") and p["sex"] != "Not specified": out["sex"] = p["sex"]
    return out

def guide_ask(text):
    q = text.strip()
    if not q: return
    code = LANGS[st.session_state.get("gd_lang", "English")]; note, qe = None, q
    if code != "en":
        qe, ok = to_english(q)
        if not ok: note = "I could not translate your question, so I read it as typed."
    pl = ui.Pipeline(ui.PIPE_SYM, "Understanding your question"); pl.at(0)
    resp = G.respond(qe, guide_profile(), ai=(llm.health_answer if ai_on() else None))
    pl.at(3); time.sleep(.15); pl.done()
    save("symptom", resp["title"], q, {"q": q, "level": resp["level"], "html": guide_card(resp, lambda s: s)})
    msgs = st.session_state.setdefault("gd_msgs", []); msgs.append(dict(id=len(msgs), q=q, resp=resp, code=code, note=note))

def symptoms():
    back_bar(); st.markdown("## Ask about a symptom"); guest_note()
    st.markdown('<div class="note">Describe how you feel or ask any health question. Emergency warning signs are always checked first by fixed rules. I do not diagnose and never recommend medicines or doses.</div>', unsafe_allow_html=True)
    st.selectbox("Language", list(LANGS), index=lang_index(), key="gd_lang")
    ex = ["I have a cold and sore throat", "My knee hurts after running", "What foods help with low haemoglobin?"]
    for c, x in zip(st.columns(3), ex): c.button(x, key="ex_" + x[:12], on_click=guide_ask, args=(x,), width="stretch")
    with st.form("gd_form", clear_on_submit=True, border=False):
        q = st.text_input("Describe what you are feeling, or ask a question", placeholder="For example: fever and headache since yesterday")
        sent = st.form_submit_button("Ask", type="primary", width="stretch")
    if sent: guide_ask(q)
    for i, m in enumerate(reversed(st.session_state.get("gd_msgs", []))):
        t, ok = translator(m["code"]); resp = m["resp"]
        with st.chat_message("user"): st.write(m["q"])
        with st.chat_message("assistant"):
            if m["note"]: st.caption(m["note"])
            if m["code"] != "en" and not ok: st.caption(translation_error(m["code"]))
            st.markdown(guide_card(resp, t), unsafe_allow_html=True)
        if i == 0 and resp["level"] in ("GREEN", "YELLOW") and resp["warn"]:
            st.markdown("### Check your situation"); st.caption("Tick anything that applies to you right now.")
            ticks = [st.checkbox(t(w), key=f"w_{m['id']}_{j}") for j, w in enumerate(resp["warn"])]
            if any(ticks): st.markdown('<div class="warn"><b>Please see a doctor today.</b> At least one warning sign applies to you. If it is severe or getting worse, call 112 or go to the nearest emergency department.</div>', unsafe_allow_html=True)
            else: st.markdown('<div class="ok">No warning signs ticked. Keep an eye on how you feel and see a doctor if things change or do not improve.</div>', unsafe_allow_html=True)
    if st.session_state.get("gd_msgs"):
        st.markdown("### What next?"); n1, n2, n3 = st.columns(3)
        n1.button("I have a report", key="sy_rep", on_click=open_mode, args=("report",), width="stretch"); n2.button("I have a prescription", key="sy_rx", on_click=open_mode, args=("rx",), width="stretch"); n3.button("Log a reading", key="sy_log", on_click=goto_page, args=("My health",), width="stretch")
    st.markdown('<p class="fine">In an emergency call 112 or 108. This guide is for general information only.</p>', unsafe_allow_html=True)

# ================= NAVIGATION HELPERS =================
RP_PAGE = "Reports and prescriptions"
def set_step(key, n): st.session_state[key] = n
def leave_mode(): st.session_state["an_mode"] = None
def open_mode(mode):
    st.session_state["an_mode"] = mode; st.session_state["rp_step"] = 0; st.session_state["rx_step"] = 0; goto_page(RP_PAGE)

def back_bar(label="Back to Home", target="Home"):
    st.button(label, key="back_" + str(st.session_state.get("nav")) + "_" + target, on_click=goto_page, args=(target,))

def wiz_nav(step_key, last, key, can_next=True, next_label="Continue", back_label="Back"):
    s = st.session_state[step_key]; st.markdown('<div class="navrow"></div>', unsafe_allow_html=True); c1, c2 = st.columns(2)
    if s == 0: c1.button("Choose another option", key=key + "_choose", on_click=leave_mode, width="stretch")
    else: c1.button(back_label, key=key + "_back", on_click=set_step, args=(step_key, s - 1), width="stretch")
    if s < last: c2.button(next_label, key=key + "_next", type="primary", on_click=set_step, args=(step_key, s + 1), disabled=not can_next, width="stretch")
    else: c2.button("Finish and go to Home", key=key + "_done", type="primary", on_click=goto_page, args=("Home",), width="stretch")

# ================= REPORTS AND PRESCRIPTIONS =================
def reports_page():
    back_bar(); mode = st.session_state.get("an_mode")
    if mode == "report": report_flow()
    elif mode == "rx": rx_flow()
    else: choose_screen()

def choose_screen():
    st.markdown("## Reports and prescriptions"); guest_note()
    st.markdown('<p class="stepnote">Choose what you have. I will explain it in simple words and tell you what to do next.</p>', unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        st.markdown(f'<div class="choice">{icon("report", 38)}<h3>I have a medical report</h3><p>Lab results, scans or discharge papers. I explain what it says, how serious it looks, and guide you until you see your doctor.</p></div>', unsafe_allow_html=True)
        st.button("Explain my report", key="ch_report", type="primary", on_click=open_mode, args=("report",), width="stretch")
    with b:
        st.markdown(f'<div class="choice">{icon("symptom", 38)}<h3>I have a doctor\'s prescription</h3><p>Best for small health problems and medicines. I read the handwriting, explain each tablet and when to take it.</p></div>', unsafe_allow_html=True)
        st.button("Read my prescription", key="ch_rx", type="primary", on_click=open_mode, args=("rx",), width="stretch")
    st.markdown('<p class="fine">Both are for understanding only. Your doctor and pharmacist make the decisions.</p>', unsafe_allow_html=True)

# ---------- lab report ----------
RSTEPS = ["Add report", "Your results", "How you feel", "Doctor visit", "Care plan"]
def rng_text(r):
    lo = "" if r["lo"] is None else format(r["lo"], "g"); hi = "" if r["hi"] is None else format(r["hi"], "g"); return lo + (" to " if lo and hi else "") + hi

def flag_context(rows):
    """Tell the AI what the fixed rules found, so it cannot miss a flagged value."""
    return [dict(test=r["name"], value=r["value"], unit=r["unit"], printed_range=rng_text(r), status=r["status"]) for r in rows if r["status"] in ("High", "Low")][:15]

def finish_report(rows, text, name, sig, source):
    an = care.make_analysis(rows, text)
    save("analysis", name or "Report", f'{care.HEAD[an["severity"]][0]}' + (f': {len(an["flags"])} of {an["n"]} tests outside the printed range' if an["n"] else ""),
         {"severity": an["severity"], "areas": an["areas"], "flagged": [f["r"]["name"] for f in an["flags"]][:12], "tests": an["n"], "ai_summary": "", "labs": SE.labs_rows(rows)})
    st.session_state.update(rp=dict(name=name or "Report", sig=sig, rows=rows, an=an, source=source), rp_sig=sig, rp_step=0)
    for k in [k for k in st.session_state if str(k).startswith(("rp_sym_", "rp_free_", "ap_"))]: del st.session_state[k]

KNOWN_TESTS = {d[0]: d for d in RR.D}

def confirm_table(res, sig, name):
    """Photos/scans: values come from OCR, so the user checks them before anything is explained."""
    import pandas as pd
    rows = res["rows"]
    df = pd.DataFrame([dict(Use=not r.get("exclude", False), Test=r["name"], Value=r["value"], Unit=r["unit"], Low=r["lo"], High=r["hi"], Check=r.get("check", "")) for r in rows])
    n_chk = int((df["Check"] != "").sum())
    st.markdown(f'<div class="warn"><b>Please check these values against your paper report.</b> Photos are read by OCR on this computer, which can misread digits. {n_chk} row(s) are marked "Check". Fix any wrong number, untick anything wrong, then confirm.</div>', unsafe_allow_html=True)
    ed = st.data_editor(df, key=f"rp_edit_{sig}", hide_index=True, width="stretch", disabled=["Check"], column_config={
        "Use": st.column_config.CheckboxColumn("Use"), "Test": st.column_config.SelectboxColumn("Test", options=list(KNOWN_TESTS), required=True), "Value": st.column_config.NumberColumn("Value", format="%g"),
        "Low": st.column_config.NumberColumn("Low (printed)", format="%g"), "High": st.column_config.NumberColumn("High (printed)", format="%g")})
    sure = st.checkbox("I have checked these values against my report.", key=f"rp_sure_{sig}")
    if st.button("Confirm values and continue", type="primary", disabled=not sure, key=f"rp_ok_{sig}"):
        out, seen = [], set()
        for _, r in ed.iterrows():
            if not r["Use"] or r["Value"] is None or r["Value"] != r["Value"] or r["Test"] in seen: continue
            seen.add(r["Test"]); lo = None if r["Low"] != r["Low"] else float(r["Low"]); hi = None if r["High"] != r["High"] else float(r["High"])
            row = RR.make_row(r["Test"], float(r["Value"]), r["Unit"] or "", lo, hi, ""); row["known"] = KNOWN_TESTS.get(r["Test"]); row["name"] = r["Test"]; out.append(row)
        if not out: st.warning("Tick at least one value to use.")
        else: finish_report(out, res["text"], name, sig, "ocr"); st.rerun()

def process_report(up):
    b = up.getvalue(); sig = hashlib.md5(b).hexdigest()[:8]; name = up.name or "Report"
    if st.session_state.get("rp_sig") == sig and st.session_state.get("rp"): return
    if st.session_state.get("rp_pend_sig") != sig:
        pl = ui.Pipeline(ui.PIPE_OCR, "Reading your report on this computer. No outside AI is used.")
        try: res = LR.read_report_file(b, name)
        except Exception as e: res = dict(rows=[], text="", mean_conf=0.0, legible=False, note="This file could not be read (" + str(e)[:80] + ").", source="ocr")
        pl.at(1); time.sleep(.2)                                                      # printed-range check was applied to every row while reading
        pl.at(2)
        try: pre = safety_alerts() if res.get("rows") else []                        # real cross-check of these rows against the profile and any prescription
        except Exception: pre = []
        res["pre_alerts"] = len(pre); time.sleep(.2); pl.at(3); time.sleep(.15); pl.done()
        st.session_state.update(rp_pend=res, rp_pend_sig=sig)
    res = st.session_state["rp_pend"]
    if not res["rows"] and llm.available() and not res.get("ai_tried"):      # local reader found no test table (handwriting, odd scan): AI reads it, and the patient still confirms every value
        res["ai_tried"] = True
        try:
            d = llm.explain_report(res.get("text", "") if res.get("legible") else "", llm.to_images(b, name))
            rws = []
            for t in d["tests"]:
                if RR.known(t["name"]) is None: continue
                row = RR.make_row(t["name"], t["value"], t["unit"], t["lo"], t["hi"], t["flag"]); row["check"] = "read by AI: please compare with your report"; rws.append(row)
            if rws: res.update(rows=rws, source="ocr", ai_read=True)
            else: res["ai_err"] = "the AI found no test values it could match"
        except Exception as e: res["ai_err"] = str(e)
    if not res["rows"]:
        narrative = res.get("legible") and len((res.get("text") or "").strip()) > 300
        msg = ("This looks like a written medical document (a letter or summary) with no table of test results, so there are no values for me to check. Reports with a results table work best." if narrative
               else res.get("note") or "I could not find test results in this file. Please upload a clearer photo or a text-based PDF.")
        if res.get("ai_err"): msg += " (The AI reader also could not help: " + res["ai_err"].rstrip(".") + ".)"
        st.markdown(f'<div class="warn"><b>I could not explain this file yet.</b> {_esc(msg)}</div>', unsafe_allow_html=True); return
    if res["source"] == "pdf": finish_report(res["rows"], res["text"], name, sig, "pdf"); st.rerun()
    else: confirm_table(res, sig, name)

def rp_upload(rp):
    st.markdown("## Add your report"); guest_note()
    st.markdown('<div class="note">Upload the report you received from the lab or hospital: a PDF is best, or a clear photo. I explain what it says in simple words, how serious it looks, and what to do next. You do not need to type anything.</div>', unsafe_allow_html=True)
    st.markdown('<div class="aibox"><span class="aiBadge" style="background:#E3EDF8;color:#51677A">Read on this computer</span> Reports are read by local OCR and trained models, with no outside AI. Photos need your confirmation before anything is explained.</div>', unsafe_allow_html=True)
    st.selectbox("Explain in", list(LANGS), index=lang_index(), key="rp_lang")
    up = st.file_uploader("Report (PDF, or a clear photo)", type=["pdf", "png", "jpg", "jpeg"], key="rp_up")
    if up: process_report(up)
    rp = st.session_state.get("rp"); ready = bool(rp and up)
    if ready:
        n = rp["an"]["n"]; what = (f"<b>{n}</b> test results" if n else "the report") + (" with an AI explanation" if rp["an"].get("ai") else "")
        st.markdown(f'<div class="ok">I have read {what} from <b>{_esc(rp["name"])}</b>. Press Continue to see what it says.</div>', unsafe_allow_html=True)
    wiz_nav("rp_step", 4, "rp0", can_next=ready)

def rp_results(rp):
    an = rp["an"]; ai = an.get("ai"); code = LANGS[st.session_state.get("rp_lang", "English")]; t, ok = get_t(code); st.markdown("## What your report says")
    if code != "en" and not ok: st.caption(translation_error(code) or "Translation did not work. English is shown.")
    st.markdown(views.sev_banner(an["severity"], t), unsafe_allow_html=True)
    if ai:
        st.markdown(views.ai_report_html(ai, t), unsafe_allow_html=True)
        st.markdown('<div class="warn" style="margin-top:.6rem"><span class="aiBadge">AI-written</span> This explanation was written by AI from your report. It can make mistakes, so please check important values on your paper report and talk to your doctor.</div>', unsafe_allow_html=True)
        if not ai["readable"]: st.markdown('<div class="warn">Parts of this report were hard to read. Please check it with your doctor.</div>', unsafe_allow_html=True)
    ralerts = safety_alerts()
    if ralerts: st.markdown(views.safety_cards(ralerts, t), unsafe_allow_html=True)
    if an["n"]:
        st.markdown(f'<div class="strip" style="margin-top:1rem"><div><small>Tests read</small><b>{an["n"]}</b></div><div><small>Healthy range</small><b>{an["n_ok"]}</b></div><div><small>Outside the range</small><b>{len(an["flags"])}</b></div><div><small>No range printed</small><b>{an["n_na"]}</b></div></div>', unsafe_allow_html=True)
        st.markdown(views.good_news(an, t), unsafe_allow_html=True)
        if an["flags"]: st.markdown("### Test results to look at"); st.markdown(views.flag_cards(an, t), unsafe_allow_html=True)
        with st.expander("All test results"):
            trs = "".join("<tr><td>" + _esc(r["name"]) + "</td><td><b>" + format(r["value"], "g") + "</b> " + _esc(r["unit"]) + "</td><td>" + rng_text(r) + "</td><td>" + r["status"] + "</td></tr>" for r in rp["rows"])
            st.markdown('<table style="width:100%;border-collapse:collapse;font-size:.92rem"><tr style="text-align:left;background:#E6EEF2"><th style="padding:.4rem">Test</th><th>Result</th><th>Printed range</th><th>Status</th></tr>' + trs + "</table>", unsafe_allow_html=True)
    if rp["source"] == "ocr": st.markdown('<div class="warn">These values were read from an image and confirmed by you. Please still compare key values with your paper report.</div>', unsafe_allow_html=True)
    st.markdown('<p class="fine">Flags use the ranges printed on your report, which vary by lab, age and sex. This is general guidance. Only a doctor can interpret results for you.</p>', unsafe_allow_html=True)
    wiz_nav("rp_step", 4, "rp1", next_label="Next: how are you feeling?")

def report_flow():
    st.session_state.setdefault("rp_step", 0); step = st.session_state["rp_step"]; rp = st.session_state.get("rp"); steps(step, RSTEPS)
    if step == 0: rp_upload(rp)
    elif rp is None: set_step("rp_step", 0); st.rerun()
    elif step == 1: rp_results(rp)
    elif step == 2: rp_feel(rp)
    elif step == 3: rp_visit(rp)
    else: rp_plan(rp)

def rp_feel(rp):
    an = rp["an"]; sig = rp["sig"]; st.markdown("## How are you feeling?")
    st.markdown('<p class="stepnote">Tick anything you have noticed lately. This helps me tailor your advice and spot anything that should not wait. It is not a diagnosis.</p>', unsafe_allow_html=True)
    urgent = False
    for i, (label, urg) in enumerate(care.symptom_options(an["areas"])):
        if st.checkbox(label, key=f"rp_sym_{sig}_{i}") and urg: urgent = True
    free = st.text_input("Anything else you want to tell me? (optional)", key=f"rp_free_{sig}")
    if free:
        g = G.respond(free)
        if g and g["level"] == "RED": urgent = True; st.markdown(guide_card(g, lambda s: s), unsafe_allow_html=True)
    st.session_state["rp_urgent"] = urgent
    if urgent: st.markdown('<div class="sev" style="--c:#C4352B;--bg:#FDECEA;--bd:#F1B8B2"><div><h2>Please get help now</h2><p>One of the things you ticked can be serious. Call 112 or go to the nearest hospital. Do not wait for an appointment.</p></div></div>', unsafe_allow_html=True)
    else: st.markdown('<div class="ok">Thank you. Nothing you ticked needs emergency help. Continue and I will build your plan.</div>', unsafe_allow_html=True)
    wiz_nav("rp_step", 4, "rp2", next_label="Next: your doctor visit")

def rp_visit(rp):
    sig = rp["sig"]; today = dt.date.today(); st.markdown("## Your doctor visit")
    st.markdown('<p class="stepnote">Your advice changes depending on whether you have seen a doctor yet, so please tell me where you are.</p>', unsafe_allow_html=True)
    opts = ["I have not seen a doctor about this yet", "I have an appointment booked", "I have already seen a doctor about this"]
    choice = st.radio("Where are you now?", opts, key=f"ap_status_{sig}")
    ap = {"status": "none"}
    if choice == opts[1]: ap = {"status": "booked", "date": st.date_input("Appointment date", today + dt.timedelta(days=3), min_value=today, key=f"ap_date_{sig}")}
    elif choice == opts[2]:
        d = st.date_input("When did you see the doctor?", today, max_value=today, key=f"ap_seen_{sig}"); ap = {"status": "seen", "date": d}
        if st.checkbox("I have a follow-up visit booked", key=f"ap_hasfu_{sig}"): ap["followup"] = st.date_input("Follow-up date", today + dt.timedelta(days=7), min_value=today, key=f"ap_fu_{sig}")
    st.session_state["rp_ap"] = ap
    wiz_nav("rp_step", 4, "rp3", next_label="See my care plan")

def rp_plan(rp):
    an = rp["an"]; ap = st.session_state.get("rp_ap", {"status": "none"}); urgent = st.session_state.get("rp_urgent", False)
    code = LANGS[st.session_state.get("rp_lang", "English")]; t, ok = get_t(code); plan = care.build_plan(an, urgent, ap)
    st.markdown("## Your care plan")
    if code != "en" and not ok: st.caption(translation_error(code) or "Translation did not work. English is shown.")
    st.markdown(views.sev_banner(plan["severity"], t), unsafe_allow_html=True)
    palerts = safety_alerts()
    if palerts: st.markdown(views.safety_cards(palerts, t, compact=True), unsafe_allow_html=True)
    st.markdown("### What to do next"); st.markdown('<ul>' + "".join("<li>" + views.E(t, x) + "</li>" for x in plan["steps"]) + "</ul>", unsafe_allow_html=True)
    if plan["prep"]: st.markdown("### Get ready for your visit"); st.markdown("<ul>" + "".join("<li>" + views.E(t, x) + "</li>" for x in plan["prep"]) + "</ul>", unsafe_allow_html=True)
    title = "Keeping well after your visit" if ap["status"] == "seen" else "While you wait for your doctor"
    st.markdown("### " + title); st.markdown("<ul>" + "".join("<li>" + views.E(t, x) + "</li>" for x in plan["habits"]) + "</ul>", unsafe_allow_html=True)
    st.markdown("### What to eat: your food guide"); st.caption("The bars show how often to have each food. These are general food ideas, not a prescribed diet. Your doctor or a dietitian can personalise them.")
    for area, g in care.guide_for(an["areas"]):
        st.markdown("#### " + g["title"]); st.markdown(views.plate(g["plate"], t) + views.food_chart(care.foods_for(area, an), t), unsafe_allow_html=True)
    st.markdown("### Warning signs: get help the same day if you notice"); st.markdown("<ul>" + "".join("<li>" + views.E(t, x) + "</li>" for x in plan["watch"]) + "</ul>", unsafe_allow_html=True)
    st.markdown("### Questions to ask your doctor"); st.markdown("<ul>" + "".join("<li>" + views.E(t, x) + "</li>" for x in plan["questions"]) + "</ul>", unsafe_allow_html=True)
    secs = [(care.HEAD[plan["severity"]][0], "p", [care.HEAD[plan["severity"]][1], care.HEAD[plan["severity"]][2]]), ("What to do next", "ul", plan["steps"])]
    if plan["prep"]: secs.append(("Get ready for your visit", "ul", plan["prep"]))
    if palerts: secs.insert(0, ("Safety check: please read first", "ul", [f'{x["title"]}: {x["medicine"]}. {x["action"]} (Source: {x["trigger_source"]})' for x in palerts]))
    secs += [("Results to discuss", "ul", [f["r"]["name"] + " " + format(f["r"]["value"], "g") + " " + f["r"]["unit"] + " (range " + rng_text(f["r"]) + ")" for f in an["flags"][:12]] or ["No results outside the printed ranges."]), (title, "ul", plan["habits"]),
             ("Foods to favour", "ul", [n for a, g in care.guide_for(an["areas"]) for n, lv in care.foods_for(a, an) if lv >= 3][:10]), ("Go easy on", "ul", [n for a, g in care.guide_for(an["areas"]) for n, lv in care.foods_for(a, an) if lv == 1][:10]),
             ("Warning signs", "ul", plan["watch"]), ("Questions for your doctor", "ul", plan["questions"])]
    if an.get("ai"): secs.insert(1, ("What your report says", "p", [an["ai"]["summary"]] + ([an["ai"]["see_doctor"]] if an["ai"]["see_doctor"] else [])))
    who = (me() or {}).get("name", "") + "   " + dt.date.today().strftime("%d %b %Y")
    st.download_button("Download my care plan (PDF)", RP.html_to_pdf(RP.doc_html("My care plan", who, secs)), file_name="MediScreen_care_plan.pdf", mime="application/pdf", type="primary", width="stretch")
    if code != "en" and ok: st.download_button("Download in " + st.session_state["rp_lang"] + " (opens in your browser)", RP.doc_html("My care plan", who, secs, t, code, code in RTL), file_name=f"MediScreen_care_plan_{code}.html", mime="text/html", width="stretch")
    c1, c2 = st.columns(2); c1.button("Log a reading", key="rp4_log", on_click=goto_page, args=("My health",), width="stretch"); c2.button("Check a symptom", key="rp4_sym", on_click=goto_page, args=("Symptoms",), width="stretch")
    st.markdown('<p class="fine">This is general guidance, not a diagnosis or a prescription. I never suggest medicines here. Please follow your doctor.</p>', unsafe_allow_html=True)
    wiz_nav("rp_step", 4, "rp4")

# ---------- prescription ----------
XSTEPS = ["Add prescription", "Check what I read", "Your medicines"]
def rx_set(data, source, img=None):
    st.session_state.pop("rx_fail", None)
    for k in [k for k in st.session_state if str(k).startswith("rxe_")]: del st.session_state[k]
    st.session_state["rx"] = dict(data, source=source, img=img, sig=hashlib.md5(json.dumps(data, sort_keys=True).encode()).hexdigest()[:8]); st.session_state["rx_step"] = 0

def rx_flow():
    st.session_state.setdefault("rx_step", 0); step = st.session_state["rx_step"]; rx = st.session_state.get("rx"); steps(step, XSTEPS)
    if step == 0: rx_add(rx)
    elif rx is None: set_step("rx_step", 0); st.rerun()
    elif step == 1: rx_check(rx)
    else: rx_explain(rx)

def rx_add(rx):
    st.markdown("## Add your prescription"); guest_note()
    st.markdown('<div class="note">Take a clear, well-lit photo of the whole prescription, or upload a scan. I read the handwriting, work out what the medicines are for, and explain each one and when to take it, using what your doctor wrote.</div>', unsafe_allow_html=True)
    st.markdown('<div class="aibox"><span class="aiBadge" style="background:#E3EDF8;color:#51677A">Read on this computer</span> Printed prescriptions are read by local OCR and trained models, with no outside AI. Handwriting is passed to the AI reader automatically if one is connected; otherwise you will be asked to type it.</div>', unsafe_allow_html=True)
    up = st.file_uploader("Prescription photo or PDF (printed)", type=["png", "jpg", "jpeg", "pdf"], key="rx_up")
    if up and not (up.name or "").lower().endswith(".pdf"): st.image(up.getvalue(), width=320)
    if up and st.button("Read my prescription", type="primary", key="rx_read", width="stretch"):
        pl = ui.Pipeline(ui.PIPE_OCR, "Reading your prescription on this computer")
        is_pdf = (up.name or "").lower().endswith(".pdf"); raw = up.getvalue()
        try: data = RXL.read_prescription_file(raw, up.name or "")
        except Exception as e: data = dict(medicines=[], raw_text="", note="This file could not be read (" + str(e)[:80] + ").", legible=False, diagnosis="", notes="", patient_name="", doctor_name="", date="")
        ai_used, ai_err = False, ""
        if not data["medicines"] and llm.available():          # local OCR found nothing (handwriting): AI vision transcribes it; the patient still confirms every line in the next step
            try:
                ai = llm.read_prescription(llm.to_images(raw, up.name or ""))
                if ai["medicines"]: data, ai_used = dict(ai, note=""), True
            except Exception as e: ai_err = str(e)
        pl.at(1); time.sleep(.2); pl.at(2); time.sleep(.2); pl.at(3); time.sleep(.15); pl.done()
        if data["medicines"]: rx_set(data, "ai" if ai_used else "ocr", None if is_pdf else raw)
        else:
            st.session_state["rx_fail"] = dict(note=data.get("note") or "Please try a clearer, closer photo of a printed prescription, or type the medicines below.", ai_err=ai_err, img=None if is_pdf else raw, ai=llm.available())
    fail = st.session_state.get("rx_fail")
    if fail and not st.session_state.get("rx"):
        why = ("The AI could not read it either (" + fail["ai_err"].rstrip(".") + "). ") if fail["ai_err"] else ("" if fail["ai"] else "This looks like handwriting, which the on-computer reader cannot read, and no AI reader is connected. ")
        st.markdown('<div class="warn"><b>I could not read the medicines from this photo.</b> ' + _esc(why + "Please type them below, one per line, exactly as you see them (for example: Tab Thyrox 75mcg 1-0-0 30 days). I will still check and explain them.") + "</div>", unsafe_allow_html=True)
        if fail.get("img"): st.image(fail["img"], caption="Your photo, to copy from", width="stretch")
    with st.expander("Type the medicines instead", expanded=bool(st.session_state.get("rx_fail") and not st.session_state.get("rx"))):
        typed = st.text_area("One medicine per line, for example:  Dolo 650 1-0-1 after food 5 days", key="rx_typed", height=110)
        if st.button("Use these medicines", key="rx_use_typed"):
            if typed.strip(): rx_set(dict(patient_name="", doctor_name="", date="", diagnosis="", medicines=D.parse_typed(typed), notes="", legible=True, raw_text=""), "typed")
            else: st.warning("Type at least one medicine first.")
    if st.button("Try a sample prescription", key="rx_sample", width="stretch"): rx_set(D.SAMPLE_RX, "sample")
    rx = st.session_state.get("rx")
    if rx: st.markdown(f'<div class="ok">I have <b>{len(rx["medicines"])}</b> medicine(s) ready ({"sample prescription, not real" if rx["source"] == "sample" else "typed by you" if rx["source"] == "typed" else "read from your handwriting by AI; please check every name carefully" if rx["source"] == "ai" else "read from your photo on this computer; please check each name"}). Press Continue to check them.</div>', unsafe_allow_html=True)
    wiz_nav("rx_step", 2, "rx0", can_next=bool(rx))

def rx_final(rx):
    out = []
    for i, m in enumerate(rx["medicines"]):
        sig = rx["sig"]
        if st.session_state.get(f"rxe_del_{i}_{sig}"): continue
        m = dict(m); default = " ".join(x for x in (m.get("dose"), m.get("frequency"), m.get("instructions"), m.get("duration")) if x)
        name = st.session_state.get(f"rxe_name_{i}_{sig}", m["name"]); tm = st.session_state.get(f"rxe_time_{i}_{sig}", default)
        if name != m["name"]: m["name"] = name
        if tm != default: m.update(dose="", frequency=tm, instructions="", duration="")
        out.append(m)
    return out

def rx_check(rx):
    sig = rx["sig"]; st.markdown("## Check what I read")
    st.markdown('<p class="stepnote">Handwriting can be hard to read, so please compare this with your prescription. Fix anything that looks wrong.</p>', unsafe_allow_html=True)
    if not rx.get("legible", True): st.markdown('<div class="warn">The writing was hard to read overall. Please check every item carefully with your pharmacist.</div>', unsafe_allow_html=True)
    c1, c2 = st.columns([1, 2]) if rx.get("img") else (None, st.container())
    if c1 is not None: c1.image(rx["img"], caption="Your photo", width="stretch")
    with c2:
        meta = [x for x in (("Patient: " + rx["patient_name"]) if rx.get("patient_name") else "", ("Doctor: " + rx["doctor_name"]) if rx.get("doctor_name") else "", ("Date: " + rx["date"]) if rx.get("date") else "") if x]
        if meta: st.markdown('<div class="note">' + " &nbsp;|&nbsp; ".join(_esc(x) for x in meta) + "</div>", unsafe_allow_html=True)
        if rx.get("diagnosis"): st.markdown(f'<div class="note" style="margin-top:.5rem">The doctor wrote: <b>{_esc(rx["diagnosis"])}</b></div>', unsafe_allow_html=True)
    if rx["source"] == "ai": st.markdown('<div class="warn"><span class="aiBadge">AI-read handwriting</span> Handwriting is easy to misread, even for AI. Compare every medicine name and timing with your photo, and confirm with your pharmacist before taking anything.</div>', unsafe_allow_html=True)
    if rx.get("raw_text") and rx.get("legible", True):
        with st.expander("What I could read on the prescription (raw text)"): st.text(rx["raw_text"])
    for i, m in enumerate(rx["medicines"]):
        conf = {"high": ("c-ok", "Read clearly"), "medium": ("c-na", "Mostly clear"), "low": ("c-low", "Hard to read")}[m.get("confidence", "medium")]
        default = " ".join(x for x in (m.get("dose"), m.get("frequency"), m.get("instructions"), m.get("duration")) if x)
        st.markdown(f'<div class="act"><b>{_esc((m["name"] + " " + m.get("strength", "")).strip())}</b><span class="chip {conf[0]}">{conf[1]}</span><small>{_esc(default or "timing not written")}</small></div>', unsafe_allow_html=True)
        with st.expander("Something wrong? Edit this medicine"):
            st.text_input("Medicine name", value=m["name"], key=f"rxe_name_{i}_{sig}"); st.text_input("How it is written (for example: 1-0-1 after food, 5 days)", value=default, key=f"rxe_time_{i}_{sig}")
            st.checkbox("Remove this medicine (it was misread or is not mine)", key=f"rxe_del_{i}_{sig}")
    ok = st.checkbox("I have compared this with my prescription, or I will check it with my pharmacist.", key=f"rxe_ok_{sig}")
    wiz_nav("rx_step", 2, "rx1", can_next=ok, next_label="Explain my medicines")

def rx_explain(rx):
    sig = rx["sig"]; code = LANGS[st.session_state.get("rx_lang", "English")]; first = ("_trdone_" + sig + code) not in st.session_state
    with st.spinner("Preparing your explanation") if (code != "en" and first) else st.container():
        t, ok = get_t(code)
        items = D.analyse(rx_final(rx)); reasons, cats = D.likely_reasons(items); dup = D.duplicates(items); sched, extra = D.schedule(items); dx = D.explain_dx(rx.get("diagnosis", ""))
        st.markdown("## Your medicines, explained"); st.selectbox("Explain in", list(LANGS), index=lang_index(), key="rx_lang")
        if code != "en" and not ok: st.caption(translation_error(code) or "Translation did not work. English is shown.")
        if rx["source"] == "sample": st.markdown('<div class="warn">This is a <b>sample prescription</b>, not a real one. It shows how the explanation will look.</div>', unsafe_allow_html=True)
        why = []
        if dx: why.append(f'{views.E(t, "Your doctor wrote")}: <b>{_esc(rx["diagnosis"])}</b>, {views.E(t, "which means")} {views.E(t, dx)}.')
        if reasons: why.append(views.E(t, "Based on the medicines, this looks like treatment for") + ": " + views.E(t, "; ".join(reasons)) + ". " + views.E(t, "Your doctor's own diagnosis may differ."))
        if not why: why.append(views.E(t, "I could not tell what this prescription is for from the medicine names."))
        st.markdown('<div class="note"><b>' + views.E(t, "What this prescription is probably for") + "</b><br>" + "<br>".join(why) + "</div>", unsafe_allow_html=True)
        alerts = safety_alerts(items)
        if alerts: st.markdown(views.safety_cards(alerts, t), unsafe_allow_html=True)
        for ing, names in dup: st.markdown('<div class="warn"><b>' + views.E(t, "Check this with your pharmacist") + ":</b> " + views.E(t, " and ".join(names) + " both contain " + ing + ". Do not add extra " + ing + " on your own. Ask whether you should take both.") + "</div>", unsafe_allow_html=True)
        if "Pregnancy" in profile().get("conditions", []): st.markdown('<div class="warn">' + views.E(t, "You told us you are pregnant. Please confirm every medicine with your doctor or pharmacist.") + "</div>", unsafe_allow_html=True)
        if any(i["entry"] is None for i in items): st.markdown('<div class="warn">' + views.E(t, "I could not identify every medicine. I do not guess, so those are marked below. Please ask your pharmacist about them.") + "</div>", unsafe_allow_html=True)
        sc = views.schedule_table(sched, extra, t)
        if sc: st.markdown("### " + views.E(t, "Your day at a glance")); st.markdown(sc, unsafe_allow_html=True)
        st.markdown("### " + views.E(t, "Each medicine")); st.markdown(views.med_cards(items, t), unsafe_allow_html=True)
        if rx.get("notes"): st.markdown('<div class="note"><b>' + views.E(t, "Notes written on the prescription") + ":</b> " + _esc(rx["notes"]) + "</div>", unsafe_allow_html=True)
        tips = [G.TOPICS[D.TOPIC[c]] for c in dict.fromkeys(cats) if c in D.TOPIC and D.TOPIC[c] in G.TOPICS]; seen_topics, tp_list = set(), []
        for tp in tips:
            if tp["title"] not in seen_topics: seen_topics.add(tp["title"]); tp_list.append(tp)
        steps_tip = [x for tp in tp_list[:2] for x in tp["steps"][:3]]; warn_tip = [x for tp in tp_list[:2] for x in tp["warn"][:2]]
        if steps_tip:
            st.markdown("### " + views.E(t, "While you recover")); st.markdown("<ul>" + "".join("<li>" + views.E(t, x) + "</li>" for x in steps_tip) + "</ul>", unsafe_allow_html=True)
            st.markdown("#### " + views.E(t, "See a doctor promptly if")); st.markdown("<ul>" + "".join("<li>" + views.E(t, x) + "</li>" for x in warn_tip) + "</ul>", unsafe_allow_html=True)
        st.markdown('<div class="note"><b>' + views.E(t, "Always") + ":</b> " + views.E(t, "Follow your doctor's prescription, not this app, if they ever differ. Never change a dose or stop a medicine on your own. Ask your pharmacist if anything is unclear.") + "</div>", unsafe_allow_html=True)
        secs = [("What this is for", "p", [re.sub(r"<[^>]+>", "", " ".join(why))]), ("Your day at a glance", "ul", [k + ": " + ", ".join(v) for k, v in {**sched, **extra}.items()] or ["Not clear from the prescription."]),
                ("Each medicine", "ul", [(i["entry"]["name"] if i["entry"] else i.get("name", "Medicine")) + ": " + (i["entry"]["purpose"] + " " if i["entry"] else "Could not be identified, ask your pharmacist. ") + i["timing"]["plain"] for i in items]),
                ("While you recover", "ul", steps_tip or ["Rest and drink fluids."]), ("See a doctor promptly if", "ul", warn_tip or ["You feel worse or are worried."])]
        if alerts: secs.insert(0, ("Safety check: please read first", "ul", [f'{x["title"]}: {x["medicine"]}. {x["explanation"]} {x["action"]} (Source: {x["trigger_source"]})' for x in alerts]))
        who = "Medicine plan   " + dt.date.today().strftime("%d %b %Y")
        st.download_button("Download my medicine plan (PDF)", RP.html_to_pdf(RP.doc_html("My medicine plan", who, secs)), file_name="MediScreen_medicine_plan.pdf", mime="application/pdf", type="primary", width="stretch")
        if code != "en" and ok: st.download_button("Download in " + st.session_state["rx_lang"] + " (opens in your browser)", RP.doc_html("My medicine plan", who, secs, t, code, code in RTL), file_name=f"MediScreen_medicine_plan_{code}.html", mime="text/html", width="stretch")
        st.session_state["_trdone_" + sig + code] = True
    if uid() and st.session_state.get("rx_saved") != sig:
        save("prescription", "Prescription" + (": " + rx["diagnosis"] if rx.get("diagnosis") else ""), f'{len(items)} medicines: ' + ", ".join((i["entry"]["name"] if i["entry"] else i.get("name", "?")) for i in items)[:140],
             {"diagnosis": rx.get("diagnosis", ""), "source": rx["source"], "medicines": [dict(written=i.get("name", ""), identified=(i["entry"]["name"] if i["entry"] else ""), ingredients=(i["entry"]["ingredients"] if i["entry"] else []), how=i["timing"]["plain"], slots=[n for n, _ in i["timing"]["slots"]], prn=bool(i["timing"]["only_if_needed"])) for i in items]}); st.session_state["rx_saved"] = sig
    c1, c2 = st.columns(2); c1.button("Check a symptom", key="rx2_sym", on_click=goto_page, args=("Symptoms",), width="stretch"); c2.button("Log a reading", key="rx2_log", on_click=goto_page, args=("My health",), width="stretch")
    wiz_nav("rx_step", 2, "rx2")

# ================= MY HEALTH =================
def delete_cb(rid): db.delete_record(uid(), rid)
def delete_vital_cb(vid): db.delete_vital(uid(), vid)

def health_log():
    kind = st.selectbox("What did you measure?", ["Blood pressure", "Blood sugar", "Weight"], key="v_kind"); v2 = None; ctx = ""
    with st.form("v_form_" + kind, clear_on_submit=True, border=False):
        a, b = st.columns(2)
        if kind == "Blood pressure": v1 = a.number_input("Top number (systolic)", 60, 260, 120, key="bp1"); v2 = b.number_input("Bottom number (diastolic)", 30, 160, 80, key="bp2")
        elif kind == "Blood sugar": v1 = a.number_input("Blood sugar (mg/dL)", 20, 600, 100, key="bs1"); ctx = b.selectbox("When was it taken?", ["Fasting", "After a meal", "Random"], key="bs2")
        else: v1 = a.number_input("Weight (kg)", 20.0, 250.0, 65.0, step=0.1, key="wt1")
        d = st.date_input("Date", dt.date.today(), max_value=dt.date.today(), key="v_date_" + kind); note = st.text_input("Note (optional)", key="v_note_" + kind)
        sv = st.form_submit_button("Save reading", type="primary", width="stretch")
    if sv:
        db.add_vital(uid(), kind, float(v1), None if v2 is None else float(v2), ctx, dt.datetime.combine(d, dt.datetime.now().time()).strftime("%Y-%m-%d %H:%M"), note)
        lab, cls, msg = vital_flag(kind, float(v1), None if v2 is None else float(v2), ctx)
        st.markdown(f'<div class="note"><b>Saved.</b><span class="chip {cls}">{lab}</span><br>{msg}<br><small>This is a general guide. Your doctor may set different targets for you.</small></div>', unsafe_allow_html=True)
    rows = db.list_vitals(uid(), kind, limit=60)
    if not rows: st.caption("No readings of this type yet."); return
    asc = list(reversed(rows)); idx = pd.to_datetime([r["taken"] for r in asc])
    if kind == "Blood pressure": df = pd.DataFrame({"Systolic": [r["v1"] for r in asc], "Diastolic": [r["v2"] for r in asc]}, index=idx); st.line_chart(df, color=["#0A6CD1", "#0FB5A6"], height=260)
    else: df = pd.DataFrame({kind: [r["v1"] for r in asc]}, index=idx); st.line_chart(df, color=["#0A6CD1"], height=260)
    st.markdown("#### Recent readings")
    for r in rows[:8]:
        lab, cls, _ = vital_flag(kind, r["v1"], r["v2"], r["context"]); c1, c2 = st.columns([5, 1], vertical_alignment="center")
        c1.markdown(f'<div class="act" style="border:0;padding:.2rem 0"><b>{_esc(fmt_vital(r))}</b><span class="chip {cls}">{lab}</span><small>{_esc(r["taken"][:10])}</small></div>', unsafe_allow_html=True)
        c2.button("Delete", key=f"dv_{r['id']}", on_click=delete_vital_cb, args=(r["id"],))

def show_record(r):
    d, k = r["data"], r["kind"]
    if k == "symptom": st.caption("You asked: " + d.get("q", "")); st.markdown(d.get("html", ""), unsafe_allow_html=True)
    elif k == "report":
        rows = [dict(x, known=RR.known(x["raw"])) for x in d.get("rows", [])]; st.markdown(r["summary"]); st.markdown(reader_html(rows, lambda s: s) or '<div class="note">No test was flagged outside a printed range.</div>', unsafe_allow_html=True)
    elif k == "analysis":
        st.markdown("**" + r["summary"] + "**")
        if d.get("flagged"): st.markdown("Results outside the range: " + ", ".join(d["flagged"]))
    elif k == "prescription":
        st.markdown("**" + r["summary"] + "**")
        for m in d.get("medicines", []): st.markdown("- " + (m.get("identified") or m.get("written") or "Medicine") + ": " + m.get("how", ""))
    elif k == "screening":
        st.markdown("**" + r["summary"] + "**")
        for s in d.get("reasons", []): st.markdown("- " + s)
        if r.get("blob"): st.download_button("Download this report (PDF)", r["blob"], file_name=f"MediScreen_{d.get('report_id', r['id'])}.pdf", mime="application/pdf", key=f"dl_{r['id']}")

def history():
    c1, c2 = st.columns([2, 3]); kinds = c1.selectbox("Show", ["Everything", "Symptoms", "Lab reports", "Prescriptions"], key="h_kind"); q = c2.text_input("Search your history", key="h_search")
    sel = {"Everything": None, "Symptoms": ["symptom"], "Lab reports": ["report", "analysis", "screening"], "Prescriptions": ["prescription"]}[kinds]
    recs = db.list_records(uid(), kinds=sel, limit=30, search=q)
    if not recs: st.markdown('<div class="note">Nothing found. Only you can see this history.</div>', unsafe_allow_html=True); return
    for rr in recs:
        with st.expander(f'{rr["created"]}  |  {KIND.get(rr["kind"], rr["kind"])}  |  {rr["title"]}'):
            full = db.get_record(uid(), rr["id"])
            if full: show_record(full)
            portal.share_box(uid(), rr["id"])
            st.button("Delete this entry", key=f"del_{rr['id']}", on_click=delete_cb, args=(rr["id"],))

def my_health():
    back_bar(); st.markdown("## My health")
    if is_guest(): guest_note(); st.markdown('<div class="note">The health log and history need an account so your readings stay private and saved.</div>', unsafe_allow_html=True); return
    t1, t2 = st.tabs(["Health log", "History"])
    with t1: health_log()
    with t2: history()

# ================= ACCOUNT =================
def backup_panel():
    codes = st.session_state.get("tf_backup")
    if not codes: return
    st.markdown('<div class="sec"><h4>Save your backup codes now</h4><p>Each code works once if you lose your phone. They will not be shown again.</p><div class="bk">' + "".join(f"<code>{_esc(c)}</code>" for c in codes) + "</div></div>", unsafe_allow_html=True)
    st.download_button("Download backup codes", "MediScreen backup codes (each works once)\n\n" + "\n".join(codes) + "\n", file_name="mediscreen_backup_codes.txt", width="stretch")
    st.button("I have saved them", key="tf_saved", on_click=lambda: st.session_state.pop("tf_backup", None))

def security_section(u):
    st.markdown("### Sign-in security")
    if u["provider"] == "google":
        st.markdown('<div class="sec"><h4>Signed in with Google</h4><p>Your account is protected by Google, including any 2-Step Verification you have turned on in your Google account.</p></div>', unsafe_allow_html=True); return
    backup_panel()
    if u.get("twofa"):
        st.markdown(f'<div class="sec"><h4>Two-step verification <span class="chip c-ok">On</span></h4><p>Signing in needs your password and a 6-digit code from your authenticator app. Backup codes left: <b>{db.backup_left(u["id"])}</b>.</p></div>', unsafe_allow_html=True)
        with st.expander("Turn off two-step verification"):
            code = st.text_input("Enter a current code or a backup code", key="tf_off_code")
            if st.button("Turn off", key="tf_off"):
                ok, msg = db.twofa_disable(u["id"], code) if code.strip() else (False, "Enter a code first.")
                if ok: st.session_state["user"] = db.get_user(u["id"]); st.rerun()
                else: st.error(msg)
        return
    st.markdown('<div class="sec"><h4>Two-step verification <span class="chip c-na">Off</span></h4><p>Adds a second check when you sign in: your password plus a 6-digit code from an authenticator app on your phone. Even if someone learns your password, they cannot get in.</p></div>', unsafe_allow_html=True)
    if st.button("Set up two-step verification", key="tf_start"): st.session_state["tf_setup"] = db.twofa_begin(u["id"])
    setup = st.session_state.get("tf_setup")
    if setup:
        secret, uri = setup
        st.markdown("**1.** Install an authenticator app on your phone, for example Google Authenticator, Microsoft Authenticator or Authy.  \n**2.** Scan this QR code in the app, or type the key under it.  \n**3.** Enter the 6-digit code the app shows.")
        c1, c2 = st.columns([1, 2], vertical_alignment="center"); c1.image(ui.qr_png(uri), width=190); c2.markdown("Key to type instead of scanning:"); c2.code(secret, language=None)
        code = st.text_input("6-digit code from the app", key="tf_code", max_chars=8)
        if st.button("Turn on", type="primary", key="tf_confirm"):
            codes, msg = db.twofa_confirm(u["id"], code) if code.strip() else (None, "Enter the 6-digit code first.")
            if codes: st.session_state.pop("tf_setup", None); st.session_state["tf_backup"] = codes; st.session_state["user"] = db.get_user(u["id"]); st.rerun()
            else: st.error(msg)

def account():
    back_bar(); st.markdown("## Account")
    if is_guest(): guest_note(); st.markdown('<div class="note">Create an account to save your history, readings and preferences.</div>', unsafe_allow_html=True); st.button("Create an account", on_click=sign_out); return
    u = me(); p = u.get("profile", {}); st.markdown(f'<div class="note">Signed in as <b>{_esc(u["email"])}</b> ({"Google" if u["provider"] == "google" else "email and password"}).</div>', unsafe_allow_html=True)
    st.markdown("### Your details"); st.caption("These help keep advice safe for you. They are optional and stay in your account.")
    with st.form("profile", border=False):
        name = st.text_input("Name", value=u["name"]); c1, c2, c3 = st.columns(3)
        age = c1.number_input("Age", 0, 120, int(p.get("age") or 30)); sex = c2.selectbox("Sex", ["Not specified", "Female", "Male", "Other"], index=["Not specified", "Female", "Male", "Other"].index(p.get("sex", "Not specified")))
        height = c3.number_input("Height (cm, optional)", 0, 250, int(p.get("height") or 0))
        conds = st.multiselect("Health conditions", CONDITIONS, default=[c for c in p.get("conditions", []) if c in CONDITIONS], help="Used so the Health Guide hides home and herbal suggestions that may not be safe for you.")
        lang = st.selectbox("Preferred language", list(LANGS), index=lang_index())
        sv = st.form_submit_button("Save details", type="primary", width="stretch")
    if sv:
        db.update_profile(u["id"], name or u["name"], {"age": age, "sex": sex, "height": height or None, "conditions": conds, "language": lang}); st.session_state["user"] = db.get_user(u["id"]); st.success("Saved."); st.rerun()
    security_section(u)
    st.markdown("### Your data and privacy")
    st.markdown("- Your history is stored under your account and is shown only when you are signed in.\n- Passwords are stored as one-way hashes, never as plain text.\n- This is a student prototype: whoever runs the server can technically access its database, and sign-in does not yet include email verification or password reset.\n- You can download or delete everything at any time.")
    st.download_button("Download all my data (JSON)", json.dumps(db.export_all(u["id"]), indent=2, default=str), file_name="my_mediscreen_data.json", mime="application/json", width="stretch")
    with st.expander("Delete my history"):
        ok = st.checkbox("Delete all my saved activity and readings", key="del_h")
        if st.button("Delete history", disabled=not ok): db.delete_history(u["id"]); st.success("Your history was deleted.")
    with st.expander("Delete my account"):
        typed = st.text_input("Type DELETE to confirm", key="del_a")
        if st.button("Delete account permanently", disabled=typed != "DELETE"): db.delete_account(u["id"]); sign_out(); st.rerun()

# ================= router =================
sync_google()
import time as _t
IDLE = 30 * 60
if me() and not is_guest():
    if _t.time() - st.session_state.get("last_active", _t.time()) > IDLE:
        sign_out(); st.session_state["auth_mode"] = "signin"; st.session_state["stage"] = "auth"; st.session_state["notice"] = "You were signed out after 30 minutes of inactivity to protect your health data."; st.rerun()
st.session_state["last_active"] = _t.time()
if not me():
    if st.session_state.get("pending"): twofa_screen()
    else: ((lambda: entry.chooser(to_auth, as_guest)) if st.session_state.get("stage", "welcome") == "welcome" else auth_screen)()
    st.stop()
if me().get("role") == "doctor":
    portal.doctor_home(me(), sign_out); st.stop()
st.session_state.setdefault("nav", "Home"); sidebar()
{"Home": home, "Symptoms": symptoms, "Reports and prescriptions": reports_page, "My health": my_health, "Account": account}[st.session_state["nav"]]()
def dock_save(resp, q, html): save("symptom", resp["title"], q, {"q": q, "level": resp["level"], "html": html})
chat_dock.render(guide_profile(), ai_on(), None if is_guest() else dock_save)
ui.flush_translations()
