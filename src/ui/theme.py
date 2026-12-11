"""Тема интерфейса: тёмный SOC / analytics dashboard (не корпоративный ViPNet)."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

# Чистая палитра: приглушённые поверхности, синий акцент, ясные статусы
SOC = {
    "bg": "#0b1220",
    "panel": "#121a2b",
    "panel_alt": "#182235",
    "border": "#2a364a",
    "accent": "#3b82f6",
    "accent_dim": "#2563eb",
    "accent_soft": "#1e3a5f",
    "text": "#e8eef7",
    "muted": "#94a3b8",
    "danger": "#f87171",
    "warn": "#fbbf24",
    "ok": "#34d399",
    "sidebar": "#080d16",
    "sidebar_active": "#1d4ed8",
    "header": "#0e1624",
    "input": "#0f1726",
    "row_alt": "#151e30",
}

# Совместимость со старым именем импорта
VIPNET = SOC

FONT_UI = "Segoe UI"
FONT_MONO = "Cascadia Mono"


def apply_soc_theme(root: tk.Misc) -> None:
    style = ttk.Style(root)
    c = SOC
    try:
        root.configure(bg=c["bg"])
    except tk.TclError:
        pass

    # Не переключаем тему ttkbootstrap на clam — сохраняем стили кнопок bootstyle.
    style.configure(
        ".",
        background=c["bg"],
        foreground=c["text"],
        fieldbackground=c["input"],
        bordercolor=c["border"],
        troughcolor=c["panel"],
        font=(FONT_UI, 10),
    )
    style.configure("TFrame", background=c["bg"])
    style.configure("Card.TFrame", background=c["panel"], relief="flat")
    style.configure("HeaderBar.TFrame", background=c["header"])
    style.configure("Sidebar.TFrame", background=c["sidebar"])
    style.configure("Status.TFrame", background=c["header"])

    style.configure(
        "Panel.TLabelframe",
        background=c["panel"],
        foreground=c["text"],
        bordercolor=c["border"],
        relief="flat",
        padding=12,
    )
    style.configure(
        "Panel.TLabelframe.Label",
        background=c["panel"],
        foreground=c["muted"],
        font=(FONT_UI, 10, "bold"),
    )

    style.configure("TLabel", background=c["bg"], foreground=c["text"], font=(FONT_UI, 10))
    style.configure("Muted.TLabel", background=c["bg"], foreground=c["muted"], font=(FONT_UI, 9))
    style.configure("SidebarMuted.TLabel", background=c["sidebar"], foreground=c["muted"], font=(FONT_UI, 9))
    style.configure("Card.TLabel", background=c["panel"], foreground=c["text"], font=(FONT_UI, 10))
    style.configure("CardTitle.TLabel", background=c["panel"], foreground=c["muted"], font=(FONT_UI, 9))
    style.configure("CardValue.TLabel", background=c["panel"], foreground=c["text"], font=(FONT_UI, 20, "bold"))
    style.configure("Header.TLabel", background=c["header"], foreground=c["text"], font=(FONT_UI, 18, "bold"))
    style.configure("SubHeader.TLabel", background=c["header"], foreground=c["muted"], font=(FONT_UI, 10))
    style.configure("PageTitle.TLabel", background=c["bg"], foreground=c["text"], font=(FONT_UI, 14, "bold"))
    style.configure("Status.TLabel", background=c["header"], foreground=c["muted"], font=(FONT_UI, 9))

    style.configure("TButton", padding=(14, 8), font=(FONT_UI, 10))
    style.configure("Accent.TButton", background=c["accent"], foreground="#ffffff", padding=(14, 8))
    style.map("Accent.TButton", background=[("active", c["accent_dim"])])

    style.configure("TRadiobutton", background=c["panel"], foreground=c["text"], font=(FONT_UI, 10))
    style.map("TRadiobutton", background=[("active", c["panel"])], foreground=[("selected", c["accent"])])
    style.configure("TCheckbutton", background=c["panel"], foreground=c["text"])

    style.configure(
        "TEntry",
        fieldbackground=c["input"],
        foreground=c["text"],
        insertcolor=c["text"],
        padding=6,
    )
    style.configure(
        "TSpinbox",
        fieldbackground=c["input"],
        foreground=c["text"],
        arrowsize=12,
        padding=4,
    )
    style.configure(
        "TCombobox",
        fieldbackground=c["input"],
        foreground=c["text"],
        padding=4,
        arrowsize=14,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", c["input"])],
        foreground=[("readonly", c["text"])],
    )

    style.configure("TNotebook", background=c["bg"], borderwidth=0)
    style.configure(
        "TNotebook.Tab",
        background=c["panel"],
        foreground=c["muted"],
        padding=[16, 10],
        font=(FONT_UI, 10),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", c["panel_alt"])],
        foreground=[("selected", c["text"])],
    )

    style.configure(
        "Treeview",
        background=c["panel_alt"],
        fieldbackground=c["panel_alt"],
        foreground=c["text"],
        rowheight=32,
        borderwidth=0,
        font=(FONT_UI, 10),
    )
    style.configure(
        "Treeview.Heading",
        background=c["panel"],
        foreground=c["muted"],
        font=(FONT_UI, 9, "bold"),
        relief="flat",
        padding=(8, 8),
    )
    style.map(
        "Treeview",
        background=[("selected", c["accent_soft"])],
        foreground=[("selected", c["text"])],
    )
    style.map("Treeview.Heading", background=[("active", c["panel_alt"])])

    style.configure(
        "Vertical.TScrollbar",
        background=c["panel"],
        troughcolor=c["bg"],
        bordercolor=c["bg"],
        arrowcolor=c["muted"],
    )
    style.configure("TSeparator", background=c["border"])
    style.configure("TPanedwindow", background=c["bg"])


def apply_vipnet_theme(root: tk.Misc) -> None:
    apply_soc_theme(root)


def style_text_widget(widget: tk.Text, *, compact: bool = False) -> None:
    c = SOC
    size = 9 if compact else 10
    widget.configure(
        bg=c["panel_alt"],
        fg=c["text"],
        insertbackground=c["accent"],
        selectbackground=c["accent_soft"],
        selectforeground=c["text"],
        relief=tk.FLAT,
        borderwidth=0,
        highlightthickness=1,
        highlightbackground=c["border"],
        highlightcolor=c["accent"],
        font=(FONT_MONO, size),
        padx=12,
        pady=10,
        spacing1=2,
        spacing3=2,
        wrap=tk.WORD,
    )
    widget.tag_configure("ok", foreground=c["ok"])
    widget.tag_configure("warn", foreground=c["warn"])
    widget.tag_configure("danger", foreground=c["danger"])
    widget.tag_configure("muted", foreground=c["muted"])


def nav_button_style(active: bool) -> dict:
    c = SOC
    if active:
        return {
            "bg": c["accent_soft"],
            "fg": c["text"],
            "activebackground": c["accent_dim"],
            "activeforeground": "#ffffff",
        }
    return {
        "bg": c["sidebar"],
        "fg": c["muted"],
        "activebackground": c["panel"],
        "activeforeground": c["text"],
    }


def attach_yscroll(parent: tk.Misc, widget: tk.Misc, *, fill: str = "both") -> ttk.Scrollbar:
    scroll = ttk.Scrollbar(parent, orient=tk.VERTICAL, command=widget.yview)
    widget.configure(yscrollcommand=scroll.set)
    widget.pack(side=tk.LEFT, fill=fill, expand=True)
    scroll.pack(side=tk.RIGHT, fill=tk.Y)
    return scroll
