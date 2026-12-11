# Карта проекта: интерпретируемый детектор DDoS (XAI)

## Назначение

Исследовательский и демонстрационный софт для НИР: обучение ансамблей деревьев на потоковых признаках, объяснение решений методами **TreeSHAP** и **LIME**, просмотр в GUI/Streamlit, опциональный near-real-time контур SOC.

## Структура каталогов

```
NIR/
├── config.yaml                 # задача ddos_binary, модели, XAI, realtime
├── requirements.txt
├── README.md
├── docs/
│   ├── PROJECT_MAP.md          # этот файл
│   ├── XAI_METHODOLOGY.md      # методика SHAP/LIME
│   └── VM_KALI.md              # опциональная интеграция с VM
├── data/
│   ├── UNSW-NB15/              # train/test CSV
│   ├── preprocessed/           # scaler, encoders
│   └── demo/                   # библиотека flow для демо
├── artifacts/
│   ├── training_results.json   # метрики + XAI-отчёт
│   ├── xgb_model.json
│   ├── rf_model.joblib
│   └── xai/                    # PNG и JSON отчёты SHAP/LIME
├── src/
│   ├── train_pipeline.py       # полный цикл обучения + XAI
│   ├── desktop_app.py          # GUI (мониторинг, XAI, обучение)
│   ├── models/                 # XGBoost, RF, feature engineering, DQN
│   ├── xai/                    # explainers, compare, feature_groups
│   ├── pipeline/               # L1–L5
│   ├── realtime/               # монитор IDS
│   ├── ui/                     # Streamlit
│   └── utils/
├── tools/                      # подготовка демо, сендеры
└── tests/
```

## Поток данных

```mermaid
flowchart LR
  CSV[UNSW DoS/Normal] --> L1[L1 ingestion]
  L1 --> L2[L2 XGBoost + RF]
  L2 --> XAI[TreeSHAP + LIME]
  L2 --> L3[Risk / Priority]
  L3 --> L4[SOAR]
  L4 --> L5[SLA]
  XAI --> UI[Desktop / Streamlit]
  L3 --> UI
```

## Модули XAI

| Файл | Роль |
|------|------|
| `src/xai/explainers.py` | TreeSHAPExplainer, LIMEExplainer |
| `src/xai/compare.py` | протокол H1–H3, графики, JSON |
| `src/xai/feature_groups.py` | алиасы и агрегация по группам |

## Запуск сценариев

1. **Обучение + XAI:** `python -m src.train_pipeline`
2. **GUI:** `python -m src` → вкладки «Обучение», «Объяснения XAI»
3. **Дашборд:** `streamlit run src/ui/app.py`
4. **Демо трафика:** «Тестовый проход» / консоль разработчика (класс DoS)

## Тесты

```bash
python -m pytest -q
```

- `tests/test_xai.py` — группы признаков, алиасы
- `tests/test_heuristics.py` — эвристики realtime
- `tests/test_pipeline.py` — SLA
