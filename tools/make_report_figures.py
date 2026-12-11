from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path("artifacts")
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["font.size"] = 10


def box(ax, xy, w, h, text, fc="#e8f1f8", ec="#2c5f82", fs=9, bold=False):
    x, y = xy
    rect = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.012,rounding_size=0.02",
        linewidth=1.2, edgecolor=ec, facecolor=fc,
    )
    ax.add_patch(rect)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", wrap=True)


def arrow(ax, p1, p2, style="-|>", ls="-", color="#333333"):
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=12,
                                 linewidth=1.2, linestyle=ls, color=color))


def fig_uhfs():
    fig, ax = plt.subplots(figsize=(9.2, 2.5))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3)
    ax.axis("off")
    stages = [
        (0.15, "Этап 1\nСанитарная\nобработка"),
        (2.55, "Этап 2\nIG + χ²:\nкандидатный пул"),
        (4.95, "Этап 3\nКластеризация\nпо корреляции"),
        (7.35, "Этап 4\nRFE и\nцелевая функция J"),
    ]
    for x, t in stages:
        box(ax, (x, 0.85), 2.0, 1.3, t, fs=9)
    for x in (2.15, 4.55, 6.95):
        arrow(ax, (x, 1.5), (x + 0.38, 1.5))
    ax.text(5, 0.35, "J = α·F1 + β·Recall − γ·N$_{feat}$ − δ·T$_{inf}$ + η·Stability",
            ha="center", va="center", fontsize=9.5, style="italic")
    fig.tight_layout()
    fig.savefig(OUT / "report_fig_uhfs.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_pipeline():
    fig, ax = plt.subplots(figsize=(10, 3.5))
    ax.set_xlim(0, 10)
    ax.set_ylim(0.7, 4.0)
    ax.axis("off")
    levels = [
        ("L1  Ingestion", "Загрузка CSV, очистка,\nкодирование, инженерия\nпризнаков, scaler"),
        ("L2  Analysis", "XGBoost и Random Forest,\nметрики Acc / F1 / AUC,\nсохранение моделей"),
        ("L3  Enrichment", "Risk Score = A·S·R,\nприоритет P1–P4,\nDQN-корректировка"),
        ("L4  Response", "SOAR: rate_limit,\nизоляция, форензика,\nжурнал XAI"),
        ("L5  Notification", "SLA: P1 — 15 мин,\nP2 — 60, P3 — 240,\nP4 — 1440 мин"),
    ]
    x_positions = [0.1, 2.08, 4.06, 6.04, 8.02]
    for x, (title, body) in zip(x_positions, levels):
        box(ax, (x, 2.15), 1.78, 1.35, "", fc="#eef5fb")
        ax.text(x + 0.89, 3.22, title, ha="center", va="center", fontsize=9.3,
                fontweight="bold", color="#173f5f")
        ax.text(x + 0.89, 2.68, body, ha="center", va="center", fontsize=7.5,
                color="#222222")
    for x in x_positions[:-1]:
        arrow(ax, (x + 1.79, 2.82), (x + 1.97, 2.82))
    ax.text(5.0, 1.55, "Объяснения XAI (TreeSHAP + LIME) рассчитываются после обучения и используются в L3–L5",
            ha="center", va="center", fontsize=8.8, color="#2c5f82")
    ax.text(5.0, 1.08, "Артефакты: xgb_model.json, rf_model.joblib, training_results.json, artifacts/xai/*.json, *.png",
            ha="center", va="center", fontsize=7.9, color="#555555")
    fig.tight_layout()
    fig.savefig(OUT / "report_fig_pipeline.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_realtime():
    fig, ax = plt.subplots(figsize=(10, 3.8))
    ax.set_xlim(0, 10)
    ax.set_ylim(0.4, 4.8)
    ax.axis("off")
    y = 1.9
    box(ax, (0.1, y), 1.95, 1.2, "Источники\nDataset · DeveloperInject\nLocal tshark", fc="#eef5fb", fs=7.8)
    box(ax, (2.55, y), 2.0, 1.2, "Windows: IDS\nRealtimeMonitor\nml_unsw / flow_heuristic", fc="#e8f1f8", fs=7.9)
    box(ax, (5.05, y), 2.0, 1.2, "L3–L5\nRisk Score · SOAR\nSLA · журнал XAI", fc="#eafaf1", ec="#1e8449", fs=8.2)
    box(ax, (7.55, y), 2.2, 1.2, "Реагирование\nrate_limit · изоляция\nуведомление по SLA", fc="#fdf2e9", ec="#a0522d", fs=7.8)
    box(ax, (2.55, 3.55), 2.0, 1.0, "Kali Linux (VM)\nlocal_attack_sender.py\nZeek → sender", fc="#f4ecf7", ec="#6c3483", fs=7.6)
    for x in (2.05, 4.55, 7.05):
        arrow(ax, (x + 0.02, y + 0.6), (x + 0.48, y + 0.6))
    arrow(ax, (3.55, 3.55), (3.55, 3.12), ls="--")
    ax.text(3.68, 3.34, "TCP :9999\nJSON Lines", ha="left", va="center", fontsize=7.6, color="#444444")
    fig.tight_layout()
    fig.savefig(OUT / "report_fig_realtime.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_stability():
    xgb = json.loads((OUT / "xai" / "xai_report_xgboost.json").read_text(encoding="utf-8"))["hypotheses"]
    rf = json.loads((OUT / "xai" / "xai_report_random_forest.json").read_text(encoding="utf-8"))["hypotheses"]
    labels = ["XGBoost", "Random Forest"]
    shap = [xgb["H3_shap_stability_jaccard"], rf["H3_shap_stability_jaccard"]]
    lime = [xgb["H3_lime_stability_jaccard"], rf["H3_lime_stability_jaccard"]]
    import numpy as np
    x = np.arange(len(labels))
    w = 0.34
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    b1 = ax.bar(x - w / 2, shap, w, label="TreeSHAP", color="#2c7fb8")
    b2 = ax.bar(x + w / 2, lime, w, label="LIME", color="#f39c12")
    ax.set_ylim(0, 1.12)
    ax.set_ylabel("Индекс Жаккара top-5")
    ax.set_xticks(x, labels)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.12), ncol=2, frameon=False)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.02,
                    f"{b.get_height():.2f}", ha="center", va="bottom", fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "report_fig_stability.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def fig_metrics():
    d = json.loads((OUT / "training_results.json").read_text(encoding="utf-8"))
    models = ["XGBoost", "Random Forest"]
    acc = [d["xgb"]["accuracy"], d["random_forest"]["accuracy"]]
    f1 = [d["xgb"]["f1_macro"], d["random_forest"]["f1_macro"]]
    auc = [d["xgb"]["auc"], d["random_forest"]["auc"]]
    import numpy as np
    x = np.arange(len(models))
    w = 0.24
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    for i, (vals, name, color) in enumerate([
        (acc, "Accuracy", "#2c7fb8"),
        (f1, "F1 (macro)", "#41b6c4"),
        (auc, "ROC-AUC", "#1e8449"),
    ]):
        bars = ax.bar(x + (i - 1) * w, vals, w, label=name, color=color)
        for b in bars:
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.001,
                    f"{b.get_height():.3f}", ha="center", va="bottom", fontsize=8.5)
    ax.set_ylim(0.94, 1.005)
    ax.set_ylabel("Значение метрики")
    ax.set_xticks(x, models)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.12), frameon=False, ncol=3, fontsize=8.5)
    ax.grid(axis="y", linestyle=":", alpha=0.5)
    fig.tight_layout()
    fig.savefig(OUT / "report_fig_metrics.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    fig_uhfs()
    fig_pipeline()
    fig_realtime()
    fig_stability()
    fig_metrics()
    print("figures written to", OUT)
