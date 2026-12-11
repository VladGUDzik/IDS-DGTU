"""
Демо-библиотека трафика для тестового прохода и консоли разработчика.
Источник: выборка из UNSW-NB15 (data/demo/flows_by_class.json) или синтетика.
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Iterator

import pandas as pd

# Классы UNSW-NB15 (attack_cat)
UNSW_ATTACK_CLASSES: tuple[str, ...] = (
    "Normal",
    "Fuzzers",
    "Analysis",
    "Backdoor",
    "DoS",
    "Exploits",
    "Generic",
    "Reconnaissance",
    "Shellcode",
    "Worms",
)

_ALIAS = {"Backdoors": "Backdoor", "backdoor": "Backdoor", "normal": "Normal"}


def normalize_attack_class(name: str) -> str:
    n = str(name or "").strip()
    return _ALIAS.get(n, n)


def _rid(seed: int) -> tuple[str, str]:
    a = seed % 250
    b = (seed * 3) % 250
    c = (seed * 5) % 250
    d = (seed * 7) % 250
    return f"10.0.{a}.{b}", f"172.16.{c}.{d}"


def synthetic_flow_event(attack_class: str, seed: int | None = None) -> dict:
    """Синтетический flow-событие под эвристику (без VM/сканирования)."""
    rng = random.Random(seed if seed is not None else random.randint(0, 10_000_000))
    src, dst = _rid(rng.randint(1, 65000))
    base = {
        "__schema": "flow_v1",
        "__demo_label": attack_class,
        "attack_cat": attack_class,
        "srcip": src,
        "dstip": dst,
        "proto": "tcp",
        "service": "other",
        "dur": 1.0,
        "spkts": 50,
        "dpkts": 50,
        "sbytes": 10_000,
        "dbytes": 10_000,
    }
    ac = normalize_attack_class(attack_class)
    if ac == "Normal":
        base.update({"dst_port": 443, "dur": 0.8, "spkts": 40, "dpkts": 55, "sbytes": 20_000, "dbytes": 65_000})
    elif ac == "DoS":
        base.update(
            {
                "proto": "udp",
                "dst_port": 80,
                "service": "http",
                "dur": 1.0,
                "spkts": 2800,
                "dpkts": 200,
                "sbytes": 4_000_000,
                "dbytes": 30_000,
            }
        )
    elif ac == "Reconnaissance":
        base.update({"unique_dst_ports": 40, "spkts": 500, "dpkts": 30, "sbytes": 70_000, "dbytes": 5_000})
    elif ac == "Exploits":
        base.update({"dst_port": 22, "service": "ssh", "dur": 1.2, "sbytes": 280_000, "dbytes": 50_000})
    elif ac == "Generic":
        base.update({"dst_port": 8080, "dur": 8.0, "spkts": 1600, "dpkts": 900, "sbytes": 320_000, "dbytes": 220_000})
    elif ac == "Fuzzers":
        base.update({"dst_port": 80, "dur": 0.3, "spkts": 800, "dpkts": 20, "sbytes": 120_000, "dbytes": 2_000})
    elif ac == "Analysis":
        base.update({"proto": "icmp", "dur": 2.0, "spkts": 30, "dpkts": 30, "sbytes": 1_500, "dbytes": 1_500})
    elif ac == "Backdoor":
        base.update({"dst_port": 4444, "dur": 15.0, "spkts": 80, "dpkts": 120, "sbytes": 8_000, "dbytes": 45_000})
    elif ac == "Shellcode":
        base.update({"dst_port": 21, "service": "ftp", "dur": 0.5, "spkts": 120, "dpkts": 10, "sbytes": 90_000, "dbytes": 500})
    elif ac == "Worms":
        base.update(
            {
                "proto": "tcp",
                "dst_port": 445,
                "dur": 4.0,
                "spkts": 400,
                "dpkts": 400,
                "unique_dst_hosts": 25,
                "sbytes": 200_000,
                "dbytes": 200_000,
            }
        )
    return base


def row_to_event(row: dict) -> dict:
    """Строка UNSW CSV → событие для IDS."""
    ev = {k: (None if pd.isna(v) else v) for k, v in row.items()}
    rid = int(ev.get("id", 0) or 0)
    src, dst = _rid(rid)
    ev["srcip"] = ev.get("srcip") or src
    ev["dstip"] = ev.get("dstip") or dst
    if "attack_cat" in ev:
        ev["__demo_label"] = normalize_attack_class(str(ev["attack_cat"]))
    elif "label" in ev:
        ev["__demo_label"] = "Normal" if int(ev.get("label", 0)) == 0 else "Attack"
    else:
        ev["__demo_label"] = "Unknown"
    return ev


def prepare_from_csv(csv_path: str, out_path: str, per_class: int = 40) -> dict[str, int]:
    """Извлечь по per_class записей на каждый attack_cat в JSON."""
    df = pd.read_csv(csv_path)
    if "attack_cat" not in df.columns:
        raise ValueError("CSV must contain attack_cat column (UNSW-NB15)")
    library: dict[str, list] = {}
    counts: dict[str, int] = {}
    for raw_cls in df["attack_cat"].astype(str).unique():
        cls = normalize_attack_class(raw_cls)
        part = df[df["attack_cat"].astype(str).map(normalize_attack_class) == cls]
        if part.empty:
            continue
        sample = part.sample(n=min(per_class, len(part)), random_state=42)
        records = [row_to_event(r.to_dict()) for _, r in sample.iterrows()]
        library[cls] = records
        counts[cls] = len(records)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(library, ensure_ascii=False, indent=2), encoding="utf-8")
    return counts


def load_demo_library(path: str) -> dict[str, list[dict]]:
    p = Path(path)
    if not p.is_file():
        return _builtin_synthetic_library()
    data = json.loads(p.read_text(encoding="utf-8"))
    return {normalize_attack_class(k): v for k, v in data.items()}


def _builtin_synthetic_library() -> dict[str, list[dict]]:
    return {cls: [synthetic_flow_event(cls, seed=i) for i in range(12)] for cls in UNSW_ATTACK_CLASSES}


def iter_class_events(
    library: dict[str, list[dict]],
    attack_class: str,
    *,
    use_synthetic: bool,
    limit: int | None = None,
) -> Iterator[dict]:
    cls = normalize_attack_class(attack_class)
    if use_synthetic:
        n = limit or 10
        for i in range(n):
            yield synthetic_flow_event(cls, seed=i + hash(cls) % 10000)
        return
    rows = library.get(cls, [])
    if not rows:
        for i in range(limit or 10):
            yield synthetic_flow_event(cls, seed=i)
        return
    for i, row in enumerate(rows):
        if limit is not None and i >= limit:
            break
        yield dict(row)


def iter_demo_showcase(
    library: dict[str, list[dict]],
    *,
    use_synthetic: bool,
    per_class: int = 5,
) -> Iterator[tuple[str, dict]]:
    """Авто-проход: по очереди все классы (тестовый проход в UI)."""
    for cls in UNSW_ATTACK_CLASSES:
        for ev in iter_class_events(library, cls, use_synthetic=use_synthetic, limit=per_class):
            yield cls, ev
