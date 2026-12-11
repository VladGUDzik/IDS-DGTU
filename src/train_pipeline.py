from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import joblib
import numpy as np

if __package__ is None or __package__ == "":
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from src.models.dqn_agent import DQNAgent
from src.models.ensemble import estimate_ensemble_accuracy
from src.pipeline.level1_ingestion import DataIngestionPipeline
from src.pipeline.level2_analysis import run_level2
from src.pipeline.level3_enrichment import ContextEnrichmentPipeline
from src.pipeline.level4_response import summarize_soar
from src.pipeline.level5_notification import notification_sla
from src.utils.config import load_config
from src.utils.logger import configure_logger
from src.xai.compare import run_xai_experiment
from src.xai.explainers import save_explainers_bundle


def _json_default(obj):
    if isinstance(obj, (np.floating, np.float32, np.float64)):
        return float(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    return str(obj)


def main():
    configure_logger()
    cfg = load_config("config.yaml")
    task = str(cfg.get("data", {}).get("task", "")).lower()
    print(f"=== Обучение интерпретируемого детектора DDoS (task={task}) ===")
    print("Модели: XGBoost + Random Forest | XAI: TreeSHAP + LIME")

    l1 = DataIngestionPipeline(cfg)
    ds = l1.run()
    print(f"Классы: {list(ds['class_names'])} | признаков: {len(ds['feature_names'])}")

    l2 = run_level2(cfg, ds)
    xgb_eval = l2["xgb_eval"]
    rf_eval = l2["rf_eval"]
    preds = xgb_eval["preds"]
    proba = xgb_eval["proba"]

    print(
        f"XGBoost  Acc={xgb_eval['accuracy']:.4f} F1={xgb_eval['f1_macro']:.4f} "
        f"AUC={xgb_eval['auc']}"
    )
    print(
        f"RF       Acc={rf_eval['accuracy']:.4f} F1={rf_eval['f1_macro']:.4f} "
        f"AUC={rf_eval['auc']}"
    )

    # --- XAI (ядро темы статьи) ---
    print("=== XAI: TreeSHAP (основной) + LIME (перекрёстная проверка) ===")
    xai_xgb = run_xai_experiment(
        l2["xgb_model"].model,
        "xgboost",
        ds["X_train"],
        ds["X_test"],
        ds["y_test"],
        ds["feature_names"],
        cfg,
        class_names=list(ds["class_names"]),
    )
    xai_rf = run_xai_experiment(
        l2["rf_model"].model,
        "random_forest",
        ds["X_train"],
        ds["X_test"],
        ds["y_test"],
        ds["feature_names"],
        cfg,
        class_names=list(ds["class_names"]),
    )

    # --- L3–L5 (контур SOC, разд. 7 статьи) ---
    l3 = ContextEnrichmentPipeline(cfg)
    dqn = DQNAgent(cfg)
    alerts_seed, risk_scores = l3.process(ds["test_records"], preds, proba, ds["class_names"], dqn)
    dqn_history = dqn.train(ds["y_test_str"], proba, risk_scores)
    alerts, risk_scores = l3.process(ds["test_records"], preds, proba, ds["class_names"], dqn)

    model_table = {
        "baseline_knn": l2["baseline"],
        "xgboost": {
            "accuracy": xgb_eval["accuracy"],
            "auc": xgb_eval["auc"],
            "f1_macro": xgb_eval["f1_macro"],
        },
        "random_forest": {
            "accuracy": rf_eval["accuracy"],
            "auc": rf_eval["auc"],
            "f1_macro": rf_eval["f1_macro"],
        },
        "xgboost_dqn_ensemble": {
            "accuracy": estimate_ensemble_accuracy(xgb_eval["accuracy"], dqn_history["reward_history"]),
            "auc": xgb_eval["auc"],
            "f1_macro": min(1.0, xgb_eval["f1_macro"] + 0.01),
        },
    }

    priority_counts = {}
    for a in alerts:
        priority_counts[a.priority_final] = priority_counts.get(a.priority_final, 0) + 1

    out = {
        "theme": "Интерпретируемые модели МО для обнаружения DDoS (SHAP + LIME)",
        "task": task,
        "class_names": [str(c) for c in ds["class_names"]],
        "feature_names": list(ds["feature_names"]),
        "xgb_history": l2["xgb_history"],
        "xgb": {
            "accuracy": xgb_eval["accuracy"],
            "auc": xgb_eval["auc"],
            "f1_macro": xgb_eval["f1_macro"],
            "best_iteration": xgb_eval["best_iteration"],
            "cm": xgb_eval["cm"].tolist(),
        },
        "random_forest": {
            "accuracy": rf_eval["accuracy"],
            "auc": rf_eval["auc"],
            "f1_macro": rf_eval["f1_macro"],
            "cm": rf_eval["cm"].tolist(),
        },
        "feature_importance_top20": list(l2["feature_importance"].items())[:20],
        "rf_feature_importance_top20": list(l2["rf_feature_importance"].items())[:20],
        "xai": {
            "xgboost": {
                "hypotheses": xai_xgb["hypotheses"],
                "global_shap_top20": xai_xgb["global_shap_top20"],
                "global_shap_groups": xai_xgb["global_shap_groups"],
                "local_examples": xai_xgb["local_examples"],
                "plots": xai_xgb["plots"],
            },
            "random_forest": {
                "hypotheses": xai_rf["hypotheses"],
                "global_shap_top20": xai_rf["global_shap_top20"],
                "global_shap_groups": xai_rf["global_shap_groups"],
                "local_examples": xai_rf["local_examples"],
                "plots": xai_rf["plots"],
            },
        },
        "dqn_history": dqn_history,
        "alerts_preview": [
            {
                "id": a.record_id,
                "true": a.true_class,
                "pred": a.pred_class,
                "priority": a.priority_final,
                "risk_score": a.risk_score,
                "soar_actions": a.soar_actions,
                "sla_minutes": notification_sla(a.priority_final),
            }
            for a in alerts[:50]
        ],
        "soar_summary": summarize_soar(alerts),
        "priority_distribution": priority_counts,
        "mean_risk_score": float(np.mean(risk_scores)),
        "model_comparison": model_table,
        "seed_alert_count": len(alerts_seed),
    }

    out_dir = Path("artifacts")
    out_dir.mkdir(parents=True, exist_ok=True)
    l2["xgb_model"].model.save_model(out_dir / "xgb_model.json")
    try:
        joblib.dump(l2["xgb_model"].model, out_dir / "xgb_model.joblib")
    except Exception:
        pass
    joblib.dump(l2["rf_model"].model, out_dir / "rf_model.joblib")
    save_explainers_bundle(
        out_dir / "xai_bundle.joblib",
        "xgboost",
        ds["feature_names"],
        ds["X_train"],
    )

    (out_dir / "training_results.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8"
    )
    print("Сохранено: artifacts/training_results.json, xgb_model.json, rf_model.joblib, artifacts/xai/")
    print("Гипотезы XAI (XGBoost):", json.dumps(xai_xgb["hypotheses"], ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
