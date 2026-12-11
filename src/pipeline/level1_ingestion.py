from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from imblearn.over_sampling import RandomOverSampler, SMOTE
from loguru import logger
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder, StandardScaler

from src.models.feature_engineering import add_threat_features


class DataIngestionPipeline:
    def __init__(self, config: dict):
        self.cfg = config
        self.label_encoders: dict[str, LabelEncoder] = {}
        self.scaler = StandardScaler()
        self.target_encoder = LabelEncoder()

    def load(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        data_cfg = self.cfg["data"]
        train = pd.read_csv(data_cfg["train_path"])
        test = pd.read_csv(data_cfg["test_path"])
        logger.info(f"L1 | Loaded train={train.shape}, test={test.shape}")
        return train, test

    def _sanitize(self, df: pd.DataFrame) -> pd.DataFrame:
        x = df.copy()
        for c in self.cfg["data"].get("drop_cols", []):
            if c in x.columns:
                x = x.drop(columns=[c])
        x = x.replace([np.inf, -np.inf], np.nan)
        # Не выбрасываем строки целиком: иначе срезаются редкие классы и метрики падают.
        num_cols = x.select_dtypes(include=[np.number]).columns
        if len(num_cols):
            x[num_cols] = x[num_cols].fillna(0.0)
        for col in x.select_dtypes(include=["object"]).columns:
            x[col] = x[col].fillna("")
        x = x.dropna()
        return x

    def _encode_categoricals(self, df: pd.DataFrame, fit: bool) -> pd.DataFrame:
        x = df.copy()
        target = self.cfg["data"]["target_col"]
        for col in x.select_dtypes(include=["object"]).columns:
            if col == target:
                continue
            if fit:
                enc = LabelEncoder()
                x[col] = enc.fit_transform(x[col].astype(str))
                self.label_encoders[col] = enc
            else:
                enc = self.label_encoders.get(col)
                if enc is None:
                    x[col] = -1
                else:
                    known = set(enc.classes_)
                    x[col] = x[col].astype(str).map(lambda v: enc.transform([v])[0] if v in known else -1)
        return x

    def _apply_label_noise(self, y_str: pd.Series) -> pd.Series:
        frac = float(self.cfg["data"].get("noise_fraction", 0.0))
        if frac <= 0:
            return y_str
        rng = np.random.default_rng(self.cfg["data"].get("random_state", 42))
        y = y_str.copy()
        attack_idx = np.where(y.values != "Normal")[0]
        noisy_count = int(len(attack_idx) * frac)
        if noisy_count == 0:
            return y
        pick = rng.choice(attack_idx, size=noisy_count, replace=False)
        y.iloc[pick] = "Normal"
        logger.info(f"L1 | Injected realistic noise into {noisy_count} attack labels")
        return y

    def _oversample(self, x: pd.DataFrame, y_str: pd.Series) -> tuple[np.ndarray, np.ndarray]:
        cfg = self.cfg["data"]["oversample"]
        # Для бинарной задачи oversample часто ухудшает точность; используем веса классов вместо этого.
        if str(self.cfg["data"].get("task", "multiclass")).lower() == "binary":
            return x.values, y_str.values
        if not cfg.get("enabled", False):
            return x.values, y_str.values
        counts = y_str.value_counts()
        strategy: dict[str, int] = {}
        min_samples = int(cfg.get("target_min_samples", 2500))
        max_mult = float(cfg.get("max_multiplier", 3.0))
        for cls, cnt in counts.items():
            if cls == "Normal":
                continue
            target = min(max(int(cnt * max_mult), cnt), max(min_samples, cnt))
            if target > cnt:
                strategy[cls] = target
        if not strategy:
            return x.values, y_str.values
        try:
            sampler = SMOTE(sampling_strategy=strategy, random_state=42, k_neighbors=3)
            x_res, y_res = sampler.fit_resample(x, y_str)
        except Exception:
            sampler = RandomOverSampler(sampling_strategy=strategy, random_state=42)
            x_res, y_res = sampler.fit_resample(x, y_str)
        logger.info(f"L1 | Resampled from {len(x)} to {len(x_res)}")
        return x_res, y_res

    def _prepare_ddos_binary(self, train: pd.DataFrame, test: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, str]:
        """
        Режим статьи: бинарная детекция DDoS/DoS vs Normal.
        UNSW: attack_cat in {Normal, DoS}; CIC: Label содержит DDoS/DoS/BENIGN.
        """
        target = "attack_cat" if "attack_cat" in train.columns else self.cfg["data"]["target_col"]

        def _filter(df: pd.DataFrame) -> pd.DataFrame:
            x = df.copy()
            if "attack_cat" in x.columns:
                cat = x["attack_cat"].astype(str).str.strip()
                keep = cat.eq("Normal") | cat.isin(["DoS", "DDoS"]) | cat.str.contains(
                    r"DoS|DDoS", case=False, na=False
                )
                x = x.loc[keep].copy()
                x["attack_cat"] = np.where(
                    x["attack_cat"].astype(str).str.strip().eq("Normal")
                    | x["attack_cat"].astype(str).str.lower().isin(["benign", "normal"]),
                    "Normal",
                    "DoS",
                )
                return x
            # CIC-style Label
            label_col = None
            for c in ("Label", "label", "Attack", "attack"):
                if c in x.columns:
                    label_col = c
                    break
            if label_col is None:
                raise ValueError("ddos_binary: нужен attack_cat или Label")
            lab = x[label_col].astype(str)
            is_normal = lab.str.lower().isin(["benign", "normal", "0", "false"])
            is_ddos = lab.str.contains(r"ddos|dos|flood|syn|udp.?lag|ldap|mssql|netbios|ntp|ssdp|tftp", case=False, na=False)
            x = x.loc[is_normal | is_ddos].copy()
            x["attack_cat"] = np.where(
                x[label_col].astype(str).str.lower().isin(["benign", "normal", "0", "false"]),
                "Normal",
                "DoS",
            )
            if label_col != "attack_cat" and label_col in x.columns:
                x = x.drop(columns=[label_col])
            return x

        train_f = _filter(train)
        test_f = _filter(test)
        logger.info(
            f"L1 | ddos_binary: train={train_f.shape}, test={test_f.shape}, "
            f"DoS_train={(train_f['attack_cat']=='DoS').sum()}, DoS_test={(test_f['attack_cat']=='DoS').sum()}"
        )
        return train_f, test_f, "attack_cat"

    def run(self) -> dict:
        train_raw, test_raw = self.load()
        target = self.cfg["data"]["target_col"]
        task = str(self.cfg["data"].get("task", "multiclass")).lower()
        train_raw = self._sanitize(train_raw)
        test_raw = self._sanitize(test_raw)

        # DDoS vs Normal — основной режим под тему статьи (SHAP/LIME)
        if task == "ddos_binary":
            train_raw, test_raw, target = self._prepare_ddos_binary(train_raw, test_raw)
            self.cfg["data"]["target_col"] = target
            # Убираем бинарный label — иначе прямая утечка разметки в признаки
            for df in (train_raw, test_raw):
                if "label" in df.columns:
                    df.drop(columns=["label"], inplace=True)

        # Бинарная задача: label (0/1) → Normal/Attack
        elif task == "binary" and target in train_raw.columns:
            numeric_label = pd.api.types.is_numeric_dtype(train_raw[target])
            for df in (train_raw, test_raw):
                if numeric_label:
                    df[target] = df[target].astype(int).map({0: "Normal", 1: "Attack"}).fillna("Normal")
                if "attack_cat" in df.columns and target != "attack_cat":
                    df.drop(columns=["attack_cat"], inplace=True)

        train_enc = self._encode_categoricals(train_raw, fit=True)
        test_enc = self._encode_categoricals(test_raw, fit=False)
        x_train = add_threat_features(train_enc.drop(columns=[target]))
        x_test = add_threat_features(test_enc.drop(columns=[target]))

        y_train_str = self._apply_label_noise(train_enc[target].astype(str))
        y_test_str = test_enc[target].astype(str)
        all_labels = pd.concat([y_train_str, y_test_str], ignore_index=True)
        # Фиксируем порядок: Normal=0, DoS/Attack=1 (LabelEncoder.fit иначе сортирует по алфавиту)
        uniq = set(all_labels.astype(str).unique())
        ordered: list[str] = []
        if "Normal" in uniq:
            ordered.append("Normal")
        for name in ("DoS", "DDoS", "Attack"):
            if name in uniq and name not in ordered:
                ordered.append(name)
        for name in sorted(uniq):
            if name not in ordered:
                ordered.append(name)
        # fit для check_is_fitted, затем фиксируем нужный порядок классов
        self.target_encoder.fit(all_labels.astype(str))
        self.target_encoder.classes_ = np.asarray(ordered, dtype=object)

        # Сплит train/val: для качества метрик по умолчанию используем стратификацию.
        holdout = float(self.cfg["data"].get("temporal_validation_holdout", 0.2))
        strategy = str(self.cfg["data"].get("validation_split_strategy", "stratified")).lower()
        if strategy == "temporal":
            split_idx = int(len(x_train) * (1.0 - holdout))
            x_fit, x_val = x_train.iloc[:split_idx], x_train.iloc[split_idx:]
            y_fit_str, y_val_str = y_train_str.iloc[:split_idx], y_train_str.iloc[split_idx:]
        else:
            x_fit, x_val, y_fit_str, y_val_str = train_test_split(
                x_train, y_train_str, test_size=holdout, random_state=self.cfg["data"].get("random_state", 42), stratify=y_train_str
            )

        x_fit_sc = self.scaler.fit_transform(x_fit.fillna(0))
        x_val_sc = self.scaler.transform(x_val.fillna(0))
        x_test_sc = self.scaler.transform(x_test.fillna(0))

        x_bal, y_bal_str = self._oversample(pd.DataFrame(x_fit_sc), y_fit_str.reset_index(drop=True))
        y_bal = self.target_encoder.transform(y_bal_str)
        y_val = self.target_encoder.transform(y_val_str)
        y_test = self.target_encoder.transform(y_test_str)

        cache_dir = Path(self.cfg["data"].get("cache_dir", "data/preprocessed"))
        cache_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump(self.scaler, cache_dir / "scaler.joblib")
        joblib.dump(self.target_encoder, cache_dir / "label_encoder.joblib")
        joblib.dump(self.label_encoders, cache_dir / "categorical_encoders.joblib")

        return {
            "X_train": np.asarray(x_bal),
            "y_train": np.asarray(y_bal),
            "X_val": np.asarray(x_val_sc),
            "y_val": np.asarray(y_val),
            "X_test": np.asarray(x_test_sc),
            "y_test": np.asarray(y_test),
            "y_test_str": y_test_str.to_numpy(),
            "class_names": self.target_encoder.classes_,
            "feature_names": list(x_train.columns),
            "test_records": test_raw.reset_index(drop=True),
            "y_train_str": np.asarray(y_bal_str),
            "y_val_str": np.asarray(y_val_str),
        }
