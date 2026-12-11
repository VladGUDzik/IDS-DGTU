from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from loguru import logger

from src.xai.explainers import LIMEExplainer, TreeSHAPExplainer
from src.xai.feature_groups import aggregate_by_group, display_name, domain_consistency_score


def _rank_correlation(a: dict[str, float], b: dict[str, float], top_k: int = 10) -> float:
    """Согласованность топ-k множеств признаков (Jaccard)."""
    sa = set(list(a.keys())[:top_k])
    sb = set(list(b.keys())[:top_k])
    if not sa and not sb:
        return 1.0
    return len(sa & sb) / max(1, len(sa | sb))


def _stability_jaccard(runs: list[dict[str, float]], top_k: int = 5) -> float:
    if len(runs) < 2:
        return 1.0
    scores = []
    base = set(list(runs[0].keys())[:top_k])
    for r in runs[1:]:
        other = set(list(r.keys())[:top_k])
        scores.append(len(base & other) / max(1, len(base | other)))
    return float(np.mean(scores))


def run_xai_experiment(
    model,
    model_name: str,
    x_train: np.ndarray,
    x_test: np.ndarray,
    y_test: np.ndarray,
    feature_names: list[str],
    config: dict,
    class_names: list[str] | None = None,
) -> dict[str, Any]:
    """
    Протокол статьи (разд. 5–6): TreeSHAP + LIME на одних объектах,
    гипотезы H1–H3 (аддитивность, скорость, устойчивость) + согласованность с ПО.
    """
    data_cfg = config.get("data", {})
    xai_cfg = config.get("xai", {})
    groups = config.get("feature_groups", {})
    sample_n = int(data_cfg.get("xai_sample_size", 200))
    local_n = int(data_cfg.get("xai_local_examples", 5))
    stability_runs = int(xai_cfg.get("stability_runs", 3))
    top_k = int(xai_cfg.get("fidelity_top_k", 5))
    out_dir = Path(xai_cfg.get("output_dir", "artifacts/xai"))
    out_dir.mkdir(parents=True, exist_ok=True)

    rng = np.random.default_rng(int(data_cfg.get("random_state", 42)))
    n = min(sample_n, len(x_test))
    idx = rng.choice(len(x_test), size=n, replace=False)
    xs = np.asarray(x_test[idx], dtype=float)
    ys = np.asarray(y_test[idx])
    bg = np.asarray(x_train[: min(200, len(x_train))], dtype=float)

    logger.info(f"XAI | {model_name}: TreeSHAP + LIME на {n} объектах")

    shap_ex = TreeSHAPExplainer(model, feature_names, background=bg)
    lime_ex = LIMEExplainer(
        model,
        feature_names,
        training_data=bg,
        num_features=int(xai_cfg.get("lime_num_features", 10)),
        num_samples=int(xai_cfg.get("lime_num_samples", 1000)),
        random_state=int(data_cfg.get("random_state", 42)),
    )

    # Глобальная важность SHAP
    global_shap = shap_ex.global_mean_abs(xs, max_rows=n)
    global_grouped = aggregate_by_group(global_shap, groups)

    # Локальные объяснения + тайминги
    shap_times: list[float] = []
    lime_times: list[float] = []
    additive_errors: list[float] = []
    agreements: list[float] = []
    domain_scores: list[float] = []
    local_examples: list[dict] = []

    # Берём смесь атак и нормы
    attack_idx = np.where(ys == 1)[0] if (ys.max() <= 1) else np.where(ys != 0)[0]
    normal_idx = np.where(ys == 0)[0]
    pick = []
    for pool in (attack_idx, normal_idx):
        if len(pool):
            pick.extend(pool[: max(1, local_n // 2)].tolist())
    if not pick:
        pick = list(range(min(local_n, len(xs))))
    pick = pick[:local_n]

    for i in pick:
        sh = shap_ex.explain(xs[i])
        lm = lime_ex.explain(xs[i], seed=42)
        shap_times.append(sh.elapsed_sec)
        lime_times.append(lm.elapsed_sec)
        if sh.additive_check is not None:
            additive_errors.append(sh.additive_check)
        agr = _rank_correlation(sh.contributions, lm.contributions, top_k=top_k)
        agreements.append(agr)
        top_feats = list(sh.contributions.keys())[:top_k]
        domain_scores.append(domain_consistency_score(top_feats, groups))
        local_examples.append(
            {
                "index": int(idx[i]),
                "y_true": int(ys[i]),
                "shap": {
                    "prediction": sh.prediction,
                    "base_value": sh.base_value,
                    "top": list(sh.contributions.items())[:top_k],
                    "additive_check": sh.additive_check,
                    "elapsed_sec": sh.elapsed_sec,
                },
                "lime": {
                    "prediction": lm.prediction,
                    "top": list(lm.contributions.items())[:top_k],
                    "fidelity": lm.fidelity,
                    "elapsed_sec": lm.elapsed_sec,
                },
                "shap_lime_agreement": agr,
            }
        )

    # H3: устойчивость LIME (разные зёрна) vs SHAP (детерминизм)
    stab_row = xs[pick[0]] if pick else xs[0]
    lime_runs = []
    for seed in range(stability_runs):
        lime_runs.append(lime_ex.explain(stab_row, seed=100 + seed).contributions)
    shap_runs = [shap_ex.explain(stab_row).contributions for _ in range(stability_runs)]
    lime_stability = _stability_jaccard(lime_runs, top_k=top_k)
    shap_stability = _stability_jaccard(shap_runs, top_k=top_k)

    mean_shap_t = float(np.mean(shap_times)) if shap_times else 0.0
    mean_lime_t = float(np.mean(lime_times)) if lime_times else 0.0
    speedup = (mean_lime_t / mean_shap_t) if mean_shap_t > 1e-9 else None

    hypotheses = {
        "H1_additivity_shap_mean_abs_error": float(np.mean(additive_errors)) if additive_errors else None,
        "H1_pass": bool(np.mean(additive_errors) < 0.05) if additive_errors else None,
        "H2_shap_mean_sec": mean_shap_t,
        "H2_lime_mean_sec": mean_lime_t,
        "H2_lime_over_shap_speedup": speedup,
        "H2_pass": bool(speedup is not None and speedup >= 5.0),
        "H3_shap_stability_jaccard": shap_stability,
        "H3_lime_stability_jaccard": lime_stability,
        "H3_pass": bool(shap_stability >= 0.99 and lime_stability < shap_stability),
        "domain_consistency_mean": float(np.mean(domain_scores)) if domain_scores else None,
        "shap_lime_agreement_mean": float(np.mean(agreements)) if agreements else None,
    }

    # График глобальной важности SHAP (топ-15)
    top15 = list(global_shap.items())[:15]
    if top15:
        labels = [display_name(k) for k, _ in top15][::-1]
        vals = [v for _, v in top15][::-1]
        fig, ax = plt.subplots(figsize=(8, 5))
        ax.barh(labels, vals, color="#2c7fb8")
        ax.set_xlabel("|SHAP| (среднее)")
        ax.set_title(f"Глобальная важность признаков — {model_name} (TreeSHAP)")
        fig.tight_layout()
        fig_path = out_dir / f"shap_global_{model_name}.png"
        fig.savefig(fig_path, dpi=120)
        plt.close(fig)
    else:
        fig_path = None

    # Группы
    if global_grouped:
        fig, ax = plt.subplots(figsize=(7, 4))
        g_items = list(global_grouped.items())[:10][::-1]
        ax.barh([k for k, _ in g_items], [v for _, v in g_items], color="#41b6c4")
        ax.set_title(f"Вклады по группам признаков — {model_name}")
        fig.tight_layout()
        g_path = out_dir / f"shap_groups_{model_name}.png"
        fig.savefig(g_path, dpi=120)
        plt.close(fig)
    else:
        g_path = None

    result = {
        "model": model_name,
        "n_explained": n,
        "global_shap_top20": list(global_shap.items())[:20],
        "global_shap_groups": list(global_grouped.items()),
        "local_examples": local_examples,
        "hypotheses": hypotheses,
        "plots": {
            "global_shap": str(fig_path) if fig_path else None,
            "groups": str(g_path) if g_path else None,
        },
    }

    (out_dir / f"xai_report_{model_name}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )
    logger.info(
        f"XAI | {model_name}: H1_err={hypotheses['H1_additivity_shap_mean_abs_error']}, "
        f"H2_speedup={speedup}, H3_shap_stab={shap_stability:.3f}, H3_lime_stab={lime_stability:.3f}"
    )
    return result
