"""
Целевые тесты детекции DDoS/DoS:
  - реальные потоки DoS из UNSW-NB15
  - синтетические сценарии flood (UDP/SYN-like)
  - эвристика realtime
  - наличие XAI-артефактов после обучения
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def training_artifacts():
    results = ROOT / "artifacts" / "training_results.json"
    model = ROOT / "artifacts" / "xgb_model.json"
    if not results.exists() or not model.exists():
        pytest.skip("Сначала: python -m src.train_pipeline")
    data = json.loads(results.read_text(encoding="utf-8"))
    return data


def test_ddos_task_is_binary_dos(training_artifacts):
    assert training_artifacts.get("task") == "ddos_binary"
    classes = [str(c) for c in training_artifacts["class_names"]]
    assert "Normal" in classes
    assert any(c in ("DoS", "DDoS", "Attack") for c in classes)


def test_ddos_model_metrics_acceptable(training_artifacts):
    xgb = training_artifacts["xgb"]
    assert xgb["accuracy"] >= 0.90
    assert xgb["f1_macro"] >= 0.85
    assert xgb["auc"] is None or xgb["auc"] >= 0.90
    rf = training_artifacts.get("random_forest") or {}
    if rf:
        assert rf["accuracy"] >= 0.90


def test_xai_hypotheses_for_ddos(training_artifacts):
    hyp = ((training_artifacts.get("xai") or {}).get("xgboost") or {}).get("hypotheses") or {}
    assert hyp.get("H1_pass") is True
    assert hyp.get("H3_shap_stability_jaccard", 0) >= 0.99
    assert hyp.get("H2_lime_over_shap_speedup", 0) >= 1.0


def test_realtime_dos_heuristic():
    from src.realtime.heuristics import classify_flow_event

    flood = {
        "proto": "udp",
        "dst_port": 80,
        "dur": 0.5,
        "spkts": 5000,
        "dpkts": 10,
        "sbytes": 5_000_000,
        "dbytes": 500,
    }
    v = classify_flow_event(flood)
    assert v.attack_class == "DoS"
    assert v.confidence >= 0.7


def test_realtime_normal_not_dos():
    from src.realtime.heuristics import classify_flow_event

    normal = {
        "proto": "tcp",
        "dst_port": 443,
        "dur": 1.2,
        "spkts": 30,
        "dpkts": 40,
        "sbytes": 12_000,
        "dbytes": 40_000,
    }
    v = classify_flow_event(normal)
    assert v.attack_class == "Normal"


def test_ml_detects_real_unsw_dos_samples():
    """Прогон обученной модели на реальных DoS из testing-set."""
    import xgboost as xgb
    from sklearn.metrics import classification_report, confusion_matrix

    from src.models.feature_engineering import add_threat_features
    from src.utils.config import load_config

    cfg = load_config(str(ROOT / "config.yaml"))
    test_path = ROOT / cfg["data"]["test_path"]
    if not test_path.exists():
        pytest.skip("Нет UNSW testing CSV")

    scaler = joblib.load(ROOT / "data" / "preprocessed" / "scaler.joblib")
    le = joblib.load(ROOT / "data" / "preprocessed" / "label_encoder.joblib")
    cat_enc = joblib.load(ROOT / "data" / "preprocessed" / "categorical_encoders.joblib")
    model = xgb.XGBClassifier()
    model.load_model(str(ROOT / "artifacts" / "xgb_model.json"))

    df = pd.read_csv(test_path)
    # Только Normal + DoS
    df = df[df["attack_cat"].isin(["Normal", "DoS"])].copy()
    y_true = (df["attack_cat"] != "Normal").astype(int).to_numpy()

    drop = list(cfg["data"].get("drop_cols", [])) + ["attack_cat", "label"]
    x = df.drop(columns=[c for c in drop if c in df.columns], errors="ignore")
    x = x.replace([np.inf, -np.inf], np.nan)
    num = x.select_dtypes(include=[np.number]).columns
    x[num] = x[num].fillna(0.0)
    for col in x.select_dtypes(include=["object"]).columns:
        x[col] = x[col].fillna("")
        enc = cat_enc.get(col)
        if enc is None:
            x[col] = -1
        else:
            known = set(enc.classes_)
            x[col] = x[col].astype(str).map(lambda v: enc.transform([v])[0] if v in known else -1)

    x = add_threat_features(x)
    # Выравнивание колонок под scaler
    feat_names = list(getattr(scaler, "feature_names_in_", x.columns))
    for c in feat_names:
        if c not in x.columns:
            x[c] = 0.0
    x = x[list(feat_names)]
    xs = scaler.transform(x.fillna(0))

    proba = model.predict_proba(xs)
    pred = (proba[:, 1] >= 0.5).astype(int)

    # Метрики именно по DoS
    dos_mask = y_true == 1
    normal_mask = y_true == 0
    dos_recall = float(np.mean(pred[dos_mask] == 1)) if dos_mask.any() else 0.0
    normal_recall = float(np.mean(pred[normal_mask] == 0)) if normal_mask.any() else 0.0
    precision_dos = (
        float(np.sum((pred == 1) & (y_true == 1)) / max(1, np.sum(pred == 1)))
    )

    report = classification_report(y_true, pred, target_names=["Normal", "DoS"], zero_division=0)
    cm = confusion_matrix(y_true, pred)

    out = ROOT / "artifacts" / "ddos_attack_test_report.json"
    out.write_text(
        json.dumps(
            {
                "n_total": int(len(y_true)),
                "n_dos": int(dos_mask.sum()),
                "n_normal": int(normal_mask.sum()),
                "dos_recall": dos_recall,
                "normal_recall": normal_recall,
                "dos_precision": precision_dos,
                "accuracy": float(np.mean(pred == y_true)),
                "confusion_matrix": cm.tolist(),
                "report": report,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    assert dos_mask.sum() >= 100, "мало DoS-сэмплов в тесте"
    assert dos_recall >= 0.85, f"DoS recall слишком низкий: {dos_recall}"
    assert precision_dos >= 0.80, f"DoS precision слишком низкий: {precision_dos}"
    assert normal_recall >= 0.90, f"Normal recall слишком низкий: {normal_recall}"


def test_synthetic_flood_scenarios_heuristic():
    """Типовые паттерны DDoS: UDP-flood, SYN-like burst, низкий IAT."""
    from src.realtime.heuristics import classify_flow_event

    scenarios = [
        (
            "UDP-flood",
            {
                "proto": "udp",
                "dst_port": 53,
                "dur": 0.2,
                "spkts": 8000,
                "dpkts": 5,
                "sbytes": 4_000_000,
                "dbytes": 200,
            },
        ),
        (
            "SYN-flood-like",
            {
                "proto": "tcp",
                "dst_port": 80,
                "dur": 0.3,
                "spkts": 4000,
                "dpkts": 20,
                "sbytes": 240_000,
                "dbytes": 800,
                "state": "REQ",
            },
        ),
        (
            "HTTP-flood-like",
            {
                "proto": "tcp",
                "dst_port": 80,
                "dur": 1.0,
                "spkts": 3000,
                "dpkts": 50,
                "sbytes": 2_000_000,
                "dbytes": 5_000,
            },
        ),
    ]
    for name, ev in scenarios:
        v = classify_flow_event(ev)
        assert v.attack_class == "DoS", f"{name}: ожидался DoS, получено {v.attack_class}"


def test_xai_artifacts_exist(training_artifacts):
    xai_dir = ROOT / "artifacts" / "xai"
    assert xai_dir.is_dir()
    assert (xai_dir / "xai_report_xgboost.json").exists()
    assert list(xai_dir.glob("shap_global_*.png")), "нет графиков SHAP"
