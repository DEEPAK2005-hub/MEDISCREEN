"""Entry page (two portals), doctor portal screens, and patient 'share with a doctor' UI."""
import streamlit as st, html as _h, json
import db, guide as G
from ui import PULSE, _esc

CSS = """<style>
.hx{position:relative;overflow:hidden;border-radius:26px;padding:2.4rem 2.2rem 2rem;margin:.2rem 0 1.2rem;color:#fff;
 background:linear-gradient(120deg,#0857A8 0%,#009FC2 38%,#0FB5A6 70%,#7BD389 100%);background-size:220% 220%;animation:gshift 14s ease-in-out infinite}
@keyframes gshift{0%,100%{background-position:0% 50%}50%{background-position:100% 50%}}
.hx h1{color:#fff;font-size:clamp(2rem,4.6vw,3.4rem);line-height:1.05;margin:.2rem 0 .7rem;max-width:17ch}
.hx p{color:#E8FBF7;font-size:1.1rem;max-width:54ch;line-height:1.5}
.hx .rot{color:#FFF6C9;height:2.1rem}
.hx .blob{position:absolute;border-radius:50%;filter:blur(2px);opacity:.22;background:#fff;animation:float 9s ease-in-out infinite}
.hx .b1{width:210px;height:210px;right:-50px;top:-60px}.hx .b2{width:120px;height:120px;right:22%;bottom:-40px;animation-delay:2s}.hx .b3{width:70px;height:70px;left:46%;top:14%;animation-delay:4s}
@keyframes float{0%,100%{transform:translateY(0) scale(1)}50%{transform:translateY(-18px) scale(1.08)}}
.hx .ecg{position:absolute;left:0;right:0;bottom:12px;opacity:.5}
.hx .ecg path{stroke-dasharray:900;animation:ecg 4.5s linear infinite}
@keyframes ecg{0%{stroke-dashoffset:900}60%,100%{stroke-dashoffset:0}}
.fl{position:absolute;font-size:1.7rem;opacity:.9;animation:float 7s ease-in-out infinite}
.pcards{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:1rem;margin:.4rem 0 1rem}
.pc{border-radius:20px;padding:1.3rem 1.4rem;color:#0A2A4A;border:1px solid rgba(0,0,0,.05);box-shadow:0 8px 26px rgba(13,36,54,.08);transition:transform .25s,box-shadow .25s}
.pc:hover{transform:translateY(-4px);box-shadow:0 14px 34px rgba(13,36,54,.14)}
.pc.pat{background:linear-gradient(160deg,#E2F6F2,#CDEFF5)}.pc.doc{background:linear-gradient(160deg,#E7EEFF,#D8F0E8)}
.pc h3{margin:.4rem 0 .3rem;font-size:1.4rem}.pc ul{margin:.3rem 0 .2rem;padding-left:1.1rem;color:#2C4656;line-height:1.6;font-size:.98rem}
.pc .ic{width:54px;height:54px;border-radius:16px;display:flex;align-items:center;justify-content:center;font-size:1.7rem;background:#fff;box-shadow:0 4px 12px rgba(0,0,0,.08)}
.flow{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:.9rem;margin:.4rem 0 1.2rem}
.flow div{background:#fff;border:1px solid #CFE3F7;border-radius:16px;padding:1rem 1.1rem;position:relative}
.flow b{display:inline-flex;width:30px;height:30px;border-radius:50%;background:linear-gradient(135deg,#009FC2,#0FB5A6);color:#fff;align-items:center;justify-content:center;margin-bottom:.4rem}
.mlbox{background:#0A2A4A;color:#DDF3F7;border-radius:18px;padding:1.1rem 1.3rem;margin:.4rem 0 1rem;font-family:ui-monospace,Menlo,Consolas,monospace;font-size:.9rem}
.mlbox .q{color:#FFF6C9}.mlbox .r{display:flex;justify-content:space-between;border-bottom:1px dashed #27465C;padding:.2rem 0}.mlbox .r i{color:#7BD389;font-style:normal}
.dcase{border:1px solid #C3DAF3;border-left:6px solid var(--c,#009FC2);border-radius:12px;padding:.7rem 1rem;margin:.4rem 0;background:#fff}
.stt{display:inline-block;padding:.1rem .6rem;border-radius:999px;font-size:.8rem;font-weight:700;color:#fff;background:var(--c,#009FC2)}
.dbanner{background:linear-gradient(120deg,#1B4F9C,#009FC2);color:#fff;border-radius:18px;padding:1.1rem 1.4rem;margin-bottom:1rem}.dbanner h2{color:#fff;margin:0}
</style>"""
SCOL = {"New": "#2F6FDB", "Under review": "#8A5CD6", "Routine follow-up": "#17A673", "Needs visit soon": "#E59A1B", "Urgent": "#D6403A", "Closed": "#6B7F8C"}

