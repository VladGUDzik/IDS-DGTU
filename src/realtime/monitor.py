from __future__ import annotations

import threading
import time
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

from src.models.feature_engineering import add_threat_features
from src.pipeline.level3_enrichment import ContextEnrichmentPipeline
from src.realtime.heuristics import classify_flow_event


class RealtimeMonitor:
    def __init__(
        self,
        config: dict,
        source,
        batch_size: int = 16,
        processing_delay_ms: int = 500,
        on_alert=None,
        on_status=None,
        engine_override: str | None = None,
    ):
        self.cfg = config
        self.source = source
        self.batch_size = batch_size
        self.processing_delay_ms = processing_delay_ms
        self.running = False
        self.thread = None
        self.log_path = "artifacts/realtime_ids.log"
        self.on_alert = on_alert
        self.on_status = on_status

        # Engine selection:
        # - "ml_unsw": UNSW-NB15 признаки (dataset / обучение)
        # - "flow_heuristic": flow-сводки (локальный tshark, Zeek с Kali)
        default_eng = str((config.get("realtime") or {}).get("engine", "flow_heuristic")).lower()
        if engine_override is not None and str(engine_override).strip():
            self.engine = str(engine_override).lower()
        else:
            self.engine = default_eng

        self.model = None
        self.scaler = None
        self.label_encoder = None
        self.cat_encoders = None
        if self.engine == "ml_unsw":
            self.model = xgb.XGBClassifier()
            self.model.load_model("artifacts/xgb_model.json")
            self.scaler = joblib.load("data/preprocessed/scaler.joblib")
            self.label_encoder = joblib.load("data/preprocessed/label_encoder.joblib")
            self.cat_encoders = joblib.load("data/preprocessed/categorical_encoders.joblib")
        self.l3 = ContextEnrichmentPipeline(config)

    def _encode_categoricals(self, df: pd.DataFrame) -> pd.DataFrame:
        out = df.copy()
        target = self.cfg["data"]["target_col"]
        for col in out.select_dtypes(include=["object"]).columns:
            if col == target:
                continue
            enc = self.cat_encoders.get(col)
            if enc is None:
                out[col] = -1
            else:
                known = set(enc.classes_)
                out[col] = out[col].astype(str).map(lambda v: enc.transform([v])[0] if v in known else -1)
        return out

    def _predict_batch(self, events: list[dict]):
        if self.engine != "ml_unsw":
            return self._predict_batch_flow(events)

        df = pd.DataFrame(events)
        target = self.cfg["data"]["target_col"]
        if target not in df.columns:
            df[target] = "Unknown"
        drop_cols = [c for c in self.cfg["data"].get("drop_cols", []) if c in df.columns]
        drop_cols += [c for c in ["srcip", "dstip", "event_ts"] if c in df.columns]
        df = df.drop(columns=[c for c in drop_cols if c in df.columns])
        df = df.replace([np.inf, -np.inf], np.nan)
        # Как при обучении: числовые пропуски не должны выкидывать строку целиком (иначе ломается
        # соответствие предсказание ↔ исходное событие и в UI попадает «чужой» класс).
        num_cols = df.select_dtypes(include=[np.number]).columns
        if len(num_cols):
            df[num_cols] = df[num_cols].fillna(0.0)
        for col in df.select_dtypes(include=["object"]).columns:
            if col != target:
                df[col] = df[col].fillna("")
        df = df.dropna()
        if df.empty:
            return []

        x_df = self._encode_categoricals(df)
        x = add_threat_features(x_df.drop(columns=[target]))
        assert self.scaler is not None and self.model is not None and self.label_encoder is not None
        # Align columns to exactly what the scaler saw during fit.
        # This drops any extra columns (e.g. 'attack_cat') and fills
        # missing ones with 0, preventing feature-name mismatches.
        if hasattr(self.scaler, "feature_names_in_"):
            expected = list(self.scaler.feature_names_in_)
            x = x.reindex(columns=expected, fill_value=0)
        x_sc = self.scaler.transform(x.fillna(0))
        proba = self.model.predict_proba(x_sc)
        preds = np.argmax(proba, axis=1)
        class_names = self.label_encoder.classes_

        class DummyDqn:
            def build_state(self, risk_score, confidence, asset_crit, class_proba, hour=12):
                return np.array([risk_score / 10.0, confidence, asset_crit / 10.0, hour / 24.0] + list(class_proba[:12]))

            def assign_priority(self, state):
                risk = state[0] * 10.0
                if risk >= 7:
                    return "P1"
                if risk >= 4:
                    return "P2"
                if risk >= 1.5:
                    return "P3"
                return "P4"

        alerts, _ = self.l3.process(df, preds, proba, class_names, DummyDqn())
        # Восстанавливаем соответствие с исходными dict (до drop колонок индексы те же).
        return list(zip(alerts, [events[i] for i in df.index.tolist()]))

    def _predict_batch_flow(self, events: list[dict]):
        # Flow-based path: classify each event, then reuse Level-3 enrichment for risk/priority/soar actions.
        # We simulate a "probability vector" shape only for downstream compatibility; confidence is set per verdict.
        class_names = list(self.cfg["risk_score"]["class_reputation"].keys())
        if "Normal" not in class_names:
            class_names.append("Normal")

        pairs: list[tuple] = []
        for i, ev in enumerate(events):
            verdict = classify_flow_event(ev)
            # Build a minimal record df for enrichment methods to infer service/asset_crit.
            service = str(ev.get("service") or verdict.inferred_service or "other")
            rep = float(self.cfg["risk_score"]["class_reputation"].get(verdict.attack_class, 0.5))
            ac = float(self.cfg["risk_score"]["asset_criticality"].get(service, self.cfg["risk_score"]["asset_criticality"].get("other", 5)))
            rs = self.l3.compute_risk_score(ac, verdict.confidence, rep)
            p_rule = self.l3.rule_based_priority(verdict.attack_class, rs)
            # Keep DQN decisioning simple for live path; we still output P-rule as final.
            p_final = p_rule
            soar = self.l3.get_soar_actions(verdict.attack_class, p_final)
            from src.pipeline.level3_enrichment import Alert

            pairs.append(
                (
                    Alert(
                        record_id=i,
                        true_class="Unknown",
                        pred_class=verdict.attack_class,
                        confidence=float(verdict.confidence),
                        risk_score=float(rs),
                        priority_rule=p_rule,
                        priority_dqn=p_rule,
                        priority_final=p_final,
                        soar_actions=soar,
                    ),
                    ev,
                )
            )
        return pairs

    def _run(self):
        if self.on_status:
            self.on_status("running")
        stream = self.source.stream()
        batch = []
        for event in stream:
            if not self.running:
                break
            batch.append(event)
            if len(batch) < self.batch_size:
                continue
            pairs = self._predict_batch(batch)
            for a, ev in pairs:
                src = ev.get("srcip", "-")
                dst = ev.get("dstip", "-")
                ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                sla = {"P1": 15, "P2": 60, "P3": 240, "P4": 1440}.get(a.priority_final, 1440)
                line = (
                    f"[IDS] ts={ts} src={src} dst={dst} pred={a.pred_class} conf={a.confidence:.3f} "
                    f"risk={a.risk_score:.2f} prio={a.priority_final} action={','.join(a.soar_actions[:1])} sla={sla}m"
                )
                print(line)
                with open(self.log_path, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
                true_cls = (
                    ev.get("__demo_label")
                    or ev.get("attack_cat")
                    or a.true_class
                )
                if self.on_alert:
                    self.on_alert(
                        {
                            "timestamp": ts,
                            "src": src,
                            "dst": dst,
                            "attack_class": a.pred_class,
                            "true_class": str(true_cls) if true_cls else "—",
                            "confidence": float(a.confidence),
                            "risk": float(a.risk_score),
                            "priority": a.priority_final,
                            "action": ",".join(a.soar_actions[:1]),
                            "sla": int(sla),
                            "raw": line,
                        }
                    )
            batch = []
            time.sleep(self.processing_delay_ms / 1000.0)
        if self.on_status:
            self.on_status("stopped")

    def start(self):
        if self.running:
            return
        self.running = True
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        stop_src = getattr(self.source, "stop", None)
        if callable(stop_src):
            try:
                stop_src()
            except Exception:
                pass
        if self.thread and self.thread.is_alive():
            self.thread.join(timeout=2.0)