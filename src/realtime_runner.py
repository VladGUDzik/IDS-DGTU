from __future__ import annotations

import argparse
import os
import sys
import time

if __package__ is None or __package__ == "":
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from src.realtime.local_capture import LocalWindowsFlowSource
from src.realtime.monitor import RealtimeMonitor
from src.realtime.sources import DatasetTestSource, DeveloperInjectSource, KaliSocketSource, local_capture_available


SOURCE_MODES = ("local", "dataset", "kali_vm", "dev_inject")


def resolve_engine(mode: str, cfg: dict) -> str:
    rt = cfg.get("realtime", {}) or {}
    by = rt.get("engines_by_source", {}) or {}
    default = str(rt.get("engine", "flow_heuristic")).lower()
    return str(by.get(mode, default)).lower()


def build_source(mode: str, cfg: dict, inject_source: DeveloperInjectSource | None = None):
    test_csv = cfg["data"]["test_path"]
    if mode == "dev_inject":
        if inject_source is None:
            inject_source = DeveloperInjectSource()
        return inject_source
    if mode == "local":
        if not local_capture_available(cfg):
            raise RuntimeError(
                "Локальный режим: установите Wireshark (tshark в PATH) или укажите "
                "путь в config.yaml → realtime.local_capture.tshark_path"
            )
        return LocalWindowsFlowSource(cfg)
    if mode == "dataset":
        return DatasetTestSource(test_csv, loop=True)
    if mode == "kali_vm":
        port = int((cfg.get("realtime", {}) or {}).get("kali_socket_port", 9999))
        return KaliSocketSource(host="0.0.0.0", port=port)
    raise ValueError(f"Unknown mode: {mode}")


def main():
    parser = argparse.ArgumentParser(description="Near-real-time IDS monitor")
    parser.add_argument("--mode", default="dataset", choices=list(SOURCE_MODES))
    parser.add_argument("--batch-size", type=int, default=16)
    parser.add_argument("--delay-ms", type=int, default=500)
    parser.add_argument("--duration-sec", type=int, default=30)
    args = parser.parse_args()

    from src.utils.config import load_config

    cfg = load_config("config.yaml")
    source = build_source(args.mode, cfg)
    engine = resolve_engine(args.mode, cfg)
    monitor = RealtimeMonitor(
        cfg,
        source,
        batch_size=args.batch_size,
        processing_delay_ms=args.delay_ms,
        engine_override=engine,
    )

    print("START monitor", f"mode={args.mode} engine={engine}")
    monitor.start()
    try:
        time.sleep(args.duration_sec)
    finally:
        monitor.stop()
        print("STOP monitor")


if __name__ == "__main__":
    main()
