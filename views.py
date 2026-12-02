"""HTML builders for the report and prescription results. Every piece of text goes through t() (translation) and is escaped.
Text that came from an AI or from the patient is always escaped; nothing is rendered as raw HTML."""
import html as _h, care, meds as D, report_reader as RR
from ui import ring, range_bar

def E(t, s): return _h.escape(t(str(s)))

def sev_banner(sev, t):
    head, sub, doc, c, bg, bd = care.HEAD[sev]
    return (f'<div class="sev" style="--c:{c};--bg:{bg};--bd:{bd}"><div><h2>{E(t, head)}</h2><p>{E(t, sub)}</p><p><b>{E(t, doc)}</b></p></div></div>')

def good_news(an, t):
    if not an["n_ok"]: return ""
    names = ", ".join(an["good"][:6]) + (" and more" if len(an["good"]) > 6 else "")
    return f'<div class="ok"><b>{E(t, "Healthy results")}:</b> {an["n_ok"]} {E(t, "of the tests with a reference range are in the healthy range")} ({_h.escape(names)}).</div>'

CHIP = {"critical": ("c-high", "Needs prompt attention"), "marked": ("c-high", "Clearly outside the range"), "moderate": ("c-low", "Outside the range"), "slight": ("c-low", "Slightly outside the range")}
def flag_cards(an, t, limit=12):
    out = []
    for f in an["flags"][:limit]:
        r = f["r"]; cls, lab = CHIP[f["level"]]; k = r["known"]
        rng = (f'{r["lo"]:g} to {r["hi"]:g}' if r["lo"] is not None and r["hi"] is not None else f'above {r["lo"]:g}' if r["lo"] is not None else f'below {r["hi"]:g}')
        bar = range_bar(r["value"], dict(lo=r["lo"], hi=r["hi"], unit=r["unit"]), "range on your report") if r["lo"] is not None and r["hi"] is not None else f'<div class="rl">{E(t, "Your value")} {r["value"]:g} {_h.escape(r["unit"])} | {E(t, "range on your report")}: {rng}</div>'
        why = f'<div class="t" style="margin-top:.3rem">{E(t, k[2])} {E(t, RR.meaning(r))}</div>' if k else ""
        out.append(f'<div class="abn"><b>{_h.escape(r["name"])}</b><span class="chip {cls}">{E(t, lab)}</span>{bar}{why}</div>')
    more = f'<div class="rl">+ {len(an["flags"]) - limit} {E(t, "more results are listed under All results.")}</div>' if len(an["flags"]) > limit else ""
    return "".join(out) + more

STAT = {"normal": ("c-ok", "Looks fine"), "watch": ("c-na", "Keep an eye on"), "attention": ("c-low", "Needs attention"), "urgent": ("c-high", "Needs prompt attention"), "info": ("c-na", "For your information")}
def ai_report_html(ai, t):
    """What the report says, in plain words (AI-written, validated)."""
    out = [f'<div class="note"><b>{E(t, "What your report says")}</b> ({E(t, ai["report_type"])})<br>{E(t, ai["summary"])}</div>']
    if ai["see_doctor"]: out.append(f'<div class="note" style="margin-top:.5rem"><b>{E(t, "Do you need to see a doctor?")}</b><br>{E(t, ai["see_doctor"])}</div>')
    for f in ai["findings"]:
        cls, lab = STAT[f["status"]]; out.append(f'<div class="abn"><b>{E(t, f["title"])}</b><span class="chip {cls}">{E(t, lab)}</span><div class="t" style="margin-top:.3rem">{E(t, f["detail"])}</div></div>')
    if ai["not_stated"]: out.append(f'<div class="rl" style="margin-top:.6rem"><b>{E(t, "Not stated in the report")}:</b> {E(t, "; ".join(ai["not_stated"]))}</div>')
    return "".join(out)

LV = {4: ("Every day", "#12805A", 4), 3: ("Most days", "#12805A", 3), 2: ("Sometimes", "#B7791F", 2), 1: ("Go easy", "#D2603F", 1)}
def food_chart(foods, t):
    rows = []
    for name, lv in foods:
        word, col, n = LV[lv]; seg = "".join(f'<i style="background:{col}"></i>' if i < n else "<i></i>" for i in range(4))
        rows.append(f'<div class="food"><span class="n">{E(t, name)}</span><span class="meter">{seg}</span><span class="w">{E(t, word)}</span></div>')
    return "".join(rows)

def plate(parts, t):
    bar = "".join(f'<div style="width:{p}%;background:{c}">{p}%</div>' for _, p, c in parts)
    leg = "".join(f'<span><i style="background:{c}"></i>{E(t, n)}</span>' for n, _, c in parts)
    return f'<div class="plate">{bar}</div><div class="legend">{leg}</div>'

