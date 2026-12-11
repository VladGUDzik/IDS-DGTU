from __future__ import annotations

import numpy as np
import pandas as pd


def add_threat_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Инженерия признаков потока для детекции DDoS.
    Алиасы к терминам статьи / CICFlowMeter:
      dur → flow_duration, sinpkt/dinpkt → IAT, rate → packet rate.
    """
    x = df.copy()
    eps = 1e-8

    # Явные алиасы (удобно читать в SHAP/LIME)
    if "dur" in x.columns and "flow_duration" not in x.columns:
        x["flow_duration"] = x["dur"].astype(float)
    if {"sinpkt", "dinpkt"}.issubset(x.columns) and "flow_iat_mean" not in x.columns:
        x["flow_iat_mean"] = (x["sinpkt"].astype(float) + x["dinpkt"].astype(float)) / 2.0

    # RST-подобный индикатор из state (UNSW: FIN/INT/CON/REQ/RST/...)
    if "state" in x.columns and "rst_count" not in x.columns:
        # после LabelEncoder state — число; до кодирования — строка
        if x["state"].dtype == object or str(x["state"].dtype).startswith("str"):
            x["rst_count"] = x["state"].astype(str).str.upper().str.contains("RST").astype(float)
        else:
            # эвристика: оставляем 0; реальный RST учитывается через закодированный state
            x["rst_count"] = 0.0

    for c in ["sbytes", "dbytes", "spkts", "dpkts", "dur", "rate", "flow_duration"]:
        if c in x.columns:
            x[f"log_{c}"] = np.log1p(np.clip(x[c].astype(float), a_min=0, a_max=None))

    if {"sbytes", "dbytes"}.issubset(x.columns):
        x["byte_ratio"] = x["sbytes"] / (x["dbytes"] + eps)
        x["byte_total"] = x["sbytes"] + x["dbytes"]
    if {"spkts", "dpkts"}.issubset(x.columns):
        x["pkt_asymmetry"] = (x["spkts"] - x["dpkts"]) / (x["spkts"] + x["dpkts"] + eps)
    if {"spkts", "dur"}.issubset(x.columns):
        x["pkt_rate"] = x["spkts"] / (x["dur"] + eps)
    elif {"spkts", "flow_duration"}.issubset(x.columns):
        x["pkt_rate"] = x["spkts"] / (x["flow_duration"] + eps)
    if {"sttl", "dttl"}.issubset(x.columns):
        x["ttl_gap"] = np.abs(x["sttl"] - x["dttl"])
    if {"sinpkt", "dinpkt"}.issubset(x.columns):
        x["inter_pkt_gap"] = np.abs(x["sinpkt"] - x["dinpkt"])

    # Псевдо-временной контекст (без утечки абсолютного времени)
    if "id" in x.columns:
        x["hour_of_day"] = (x["id"] % 24).astype(int)
    else:
        x["hour_of_day"] = (np.arange(len(x)) % 24).astype(int)
    x["is_business_hours"] = x["hour_of_day"].between(8, 18).astype(int)
    return x
