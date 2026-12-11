from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np


@dataclass
class LocalExplanation:
    method: str
    prediction: float
    base_value: float | None
    contributions: dict[str, float]
    elapsed_sec: float
    fidelity: float | None = None
    additive_check: float | None = None  # |sum(phi)+base - f(x)| для SHAP (H1)


def _attack_proba(model, x_row: np.ndarray) -> float:
    proba = model.predict_proba(x_row.reshape(1, -1))[0]
    if len(proba) == 2:
        return float(proba[1])
    return float(np.max(proba))


class TreeSHAPExplainer:
    """TreeSHAP — точные значения Шепли для ансамблей деревьев (Lundberg et al., 2020)."""

    def __init__(self, model, feature_names: list[str], background: np.ndarray | None = None):
        import shap

        self.feature_names = list(feature_names)
        self.model = model
        # TreeExplainer работает с sklearn RF и XGBoost
        kwargs = {}
        if background is not None and len(background) > 0:
            # ограничиваем фон для скорости
            bg = background[: min(100, len(background))]
            kwargs["data"] = bg
        self.explainer = shap.TreeExplainer(model, **kwargs)

    def explain(self, x_row: np.ndarray) -> LocalExplanation:
        t0 = time.perf_counter()
        x = np.asarray(x_row, dtype=float).reshape(1, -1)
        sv = self.explainer.shap_values(x)
        # binary: list [neg, pos] или массив (1, n_features) / (1, n_features, n_classes)
        if isinstance(sv, list):
            values = np.asarray(sv[-1]).reshape(-1)
            base = self.explainer.expected_value
            if isinstance(base, (list, np.ndarray)):
                base_v = float(np.asarray(base).reshape(-1)[-1])
            else:
                base_v = float(base)
        else:
            arr = np.asarray(sv)
            if arr.ndim == 3:
                values = arr[0, :, -1]
                base = self.explainer.expected_value
                base_v = float(np.asarray(base).reshape(-1)[-1])
            elif arr.ndim == 2:
                values = arr[0]
                base_v = float(np.asarray(self.explainer.expected_value).reshape(-1)[0])
            else:
                values = arr.reshape(-1)
                base_v = float(np.asarray(self.explainer.expected_value).reshape(-1)[0])

        contrib = {self.feature_names[i]: float(values[i]) for i in range(len(self.feature_names))}
        pred = _attack_proba(self.model, x_row)
        recon = float(sum(contrib.values()) + base_v)
        # H1: TreeSHAP аддитивен в пространстве выхода explainer'а.
        # У XGB binary:logistic значения часто в log-odds → сравниваем с margin и с proba.
        additive = abs(recon - pred)
        try:
            if hasattr(self.model, "predict"):
                # XGBoost sklearn API
                raw = None
                try:
                    raw = float(np.asarray(self.model.predict(x, output_margin=True)).reshape(-1)[0])
                except TypeError:
                    raw = None
                if raw is not None:
                    additive = min(additive, abs(recon - raw))
                # если recon в logit, а pred в вероятности
                from math import exp
                sig = 1.0 / (1.0 + exp(-recon))
                additive = min(additive, abs(sig - pred))
        except Exception:
            pass
        elapsed = time.perf_counter() - t0
        return LocalExplanation(
            method="TreeSHAP",
            prediction=pred,
            base_value=base_v,
            contributions=dict(sorted(contrib.items(), key=lambda kv: abs(kv[1]), reverse=True)),
            elapsed_sec=elapsed,
            additive_check=additive,
        )

    def global_mean_abs(self, x: np.ndarray, max_rows: int = 200) -> dict[str, float]:
        n = min(max_rows, len(x))
        xs = np.asarray(x[:n], dtype=float)
        sv = self.explainer.shap_values(xs)
        if isinstance(sv, list):
            arr = np.abs(np.asarray(sv[-1]))
        else:
            arr = np.asarray(sv)
            if arr.ndim == 3:
                arr = np.abs(arr[:, :, -1])
            else:
                arr = np.abs(arr)
        means = arr.mean(axis=0)
        return dict(
            sorted(
                zip(self.feature_names, [float(v) for v in means]),
                key=lambda kv: kv[1],
                reverse=True,
            )
        )


