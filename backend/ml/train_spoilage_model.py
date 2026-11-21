"""Train a prototype spoilage-risk classifier.

SYNTHETIC PROTOTYPE ONLY. No labelled pharmaceutical spoilage outcomes exist in
this project, so labels are derived by a transparent rule on telemetry exposure
duration outside permitted limits. This model is EXPERIMENTAL and must not be
used to declare a batch safe or override cold-chain limits.
"""
import os, json, joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (accuracy_score, precision_score, recall_score,
                             f1_score, roc_auc_score, confusion_matrix)

SEED = 42
np.random.seed(SEED)

N = 2000
med_types = ["Vaccine", "Insulin", "Antibiotic", "Biologic"]
rows = []
for _ in range(N):
    mt = np.random.choice(med_types)
    min_t = {"Vaccine":2,"Insulin":2,"Antibiotic":15,"Biologic":2}[mt]
    max_t = {"Vaccine":8,"Insulin":8,"Antibiotic":25,"Biologic":8}[mt]
    min_h = 30.0; max_h = 60.0
    temp = np.random.normal((min_t+max_t)/2, 3)
    hum = np.random.normal(45, 8)
    t_dev = max(0, min_t-temp) + max(0, temp-max_t)
    h_dev = max(0, min_h-hum) + max(0, hum-max_h)
    dur = np.random.exponential(2) if (t_dev>0 or h_dev>0) else 0.0
    rows.append(dict(medicine_type=mt, temperature=temp, humidity=hum,
                     min_temp=min_t, max_temp=max_t, min_humidity=min_h,
                     max_humidity=max_h, temp_deviation=t_dev, humidity_deviation=h_dev,
                     duration_outside=dur))
df = pd.DataFrame(rows)
df["label"] = ((df["duration_outside"]>3) | (df["temp_deviation"]>4) |
               (df["humidity_deviation"]>10)).astype(int)

df = pd.get_dummies(df, columns=["medicine_type"], drop_first=True)
feature_cols = [c for c in df.columns if c != "label"]
X = df[feature_cols]; y = df["label"]

Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=0.25, random_state=SEED, stratify=y)

scaler = StandardScaler()
Xtr_s = scaler.fit_transform(Xtr); Xte_s = scaler.transform(Xte)

models = {
    "logistic_regression": LogisticRegression(max_iter=1000, random_state=SEED),
    "decision_tree": DecisionTreeClassifier(random_state=SEED),
    "random_forest": RandomForestClassifier(n_estimators=200, random_state=SEED),
}
results = {}
for name, m in models.items():
    if name == "logistic_regression":
        m.fit(Xtr_s, ytr); pred = m.predict(Xte_s); proba = m.predict_proba(Xte_s)[:,1]
    else:
        m.fit(Xtr, ytr); pred = m.predict(Xte); proba = m.predict_proba(Xte)[:,1]
    results[name] = dict(
        accuracy=float(accuracy_score(yte, pred)),
        precision=float(precision_score(yte, pred, zero_division=0)),
        recall=float(recall_score(yte, pred, zero_division=0)),
        f1=float(f1_score(yte, pred, zero_division=0)),
        roc_auc=float(roc_auc_score(yte, proba)),
        confusion_matrix=confusion_matrix(yte, pred).tolist(),
    )

best_name = max(results, key=lambda n: results[n]["f1"])
if best_name == "logistic_regression":
    best_model = models[best_name]; best_model.fit(Xtr_s, ytr)
else:
    best_model = models[best_name]; best_model.fit(Xtr, ytr)

out_dir = os.path.join(os.path.dirname(__file__))
os.makedirs(out_dir, exist_ok=True)
joblib.dump({"model": best_model, "scaler": scaler if best_name=="logistic_regression" else None,
             "features": feature_cols, "model_name": best_name}, os.path.join(out_dir, "spoilage_model.joblib"))
with open(os.path.join(out_dir, "training_report.json"), "w") as f:
    json.dump({"synthetic_prototype": True, "n_samples": N, "results": results,
               "selected_model": best_name, "model_version": "1.0.0-proto"}, f, indent=2)
print(json.dumps(results, indent=2))
print("Selected:", best_name)
