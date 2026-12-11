from __future__ import annotations

import numpy as np
import xgboost as xgb
from sklearn.metrics import classification_report, confusion_matrix, f1_score, roc_auc_score


class XGBoostTrainingCallback(xgb.callback.TrainingCallback):
    def __init__(self) -> None:
        self.history = {"train_mlogloss": [], "eval_mlogloss": [], "train_merror": [], "eval_merror": []}

    def after_iteration(self, model, epoch, evals_log):
        for dataset, metrics in evals_log.items():
            for metric, vals in metrics.items():
                key = f"{dataset}_{metric}"
                if key in self.history:
                    self.history[key].append(vals[-1])
        return False


class XGBoostClassifier:
    def __init__(self, config: dict, n_classes: int):
        cfg = config["xgboost"]
        self.callback = XGBoostTrainingCallback()
        if n_classes == 2:
            objective = "binary:logistic"
            num_class = None
            eval_metric = ["logloss", "error"]
        else:
            objective = "multi:softprob"
            num_class = n_classes
            eval_metric = cfg["eval_metric"]
        params = dict(
            n_estimators=cfg["n_estimators"],
            max_depth=cfg["max_depth"],
            learning_rate=cfg["learning_rate"],
            subsample=cfg["subsample"],
            colsample_bytree=cfg["colsample_bytree"],
            min_child_weight=cfg["min_child_weight"],
            gamma=cfg["gamma"],
            reg_alpha=cfg["reg_alpha"],
            reg_lambda=cfg["reg_lambda"],
            objective=objective,
            eval_metric=eval_metric,
            early_stopping_rounds=cfg["early_stopping_rounds"],
            n_jobs=cfg["n_jobs"],
            random_state=cfg["random_state"],
            callbacks=[self.callback],
            tree_method="hist",
            device="cpu",
        )
        if num_class is not None:
            params["num_class"] = num_class
        self.model = xgb.XGBClassifier(**params)

    def fit(self, x_train, y_train, x_val, y_val, sample_weight=None, sample_weight_val=None) -> dict:
        kwargs = {
            "eval_set": [(x_train, y_train), (x_val, y_val)],
            "verbose": False,
        }
        if sample_weight is not None:
            kwargs["sample_weight"] = sample_weight
        if sample_weight_val is not None:
            kwargs["sample_weight_eval_set"] = [sample_weight, sample_weight_val] if sample_weight is not None else [None, sample_weight_val]
        self.model.fit(x_train, y_train, **kwargs)
        evals = self.model.evals_result()
        return {
            "train_mlogloss": evals.get("validation_0", {}).get("mlogloss", []),
            "eval_mlogloss": evals.get("validation_1", {}).get("mlogloss", []),
            "train_merror": evals.get("validation_0", {}).get("merror", []),
            "eval_merror": evals.get("validation_1", {}).get("merror", []),
        }

    def predict(self, x):
        proba = self.model.predict_proba(x)
        pred = np.argmax(proba, axis=1)
        return pred, proba

    def evaluate(self, x_test, y_test, class_names, threshold: float | None = None) -> dict:
        pred, proba = self.predict(x_test)
        if threshold is not None and proba.ndim == 2 and proba.shape[1] == 2:
            pred = (proba[:, 1] >= float(threshold)).astype(int)
        report = classification_report(y_test, pred, target_names=class_names, output_dict=True, zero_division=0)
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
            "auc": auc,
            "report": report,
            "cm": cm,
            "preds": pred,
            "proba": proba,
            "best_iteration": getattr(self.model, "best_iteration", None),
            "threshold": float(threshold) if threshold is not None else None,
        }

    def feature_importance(self, feature_names: list[str]) -> dict[str, float]:
        scores = self.model.feature_importances_
        return dict(sorted(zip(feature_names, scores), key=lambda x: x[1], reverse=True))