class LIMEExplainer:
    """LIME — локальная линейная аппроксимация (Ribeiro et al., 2016)."""

    def __init__(
        self,
        model,
        feature_names: list[str],
        training_data: np.ndarray,
        num_features: int = 10,
        num_samples: int = 1000,
        random_state: int = 42,
    ):
        from lime.lime_tabular import LimeTabularExplainer

        self.feature_names = list(feature_names)
        self.model = model
        self.num_features = num_features
        self.num_samples = num_samples
        self.explainer = LimeTabularExplainer(
            np.asarray(training_data, dtype=float),
            feature_names=self.feature_names,
            class_names=["Normal", "Attack"],
            mode="classification",
            discretize_continuous=True,
            random_state=random_state,
        )

    def explain(self, x_row: np.ndarray, seed: int | None = None) -> LocalExplanation:
        t0 = time.perf_counter()
        x = np.asarray(x_row, dtype=float)
        if seed is not None:
            # LIME использует numpy RNG внутри; фиксируем для stability-тестов
            np.random.seed(seed)
        exp = self.explainer.explain_instance(
            x,
            self.model.predict_proba,
            num_features=self.num_features,
            num_samples=self.num_samples,
            labels=(1,) if hasattr(self.model, "n_classes_") and self.model.n_classes_ == 2 else None,
        )
        # label 1 = Attack/DoS при бинарной задаче
        label = 1 if 1 in exp.available_labels() else exp.available_labels()[0]
        pairs = exp.as_list(label=label)
        contrib: dict[str, float] = {}
        for name, weight in pairs:
            # LIME возвращает условия вида "feat > 0.5" — берём имя признака
            feat = name.split(" ")[0].strip()
            if feat not in self.feature_names:
                for fn in self.feature_names:
                    if fn in name:
                        feat = fn
                        break
            contrib[feat] = contrib.get(feat, 0.0) + float(weight)

        pred = _attack_proba(self.model, x_row)
        # fidelity: согласие локальной модели с чёрным ящиком (из LIME score)
        try:
            fidelity = float(exp.score)
        except Exception:
            fidelity = None
        elapsed = time.perf_counter() - t0
        return LocalExplanation(
            method="LIME",
            prediction=pred,
            base_value=None,
            contributions=dict(sorted(contrib.items(), key=lambda kv: abs(kv[1]), reverse=True)),
            elapsed_sec=elapsed,
            fidelity=fidelity,
        )


def load_explainers(
    model: Any,
    feature_names: list[str],
    background: np.ndarray,
    config: dict,
) -> tuple[TreeSHAPExplainer, LIMEExplainer]:
    xai_cfg = config.get("xai", {})
    shap_ex = TreeSHAPExplainer(model, feature_names, background=background)
    lime_ex = LIMEExplainer(
        model,
        feature_names,
        training_data=background,
        num_features=int(xai_cfg.get("lime_num_features", 10)),
        num_samples=int(xai_cfg.get("lime_num_samples", 1000)),
        random_state=int(config.get("data", {}).get("random_state", 42)),
    )
    return shap_ex, lime_ex


def explain_instance(
    model: Any,
    x_row: np.ndarray,
    feature_names: list[str],
    background: np.ndarray,
    config: dict,
) -> dict[str, Any]:
    shap_ex, lime_ex = load_explainers(model, feature_names, background, config)
    sh = shap_ex.explain(x_row)
    lm = lime_ex.explain(x_row)
    return {
        "shap": {
            "prediction": sh.prediction,
            "base_value": sh.base_value,
            "contributions": sh.contributions,
            "elapsed_sec": sh.elapsed_sec,
            "additive_check": sh.additive_check,
        },
        "lime": {
            "prediction": lm.prediction,
            "contributions": lm.contributions,
            "elapsed_sec": lm.elapsed_sec,
            "fidelity": lm.fidelity,
        },
    }


def save_explainers_bundle(
    path: str | Path,
    model_name: str,
    feature_names: list[str],
    background: np.ndarray,
) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            "model_name": model_name,
            "feature_names": feature_names,
            "background": background[: min(200, len(background))],
        },
        path,
    )
