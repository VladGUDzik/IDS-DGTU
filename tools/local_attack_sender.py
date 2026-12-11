from __future__ import annotations

import argparse
import json
import random
import socket
import time


def send_events(host: str, port: int, scenario: str, seconds: int, rate: int) -> int:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.connect((host, port))
    end = time.time() + seconds
    interval = 1.0 / max(1, rate)

    def emit(ev: dict):
        s.sendall((json.dumps(ev, ensure_ascii=False) + "\n").encode("utf-8"))

    try:
        while time.time() < end:
            if scenario == "normal":
                emit(
                    {
                        "__schema": "flow_v1",
                        "srcip": "127.0.0.1",
                        "dstip": "127.0.0.1",
                        "dst_port": random.choice([80, 443, 22, 53]),
                        "proto": random.choice(["tcp", "udp"]),
                        "service": "other",
                        "dur": random.uniform(0.05, 2.5),
                        "spkts": random.randint(5, 80),
                        "dpkts": random.randint(5, 120),
                        "sbytes": random.randint(500, 50_000),
                        "dbytes": random.randint(500, 80_000),
                    }
                )
            elif scenario == "dos":
                # Intentionally crosses DoS thresholds
                dur = random.uniform(0.5, 2.0)
                total_pkts = random.randint(2500, 8000)
                sp = int(total_pkts * random.uniform(0.45, 0.7))
                dp = total_pkts - sp
                emit(
                    {
                        "__schema": "flow_v1",
                        "srcip": "127.0.0.1",
                        "dstip": "127.0.0.1",
                        "dst_port": 80,
                        "proto": "udp",
                        "service": "http",
                        "dur": dur,
                        "spkts": sp,
                        "dpkts": dp,
                        "sbytes": random.randint(2_000_000, 8_000_000),
                        "dbytes": random.randint(0, 300_000),
                    }
                )
            elif scenario == "scan":
                # Recon requires unique_dst_ports/hosts telemetry
                emit(
                    {
                        "__schema": "flow_v1",
                        "srcip": "127.0.0.1",
                        "dstip": "127.0.0.1",
                        "dst_port": 0,
                        "proto": "tcp",
                        "service": "other",
                        "dur": random.uniform(0.2, 2.0),
                        "spkts": random.randint(200, 800),
                        "dpkts": random.randint(10, 120),
                        "sbytes": random.randint(20_000, 150_000),
                        "dbytes": random.randint(0, 30_000),
                        "unique_dst_ports": random.randint(25, 120),
                        "unique_dst_hosts": random.randint(1, 10),
                    }
                )
            else:
                raise ValueError(f"Unknown scenario: {scenario}")

            time.sleep(interval)
    finally:
        s.close()
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Синтетические flow-события в IDS (режим источника kali_vm, TCP).")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=9999)
    ap.add_argument("--scenario", choices=["normal", "dos", "scan"], default="normal")
    ap.add_argument("--seconds", type=int, default=15)
    ap.add_argument("--rate", type=int, default=8, help="events per second")
    args = ap.parse_args()
    return send_events(args.host, args.port, args.scenario, args.seconds, args.rate)


if __name__ == "__main__":
    raise SystemExit(main())

