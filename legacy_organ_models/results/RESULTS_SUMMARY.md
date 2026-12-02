# MediScreen AI — Results Summary (auto-generated from results/metrics.json)

| Organ | Dataset (n) | Model | Test AUC | τ* | Sensitivity @τ* (FN) | Specificity @τ* | ECE uncal→cal | Brier uncal→cal | Latency (ms) |
|---|---|---|---|---|---|---|---|---|---|
| Kidney | 400 | Logistic Regression | 1.000 | 0.56 | 96.0% (2) | 100.0% | 0.026→0.079 | 0.010→0.019 | 8.1 |
| Heart | 1048 | Random Forest | 0.897 | 0.14 | 97.1% (3) | 30.2% | 0.082→0.097 | 0.134→0.130 | 41.9 |
| Diabetes | 768 | Logistic Regression | 0.812 | 0.13 | 98.1% (1) | 47.0% | 0.110→0.095 | 0.175→0.173 | 7.3 |

## 5-fold CV (training set)
| Organ | Model | AUC | Accuracy |
|---|---|---|---|
| Kidney | Logistic Regression | 1.000 ± 0.000 | 0.994 ± 0.009 |
| Kidney | Random Forest | 0.999 ± 0.001 | 0.994 ± 0.009 |
| Kidney | SVM (RBF) | 1.000 ± 0.000 | 0.994 ± 0.009 |
| Heart | Logistic Regression | 0.829 ± 0.017 | 0.778 ± 0.009 |
| Heart | Random Forest | 0.867 ± 0.014 | 0.778 ± 0.020 |
| Heart | SVM (RBF) | 0.843 ± 0.022 | 0.783 ± 0.022 |
| Diabetes | Logistic Regression | 0.843 ± 0.021 | 0.788 ± 0.021 |
| Diabetes | Random Forest | 0.820 ± 0.026 | 0.765 ± 0.034 |
| Diabetes | SVM (RBF) | 0.837 ± 0.035 | 0.764 ± 0.036 |