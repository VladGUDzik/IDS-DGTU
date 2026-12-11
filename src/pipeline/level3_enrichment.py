from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass
class Alert:
    record_id: int
    true_class: str
    pred_class: str
    confidence: float
    risk_score: float
    priority_rule: str
    priority_dqn: str
    priority_final: str
    soar_actions: list[str]


class ContextEnrichmentPipeline:
    PRIORITY_ORDER = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}

    def __init__(self, config: dict):
        self.cfg = config
        self.asset_crit = config["risk_score"]["asset_criticality"]
        self.rep = config["risk_score"]["class_reputation"]
        self.th = config["risk_score"]["thresholds"]

    def compute_risk_score(self, asset_crit: float, confidence: float, reputation: float) -> float:
        return asset_crit * confidence * reputation

    def rule_based_priority(self, pred_class: str, risk_score: float) -> str:
        if pred_class == "Normal":
            return "P4"
        if risk_score >= self.th["P1"]:
            return "P1"
        if risk_score >= self.th["P2"]:
            return "P2"
        if risk_score >= self.th["P3"]:
            return "P3"
        return "P4"

    def get_soar_actions(self, pred_class: str, priority: str) -> list[str]:
        if pred_class in ("DoS", "DDoS", "Attack"):
            # DDoS: rate-limit / изоляция + журнал обоснования XAI (статья, разд. 7)
            base = ["rate_limit", "log_xai_rationale", "forensic_snapshot"]
        elif pred_class in ("Reconnaissance", "Exploits"):
            base = ["switch_port_isolation", "forensic_snapshot"]
        elif pred_class in ("Backdoor", "Shellcode", "Worms"):
            base = ["session_invalidation", "forensic_snapshot"]
        else:
            base = ["log_and_monitor"]
        if priority == "P1" and "forensic_snapshot" not in base:
            base.append("forensic_snapshot")
        return base

    def process(self, records_df, xgb_preds, xgb_proba, class_names, dqn_agent) -> tuple[list[Alert], np.ndarray]:
        alerts = []
        risk_scores = np.zeros(len(xgb_preds), dtype=float)
        for i, pred_idx in enumerate(xgb_preds):
            pred_cls = str(class_names[pred_idx])
            true_cls = str(records_df["attack_cat"].iloc[i]) if "attack_cat" in records_df.columns else "Unknown"
            conf = float(np.max(xgb_proba[i]))
            service = str(records_df["service"].iloc[i]) if "service" in records_df.columns else "other"
            ac = float(self.asset_crit.get(service, self.asset_crit.get("other", 5)))
            rep = float(self.rep.get(pred_cls, 0.5))
            rs = self.compute_risk_score(ac, conf, rep)
            risk_scores[i] = rs
            p_rule = self.rule_based_priority(pred_cls, rs)
            state = dqn_agent.build_state(rs, conf, ac, xgb_proba[i], hour=int(i % 24))
            p_dqn = dqn_agent.assign_priority(state)
            p_final = p_rule if self.PRIORITY_ORDER[p_rule] <= self.PRIORITY_ORDER[p_dqn] else p_dqn
            alerts.append(
                Alert(
                    record_id=i,
                    true_class=true_cls,
                    pred_class=pred_cls,
                    confidence=conf,
                    risk_score=rs,
                    priority_rule=p_rule,
                    priority_dqn=p_dqn,
                    priority_final=p_final,
                    soar_actions=self.get_soar_actions(pred_cls, p_final),
                )
            )
        return alerts, risk_scores
