from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="DDoS XAI — SHAP & LIME",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

PLOTLY = dict(
    template="plotly_dark",
    paper_bgcolor="#121A2B",
    plot_bgcolor="#0B1220",
    font=dict(color="#E8EEF7", family="Segoe UI, Inter, system-ui, sans-serif"),
    margin=dict(l=48, r=24, t=64, b=40),
    colorway=["#3B82F6", "#34D399", "#FBBF24", "#F87171", "#94A3B8", "#60A5FA"],
)

st.markdown(
    """
    <style>
      .block-container { padding-top: 1.6rem; padding-bottom: 2.4rem; max-width: 1280px; }
      h1 { font-weight: 700; letter-spacing: -0.02em; }
      [data-testid="stMetric"] {
        background: #121A2B;
        border: 1px solid #2A364A;
        border-radius: 12px;
        padding: 12px 16px;
      }
      [data-testid="stMetricLabel"] { color: #94A3B8; }
      [data-testid="stDataFrame"] { border-radius: 10px; overflow: hidden; }
      .stTabs [data-baseweb="tab-list"] { gap: 8px; }
      .stTabs [data-baseweb="tab"] { padding: 10px 16px; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Интерпретируемое обнаружение DDoS-атак")
st.caption("XGBoost / Random Forest · TreeSHAP (основной) · LIME (перекрёстная проверка)")

results_path = Path("artifacts/training_results.json")
if not results_path.exists():
    st.warning("Сначала выполните обучение: `python -m src.train_pipeline`")
    st.stop()

results = json.loads(results_path.read_text(encoding="utf-8"))
xai = (results.get("xai") or {}).get("xgboost") or {}

st.markdown(results.get("theme", "DDoS XAI"))
st.caption(
    f"Задача: {results.get('task', '—')}  ·  классы: {', '.join(results.get('class_names') or [])}"
)

xgb = results.get("xgb") or {}
rf = results.get("random_forest") or {}
auc = xgb.get("auc")
c1, c2, c3, c4 = st.columns(4)
c1.metric("XGBoost Accuracy", f"{float(xgb.get('accuracy') or 0)*100:.2f}%")
c2.metric("XGBoost F1-macro", f"{float(xgb.get('f1_macro') or 0):.4f}")
c3.metric("XGBoost AUC", f"{auc:.4f}" if auc else "N/A")
c4.metric("RF Accuracy", f"{float(rf.get('accuracy') or 0)*100:.2f}%")

tab_models, tab_xai, tab_local, tab_soc = st.tabs(
    ["Модели", "Глобальный SHAP", "Локальные объяснения", "SOC / риски"]
)

with tab_models:
    st.subheader("Сравнение моделей")
    cmp = results.get("model_comparison") or {}
    rows = []
    for name, m in cmp.items():
        if isinstance(m, dict) and "accuracy" in m:
            rows.append(
                {
                    "Модель": name,
                    "Accuracy": m.get("accuracy"),
                    "F1-macro": m.get("f1_macro"),
                    "AUC": m.get("auc"),
                }
            )
    if rows:
        st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True, height=220)

    fi = pd.DataFrame(results.get("feature_importance_top20") or [], columns=["feature", "score"])
    if not fi.empty:
        fi = fi.sort_values("score")
        fig = px.bar(fi, x="score", y="feature", orientation="h", title="XGBoost: важность признаков (gain)")
        fig.update_layout(**PLOTLY, height=520)
        st.plotly_chart(fig, width="stretch")

with tab_xai:
    hyp = xai.get("hypotheses") or {}
    st.subheader("Проверка гипотез статьи (H1–H3)")
    hcols = st.columns(3)
    hcols[0].metric("H1 · ошибка аддитивности SHAP", f"{hyp.get('H1_additivity_shap_mean_abs_error', '—')}")
    hcols[1].metric("H2 · ускорение TreeSHAP vs LIME", f"{hyp.get('H2_lime_over_shap_speedup', '—')}")
    hcols[2].metric(
        "H3 · устойчивость SHAP / LIME",
        f"{hyp.get('H3_shap_stability_jaccard', '—')} / {hyp.get('H3_lime_stability_jaccard', '—')}",
    )
    with st.expander("Сырые значения гипотез"):
        st.json(hyp)

    gshap = pd.DataFrame(xai.get("global_shap_top20") or [], columns=["feature", "|SHAP|"])
    if not gshap.empty:
        gshap = gshap.sort_values("|SHAP|")
        fig = px.bar(
            gshap,
            x="|SHAP|",
            y="feature",
            orientation="h",
            title="Глобальная важность (TreeSHAP) — признаки потока",
        )
        fig.update_layout(**PLOTLY, height=520)
        st.plotly_chart(fig, width="stretch")

    groups = pd.DataFrame(xai.get("global_shap_groups") or [], columns=["group", "score"])
    if not groups.empty:
        fig_g = px.bar(groups, x="group", y="score", title="Вклады по смысловым группам признаков")
        fig_g.update_layout(**PLOTLY, height=380)
        st.plotly_chart(fig_g, width="stretch")

    plot = (xai.get("plots") or {}).get("global_shap")
    if plot and Path(plot).exists():
        st.image(plot)

with tab_local:
    st.subheader("Локальные объяснения одного потока: SHAP vs LIME")
    examples = xai.get("local_examples") or []
    if not examples:
        st.info("Нет локальных примеров — переобучите пайплайн.")
    else:
        for ex in examples:
            with st.expander(
                f"Поток #{ex.get('index')}  ·  y={ex.get('y_true')}  ·  "
                f"согласие SHAP∩LIME={ex.get('shap_lime_agreement', 0):.2f}",
                expanded=False,
            ):
                col_a, col_b = st.columns(2, gap="large")
                with col_a:
                    st.markdown("**TreeSHAP**")
                    st.caption(
                        f"P(атака)={ex['shap']['prediction']:.4f} · base={ex['shap'].get('base_value')} · "
                        f"аддитивность |Σφ+base−f|={ex['shap'].get('additive_check')}"
                    )
                    st.dataframe(
                        pd.DataFrame(ex["shap"]["top"], columns=["признак", "φ"]),
                        hide_index=True,
                        width="stretch",
                    )
                with col_b:
                    st.markdown("**LIME**")
                    st.caption(
                        f"P(атака)={ex['lime']['prediction']:.4f} · fidelity={ex['lime'].get('fidelity')}"
                    )
                    st.dataframe(
                        pd.DataFrame(ex["lime"]["top"], columns=["признак", "вес"]),
                        hide_index=True,
                        width="stretch",
                    )

with tab_soc:
    st.subheader("Контур SOC: риск и приоритеты")
    left, right = st.columns((1, 1.2), gap="large")
    with left:
        st.metric("Средний Risk Score", f"{results.get('mean_risk_score', 0):.3f}")
        pc = pd.DataFrame(list((results.get("priority_distribution") or {}).items()), columns=["priority", "count"])
        if not pc.empty:
            fig_pr = px.pie(pc, names="priority", values="count", title="Распределение приоритетов", hole=0.45)
            fig_pr.update_layout(**PLOTLY, height=360, showlegend=True)
            st.plotly_chart(fig_pr, width="stretch")
    with right:
        st.markdown("**Лента алертов (превью)**")
        preview = results.get("alerts_preview") or []
        if preview:
            df = pd.DataFrame(preview)
            st.dataframe(df, width="stretch", hide_index=True, height=420)
        else:
            st.caption("Превью алертов пока нет.")