def _sample():
    try:
        import symptoms_ml as S
        if not S.available(): return ""
        q = "fever and dry cough since 3 days, no headache"; a = S.analyze(q)
        rows = "".join(f'<div class="r"><span>"{_h.escape(r["text"])}"</span><i>{"negated, dropped" if r["negated"] else _h.escape(G.TOPICS[r["top"]]["title"] if r["top"] in G.TOPICS else str(r["top"])) + " " + format(r["p"], ".0%")}</i></div>' for r in a["clauses"])
        return f'<div class="mlbox"><div class="q">You type: {_h.escape(q)}</div>{rows}<div class="r"><span>duration read</span><i>{_h.escape(a["duration"] or "none")}</i></div></div>'
    except Exception: return ""

def welcome(to_auth):
    st.markdown(CSS, unsafe_allow_html=True)
    c1, _, c3 = st.columns([4, 2, 3], vertical_alignment="center")
    c1.markdown(f'<div class="brand">{PULSE} MediScreen</div>', unsafe_allow_html=True)
    with c3:
        a, b = st.columns(2); a.button("Patient sign in", key="w_p", on_click=to_auth, args=("signin", "patient"), width="stretch"); b.button("Doctor sign in", key="w_d", on_click=to_auth, args=("signin", "doctor"), width="stretch")
    import safety_engine as _SE
    st.markdown('''<div class="hx"><span class="blob b1"></span><span class="blob b2"></span><span class="blob b3"></span>
      <span class="fl" style="right:9%;top:22%">💊</span><span class="fl" style="right:22%;top:58%;animation-delay:1.5s">🩺</span><span class="fl" style="right:5%;top:62%;animation-delay:3s">❤️</span><span class="fl" style="right:30%;top:14%;animation-delay:2.2s">🧪</span>
      <h1 class="rise">Understand your health. Help your doctor decide.</h1>
      <div class="rot"><span>Describe a symptom in your own words.</span><span>Upload a report. It is read on your device.</span><span>Check a prescription, safely.</span><span>Share with a real doctor, only if you choose.</span></div>
      <p class="rise d1">MediScreen reads your symptoms, lab reports and prescriptions with machine-learning models that run locally, explains them simply, and lets a doctor review what you share.</p>
      <div class="glass rise d2" style="position:relative;margin:.9rem 0 1.6rem"><span class="livebadge">Live safety architecture</span> <span style="font-size:.85rem;opacity:.95">Every question passes these layers, in order</span>
        <div class="arch"><div style="animation-delay:.2s"><b>1. Emergency rules</b>Fixed, checked first. No AI.</div><div style="animation-delay:.35s"><b>2. Local ML readers</b>Symptoms, reports, prescriptions. On this computer.</div><div style="animation-delay:.5s"><b>3. Range checks</b>Plausible values only. You confirm every number.</div><div style="animation-delay:.65s"><b>4. Drug-lab safety check</b>__NR__ written rules across profile, results, medicines.</div><div style="animation-delay:.8s"><b>5. Doctor review</b>Optional, only if you share.</div></div></div>
      <svg class="ecg" viewBox="0 0 900 40" preserveAspectRatio="none" height="38"><path d="M0 22 H180 L200 22 L215 4 L232 38 L248 14 L262 22 H520 L540 22 L555 6 L572 36 L588 14 L602 22 H900" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'''.replace('__NR__', str(len(_SE.RULES))), unsafe_allow_html=True)
    st.markdown("### Choose your portal")
    st.markdown('''<div class="pcards"><div class="pc pat"><div class="ic">🧑‍⚕️</div><h3>Patient portal</h3><ul><li>Ask about your own symptoms</li><li>Understand lab reports and prescriptions</li><li>Track blood pressure, sugar and weight</li><li>Share a result with a doctor, if you want</li></ul></div>
      <div class="pc doc"><div class="ic">👨‍⚕️</div><h3>Doctor portal</h3><ul><li>A queue of cases patients chose to share</li><li>Symptom and report analysis laid out for you</li><li>Set triage status, write notes, seal your review</li><li>Patients see your note in their account</li></ul></div></div>''', unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        st.button("Create patient account", key="w_pc", type="primary", on_click=to_auth, args=("signup", "patient"), width="stretch"); st.button("Try without an account", key="w_guest", on_click=lambda: st.session_state.update(user={"id": None, "name": "Guest", "guest": True, "profile": {}}), width="stretch")
    with b: st.button("Register as a doctor", key="w_dc", on_click=to_auth, args=("signup", "doctor"), width="stretch")
    st.markdown("### See the machine learning at work")
    st.caption("This is the real symptom model running right now, not a picture.")
    st.markdown(_sample(), unsafe_allow_html=True)
    st.markdown("### How it works")
    st.markdown('''<div class="flow"><div><b>1</b><br><strong>Tell us</strong><br>Type a symptom, or photograph a report or prescription.</div><div><b>2</b><br><strong>Models read it</strong><br>Local OCR and ML read the text; you confirm every number.</div><div><b>3</b><br><strong>Clear next steps</strong><br>Emergencies are checked first by fixed rules.</div><div><b>4</b><br><strong>Doctor review</strong><br>Optionally share a case and get a doctor's note.</div></div>''', unsafe_allow_html=True)
    st.markdown('<div class="em"><b>Emergency?</b> Call 112 (emergency) or 108 (ambulance) now.</div><p class="fine">MediScreen is a student research prototype. It supports decisions and does not diagnose.</p>', unsafe_allow_html=True)

# ---------------- patient: share with a doctor ----------------
def _context(uid):
    import safety_engine as SE
    u = db.get_user(uid) or {}; prof = u.get("profile") or {}
    try: labs = SE.labs_from_saved(db, uid)
    except Exception: labs = []
    try: meds = SE.meds_from_saved(db, uid)
    except Exception: meds = []
    vit = [dict(kind=v["kind"], v1=v["v1"], v2=v["v2"], taken=v["taken"], context=v["context"]) for v in db.list_vitals(uid, limit=12)]
    return dict(conditions=prof.get("conditions", []), labs=labs, meds=meds, vitals=vit)

def share_box(uid, rid):
    done = [s for s in db.my_shares(uid) if s["record_id"] == rid]
    if done:
        s = done[0]; col = SCOL.get(s["status"], "#009FC2")
        st.markdown(f'<div class="dcase" style="--c:{col}"><span class="stt" style="--c:{col}">{_esc(s["status"])}</span> Shared on {_esc(s["created"])}' + (f' | reviewed by Dr. {_esc(s["doctor"])}' if s["doctor"] else " | waiting for a doctor") + (" | sealed" if s["sealed"] else "") + "</div>", unsafe_allow_html=True)
        if s["doctor_note"]: st.markdown(f'<div class="note"><b>Doctor\'s note:</b> {_esc(s["doctor_note"])}</div>', unsafe_allow_html=True)
        if not s["sealed"] and st.button("Stop sharing", key=f"rev_{rid}"): db.revoke_share(uid, s["id"]); st.rerun()
        return
    with st.expander("Share with a doctor"):
        st.caption("A copy of this entry, your name, age, sex, listed conditions, your latest saved lab results and medicines, and your recent blood pressure and sugar readings go to registered doctors on MediScreen. Nothing else. You can stop sharing until a doctor seals the review.")
        note = st.text_area("Message to the doctor (optional)", key=f"sn_{rid}", max_chars=600)
        ok = st.checkbox("I agree to share this entry with doctors on MediScreen", key=f"sc_{rid}")
        if st.button("Share", key=f"sb_{rid}", disabled=not ok): db.share_record(uid, rid, note, _context(uid)); st.rerun()

# ---------------- doctor portal ----------------
DPAGES = ["Case queue", "My reviews", "Account"]

def doctor_sidebar(u, sign_out):
    st.sidebar.markdown(f'<div class="brand" style="padding-bottom:.5rem">{PULSE} MediScreen</div><div class="side-user"><b>Dr. {_esc(u["name"])}</b><small>Doctor portal | Reg. {_esc(u["reg"])}</small></div>', unsafe_allow_html=True)
    st.sidebar.radio("Menu", DPAGES, key="dnav", label_visibility="collapsed"); st.sidebar.write("")
    st.sidebar.button("Sign out", on_click=sign_out, width="stretch")
    st.sidebar.caption("Decision support only. The treating doctor decides. Emergency: 112 / 108.")

URG = {"RED": ("Emergency", "#D6403A", 0), "HIGH": ("Drug-lab alert", "#B4410C", 1), "YELLOW": ("Doctor soon", "#E59A1B", 2), "GREEN": ("Routine", "#17A673", 3)}

def _ctx(c):
    """Labs, medicines, vitals and conditions the patient shared, plus anything inside the shared record itself."""
    p = c["patient_profile"]; x = p.get("ctx", {}) or {}; d = c.get("data") or {}
    meds = list(x.get("meds", []))
    if c.get("kind") == "prescription": meds = [dict(name=m.get("identified") or m.get("written") or "Medicine", ingredients=m.get("ingredients") or []) for m in d.get("medicines", [])] or meds
    labs = list(x.get("labs", [])) or list(d.get("labs", []))
    return dict(conditions=list(dict.fromkeys(list(p.get("conditions", [])) + list(x.get("conditions", [])))), labs=labs, meds=meds, vitals=x.get("vitals", []))

def alerts_for(c):
    import safety_engine as SE
    k = _ctx(c); return SE.check(k["meds"], k["conditions"], k["labs"], k["vitals"])

def urgency(c):
    """Deterministic triage class from stored rule outputs: RED emergency, HIGH drug-lab alert, YELLOW doctor soon, GREEN routine. Returns (code, reasons)."""
    d = c.get("data") or {}; why = []
    if d.get("level") == "RED" or d.get("severity") == "URGENT": return "RED", ["Emergency rule or urgent report severity"]
    al = alerts_for(c); hi = [a for a in al if a["severity"] == "HIGH"]
    if hi: return "HIGH", [f'{a["title"]} ({a["medicine"]})' for a in hi[:3]]
    if d.get("level") == "YELLOW" or d.get("severity") == "DOCTOR_SOON": return "YELLOW", ["Guidance says to see a doctor soon"]
    if al: return "YELLOW", [f'{a["title"]} ({a["medicine"]})' for a in al[:2]]
    return "GREEN", ["No emergency rule or drug-lab alert triggered"]

def _chip(code): n, col, _ = URG[code]; return f'<span class="urg" style="--c:{col}">{n}</span>'

def _case_list(rows, key):
    for r in rows:
        col = SCOL.get(r["status"], "#009FC2"); p = r["patient_profile"]; bits = [x for x in [(f'{p.get("age")} y' if p.get("age") else ""), p.get("sex") if p.get("sex") not in (None, "Not specified") else ""] if x]
        u = r["_u"]; ucol = URG[u[0]][1]
        st.markdown(f'<div class="dcase" style="--c:{ucol}">{_chip(u[0])} <span class="stt" style="--c:{col}">{_esc(r["status"])}</span> <b>{_esc(r["patient"])}</b> {(" (" + ", ".join(bits) + ")") if bits else ""} | {_esc(r["title"])} | {_esc(r["created"])}{" | sealed" if r["sealed"] else ""}'
                    f'<div class="fine2">{_esc("; ".join(u[1]))}</div></div>', unsafe_allow_html=True)
        st.button("Open case inspector", key=f"{key}_{r['id']}", on_click=lambda i=r["id"]: st.session_state.update(open_case=i))

def _labs_panel(k):
    import ui
    if not k["labs"]: return '<div class="note">No saved lab results were shared.</div>'
    out = []
    for r in k["labs"][:14]:
        flag = r.get("status", "Unknown"); col = "#D6403A" if flag in ("High", "Low") else "#17A673" if flag == "Normal" else "#6B7F8C"
        bar = ui.range_bar(r["value"], dict(lo=r.get("lo"), hi=r.get("hi"), unit=r.get("unit", ""))) if r.get("lo") is not None and r.get("hi") is not None else ""
        out.append(f'<div class="dcase" style="--c:{col}"><b>{_esc(r["name"])}</b> {format(r["value"], "g")} {_esc(r.get("unit", ""))} <span class="stt" style="--c:{col}">{_esc(flag)}</span>{bar}</div>')
    return "".join(out)

def _vitals_panel(k):
    import ui
    v = k["vitals"]; bp = [x for x in v if x["kind"] == "Blood pressure"]; bs = [x for x in v if x["kind"] == "Blood sugar"]; h = []
    if bp: h.append(f'<div class="kpi"><small>Blood pressure (latest {_esc(str(bp[0]["taken"])[:10])})</small><b>{bp[0]["v1"]:.0f}/{bp[0]["v2"]:.0f}</b>{ui.spark([x["v1"] for x in reversed(bp)], 160, 38)}</div>')
    if bs: h.append(f'<div class="kpi"><small>Blood sugar (latest {_esc(str(bs[0]["taken"])[:10])})</small><b>{bs[0]["v1"]:g} mg/dL</b>{ui.spark([x["v1"] for x in reversed(bs)], 160, 38, "#0A6CD1")}</div>')
    return '<div class="kpis">' + "".join(h) + "</div>" if h else '<div class="note">No readings were shared.</div>'

def _case_detail(u, sid):
    import views
    c = db.get_share(sid)
    if not c: st.session_state.pop("open_case", None); st.rerun()
    st.button("Back to queue", on_click=lambda: st.session_state.pop("open_case", None))
    p = c["patient_profile"]; k = _ctx(c); code, why = urgency(c)
    st.markdown(f'### {_esc(c["patient"])} | {_esc(c["title"])} {_chip(code)}', unsafe_allow_html=True)
    st.caption(f'Shared {c["created"]} | age {p.get("age", "?")} | sex {p.get("sex", "?")} | conditions: {", ".join(k["conditions"]) or "none listed"} | why this priority: {"; ".join(why)}')
    if c["patient_note"]: st.markdown(f'<div class="note"><b>Patient\'s message:</b> {_esc(c["patient_note"])}</div>', unsafe_allow_html=True)
    L, R = st.columns(2)
    with L:
        st.markdown("#### Results, readings and medicines")
        st.markdown(_labs_panel(k), unsafe_allow_html=True); st.markdown(_vitals_panel(k), unsafe_allow_html=True)
        meds = [m if isinstance(m, str) else (m.get("name") or "Medicine") for m in k["meds"]]
        st.markdown("**Active medicines:** " + (", ".join(_esc(m) for m in dict.fromkeys(meds)) or "none shared"), unsafe_allow_html=True)
    with R:
        st.markdown("#### Rule-based drug and lab alerts")
        al = alerts_for(c); st.markdown(views.safety_cards(al, lambda s: s) if al else '<div class="note">No cross-modal alert was triggered by the shared data.</div>', unsafe_allow_html=True)
        d = c["data"]
        if d.get("html"): st.markdown("#### What the patient was shown, with the symptom model breakdown"); st.markdown(d["html"], unsafe_allow_html=True)
        else:
            st.markdown(f'**Summary:** {_esc(c["summary"] or "")}')
            shown = {kk: v for kk, v in d.items() if kk not in ("html", "labs") and v not in (None, "", [], {})}
            if shown: st.json(shown, expanded=False)
    st.markdown("#### Your review")
    if c["sealed"]: st.success("Sealed on " + c["updated"] + ". Status: " + c["status"]); st.write(c["doctor_note"] or ""); return
    with st.form(f"rv_{sid}", border=False):
        stt = st.selectbox("Triage status", db.STATUSES, index=db.STATUSES.index(c["status"]) if c["status"] in db.STATUSES else 0)
        note = st.text_area("Note for the patient (plain language)", value=c["doctor_note"] or "", max_chars=2000)
        seal = st.checkbox("Seal this review (cannot be edited afterwards)")
        go = st.form_submit_button("Save review", type="primary", width="stretch")
    if go:
        ok, msg = db.review_share(sid, u["id"], stt, note, seal)
        st.success("Saved.") if ok else st.error(msg)
        if ok: st.rerun()

def doctor_home(u, sign_out):
    st.markdown(CSS, unsafe_allow_html=True); doctor_sidebar(u, sign_out)
    st.markdown('<div class="dbanner"><h2>Clinical triage dashboard</h2>Cases patients chose to share, ranked by deterministic urgency. Rules, not AI, decide the priority.</div>', unsafe_allow_html=True)
    if not u.get("doctor_ok"):
        st.warning("Your registration number is waiting to be verified, so you cannot view patient cases yet. In this prototype an administrator approves doctors after checking the medical council register."); return
    nav = st.session_state.get("dnav", "Case queue")
    if st.session_state.get("open_case"): _case_detail(u, st.session_state["open_case"]); return
    if nav == "Case queue":
        rows = [r for r in db.doctor_queue() if r["status"] != "Closed"]
        for r in rows: r["_u"] = urgency(r)
        cnt = {k: sum(1 for r in rows if r["_u"][0] == k) for k in URG}
        st.markdown('<div class="kpis">' + "".join(f'<div class="kpi" style="--c:{URG[k][1]}"><small>{URG[k][0]}</small><b>{cnt[k]}</b></div>' for k in URG) + "</div>", unsafe_allow_html=True)
        f = st.radio("Filter by urgency", ["All"] + [URG[k][0] for k in URG], horizontal=True, key="dq_urg")
        code = next((k for k in URG if URG[k][0] == f), None); show = [r for r in rows if code is None or r["_u"][0] == code]
        show.sort(key=lambda r: (URG[r["_u"][0]][2], 0 if r["status"] == "New" else 1, -r["id"]))
        st.caption(f"{len(show)} case{'s' if len(show) != 1 else ''}, most urgent first")
        if not show: st.markdown('<div class="note">No cases waiting.</div>', unsafe_allow_html=True)
        _case_list(show, "q")
    elif nav == "My reviews":
        rows = db.doctor_queue(mine_only=True, doctor_id=u["id"])
        for r in rows: r["_u"] = urgency(r)
        st.caption(f"{len(rows)} reviewed by you")
        if not rows: st.markdown('<div class="note">You have not reviewed any case yet.</div>', unsafe_allow_html=True)
        _case_list(rows, "m")
    else:
        st.markdown("## Account"); st.write(f'**Name:** Dr. {u["name"]}  \n**Email:** {u["email"]}  \n**Registration:** {u["reg"]}  \n**Status:** ' + ("verified" if u["doctor_ok"] else "pending"))
        st.caption("Two-step verification for doctor accounts is strongly recommended and uses the same authenticator setup as patient accounts.")