# ---------------- prescription ----------------
SLOT_ORDER = ["Morning", "Afternoon", "Evening", "Night", "Bedtime"]
def med_cards(items, t):
    out = []
    for it in items:
        e, how, tm = it["entry"], it["match"], it["timing"]; written = _h.escape(" ".join(x for x in (it.get("name", ""), it.get("strength", "")) if x).strip() or "Medicine")
        conf = {"high": ("c-ok", "Read clearly"), "medium": ("c-na", "Mostly clear"), "low": ("c-low", "Hard to read")}[it.get("confidence", "medium")]
        chips = "".join(f'<span class="pill">{E(t, n)}: {v:g}</span>' for n, v in sorted(tm["slots"], key=lambda x: SLOT_ORDER.index(x[0]))) if tm.get("_pat") else ""
        if e is None:
            out.append(f'<div class="med"><h3>{written}<span class="chip {conf[0]}">{E(t, conf[1])}</span></h3><div class="warn" style="margin-top:.5rem">{E(t, "I could not identify this medicine from what was written, so I will not guess. Please ask your pharmacist or doctor.")}</div>'
                       f'<div class="how"><b>{E(t, "How to take it, as written")}:</b> {E(t, tm["plain"])}</div>{chips}</div>'); continue
        approx = f'<div class="warn" style="margin:.4rem 0">{E(t, "The writing was not perfectly clear. I think this is " + e["name"] + ". Please confirm with your pharmacist before relying on this explanation.")}</div>' if how == "approximate" else ""
        hard = f'<div class="warn" style="margin:.4rem 0">{E(t, "The handwriting was hard to read, so please double-check this one with your pharmacist.")}</div>' if it["low"] and how != "approximate" else ""
        info = f'<p style="margin:.3rem 0">{E(t, e["purpose"])}</p>' + (f'<p class="rl"><b>{E(t, "Good to know")}:</b> {E(t, e["note"])}</p>' if e["note"] else "") + (f'<p class="rl"><b>{E(t, "Be careful")}:</b> {E(t, e["caution"])}</p>' if e["caution"] else "")
        out.append(f'<div class="med"><h3>{_h.escape(e["name"])}<span class="chip {conf[0]}">{E(t, conf[1])}</span></h3><div class="sub">{E(t, "Written on the prescription")}: {written}</div>{approx}{hard}{info}'
                   f'<div class="how"><b>{E(t, "How to take it, from your prescription")}:</b> {E(t, tm["plain"])}</div>{chips}</div>')
    return "".join(out)

def schedule_table(sched, extra, t):
    if not sched and not extra: return ""
    rows = "".join(f'<tr><th>{E(t, k)}</th><td>' + "".join(f'<span class="pill">{_h.escape(m)}</span>' for m in v) + "</td></tr>" for k, v in sorted(sched.items(), key=lambda kv: SLOT_ORDER.index(kv[0])))
    rows += "".join(f'<tr><th>{E(t, k)}</th><td>' + "".join(f'<span class="pill">{_h.escape(m)}</span>' for m in v) + "</td></tr>" for k, v in extra.items())
    return f'<table class="sched">{rows}</table>'


def safety_cards(alerts, t, compact=False):
    """Deterministic drug-lab-condition alerts as cards. All fixed text is translated through E; the medicine name and the data source stay as written."""
    if not alerts: return ""
    h = ['<div class="sfwrap"><div class="sfhead"><span class="sfico">&#9888;</span><div><b>' + E(t, "Safety check across your profile, results and medicines") + '</b><small>' + E(t, "Rule-based and reviewed. No AI is used for this check.") + "</small></div></div>"]
    for a in alerts:
        h.append(f'<div class="sfc {a["severity"]}"><div class="sft"><span class="sfchip {a["severity"]}">{E(t, "Talk to your doctor today" if a["severity"] == "HIGH" else "Please check")}</span> <b>{E(t, a["title"])}</b></div>'
                 f'<div class="sfm">{_h.escape(a["medicine"])}</div><div class="sfs">{_h.escape(a["trigger_source"])}</div>'
                 + ("" if compact else f'<p>{E(t, a["explanation"])}</p>') + f'<p class="sfa"><b>{E(t, "What to do")}:</b> {E(t, a["action"])}</p></div>')
    h.append('<p class="fine">' + E(t, "These checks use the profile, results and medicines you entered. They cannot see everything about your health. Your doctor or pharmacist decides.") + "</p></div>"); return "".join(h)
