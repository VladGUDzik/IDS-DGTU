#!/usr/bin/env python3
"""Подготовка демо-библиотеки flow-записей по классам атак из UNSW-NB15."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.realtime.demo_traffic import prepare_from_csv, _builtin_synthetic_library
import json


def main() -> int:
    ap = argparse.ArgumentParser(description="Собрать data/demo/flows_by_class.json из UNSW-NB15")
    ap.add_argument(
        "--csv",
        default=str(ROOT / "data" / "UNSW-NB15" / "UNSW_NB15_testing-set.csv"),
        help="Путь к testing-set.csv",
    )
    ap.add_argument("--out", default=str(ROOT / "data" / "demo" / "flows_by_class.json"))
    ap.add_argument("--per-class", type=int, default=40)
    args = ap.parse_args()
    csv_path = Path(args.csv)
    if not csv_path.is_file():
        print(f"CSV не найден: {csv_path}")
        print("Скачайте UNSW-NB15: https://research.unsw.edu.au/projects/unsw-nb15-dataset")
        print("Положите UNSW_NB15_testing-set.csv в data/UNSW-NB15/")
        print("Создаю синтетическую библиотеку для демо…")
        lib = _builtin_synthetic_library()
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(lib, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Синтетика сохранена: {out} ({sum(len(v) for v in lib.values())} записей)")
        return 0
    counts = prepare_from_csv(str(csv_path), args.out, per_class=args.per_class)
    print(f"Готово: {args.out}")
    for k, v in sorted(counts.items()):
        print(f"  {k}: {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
