from __future__ import annotations

import argparse
import json
import os
import socket
import time
from pathlib import Path


def iter_new_lines(path: Path, sleep_s: float = 0.2):
    path.parent.mkdir(parents=True, exist_ok=True)
    # Wait until file exists (Zeek creates it after start)
    while not path.exists():
        time.sleep(sleep_s)
    with path.open("r", encoding="utf-8", errors="ignore") as f:
        # tail -f semantics
        f.seek(0, os.SEEK_END)
        while True:
            line = f.readline()
            if not line:
                time.sleep(sleep_s)
                continue
            yield line.rstrip("\n")


def zeek_conn_to_flow_event(obj: dict) -> dict:
    # Zeek JSON conn.log keys (typical):
    #  - id.orig_h / id.resp_h / id.orig_p / id.resp_p
    #  - proto, service, duration, orig_bytes, resp_bytes, orig_pkts, resp_pkts
    #  - conn_state
    srcip = obj.get("id.orig_h") or obj.get("orig_h")
    dstip = obj.get("id.resp_h") or obj.get("resp_h")
    dst_port = obj.get("id.resp_p") or obj.get("resp_p")
    proto = obj.get("proto")
    service = obj.get("service")
    dur = obj.get("duration") or 0.0
    sbytes = obj.get("orig_bytes") or 0
    dbytes = obj.get("resp_bytes") or 0
    spkts = obj.get("orig_pkts") or 0
    dpkts = obj.get("resp_pkts") or 0

    # Minimal flow event used by IDS flow_heuristic engine
    return {
        "__schema": "flow_v1",
        "srcip": srcip or "-",
        "dstip": dstip or "-",
        "dst_port": int(dst_port) if dst_port is not None else 0,
        "proto": str(proto or "").lower(),
        "service": service or "other",
        "dur": float(dur) if dur is not None else 0.0,
        "sbytes": int(sbytes) if sbytes is not None else 0,
        "dbytes": int(dbytes) if dbytes is not None else 0,
        "spkts": int(spkts) if spkts is not None else 0,
        "dpkts": int(dpkts) if dpkts is not None else 0,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="Tail Zeek conn.log (JSON) and forward to IDS (режим kali_vm, TCP-сокет).")
    ap.add_argument("--ids-host", default="127.0.0.1", help="Адрес Windows-хоста с IDS (режим источника kali_vm)")
    ap.add_argument("--ids-port", type=int, default=9999, help="Порт realtime.kali_socket_port (по умолчанию 9999)")
    ap.add_argument("--conn-log", default="zeek_logs/conn.log", help="Path to Zeek conn.log (JSON lines)")
    ap.add_argument("--sleep", type=float, default=0.2, help="Tail polling sleep seconds")
    args = ap.parse_args()

    conn_log = Path(args.conn_log)

    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((args.ids_host, args.ids_port))
    try:
        for line in iter_new_lines(conn_log, sleep_s=args.sleep):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            ev = zeek_conn_to_flow_event(obj)
            s.sendall((json.dumps(ev, ensure_ascii=False) + "\n").encode("utf-8"))
    finally:
        try:
            s.close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

