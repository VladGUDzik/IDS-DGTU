"""Корневая папка проекта (исходники и PyInstaller onedir)."""
from __future__ import annotations

import sys
from pathlib import Path


def app_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def chdir_app_root() -> Path:
    root = app_root()
    import os

    os.chdir(root)
    return root
