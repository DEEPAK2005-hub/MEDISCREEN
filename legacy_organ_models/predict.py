"""Inference: completeness gate -> calibrated probability -> triage band -> entropy confidence -> SHAP -> plain English."""
import time, joblib, numpy as np, pandas as pd, shap
from functools import lru_cache
from schema import ORGANS

MIN_COMPLETENESS = 0.60   # below this, prediction is blocked
WARN_COMPLETENESS = 0.80  # below this, confidence is capped at "low"

@lru_cache(maxsize=None)
def load_bundle(key):
    b = joblib.load(f"models/{key}.joblib"); base = b["base"]; model = base.named_steps["model"]
    bg = base[:-1].transform(b["background"])
    b["explainer"] = shap.LinearExplainer(model, bg) if b["model_name"] == "Logistic Regression" else shap.TreeExplainer(model)
    return b

def entropy(p):
    p = float(np.clip(p, 1e-7, 1 - 1e-7)); return float(-(p*np.log2(p) + (1-p)*np.log2(1-p)))

def confidence_zone(p):
    h = entropy(p); return ("high" if h < 0.50 else "medium" if h < 0.85 else "low"), h

def band(p, tau):
    if p >= max(0.5, tau): return "HIGH"
    if p >= tau: return "ELEVATED"
    return "LOW"

def _is_missing(v):
    return v is None or (isinstance(v, float) and np.isnan(v)) or (isinstance(v, str) and not v.strip())

def _fmt(v): return f"{v:g}"

def sentence(feat, spec, val, share, up):
    pct = f"about {share*100:.0f}% of the total influence"
    verb = "raised" if up else "lowered"
    if spec["kind"] == "num" and spec.get("lo") is not None:
        lo, hi = spec["lo"], spec["hi"]; u = f" {spec['unit']}" if spec["unit"] else ""
        shown = f"{_fmt(val)}{u}; usual range {_fmt(lo)}–{_fmt(hi)}{u}"
        if val > hi:   return f"High {spec['label']} ({shown}) {verb} the risk estimate — {pct}."
        if val < lo:   return f"Low {spec['label']} ({shown}) {verb} the risk estimate — {pct}."
        return f"{spec['label']} ({shown}) is in the usual range, but together with the other findings it {verb} the risk estimate — {pct}."
    if spec["kind"] == "bin":
        txt = spec["bad"] if val == 1 else f"no {spec['bad']}"
        return f"{txt[0].upper()+txt[1:]} {verb} the risk estimate — {pct}."
    if spec["kind"] == "cat":
        return f"{spec['label']}: {spec['choices'].get(int(val), val)} {verb} the risk estimate — {pct}."
    return f"{spec['label']} ({_fmt(val)}) {verb} the risk estimate — {pct}."

def pct_text(p): return ">99%" if p > 0.99 else "<1%" if p < 0.01 else f"{p*100:.0f}%"

def predict(key, values, top_n=5):
    cfg, b = ORGANS[key], load_bundle(key); feats = b["features"]; schema = cfg["schema"]
    given = {f: float(values[f]) for f in feats if f in values and not _is_missing(values[f])}
    missing = [f for f in feats if f not in given]; comp = len(given) / len(feats)
    base = dict(organ=key, title=cfg["title"], completeness=comp, missing=missing, available=list(given), tau=b["tau"])
    if comp < MIN_COMPLETENESS:
        return dict(base, status="blocked", message=f"Only {len(given)} of {len(feats)} required values were provided "
                    f"({comp*100:.0f}%). At least {MIN_COMPLETENESS*100:.0f}% are needed. The system will not guess missing medical data.")
    t0 = time.perf_counter()
    row = pd.DataFrame([{f: given.get(f, np.nan) for f in feats}])
    p = float(b["calibrated"].predict_proba(row)[0, 1])
    zone, H = confidence_zone(p)
    if comp < WARN_COMPLETENESS: zone = "low"          # many imputed inputs -> never claim high confidence
    sv = b["explainer"].shap_values(b["base"][:-1].transform(row))
    sv = np.asarray(sv[1] if isinstance(sv, list) else sv); sv = sv[0, :, 1] if sv.ndim == 3 else sv[0]
    tot = float(np.abs(sv).sum()) or 1.0
    fac = pd.DataFrame({"feature": feats, "label": [schema[f]["label"] for f in feats], "value": [given.get(f, np.nan) for f in feats],
                        "shap": sv, "share": np.abs(sv) / tot, "imputed": [f in missing for f in feats]})
    shown = fac[~fac.imputed].reindex(fac.shap.abs().sort_values(ascending=False).index).dropna(subset=["shap"]).head(top_n)
    up = [sentence(r.feature, schema[r.feature], r.value, r.share, True) for r in shown.itertuples() if r.shap > 0]
    down = [sentence(r.feature, schema[r.feature], r.value, r.share, False) for r in shown.itertuples() if r.shap < 0]
    ms = (time.perf_counter() - t0) * 1000
    return dict(base, status="ok", probability=p, band=band(p, b["tau"]), screen_positive=p >= b["tau"], entropy=H, zone=zone,
                factors=fac, shown=shown, reasons_up=up, reasons_down=down, latency_ms=ms, model=b["model_name"],
                imputed=[schema[f]["label"] for f in missing])

# ---- doctor-side auditable checklist: generated from this patient's result, never prescribes treatment ----
def triage_checklist(r):
    c = ["Verify the extracted/entered values against the original lab report.",
         "Review the patient's clinical history and symptoms — the model sees only the listed fields."]
    if r["missing"]: c.append("Obtain the missing values (" + ", ".join(ORGANS[r["organ"]]["schema"][m]["label"] for m in r["missing"][:6]) + ("…" if len(r["missing"]) > 6 else "") + ") and re-run.")
    if r["zone"] == "low": c.append("Model confidence is LOW (probability near the decision boundary or many inputs estimated) — interpret cautiously.")
    if r["band"] in ("HIGH", "ELEVATED"): c.append("Screen-positive: consider confirmatory testing per local clinical guidelines.")
    else: c.append("Screen-negative at the safety threshold: this does not rule out disease; follow standard clinical judgement.")
    c.append("Record the clinician's final decision — this tool provides decision support only, not a diagnosis.")
    return c

def patient_report(r, meta, lang_note=""):
    if r["status"] != "ok": return f"HEALTH SCREENING SUMMARY\nPatient: {meta.get('name','-')}\n\n{r['message']}\n"
    lab = {"HIGH": "HIGH RISK", "ELEVATED": "ELEVATED RISK – follow-up advised", "LOW": "LOW RISK"}[r["band"]]
    out = [f"AI-ASSISTED HEALTH SCREENING SUMMARY — {r['title']}", "=" * 52, f"Patient: {meta.get('name','-')}   Sample ID: {meta.get('sample_id','-')}",
           f"Result: {lab}", f"Estimated risk: {pct_text(r['probability'])}   (confidence: {r['zone']})", "", "Main factors:"]
    out += [f" - {s}" for s in (r["reasons_up"] + r["reasons_down"])] or [" - Based on a combination of factors."]
    if r["imputed"]: out += ["", "Note: these values were not provided and were estimated from typical values: " + ", ".join(r["imputed"]) + "."]
    out += ["", "IMPORTANT: This is a screening aid, not a diagnosis. Please show this summary to a qualified doctor."]
    return "\n".join(out)
