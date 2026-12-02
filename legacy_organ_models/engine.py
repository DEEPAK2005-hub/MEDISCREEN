"""Training + evaluation engine. Every reported number is computed here and saved to results/metrics.json."""
import json, time, joblib, numpy as np, pandas as pd
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.calibration import CalibratedClassifierCV, calibration_curve
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_predict
from sklearn.metrics import (accuracy_score, precision_score, recall_score, f1_score, roc_auc_score,
                             brier_score_loss, confusion_matrix)
from schema import ORGANS

SEED = 42
TARGET_SENSITIVITY = 0.98   # threshold rule: highest threshold that keeps out-of-fold sensitivity >= this

def make_pipe(name):
    # Imputer + scaler live INSIDE the pipeline, so they are re-fitted on each training fold only (no leakage).
    model = {"Logistic Regression": LogisticRegression(max_iter=5000, random_state=SEED),
             "Random Forest": RandomForestClassifier(n_estimators=100, class_weight="balanced", random_state=SEED, n_jobs=1),
             "SVM (RBF)": SVC(probability=True, class_weight="balanced", random_state=SEED)}[name]
    return Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler()), ("model", model)])

def ece(y, p, bins=10):
    y, p = np.asarray(y), np.asarray(p); edges = np.linspace(0, 1, bins + 1); tot = 0.0
    for i in range(bins):
        m = (p >= edges[i]) & ((p < edges[i+1]) if i < bins - 1 else (p <= edges[i+1]))
        if m.any(): tot += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(tot)

def wilson(k, n, z=1.96):
    if n == 0: return (0.0, 0.0)
    ph = k / n; d = 1 + z*z/n; c = ph + z*z/(2*n); a = z*np.sqrt(ph*(1-ph)/n + z*z/(4*n*n))
    return (float((c - a)/d), float((c + a)/d))

def metrics_at(y, p, t):
    pred = (p >= t).astype(int); tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    lo, hi = wilson(int(tp), int(tp + fn))
    return dict(threshold=round(float(t), 2), accuracy=accuracy_score(y, pred), precision=precision_score(y, pred, zero_division=0),
                sensitivity=recall_score(y, pred), specificity=float(tn/(tn+fp)) if tn+fp else 0.0, f1=f1_score(y, pred),
                tp=int(tp), fp=int(fp), tn=int(tn), fn=int(fn), sensitivity_ci95=[lo, hi])

def pick_threshold(y, p):
    best = None
    for t in np.round(np.arange(0.05, 0.91, 0.01), 2):
        s = recall_score(y, (p >= t).astype(int))
        if s >= TARGET_SENSITIVITY: best = float(t)
    if best is None:   # fall back to the most sensitive threshold
        best = float(np.round(np.arange(0.05, 0.91, 0.01), 2)[int(np.argmax([recall_score(y, (p >= t).astype(int)) for t in np.round(np.arange(0.05, 0.91, 0.01), 2)]))])
    return best

def train_organ(key):
    cfg = ORGANS[key]; X, y = cfg["loader"]()
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.2, stratify=y, random_state=SEED)
    cv = StratifiedKFold(5, shuffle=True, random_state=SEED)
    # ---- 5-fold CV on the training set only (fold-isolated preprocessing) ----
    cv_rows = []
    for name in ["Logistic Regression", "Random Forest", "SVM (RBF)"]:
        folds = []
        for tr, va in cv.split(Xtr, ytr):
            pipe = make_pipe(name).fit(Xtr.iloc[tr], ytr.iloc[tr]); p = pipe.predict_proba(Xtr.iloc[va])[:, 1]
            folds.append(dict(auc=roc_auc_score(ytr.iloc[va], p), acc=accuracy_score(ytr.iloc[va], p >= .5),
                              sens=recall_score(ytr.iloc[va], p >= .5), brier=brier_score_loss(ytr.iloc[va], p)))
        f = pd.DataFrame(folds)
        cv_rows.append({"model": name, **{f"{m}_mean": float(f[m].mean()) for m in f}, **{f"{m}_std": float(f[m].std(ddof=1)) for m in f}})
    cv_df = pd.DataFrame(cv_rows)
    best = cv_df[cv_df.model != "SVM (RBF)"].sort_values("auc_mean", ascending=False).iloc[0].model  # SVM has no SHAP -> comparison only
    # ---- calibration (Platt / sigmoid), fitted on training data only ----
    calibrated = CalibratedClassifierCV(make_pipe(best), method="sigmoid", cv=5).fit(Xtr, ytr)
    uncal = make_pipe(best).fit(Xtr, ytr)
    # ---- threshold chosen on OUT-OF-FOLD calibrated probabilities of the training set (test set untouched) ----
    oof = cross_val_predict(CalibratedClassifierCV(make_pipe(best), method="sigmoid", cv=5), Xtr, ytr, cv=cv, method="predict_proba")[:, 1]
    tau = pick_threshold(ytr, oof)
    # ---- locked evaluation on the untouched test set ----
    pc, pu = calibrated.predict_proba(Xte)[:, 1], uncal.predict_proba(Xte)[:, 1]
    def curve(p):
        fr, mp = calibration_curve(yte, p, n_bins=8, strategy="quantile"); return dict(observed=fr.tolist(), predicted=mp.tolist())
    # single-patient latency of the full inference path (impute + scale + calibrated model)
    row = Xte.iloc[[0]]; ts = []
    for _ in range(100):
        t0 = time.perf_counter(); calibrated.predict_proba(row); ts.append((time.perf_counter() - t0) * 1000)
    grid = [metrics_at(yte, pc, t) for t in [0.10, 0.15, 0.20, 0.30, 0.40, 0.50, 0.60]]
    res = dict(organ=key, title=cfg["title"], dataset=cfg["data"], n_total=int(len(X)), n_train=int(len(Xtr)), n_test=int(len(Xte)),
               positive_rate=float(y.mean()), missing_rate=float(X.isna().mean().mean()), selected_model=best,
               cv=cv_df.round(4).to_dict("records"), tau=tau, target_sensitivity=TARGET_SENSITIVITY,
               test_at_050=metrics_at(yte, pc, 0.5), test_at_tau=metrics_at(yte, pc, tau), test_threshold_grid=grid,
               auc_test=float(roc_auc_score(yte, pc)),
               calibration=dict(ece_uncalibrated=ece(yte, pu), ece_calibrated=ece(yte, pc), brier_uncalibrated=float(brier_score_loss(yte, pu)),
                                brier_calibrated=float(brier_score_loss(yte, pc)), curve_uncalibrated=curve(pu), curve_calibrated=curve(pc)),
               latency_ms=dict(median=float(np.median(ts)), p95=float(np.percentile(ts, 95))))
    bundle = dict(calibrated=calibrated, base=uncal, features=list(X.columns), tau=tau, background=Xtr.sample(min(100, len(Xtr)), random_state=SEED),
                  medians=uncal.named_steps["imputer"].statistics_.tolist(), model_name=best)
    joblib.dump(bundle, f"models/{key}.joblib")
    return res

def train_all():
    out = {k: train_organ(k) for k in ORGANS}
    json.dump(out, open("results/metrics.json", "w"), indent=1); return out
