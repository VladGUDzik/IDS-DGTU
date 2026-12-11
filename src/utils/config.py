from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml


def load_config(path: str | Path = "config.yaml") -> dict[str, Any]:
    from src.utils.paths import app_root

    p = Path(path)
    if p.is_absolute():
        with p.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f)

    # 1) рядом с exe / корнем проекта
    candidates: list[Path] = [app_root() / p]

    # 2) для PyInstaller: иногда data-файлы оказываются в _internal или sys._MEIPASS
    root = app_root()
    candidates.append(root / "_internal" / p)

    import sys

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(str(meipass)) / p)

    for c in candidates:
        if c.is_file():
            with c.open("r", encoding="utf-8") as f:
                return yaml.safe_load(f)

    raise FileNotFoundError(f"Config not found. Tried: {', '.join(str(c) for c in candidates)}")
