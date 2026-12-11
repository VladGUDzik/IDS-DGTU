from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import ttkbootstrap as tb
from ttkbootstrap.constants import BOTH, LEFT, RIGHT, X, Y

from src.realtime.demo_traffic import (
    UNSW_ATTACK_CLASSES,
    iter_class_events,
    iter_demo_showcase,
    load_demo_library,
    normalize_attack_class,

)
from src.realtime.heuristics import attack_selftest_cases, classify_flow_event
from src.realtime.monitor import RealtimeMonitor
from src.realtime.sources import DeveloperInjectSource
from src.realtime_runner import build_source, resolve_engine
from src.ui.theme import SOC, apply_soc_theme, nav_button_style, style_text_widget
from src.utils.config import load_config
from src.utils.paths import app_root, chdir_app_root

DEMO_PREPARE = Path("tools/prepare_demo_dataset.py")


class DesktopApp:
    def __init__(self) -> None:
        self.root = tb.Window(themename="darkly")
        self.root.title("DDoS XAI — интерпретируемое обнаружение (SHAP / LIME)")
        self.root.geometry("1480x920")
        self.root.minsize(1280, 760)
        apply_soc_theme(self.root)

        self.cfg = load_config("config.yaml")
        self.demo_cfg = (self.cfg.get("realtime") or {}).get("demo") or {}
        self.demo_library_path = str(self.demo_cfg.get("library_path", "data/demo/flows_by_class.json"))
        self._ensure_demo_library()

        self.monitor: RealtimeMonitor | None = None
        self.inject_source = DeveloperInjectSource()
        self.monitor_running = False
        self.training_running = False
        self.demo_showcase_running = False
        self.model_trained = Path("artifacts/xgb_model.json").exists()
        self.total_events = 0
        self.attack_events = 0
        self.class_hits: dict[str, int] = {c: 0 for c in UNSW_ATTACK_CLASSES}

        self.current_attack = tk.StringVar(value="—")
        self.current_true = tk.StringVar(value="—")
        self.current_conf = tk.StringVar(value="—")
        self.current_prio = tk.StringVar(value="—")
        self.event_queue: queue.Queue[dict] = queue.Queue()

        self.nav_var = tk.StringVar(value="monitor")
        self.source_mode = tk.StringVar(value="dev_inject")
        self.events_total_var = tk.StringVar(value="0")
        self.events_attack_sub = tk.StringVar(value="атак: 0")
        self.batch_size_var = tk.IntVar(value=8)
        self.delay_var = tk.IntVar(value=400)
        self.training_progress = tk.StringVar(value="Ожидание")
        self.metrics_text = tk.StringVar(value="Метрик пока нет")
        self.status_text = tk.StringVar(value=self._status_line())
        self.header_engine = tk.StringVar(value="")

        # Консоль разработчика
        self.dev_attack_class = tk.StringVar(value="DoS")
        self.dev_traffic_kind = tk.StringVar(value="anomaly")  # normal | anomaly
        self.dev_data_source = tk.StringVar(value="unsw")  # unsw | synthetic
        self.dev_packet_count = tk.IntVar(value=5)
        self.dev_interval_ms = tk.IntVar(value=300)
        self.dev_demo_per_class = tk.IntVar(value=int(self.demo_cfg.get("showcase_per_class", 5)))

        self._pages: dict[str, ttk.Frame] = {}
        self._build_shell()
        self._show_page("monitor")
        self._on_source_change()
        self._poll_queue()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _ensure_demo_library(self) -> None:
        p = Path(self.demo_library_path)
        if p.is_file():
            return
        p.parent.mkdir(parents=True, exist_ok=True)
        if DEMO_PREPARE.is_file():
            subprocess.run(
                [sys.executable, str(DEMO_PREPARE), "--out", str(p)],
                cwd=Path(__file__).resolve().parents[1],
                capture_output=True,
            )

    @property
    def demo_library(self) -> dict:
        return load_demo_library(self.demo_library_path)

    def _status_line(self) -> str:
        model = "обучена" if self.model_trained else "нет"
        mon = "работает" if self.monitor_running else "остановлен"
        demo = "тест. проход" if self.demo_showcase_running else "—"
        return f"Модель: {model} | Монитор: {mon} | Демо: {demo} | События: {self.total_events} | Атак: {self.attack_events}"

    def _build_shell(self) -> None:
        outer = ttk.Frame(self.root)
        outer.pack(fill=BOTH, expand=True)

        header = ttk.Frame(outer, style="HeaderBar.TFrame", padding=(24, 16))
        header.pack(fill=X)
        hf = ttk.Frame(header, style="HeaderBar.TFrame")
        hf.pack(fill=X)
        titles = ttk.Frame(hf, style="HeaderBar.TFrame")
        titles.pack(side=LEFT)
        ttk.Label(titles, text="Детектор DDoS + XAI", style="Header.TLabel").pack(anchor=tk.W)
        ttk.Label(
            titles,
            text="TreeSHAP / LIME  ·  мониторинг потоков и объяснения",
            style="SubHeader.TLabel",
        ).pack(anchor=tk.W, pady=(4, 0))
        ttk.Label(hf, textvariable=self.header_engine, style="SubHeader.TLabel").pack(side=RIGHT)

        kpis = ttk.Frame(outer, padding=(20, 12, 20, 4))
        kpis.pack(fill=X)
        self._card(kpis, "Предсказание", self.current_attack, sub=self.current_prio).pack(
            side=LEFT, fill=X, expand=True
        )
        self._card(kpis, "Эталон (разметка)", self.current_true).pack(side=LEFT, fill=X, expand=True, padx=12)
        self._card(kpis, "Уверенность", self.current_conf).pack(side=LEFT, fill=X, expand=True)
        self._card(kpis, "События", self.events_total_var, sub=self.events_attack_sub).pack(
            side=LEFT, fill=X, expand=True, padx=(12, 0)
        )

        body = ttk.Frame(outer, padding=(0, 8, 0, 0))
        body.pack(fill=BOTH, expand=True)

        self.sidebar = ttk.Frame(body, style="Sidebar.TFrame", width=232, padding=(16, 16))
        self.sidebar.pack(side=LEFT, fill=Y)
        self.sidebar.pack_propagate(False)

        ttk.Label(self.sidebar, text="Разделы", style="SidebarMuted.TLabel").pack(anchor=tk.W, pady=(0, 8))

        nav_items = (
            ("monitor", "Мониторинг"),
            ("xai", "Объяснения XAI"),
            ("developer", "Консоль разработчика"),
            ("demo", "Тестовый проход"),
            ("training", "Обучение"),
        )
        self._nav_buttons: dict[str, tk.Button] = {}
        for key, label in nav_items:
            b = tk.Button(
                self.sidebar,
                text=label,
                anchor=tk.W,
                relief=tk.FLAT,
                bd=0,
                highlightthickness=0,
                cursor="hand2",
                font=("Segoe UI", 11),
                padx=14,
                pady=11,
                command=lambda k=key: self._show_page(k),
            )
            b.pack(fill=X, pady=3)
            self._nav_buttons[key] = b

        ttk.Label(self.sidebar, text="Счётчики классов", style="SidebarMuted.TLabel").pack(
            anchor=tk.W, pady=(20, 8)
        )
        self.class_stats_frame = ttk.Frame(self.sidebar, style="Sidebar.TFrame")
        self.class_stats_frame.pack(fill=X)
        self._class_stat_labels: dict[str, tk.Label] = {}
        for cls in UNSW_ATTACK_CLASSES:
            lb = tk.Label(
                self.class_stats_frame,
                text=f"{cls:<14}  0",
                anchor=tk.W,
                bg=SOC["sidebar"],
                fg=SOC["muted"],
                font=("Cascadia Mono", 9),
                pady=2,
            )
            lb.pack(fill=X)
            self._class_stat_labels[cls] = lb

        self.content = ttk.Frame(body, padding=(20, 8, 20, 16))
        self.content.pack(side=LEFT, fill=BOTH, expand=True)

        self._build_page_monitor()
        self._build_page_xai()
        self._build_page_developer()
        self._build_page_demo()
        self._build_page_training()

        status = ttk.Frame(self.root, style="Status.TFrame", padding=(16, 8))
        status.pack(side=tk.BOTTOM, fill=X)
        ttk.Label(status, textvariable=self.status_text, style="Status.TLabel", anchor=tk.W).pack(fill=X)

    def _show_page(self, key: str) -> None:
        self.nav_var.set(key)
        for k, frame in self._pages.items():
            frame.pack_forget()
        self._pages[key].pack(fill=BOTH, expand=True)
        for k, btn in self._nav_buttons.items():
            btn.configure(**nav_button_style(k == key))

    def _card(self, parent, title: str, value_var: tk.StringVar, sub: tk.StringVar | None = None):
        frame = ttk.Frame(parent, style="Card.TFrame", padding=(16, 14))
        ttk.Label(frame, text=title.upper(), style="CardTitle.TLabel").pack(anchor=tk.W)
        ttk.Label(frame, textvariable=value_var, style="CardValue.TLabel").pack(anchor=tk.W, pady=(6, 0))
        if sub is not None:
            ttk.Label(frame, textvariable=sub, style="CardTitle.TLabel").pack(anchor=tk.W, pady=(4, 0))
        return frame

    def _scrollable_tree(self, parent, columns: tuple[str, ...], widths: dict[str, int], height: int = 16):
        wrap = ttk.Frame(parent, style="Card.TFrame")
        tree = ttk.Treeview(wrap, columns=columns, show="headings", height=height)
        for c in columns:
            tree.heading(c, text=c)
            tree.column(c, width=widths.get(c, 100), anchor=tk.W, minwidth=64, stretch=True)
        scroll = ttk.Scrollbar(wrap, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side=LEFT, fill=BOTH, expand=True)
        scroll.pack(side=RIGHT, fill=Y)
        tree.tag_configure("prio_high", foreground=SOC["danger"])
        tree.tag_configure("prio_med", foreground=SOC["warn"])
        tree.tag_configure("prio_ok", foreground=SOC["ok"])
        return wrap, tree

    def _build_page_monitor(self) -> None:
        page = ttk.Frame(self.content)
        self._pages["monitor"] = page
        ttk.Label(page, text="Мониторинг потоков", style="PageTitle.TLabel").pack(anchor=tk.W, pady=(0, 10))

        top = ttk.LabelFrame(page, text="Источник и управление", style="Panel.TLabelframe", padding=16)
        top.pack(fill=X, pady=(0, 12))
        srcs = ttk.Frame(top, style="Card.TFrame")
        srcs.pack(fill=X)
        for val, label in (
            ("dev_inject", "Консоль разработчика (инъекция)"),
            ("dataset", "UNSW тест (XGBoost)"),
            ("local", "Локальный захват (tshark)"),
            ("kali_vm", "Сокет Kali → IDS"),
        ):
            ttk.Radiobutton(
                srcs, text=label, variable=self.source_mode, value=val, command=self._on_source_change
            ).pack(side=LEFT, padx=(0, 16))
        row = ttk.Frame(top, style="Card.TFrame")
        row.pack(fill=X, pady=(12, 0))
        ttk.Label(row, text="Пакет", style="Card.TLabel").pack(side=LEFT)
        ttk.Spinbox(row, from_=1, to=256, textvariable=self.batch_size_var, width=6).pack(side=LEFT, padx=(8, 16))
        ttk.Label(row, text="Задержка, мс", style="Card.TLabel").pack(side=LEFT)
        ttk.Spinbox(row, from_=0, to=5000, textvariable=self.delay_var, width=8).pack(side=LEFT, padx=(8, 16))
        tb.Button(row, text="Старт", command=self.start_monitor, bootstyle="success").pack(side=LEFT, padx=(8, 6))
        tb.Button(row, text="Стоп", command=self.stop_monitor, bootstyle="danger").pack(side=LEFT, padx=6)
        tb.Button(row, text="Self-test", command=self.run_attack_selftest, bootstyle="info-outline").pack(
            side=LEFT, padx=6
        )

        ids_box = ttk.LabelFrame(page, text="Лента событий", style="Panel.TLabelframe", padding=12)
        ids_box.pack(fill=BOTH, expand=True)
        cols = ("время", "источник", "назначение", "эталон", "класс", "увер.", "риск", "приор.", "действие")
        widths = {
            "время": 148,
            "источник": 118,
            "назначение": 118,
            "эталон": 110,
            "класс": 110,
            "увер.": 72,
            "риск": 64,
            "приор.": 72,
            "действие": 150,
        }
        panes = ttk.Panedwindow(ids_box, orient=tk.VERTICAL)
        panes.pack(fill=BOTH, expand=True)
        table_wrap, self.tree = self._scrollable_tree(panes, cols, widths, height=14)
        panes.add(table_wrap, weight=4)
        log_frame = ttk.Frame(panes, style="Card.TFrame")
        ttk.Label(log_frame, text="Журнал", style="CardTitle.TLabel").pack(anchor=tk.W, padx=8, pady=(6, 0))
        log_inner = ttk.Frame(log_frame, style="Card.TFrame")
        log_inner.pack(fill=BOTH, expand=True, padx=8, pady=8)
        self.ids_log = tk.Text(log_inner, height=8)
        style_text_widget(self.ids_log, compact=True)
        yscroll = ttk.Scrollbar(log_inner, orient=tk.VERTICAL, command=self.ids_log.yview)
        self.ids_log.configure(yscrollcommand=yscroll.set)
        self.ids_log.pack(side=LEFT, fill=BOTH, expand=True)
        yscroll.pack(side=RIGHT, fill=Y)
        panes.add(log_frame, weight=1)

    def _build_page_developer(self) -> None:
        page = ttk.Frame(self.content)
        self._pages["developer"] = page
        ttk.Label(page, text="Консоль разработчика", style="PageTitle.TLabel").pack(anchor=tk.W, pady=(0, 10))

        cfg = ttk.LabelFrame(page, text="Параметры отправки пакетов (flow-события)", style="Panel.TLabelframe", padding=16)
        cfg.pack(fill=X)

        r1 = ttk.Frame(cfg, style="Card.TFrame")
        r1.pack(fill=X, pady=4)
        ttk.Label(r1, text="Класс атаки / трафика", style="Card.TLabel").pack(side=LEFT)
        ttk.Combobox(
            r1,
            textvariable=self.dev_attack_class,
            values=list(UNSW_ATTACK_CLASSES),
            state="readonly",
            width=22,
        ).pack(side=LEFT, padx=8)

        r2 = ttk.Frame(cfg, style="Card.TFrame")
        r2.pack(fill=X, pady=4)
        ttk.Label(r2, text="Тип трафика", style="Card.TLabel").pack(side=LEFT)
        ttk.Radiobutton(r2, text="Нормальный", variable=self.dev_traffic_kind, value="normal").pack(side=LEFT, padx=8)
        ttk.Radiobutton(r2, text="Аномальный (атака)", variable=self.dev_traffic_kind, value="anomaly").pack(side=LEFT)

        r3 = ttk.Frame(cfg, style="Card.TFrame")
        r3.pack(fill=X, pady=4)
        ttk.Label(r3, text="Данные", style="Card.TLabel").pack(side=LEFT)
        ttk.Radiobutton(r3, text="UNSW (реальные записи)", variable=self.dev_data_source, value="unsw").pack(side=LEFT, padx=8)
        ttk.Radiobutton(r3, text="Синтетика", variable=self.dev_data_source, value="synthetic").pack(side=LEFT)

        r4 = ttk.Frame(cfg, style="Card.TFrame")
        r4.pack(fill=X, pady=4)
        ttk.Label(r4, text="Кол-во", style="Card.TLabel").pack(side=LEFT)
        ttk.Spinbox(r4, from_=1, to=500, textvariable=self.dev_packet_count, width=8).pack(side=LEFT, padx=8)
        ttk.Label(r4, text="Интервал, мс", style="Card.TLabel").pack(side=LEFT)
        ttk.Spinbox(r4, from_=50, to=10000, textvariable=self.dev_interval_ms, width=8).pack(side=LEFT, padx=8)

        btns = ttk.Frame(cfg, style="Card.TFrame")
        btns.pack(fill=X, pady=(12, 0))
        tb.Button(btns, text="Отправить пакеты", command=self.dev_send_packets, bootstyle="success").pack(side=LEFT)
        tb.Button(btns, text="Старт монитора + отправка", command=self.dev_send_with_monitor, bootstyle="primary").pack(side=LEFT, padx=8)
        tb.Button(btns, text="Предпросмотр (1 пакет)", command=self.dev_preview_one, bootstyle="secondary").pack(side=LEFT)

        log_wrap = ttk.LabelFrame(page, text="Журнал консоли", style="Panel.TLabelframe", padding=8)
        log_wrap.pack(fill=BOTH, expand=True, pady=(12, 0))
        log_inner = ttk.Frame(log_wrap)
        log_inner.pack(fill=BOTH, expand=True)
        self.dev_log = tk.Text(log_inner, height=18)
        style_text_widget(self.dev_log)
        yscroll = ttk.Scrollbar(log_inner, orient=tk.VERTICAL, command=self.dev_log.yview)
        self.dev_log.configure(yscrollcommand=yscroll.set)
        self.dev_log.pack(side=LEFT, fill=BOTH, expand=True)
        yscroll.pack(side=RIGHT, fill=Y)
        self._dev_log("Консоль разработчика: выберите класс и тип трафика, затем отправьте flow-события в IDS.")
        self._dev_log(f"Библиотека: {self.demo_library_path}")

    def _build_page_demo(self) -> None:
        page = ttk.Frame(self.content)
        self._pages["demo"] = page
        ttk.Label(page, text="Тестовый проход", style="PageTitle.TLabel").pack(anchor=tk.W, pady=(0, 10))

        info = ttk.LabelFrame(page, text="Сценарий", style="Panel.TLabelframe", padding=16)
        info.pack(fill=X)
        ttk.Label(
            info,
            text="Автоматически отправляет по очереди все классы UNSW-NB15 (Normal, DoS, Exploits, …).\n"
            "Используются реальные записи из датасета (если подготовлены) или синтетические аналоги.",
            wraplength=980,
            justify=tk.LEFT,
            style="Card.TLabel",
        ).pack(anchor=tk.W)

        row = ttk.Frame(info)
        row.pack(fill=X, pady=(12, 0))
        ttk.Label(row, text="Пакетов на класс").pack(side=LEFT)
        ttk.Spinbox(row, from_=1, to=30, textvariable=self.dev_demo_per_class, width=6).pack(side=LEFT, padx=8)
        tb.Button(row, text="Запустить тестовый проход", command=self.start_test_pass, bootstyle="warning").pack(side=LEFT, padx=8)
        tb.Button(row, text="Остановить проход", command=self.stop_test_pass, bootstyle="danger-outline").pack(side=LEFT)

        log_wrap = ttk.LabelFrame(page, text="Ход прохода", style="Panel.TLabelframe", padding=8)
        log_wrap.pack(fill=BOTH, expand=True, pady=(12, 0))
        log_inner = ttk.Frame(log_wrap)
        log_inner.pack(fill=BOTH, expand=True)
        self.demo_log = tk.Text(log_inner, height=20)
        style_text_widget(self.demo_log)
        yscroll = ttk.Scrollbar(log_inner, orient=tk.VERTICAL, command=self.demo_log.yview)
        self.demo_log.configure(yscrollcommand=yscroll.set)
        self.demo_log.pack(side=LEFT, fill=BOTH, expand=True)
        yscroll.pack(side=RIGHT, fill=Y)

    def _build_page_xai(self) -> None:
        page = ttk.Frame(self.content)
        self._pages["xai"] = page
        ttk.Label(page, text="Объяснения модели", style="PageTitle.TLabel").pack(anchor=tk.W, pady=(0, 10))
        info = ttk.LabelFrame(page, text="Explainable AI (тема НИР)", style="Panel.TLabelframe", padding=16)
        info.pack(fill=X)
        ttk.Label(
            info,
            text="TreeSHAP — основной метод объяснения ансамблей деревьев; LIME — перекрёстная проверка.\n"
            "Признаки: flow_duration (dur), flow_iat_mean (sinpkt/dinpkt), rst_count/state, rate, …\n"
            "После обучения здесь отображаются гипотезы H1–H3 и топ признаков из artifacts/training_results.json.",
            wraplength=980,
            justify=tk.LEFT,
            style="Card.TLabel",
        ).pack(anchor=tk.W)
        row = ttk.Frame(info, style="Card.TFrame")
        row.pack(fill=X, pady=(12, 0))
        tb.Button(row, text="Обновить из артефактов", command=self.refresh_xai_view, bootstyle="info").pack(side=LEFT)
        summary_card = ttk.Frame(page, style="Card.TFrame", padding=16)
        summary_card.pack(fill=X, pady=(12, 0))
        self.xai_summary = tk.StringVar(value="Нет данных — сначала обучите модель.")
        ttk.Label(
            summary_card,
            textvariable=self.xai_summary,
            wraplength=1000,
            justify=tk.LEFT,
            style="Card.TLabel",
        ).pack(anchor=tk.W)
        log_wrap = ttk.LabelFrame(page, text="Детали SHAP / LIME", style="Panel.TLabelframe", padding=8)
        log_wrap.pack(fill=BOTH, expand=True, pady=(12, 0))
        log_inner = ttk.Frame(log_wrap)
        log_inner.pack(fill=BOTH, expand=True)
        self.xai_log = tk.Text(log_inner, height=20)
        style_text_widget(self.xai_log)
        yscroll = ttk.Scrollbar(log_inner, orient=tk.VERTICAL, command=self.xai_log.yview)
        self.xai_log.configure(yscrollcommand=yscroll.set)
        self.xai_log.pack(side=LEFT, fill=BOTH, expand=True)
        yscroll.pack(side=RIGHT, fill=Y)
        self.refresh_xai_view()

    def refresh_xai_view(self) -> None:
        path = Path("artifacts/training_results.json")
        if not hasattr(self, "xai_log"):
            return
        self.xai_log.delete("1.0", tk.END)
        if not path.exists():
            self.xai_summary.set("Нет artifacts/training_results.json — запустите обучение.")
            return
        data = json.loads(path.read_text(encoding="utf-8"))
        xai = ((data.get("xai") or {}).get("xgboost")) or {}
        hyp = xai.get("hypotheses") or {}
        self.xai_summary.set(
            f"Тема: {data.get('theme', 'DDoS XAI')} | task={data.get('task')}\n"
            f"XGBoost Acc={data.get('xgb', {}).get('accuracy', 0):.4f} | "
            f"RF Acc={(data.get('random_forest') or {}).get('accuracy', 0):.4f}\n"
            f"H1 additivity_err={hyp.get('H1_additivity_shap_mean_abs_error')} | "
            f"H2 speedup={hyp.get('H2_lime_over_shap_speedup')} | "
            f"H3 SHAP/LIME stab={hyp.get('H3_shap_stability_jaccard')}/{hyp.get('H3_lime_stability_jaccard')}"
        )
        self.xai_log.insert(tk.END, "=== Гипотезы (XGBoost) ===\n")
        self.xai_log.insert(tk.END, json.dumps(hyp, ensure_ascii=False, indent=2) + "\n\n")
        self.xai_log.insert(tk.END, "=== Глобальный SHAP (топ-20) ===\n")
        for feat, score in (xai.get("global_shap_top20") or [])[:20]:
            self.xai_log.insert(tk.END, f"  {feat:30} {score:.6f}\n")
        self.xai_log.insert(tk.END, "\n=== Группы признаков ===\n")
        for g, score in (xai.get("global_shap_groups") or []):
            self.xai_log.insert(tk.END, f"  {g:20} {score:.6f}\n")
        self.xai_log.insert(tk.END, "\n=== Локальные примеры (SHAP vs LIME) ===\n")
        for ex in (xai.get("local_examples") or [])[:5]:
            self.xai_log.insert(
                tk.END,
                f"\n# {ex.get('index')} y={ex.get('y_true')} agreement={ex.get('shap_lime_agreement', 0):.2f}\n",
            )
            self.xai_log.insert(tk.END, f"  SHAP top: {ex.get('shap', {}).get('top')}\n")
            self.xai_log.insert(tk.END, f"  LIME top: {ex.get('lime', {}).get('top')}\n")

    def _build_page_training(self) -> None:
        page = ttk.Frame(self.content)
        self._pages["training"] = page
        ttk.Label(page, text="Обучение модели", style="PageTitle.TLabel").pack(anchor=tk.W, pady=(0, 10))
        info = ttk.LabelFrame(page, text="Конвейер", style="Panel.TLabelframe", padding=16)
        info.pack(fill=X)
        ttk.Label(
            info,
            text="DDoS (Normal vs DoS) → XGBoost + Random Forest → TreeSHAP + LIME.\n"
            "Результат пишется в artifacts/; метрики и объяснения появятся ниже и на вкладке XAI.",
            wraplength=980,
            justify=tk.LEFT,
            style="Card.TLabel",
        ).pack(anchor=tk.W)
        row = ttk.Frame(info, style="Card.TFrame")
        row.pack(fill=X, pady=(12, 0))
        tb.Button(row, text="Запустить обучение", command=self.start_training, bootstyle="primary").pack(side=LEFT)
        ttk.Label(row, textvariable=self.training_progress, style="Card.TLabel").pack(side=LEFT, padx=16)
        metrics_card = ttk.Frame(page, style="Card.TFrame", padding=16)
        metrics_card.pack(fill=X, pady=(12, 0))
        ttk.Label(metrics_card, text="МЕТРИКИ", style="CardTitle.TLabel").pack(anchor=tk.W)
        ttk.Label(
            metrics_card,
            textvariable=self.metrics_text,
            wraplength=980,
            justify=tk.LEFT,
            style="Card.TLabel",
        ).pack(anchor=tk.W, pady=(6, 0))
        log_wrap = ttk.LabelFrame(page, text="Журнал обучения", style="Panel.TLabelframe", padding=8)
        log_wrap.pack(fill=BOTH, expand=True, pady=(12, 0))
        log_inner = ttk.Frame(log_wrap)
        log_inner.pack(fill=BOTH, expand=True)
        self.training_log = tk.Text(log_inner, height=20)
        style_text_widget(self.training_log)
        yscroll = ttk.Scrollbar(log_inner, orient=tk.VERTICAL, command=self.training_log.yview)
        self.training_log.configure(yscrollcommand=yscroll.set)
        self.training_log.pack(side=LEFT, fill=BOTH, expand=True)
        yscroll.pack(side=RIGHT, fill=Y)

    def _dev_log(self, line: str) -> None:
        if hasattr(self, "dev_log"):
            self.dev_log.insert(tk.END, line + "\n")
            self.dev_log.see(tk.END)

    def _demo_log(self, line: str) -> None:
        if hasattr(self, "demo_log"):
            self.demo_log.insert(tk.END, line + "\n")
            self.demo_log.see(tk.END)

    def _append_ids_log(self, line: str) -> None:
        tag = None
        if "FAIL" in line:
            tag = "danger"
        elif "OK" in line or "Итого" in line:
            tag = "ok"
        if tag:
            self.ids_log.insert(tk.END, line + "\n", tag)
        else:
            self.ids_log.insert(tk.END, line + "\n")
        self.ids_log.see(tk.END)

    def _resolve_dev_class(self) -> str:
        if self.dev_traffic_kind.get() == "normal":
            return "Normal"
        return normalize_attack_class(self.dev_attack_class.get())

    def _collect_dev_events(self, count: int | None = None) -> list[dict]:
        cls = self._resolve_dev_class()
        n = count if count is not None else self.dev_packet_count.get()
        use_syn = self.dev_data_source.get() == "synthetic"
        lib = self.demo_library
        return list(iter_class_events(lib, cls, use_synthetic=use_syn, limit=n))

    def dev_preview_one(self) -> None:
        ev = self._collect_dev_events(1)[0]
        v = classify_flow_event(ev)
        self._dev_log(
            f"[PREVIEW] эталон={ev.get('__demo_label')} → эвристика={v.attack_class} conf={v.confidence:.3f} "
            f"src={ev.get('srcip')} dst={ev.get('dstip')}"
        )

    def dev_send_packets(self) -> None:
        events = self._collect_dev_events()
        self.inject_source.push_many(events)
        self._dev_log(f"[SEND] {len(events)} пакет(ов), класс={self._resolve_dev_class()}, источник={self.dev_data_source.get()}")
        if not self.monitor_running:
            self._dev_log("[HINT] Запустите монитор (источник «Консоль разработчика») для отображения в ленте.")

    def dev_send_with_monitor(self) -> None:
        self.source_mode.set("dev_inject")
        self._on_source_change()
        if not self.monitor_running:
            self.start_monitor()
        time.sleep(0.3)
        self.dev_send_packets()

    def start_test_pass(self) -> None:
        if self.demo_showcase_running:
            return
        self.source_mode.set("dev_inject")
        if not self.monitor_running:
            self.start_monitor()
        self.demo_showcase_running = True
        per = self.dev_demo_per_class.get()
        pause = float(self.demo_cfg.get("showcase_pause_ms", 800)) / 1000.0
        use_syn = not Path(self.demo_library_path).is_file()

        def _run():
            self._demo_log("=== Старт тестового прохода (все классы UNSW) ===")
            for cls, ev in iter_demo_showcase(self.demo_library, use_synthetic=use_syn, per_class=per):
                if not self.demo_showcase_running:
                    break
                self.inject_source.push(ev)
                self.event_queue.put({"type": "demo_tick", "class": cls})
                time.sleep(pause)
            self.event_queue.put({"type": "demo_done"})

        threading.Thread(target=_run, daemon=True).start()

    def stop_test_pass(self) -> None:
        self.demo_showcase_running = False
        self._demo_log("=== Тестовый проход остановлен ===")

    def _on_source_change(self) -> None:
        try:
            eng = resolve_engine(self.source_mode.get(), self.cfg)
            self.header_engine.set(f"Движок: {eng}")
        except Exception:
            self.header_engine.set("Движок: —")

    def run_attack_selftest(self) -> None:
        self._append_ids_log("[SELFTEST] Проверка классов (синтетика)")
        ok = 0
        for title, event, expected in attack_selftest_cases():
            v = classify_flow_event(event)
            match = v.attack_class == expected
            ok += int(match)
            self._append_ids_log(
                f"[SELFTEST] {'OK' if match else 'FAIL'} | {title} | exp={expected} got={v.attack_class}"
            )
        self._append_ids_log(f"[SELFTEST] Итого {ok}/{len(attack_selftest_cases())}")

    def start_training(self) -> None:
        if self.training_running:
            return
        self.training_running = True
        self.training_progress.set("Обучение…")
        threading.Thread(target=self._run_training_subprocess, daemon=True).start()

    def _run_training_subprocess(self) -> None:
        proc = subprocess.Popen(
            [sys.executable, "-m", "src.train_pipeline"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
        assert proc.stdout
        for line in proc.stdout:
            self.event_queue.put({"type": "training_log", "line": line})
        self.event_queue.put({"type": "training_done", "code": proc.wait()})

    def start_monitor(self) -> None:
        if self.monitor_running:
            return
        mode = self.source_mode.get()
        engine = resolve_engine(mode, self.cfg)
        self.header_engine.set(f"Движок: {engine}")
        if engine == "ml_unsw" and not Path("artifacts/xgb_model.json").exists():
            self._append_ids_log("Нет модели. Сначала обучение.")
            return
        try:
            source = build_source(mode, self.cfg, inject_source=self.inject_source)
        except RuntimeError as e:
            self._append_ids_log(str(e))
            return
        self.monitor = RealtimeMonitor(
            self.cfg,
            source,
            batch_size=self.batch_size_var.get(),
            processing_delay_ms=self.delay_var.get(),
            on_alert=lambda e: self.event_queue.put({"type": "alert", "event": e}),
            on_status=lambda s: self.event_queue.put({"type": "monitor_status", "status": s}),
            engine_override=engine,
        )
        self.monitor.start()
        self.monitor_running = True
        self.status_text.set(self._status_line())

    def stop_monitor(self) -> None:
        self.demo_showcase_running = False
        if self.monitor:
            self.monitor.stop()
        self.monitor_running = False
        self.status_text.set(self._status_line())

    def _display_class(self, name: str) -> str:
        return "Норма" if name in ("Normal", "Норма") else name

    def _update_class_stats(self, true_cls: str, pred_cls: str) -> None:
        for key in (true_cls, pred_cls):
            k = normalize_attack_class(key)
            if k in self.class_hits:
                self.class_hits[k] += 1
        for cls, lb in self._class_stat_labels.items():
            n = self.class_hits[cls]
            color = SOC["warn"] if n else SOC["muted"]
            lb.configure(text=f"{cls:<14}  {n}", fg=color)

    def _priority_tag(self, priority: str, pred: str) -> str:
        p = str(priority).upper()
        if p in {"P1", "CRITICAL", "HIGH"}:
            return "prio_high"
        if p in {"P2", "MEDIUM", "MED"}:
            return "prio_med"
        if pred in ("Normal", "Норма"):
            return "prio_ok"
        return "prio_med"

    def _poll_queue(self) -> None:
        while True:
            try:
                msg = self.event_queue.get_nowait()
            except queue.Empty:
                break
            mtype = msg.get("type")
            if mtype == "training_log":
                self.training_log.insert(tk.END, msg["line"])
                self.training_log.see(tk.END)
            elif mtype == "training_done":
                self.training_running = False
                ok = msg["code"] == 0
                self.model_trained = ok and Path("artifacts/xgb_model.json").exists()
                self.training_progress.set("Готово" if ok else "Ошибка")
                if ok and Path("artifacts/training_results.json").exists():
                    data = json.loads(Path("artifacts/training_results.json").read_text(encoding="utf-8"))
                    rf = data.get("random_forest") or {}
                    hyp = ((data.get("xai") or {}).get("xgboost") or {}).get("hypotheses") or {}
                    self.metrics_text.set(
                        f"XGB Acc={data['xgb']['accuracy']:.4f} F1={data['xgb']['f1_macro']:.4f} | "
                        f"RF Acc={rf.get('accuracy', 0):.4f} | "
                        f"XAI H2 speedup={hyp.get('H2_lime_over_shap_speedup')}"
                    )
                    try:
                        self.refresh_xai_view()
                    except Exception:
                        pass
            elif mtype == "demo_tick":
                self._demo_log(f"→ Класс: {msg['class']}")
            elif mtype == "demo_done":
                self.demo_showcase_running = False
                self._demo_log("=== Тестовый проход завершён ===")
            elif mtype == "alert":
                e = msg["event"]
                self.total_events += 1
                pred = e["attack_class"]
                true = e.get("true_class", "—")
                if pred not in ("Normal", "Норма", "Attack"):
                    self.attack_events += 1
                elif pred == "Attack":
                    self.attack_events += 1
                self.current_attack.set(self._display_class(pred))
                self.current_true.set(self._display_class(str(true)))
                self.current_conf.set(f"{e['confidence']:.3f}")
                self.current_prio.set(e["priority"])
                self.events_total_var.set(str(self.total_events))
                self.events_attack_sub.set(f"атак: {self.attack_events}")
                self._update_class_stats(str(true), pred)
                vals = (
                    e["timestamp"],
                    e["src"],
                    e["dst"],
                    self._display_class(str(true)),
                    self._display_class(pred),
                    f"{e['confidence']:.3f}",
                    f"{e['risk']:.2f}",
                    e["priority"],
                    e.get("action", ""),
                )
                self.tree.insert("", 0, values=vals, tags=(self._priority_tag(str(e["priority"]), pred),))
                if len(self.tree.get_children()) > 500:
                    self.tree.delete(self.tree.get_children()[-1])
                self._append_ids_log(e["raw"])
            elif mtype == "monitor_status":
                self.monitor_running = msg["status"] == "running"
            self.status_text.set(self._status_line())
        self.root.after(120, self._poll_queue)

    def _on_close(self) -> None:
        self.demo_showcase_running = False
        self.stop_monitor()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    chdir_app_root()
    DesktopApp().run()


if __name__ == "__main__":
    main()
