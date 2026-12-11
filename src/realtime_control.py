from __future__ import annotations

import argparse
import os
import sys

if __package__ is None or __package__ == "":
    sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from src.realtime.monitor import RealtimeMonitor
from src.realtime_runner import SOURCE_MODES, build_source, resolve_engine
from src.utils.config import load_config


def main():
    parser = argparse.ArgumentParser(description="Interactive realtime monitor control")
    parser.add_argument("--source", choices=list(SOURCE_MODES))
    parser.add_argument("--delay-ms", type=int)
    parser.add_argument("--batch-size", type=int)
    args = parser.parse_args()

    cfg = load_config("config.yaml")
    if args.source:
        source_name = args.source
    else:
        source_name = input(f"source {SOURCE_MODES} (default dataset): ").strip() or "dataset"
    if args.delay_ms is not None:
        delay_ms = args.delay_ms
    else:
        delay_ms = int(input("processing delay ms (default 500): ").strip() or "500")
    if args.batch_size is not None:
        batch_size = args.batch_size
    else:
        batch_size = int(input("batch size (default 16): ").strip() or "16")

    try:
        source = build_source(source_name, cfg)
    except RuntimeError as e:
        print(e)
        raise SystemExit(1) from e
    engine = resolve_engine(source_name, cfg)
    monitor = RealtimeMonitor(
        cfg,
        source,
        batch_size=batch_size,
        processing_delay_ms=delay_ms,
        engine_override=engine,
    )

    print("Type `start`, `stop`, `exit`.")
    while True:
        cmd = input("> ").strip().lower()
        if cmd == "start":
            monitor.start()
            print("monitor started")
        elif cmd == "stop":
            monitor.stop()
            print("monitor stopped")
        elif cmd == "exit":
            monitor.stop()
            print("bye")
            break
        else:
            print("unknown command")


if __name__ == "__main__":
    main()
