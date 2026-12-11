# Интерпретируемые модели МО для обнаружения DDoS-атак (SHAP и LIME)

Программная реализация методики научной статьи: **Explainable AI (XAI)** для детекторов DDoS на ансамблях деревьев (**XGBoost**, **Random Forest**) с постхок-объяснениями **TreeSHAP** (основной метод) и **LIME** (перекрёстная проверка).

Специальность: 2.3.6 «Методы и системы защиты информации, информационная безопасность».

## Соответствие теме статьи

| Элемент статьи | Реализация в проекте |
|----------------|----------------------|
| Задача DDoS: атака / норма | `task: ddos_binary` — классы **Normal** vs **DoS** (UNSW-NB15) |
| Модели RF + XGBoost | `src/models/random_forest_classifier.py`, `xgboost_classifier.py` |
| TreeSHAP (глобально и локально) | `src/xai/explainers.py` → `TreeSHAPExplainer` |
| LIME (локально) | `src/xai/explainers.py` → `LIMEExplainer` |
| Признаки потока: duration, IAT, RST… | `dur`→`flow_duration`, `sinpkt`/`dinpkt`→`flow_iat_mean`, `rst_count`/`state` |
| Метрики объяснений H1–H3 | `src/xai/compare.py` (аддитивность, скорость, устойчивость) |
| Группировка признаков для SOC | `feature_groups` в `config.yaml` + агрегация SHAP |
| Контур SOC (разд. 7) | Risk Score, приоритеты, журнал обоснования XAI |

Датасет по умолчанию — **UNSW-NB15** (доступен локально). Протокол статьи также допускает **CIC-DDoS2019** / **CIC-IDS2017**: положите CSV в `data/` и укажите пути в `config.yaml`.

## Быстрый старт

```bash
pip install -r requirements.txt
python tools/prepare_demo_dataset.py
python -m src.train_pipeline
python -m src
```

После обучения артефакты:

- `artifacts/training_results.json` — метрики моделей + отчёт XAI (H1–H3, топ признаков)
- `artifacts/xgb_model.json`, `artifacts/rf_model.joblib` — модели
- `artifacts/xai/shap_global_*.png` — графики глобальной важности TreeSHAP
- `artifacts/xai/xai_report_*.json` — детальные отчёты по каждой модели

### Интерфейсы

| Запуск | Назначение |
|--------|------------|
| `python -m src` | Desktop GUI: мониторинг, **страница XAI**, обучение |
| `streamlit run src/ui/app.py` | Дашборд метрик и SHAP/LIME |
| `python -m src.realtime_runner --mode burst --duration-sec 20` | CLI near-real-time IDS |

## Архитектура

```
Данные (UNSW DoS/Normal)
    → L1 очистка / признаки потока
    → L2 XGBoost + Random Forest
    → XAI TreeSHAP + LIME (сравнение гипотез)
    → L3–L5 Risk / SOAR / SLA (контур SOC)
    → UI: объяснение решения оператору
```

Подробная карта: [docs/PROJECT_MAP.md](docs/PROJECT_MAP.md)  
Методика XAI: [docs/XAI_METHODOLOGY.md](docs/XAI_METHODOLOGY.md)  
VM Kali (опционально): [docs/VM_KALI.md](docs/VM_KALI.md)

## Ключевые признаки (как в статье)

| Термин статьи / CICFlowMeter | Признак в UNSW-NB15 |
|------------------------------|---------------------|
| Flow Duration | `dur` → `flow_duration` |
| Flow IAT Mean | среднее `sinpkt`, `dinpkt` → `flow_iat_mean` |
| RST Flag Count | `rst_count` (из `state`) + контекст `ct_state_ttl` |
| Packet rate / load | `rate`, `sload`, `pkt_rate` |

Интерпретация важности этих признаков должна согласовываться с физикой SYN-/UDP-flood (короткие потоки, аномальный IAT, счётчики флагов).

## Конфигурация

Все параметры — в `config.yaml`:

- `data.task: ddos_binary` — режим статьи
- `xgboost.*`, `random_forest.*` — гиперпараметры
- `xai.*` — число семплов LIME, top-k, каталог отчётов
- `feature_groups` — смысловые кластеры для агрегации SHAP

## Проверки

```bash
python -m pytest -q
```

## Лицензия и данные

Наборы UNSW-NB15 / CIC не входят в git (объём). Скрипты ожидают CSV по путям из `config.yaml`.
