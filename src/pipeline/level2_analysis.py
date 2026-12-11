from __future__ import annotations

import numpy as np
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import label_binarize

from src.models.random_forest_classifier import RFClassifier
from src.models.xgboost_classifier import XGBoostClassifier


def train_baseline_knn(x_train, y_train, x_test, y_test, n_classes: int) -> dict:
    knn = KNeighborsClassifier(n_neighbors=7)
    knn.fit(x_train, y_train)
    pred = knn.predict(x_test)
    acc = accuracy_score(y_test, pred)
    f1 = f1_score(y_test, pred, average="macro")
    try:
        proba = knn.predict_proba(x_test)
        y_bin = label_binarize(y_test, classes=list(range(n_classes)))
        auc = roc_auc_score(y_bin, proba, average="weighted", multi_class="ovr")
    except Exception:
        auc = None
    return {"accuracy": float(acc), "f1_macro": float(f1), "auc": auc}


def run_level2(config: dict, ds: dict) -> dict:
    """Обучение XGBoost + Random Forest (статья, разд. 3.4 / 5.2)."""
    n_classes = len(ds["class_names"])
    y_train = ds["y_train"]
    y_val = ds["y_val"]

    # --- XGBoost ---
    xgb_model = XGBoostClassifier(config, n_classes=n_classes)
    if n_classes == 2:
        pos = float(np.sum(y_train == 1))
        neg = float(np.sum(y_train == 0))
        spw = (neg / max(pos, 1.0)) if pos > 0 else 1.0
        try:
            xgb_model.model.set_params(scale_pos_weight=spw)
        except Exception:
            pass
        xgb_history = xgb_model.fit(ds["X_train"], ds["y_train"], ds["X_val"], ds["y_val"])
    else:
        uniq, cnt = np.unique(y_train, return_counts=True)
        w_map = {int(u): float(len(y_train) / (len(uniq) * c)) for u, c in zip(uniq, cnt)}
        sw_train = np.asarray([w_map.get(int(y), 1.0) for y in y_train], dtype=float)
        sw_val = np.asarray([w_map.get(int(y), 1.0) for y in y_val], dtype=float)
        xgb_history = xgb_model.fit(
            ds["X_train"],
            ds["y_train"],
            ds["X_val"],
            ds["y_val"],
            sample_weight=sw_train,
            sample_weight_val=sw_val,
        )

    threshold = None
    if n_classes == 2:
        _, proba_val = xgb_model.predict(ds["X_val"])
        best_acc = -1.0
        best_thr = 0.5
        for thr in np.linspace(0.05, 0.95, 91):
            pred_val = (proba_val[:, 1] >= thr).astype(int)
            acc = float(np.mean(pred_val == ds["y_val"]))
            if acc > best_acc:
                best_acc = acc
                best_thr = float(thr)
        threshold = best_thr

    xgb_eval = xgb_model.evaluate(ds["X_test"], ds["y_test"], ds["class_names"], threshold=threshold)

    # --- Random Forest ---
    rf_model = RFClassifier(config)
    rf_model.fit(ds["X_train"], ds["y_train"])
    rf_eval = rf_model.evaluate(ds["X_test"], ds["y_test"], ds["class_names"])

    baseline = train_baseline_knn(
        ds["X_train"], ds["y_train"], ds["X_test"], ds["y_test"], n_classes
    )

    return {
        "xgb_model": xgb_model,
        "rf_model": rf_model,
        "xgb_history": xgb_history,
        "xgb_eval": xgb_eval,
        "rf_eval": rf_eval,
        "feature_importance": xgb_model.feature_importance(ds["feature_names"]),
        "rf_feature_importance": rf_model.feature_importance(ds["feature_names"]),
        "baseline": baseline,
    }
