from __future__ import annotations

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix, f1_score, roc_auc_score


class RFClassifier:
    """Random Forest для детекции DDoS (статья: Breiman, 2001)."""

    def __init__(self, config: dict):
        cfg = config.get("random_forest", {})
        self.model = RandomForestClassifier(
            n_estimators=int(cfg.get("n_estimators", 200)),
            max_depth=cfg.get("max_depth", 16),
            min_samples_leaf=int(cfg.get("min_samples_leaf", 2)),
            n_jobs=int(cfg.get("n_jobs", -1)),
            random_state=int(cfg.get("random_state", 42)),
            class_weight="balanced_subsample",
        )

    def fit(self, x_train, y_train, x_val=None, y_val=None) -> dict:
        self.model.fit(x_train, y_train)
        return {"n_estimators": self.model.n_estimators}

    def predict(self, x):
        proba = self.model.predict_proba(x)
        pred = np.argmax(proba, axis=1)
        return pred, proba

    def evaluate(self, x_test, y_test, class_names) -> dict:
        pred, proba = self.predict(x_test)
        report = classification_report(
            y_test, pred, target_names=class_names, output_dict=True, zero_division=0
        )
        cm = confusion_matrix(y_test, pred)
        f1_macro = f1_score(y_test, pred, average="macro")
        try:
            if proba.ndim == 2 and proba.shape[1] == 2:
                auc = roc_auc_score(y_test, proba[:, 1])
            else:
                auc = roc_auc_score(y_test, proba, multi_class="ovr", average="weighted")
        except Exception:
            auc = None
        return {
            "accuracy": float(np.mean(pred == y_test)),
            "f1_macro": float(f1_macro),
            "auc": float(auc) if auc is not None else None,
            "report": report,
            "cm": cm,
            "preds": pred,
            "proba": proba,
        }

    def feature_importance(self, feature_names: list[str]) -> dict[str, float]:
        scores = self.model.feature_importances_
        return dict(sorted(zip(feature_names, scores), key=lambda x: x[1], reverse=True))
