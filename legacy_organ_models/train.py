from engine import train_all
r = train_all()
for k, v in r.items():
    t = v["test_at_tau"]; c = v["calibration"]
    print(f"\n== {k}: {v['selected_model']} | n_test={v['n_test']} | tau*={v['tau']}")
    print(f"   AUC={v['auc_test']:.3f}  Sens@tau={t['sensitivity']:.3f} (FN={t['fn']}, CI95={t['sensitivity_ci95'][0]:.2f}-{t['sensitivity_ci95'][1]:.2f})  Spec={t['specificity']:.3f}  Acc={t['accuracy']:.3f}")
    print(f"   ECE uncal={c['ece_uncalibrated']:.4f} -> cal={c['ece_calibrated']:.4f} | Brier {c['brier_uncalibrated']:.4f} -> {c['brier_calibrated']:.4f} | latency median={v['latency_ms']['median']:.1f} ms")
    for m in v["cv"]: print(f"   CV {m['model']:<20} AUC={m['auc_mean']:.3f}±{m['auc_std']:.3f}  Acc={m['acc_mean']:.3f}")
