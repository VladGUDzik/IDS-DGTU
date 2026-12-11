# -*- coding: utf-8 -*-
"""Дописывает оставшиеся разделы уже обновлённой статьи."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.text.paragraph import Paragraph

SRC = Path(
    r"C:\Users\Пользователь\Downloads"
    r"\Интерпретируемые модели машинного обучения для обнаружения DDoS-атак SHAP и LIME.docx"
)
DST_PROJECT = Path(
    r"D:\DGTU\NIR\docs"
    r"\Интерпретируемые модели машинного обучения для обнаружения DDoS-атак SHAP и LIME.docx"
)


def set_runs_text(paragraph: Paragraph, text: str) -> None:
    runs = paragraph.runs
    if not runs:
        paragraph.add_run(text)
        return
    runs[0].text = text
    for r in runs[1:]:
        r.text = ""


def insert_after(paragraph: Paragraph, text: str, style_name: str) -> Paragraph:
    new_p = deepcopy(paragraph._p)
    paragraph._p.addnext(new_p)
    np = Paragraph(new_p, paragraph._parent)
    np.style = paragraph.part.document.styles[style_name]
    for r in np.runs:
        r.text = ""
    if np.runs:
        np.runs[0].text = text
    else:
        np.add_run(text)
    return np


def fill_table(table, rows: list[list[str]]) -> None:
    for i, row in enumerate(rows):
        if i >= len(table.rows):
            break
        for j, val in enumerate(row):
            if j >= len(table.rows[i].cells):
                break
            cell = table.rows[i].cells[j]
            if cell.paragraphs:
                set_runs_text(cell.paragraphs[0], val)
            else:
                cell.text = val


def main() -> None:
    doc = Document(str(SRC))
    index = {p.text.strip(): p for p in doc.paragraphs if p.text.strip()}

    def P(exact: str) -> Paragraph:
        if exact not in index:
            raise KeyError(exact[:80])
        return index[exact]

    set_runs_text(
        P("Научная статья (черновик). Специальность: 2.3.6 «Методы и системы защиты информации, информационная безопасность»"),
        "Научная статья. Специальность: 2.3.6 «Методы и системы защиты информации, информационная безопасность». "
        "Программный контур методики: уровни L1–L5, python -m src.train_pipeline, рабочий стол python -m src, "
        "дашборд Streamlit, конфигурация config.yaml, артефакты artifacts/.",
    )

    set_runs_text(
        P("5.3. Форма таблицы результатов (заполняется по итогам запусков)"),
        "5.3. Результаты классификации и XAI (UNSW-NB15, Normal/DoS)",
    )

    # Гипотезы: оставить формулировку, добавить исход после H4
    h4 = P(
        "H4 (артефакты). Если в данных есть признаки-идентификаторы (например, порт назначения), их вклад "
        "в итоговую оценку не должен определять решение; проверка проводится на сравнении моделей между "
        "разными наборами данных."
    )
    set_runs_text(
        h4,
        "H4 (артефакты). Если в данных есть признаки-идентификаторы (например, порт назначения), их вклад "
        "в итоговую оценку не должен определять решение. В прототипе идентификаторы отбрасываются "
        "(exclude_identifier_like); межнаборный перенос CIC↔UNSW в этом прогоне не выполнялся, поэтому "
        "H4 проверяется частично — через состав глобального SHAP на одном наборе.",
    )
    insert_after(
        h4,
        "Исход гипотез по факту запуска программы (раздел 6, таблица 5.3): H1 принята; H2 принята "
        "в ослабленной форме (TreeSHAP быстрее LIME примерно в 5 раз на XGBoost, а не на порядок); "
        "H3 принята; H4 — частично: адреса и id не входят в f(x), однако верх профиля SHAP занимают "
        "sttl и proto, что требует осторожной предметной интерпретации.",
        "Normal",
    )

    # Таблица 5.2 (table 2) — фактическая конфигурация прототипа
    fill_table(
        doc.tables[2],
        [
            ["Параметр", "Значение"],
            [
                "Модели",
                "XGBoost и Random Forest (src/models); логистическая регрессия как опорная в сравнении model_comparison, не основной детектор",
            ],
            [
                "Объяснение",
                "TreeSHAP — основной (xai.primary=shap); LIME tabular — вторичный; отчёты artifacts/xai/",
            ],
            [
                "Данные",
                "UNSW-NB15, task=ddos_binary, train_path/test_path в config.yaml",
            ],
            [
                "Подвыборка XAI",
                "xai_sample_size=200, lime_num_samples=1000, stability_runs=3, random_state=42",
            ],
            [
                "Онлайн-контур",
                "RealtimeMonitor: dataset→ml_unsw; GUI вкладки Мониторинг / XAI / Тестовый проход / Обучение",
            ],
        ],
    )

    # Таблица 5.3 — полный набор чисел
    fill_table(
        doc.tables[3],
        [
            [
                "Модель",
                "Accuracy / F1-macro",
                "ROC-AUC",
                "DoS recall / precision",
                "H1 |ошибка|",
                "Jaccard SHAP / LIME",
                "мс/объект SHAP / LIME",
            ],
            [
                "Random Forest",
                "0,988 / 0,979",
                "0,999",
                "см. hold-out XGBoost",
                "≈ 1,9·10⁻⁹",
                "1,00 / 0,67",
                "82 / 96",
            ],
            [
                "XGBoost",
                "0,990 / 0,983",
                "0,999",
                "0,974 / 0,973 (n=68 264; DoS=12 264)",
                "≈ 1,4·10⁻⁸",
                "1,00 / 0,55",
                "9,9 / 49,6",
            ],
        ],
    )

    # Раздел 6: сделать научным ядром, сохранив программу как способ получения цифр
    p6a = P(
        "Эксперимент реализуется исследовательским прототипом на Python (xgboost, scikit-learn, shap, "
        "lime; зависимости — requirements.txt). Порядок работы аналитика совпадает с порядком разделов "
        "методики. 1) Установка: pip install -r requirements.txt. 2) При необходимости демо-библиотеки "
        "потоков: python tools/prepare_demo_dataset.py. 3) Обучение и XAI: python -m src.train_pipeline "
        "(либо вкладка «Обучение»). 4) Просмотр метрик и объяснений: python -m src — страницы "
        "«Объяснения XAI» и «Мониторинг»; альтернатива — streamlit run src/ui/app.py. 5) Проверка "
        "реакции детектора на размеченные потоки DoS: python -m pytest (в том числе тест на "
        "testing-set UNSW) и python -m src.realtime_runner --mode dataset --duration-sec 30. "
        "Зёрна генераторов и гиперпараметры фиксируются в config.yaml (random_state: 42). Из "
        "обучающих данных исключаются идентификаторы потока; адреса в онлайн-журнале монитора "
        "служат только отображению события, а не признаком модели."
    )
    set_runs_text(
        p6a,
        "Эксперимент — это не отдельный «ручной» расчёт, а прогон того же конвейера, который описан "
        "в разделах 3.4 и 5.2. Команда python -m src.train_pipeline выполняет L1 (очистка, ddos_binary), "
        "L2 (XGBoost + Random Forest), расчёт TreeSHAP/LIME и запись artifacts/training_results.json "
        "вместе с графикой artifacts/xai/. Контроль классификации на полном testing-set UNSW "
        "(Normal/DoS) даёт отчёт artifacts/ddos_attack_test_report.json; регрессионные проверки "
        "оформлены как python -m pytest (21 тест принято). Near-real-time проверка — повтор "
        "размеченных потоков: python -m src.realtime_runner --mode dataset (движок ml_unsw). "
        "Оператор читает те же числа без повторного скрипта: вкладка «Обучение» запускает конвейер, "
        "«Объяснения XAI» показывает H1–H3 и глобальный профиль, Streamlit (src/ui/app.py) дублирует "
        "метрики и вкладку «SOC / риски».",
    )

    p6b_start = (
        "По итогам прогона XGBoost на тестовой выборке UNSW (Normal/DoS) показал Accuracy 0,990"
    )
    p6b = None
    for p in doc.paragraphs:
        if p.text.startswith(p6b_start):
            p6b = p
            break
    if p6b is None:
        raise KeyError("section 6 results paragraph")
    set_runs_text(
        p6b,
        "По итогам прогона XGBoost на тестовой выборке UNSW (Normal/DoS) показал Accuracy 0,990, "
        "F1-macro 0,983, ROC-AUC 0,999; Random Forest — Accuracy 0,988, F1-macro 0,979, ROC-AUC 0,999 "
        "(таблица 5.3). На полном testing-set после фильтрации классов (68 264 потока, из них 12 264 DoS) "
        "полнота по DoS составила 0,974, точность 0,973, полнота по Normal — 0,994. H1 принята: средняя "
        "абсолютная ошибка аддитивности TreeSHAP для XGBoost ≈ 1,4·10⁻⁸ (для RF ещё ниже). H2 принята "
        "в ослабленной форме: 9,9 мс против 49,6 мс на объект (ускорение ≈ 5, а не 10). H3 принята: "
        "Jaccard топ-признаков TreeSHAP = 1,00, LIME ≈ 0,55. Согласованность с группами flood-признаков "
        "умеренная (domain_consistency ≈ 0,40): глобальный TreeSHAP для XGBoost возглавляют sttl, proto, "
        "ct_dst_src_ltm, byte_ratio. Это содержательный вывод методики: оператор на вкладке XAI видит, "
        "что модель опирается не только на Flow Duration / IAT, и не должен принимать встроенный gain "
        "за физику атаки. Повтор размеченных потоков в мониторе даёт для DoS уверенность обычно 0,90–1,00, "
        "приоритет P1/P2 и действие rate_limit (L3–L4), нормальный трафик — P4 и log_and_monitor при "
        "SLA 1440 мин (L5). Таким образом разделы 3–7 замыкаются на одних и тех же объектах и на одном "
        "исполняемом контуре, без генерации сетевых flood-пакетов во внешнюю сеть.",
    )

    # Раздел 7: явное отображение на GUI
    recs = [
        (
            "Двухуровневая схема. Быстрая модель (XGBoost, движок ml_unsw) принимает решение в "
            "RealtimeMonitor; TreeSHAP считается при обучении и доступен оператору для разбора "
            "заблокированных и пограничных потоков как журнал обоснования (JSON + вкладка XAI). "
            "Онлайн-монитор запускается из GUI кнопкой «Старт» или командой python -m src.realtime_runner.",
            "Двухуровневая схема. Вкладка «Мониторинг» (python -m src): источник dataset / демо / "
            "инъекция, кнопка «Старт» поднимает RealtimeMonitor; XGBoost (ml_unsw) классифицирует "
            "поток онлайн. TreeSHAP не гоняется на каждый пакет, а готовится при обучении и читается "
            "на вкладке «Объяснения XAI» как журнал обоснования (плюс artifacts/xai/*.json). CLI-эквивалент: "
            "python -m src.realtime_runner --mode dataset.",
        ),
        (
            "Группировка признаков. Для учёта корреляций объяснения агрегируются по смысловым группам "
            "(темп пакетов, TCP-флаги, размеры пакетов, межпакетные интервалы) — тем же словарём, "
            "которым пользуется обучение, чтобы SOC и эксперимент не расходились.",
            "Группировка признаков (L3, src/pipeline/level3_enrichment.py и feature_groups). "
            "Агрегация SHAP по темпу пакетов, TCP-флагам, размерам и IAT — тот же словарь, что в "
            "обучении. В Streamlit это вкладка «SOC / риски»; на рабочем столе те же группы видны "
            "в тексте объяснения, чтобы разбор инцидента не расходился с разделом 3.5.",
        ),
        (
            "Периодический аудит. Повторный python -m src.train_pipeline обновляет shap_global_*.png; "
            "сдвиг профиля — индикатор дрейфа данных или изменения тактики. Сравнение хранится в "
            "training_results.json (ключ xai).",
            "Периодический аудит. Вкладка «Обучение» (или python -m src.train_pipeline) перезаписывает "
            "artifacts/training_results.json и shap_global_*.png; сдвиг глобального профиля SHAP — "
            "индикатор дрейфа или смены тактики. Регрессия качества: python -m pytest.",
        ),
        (
            "Защита объяснений. Объяснения не должны быть доступны внешним лицам: подробный отклик об "
            "«опасных» признаках облегчает подгонку атаки под модель (adversarial evasion). В прототипе "
            "отчёты лежат локально в artifacts/xai/ и не отдаются источником realtime.",
            "Защита объяснений. Подробный отклик об «опасных» признаках облегчает подгонку атаки под "
            "модель. Отчёты остаются локально в artifacts/xai/ и на вкладке XAI; realtime-источник "
            "отдаёт только класс, риск, приоритет и действие, без полного вектора φ.",
        ),
        (
            "LIME как перекрёстная проверка. Согласие SHAP и LIME на одном потоке — повод для большей "
            "уверенности; расхождение — триггер ручной проверки (в текущем прогоне среднее согласие "
            "топ-признаков невысоко, что как раз аргумент не полагаться на LIME в одиночку).",
            "LIME как перекрёстная проверка. Согласие с SHAP на одном потоке повышает уверенность "
            "оператора; расхождение — повод открыть «Объяснения XAI» и «Тестовый проход» (повтор "
            "класса DoS из демо-библиотеки). В текущем прогоне среднее согласие топ-признаков невысоко, "
            "поэтому GUI по умолчанию опирается на TreeSHAP. Уровень L4 (level4_response) фиксирует "
            "действие (rate_limit / log_and_monitor), L5 (level5_notification) — SLA: P1=15 мин, "
            "P2=60 мин, P4=1440 мин — те же поля, что в ленте мониторинга.",
        ),
    ]
    for old, new in recs:
        set_runs_text(P(old), new)

    set_runs_text(P("9. Заключение (предварительное)"), "9. Заключение")

    p9 = None
    for p in doc.paragraphs:
        if p.text.startswith("Показано, что для детекторов DDoS"):
            p9 = p
            break
    if p9 is None:
        raise KeyError("conclusion")
    set_runs_text(
        p9,
        "Показано, что для детекторов DDoS на основе ансамблей деревьев метод TreeSHAP теоретически "
        "и эмпирически предпочтителен как основной инструмент объяснения: он точен (H1), "
        "детерминирован (H3), обладает аксиоматическими гарантиями и на реализованном контуре "
        "считается быстрее LIME (H2, ≈ 5 раз для XGBoost), тогда как LIME остаётся независимой "
        "проверкой. Методика проведена через весь жизненный цикл программы: L1–L5, config.yaml, "
        "train_pipeline, артефакты XAI, рабочий стол (мониторинг, объяснения, тестовый проход, "
        "обучение) и Streamlit. На UNSW-NB15 (Normal/DoS) XGBoost даёт Accuracy 0,990 и F1-macro 0,983 "
        "при полноте DoS 0,974 на 12 264 атакующих потоках; монитор на тех же объектах назначает "
        "P1/P2 и rate_limit. Зазор между ожидаемыми flood-признаками и фактическим профилем SHAP "
        "подтверждает, что объяснение нужно не как иллюстрация, а как рабочий контур SOC.",
    )

    DST_PROJECT.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(SRC))
    doc.save(str(DST_PROJECT))
    print("saved", SRC)
    print("saved", DST_PROJECT)


if __name__ == "__main__":
    main()
