from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class FlowVerdict:
    attack_class: str
    confidence: float
    inferred_service: str


def attack_selftest_cases() -> list[tuple[str, dict, str]]:
    """
    Synthetic self-test cases for screen/CI checks.
    No VM traffic generation and no real scanning required.
    """
    return [
        (
            "Normal baseline",
            {
                "proto": "tcp",
                "dst_port": 443,
                "dur": 0.9,
                "spkts": 40,
                "dpkts": 50,
                "sbytes": 18_000,
                "dbytes": 42_000,
            },
            "Normal",
        ),
        (
            "DoS high PPS",
            {
                "proto": "udp",
                "dst_port": 80,
                "dur": 1.0,
                "spkts": 2600,
                "dpkts": 300,
                "sbytes": 3_500_000,
                "dbytes": 40_000,
            },
            "DoS",
        ),
        (
            "Recon via unique ports",
            {
                "proto": "tcp",
                "dur": 1.3,
                "spkts": 500,
                "dpkts": 30,
                "sbytes": 70_000,
                "dbytes": 9_000,
                "unique_dst_ports": 35,
            },
            "Reconnaissance",
        ),
        (
            "Exploits short burst",
            {
                "proto": "tcp",
                "dst_port": 22,
                "dur": 1.2,
                "spkts": 200,
                "dpkts": 120,
                "sbytes": 260_000,
                "dbytes": 60_000,
            },
            "Exploits",
        ),
        (
            "Generic noisy traffic",
            {
                "proto": "tcp",
                "dst_port": 8080,
                "dur": 8.0,
                "spkts": 1500,
                "dpkts": 800,
                "sbytes": 300_000,
                "dbytes": 210_000,
            },
            "Generic",
        ),
    ]


def _as_float(v, default: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return default


def _as_int(v, default: int = 0) -> int:
    try:
        return int(v)
    except Exception:
        return default


def _infer_service(dst_port: int | None, proto: str | None, service_hint: str | None) -> str:
    if service_hint and service_hint not in ("-", "unknown", "Unknown", "None"):
        return str(service_hint)
    p = int(dst_port or 0)
    proto = (proto or "").lower()
    if p in (80, 8080, 8000, 443):
        return "http"
    if p in (21, 20):
        return "ftp"
    if p in (25, 587, 465):
        return "smtp"
    if p == 23:
        return "telnet"
    if p == 53 and proto in ("udp", "icmp", "tcp"):
        return "dns"
    if p == 22:
        return "ssh"
    return "other"


def classify_flow_event(e: dict) -> FlowVerdict:
    """
    Lightweight "live traffic" classifier.

    This is intentionally flow/telemetry based, so it can work with Zeek/tshark-derived events
    without requiring UNSW-NB15's full feature schema.

    Expected fields (best-effort):
      - dur, spkts, dpkts, sbytes, dbytes
      - proto, dst_port, service
      - flags_syn / flags_ack (optional; for SYN flood style detection)
      - unique_dst_ports / unique_dst_hosts (optional; for scanning)
    """
    dur = max(_as_float(e.get("dur"), 0.0), 0.0)
    spkts = max(_as_int(e.get("spkts"), 0), 0)
    dpkts = max(_as_int(e.get("dpkts"), 0), 0)
    sbytes = max(_as_int(e.get("sbytes"), 0), 0)
    dbytes = max(_as_int(e.get("dbytes"), 0), 0)

    proto = str(e.get("proto") or "").lower()
    dst_port = _as_int(e.get("dst_port"), 0) or None
    service = _infer_service(dst_port, proto, e.get("service"))

    # Convenience rates
    pps = (spkts + dpkts) / (dur + 1e-6)
    bps = (sbytes + dbytes) / (dur + 1e-6)

    # Optional scan/sweep telemetry (can be produced by a small aggregator on sensor side)
    unique_ports = _as_int(e.get("unique_dst_ports"), 0)
    unique_hosts = _as_int(e.get("unique_dst_hosts"), 0)

    # Optional TCP flag telemetry (if sensor provides it)
    syn = _as_int(e.get("flags_syn"), 0)
    ack = _as_int(e.get("flags_ack"), 0)

    # --- Heuristics ---
    # 1) Recon / scanning: many unique ports/hosts in short window
    if unique_ports >= 20 or unique_hosts >= 20:
        conf = min(0.95, 0.55 + 0.02 * max(unique_ports, unique_hosts))
        return FlowVerdict(attack_class="Reconnaissance", confidence=conf, inferred_service=service)

    # 2) DoS-like: require high rate AND meaningful volume to avoid false positives
    total_pkts = spkts + dpkts
    total_bytes = sbytes + dbytes
    if dur <= 3.0 and total_pkts >= 2000 and pps >= 900:
        return FlowVerdict(attack_class="DoS", confidence=0.85, inferred_service=service)
    if dur <= 5.0 and total_bytes >= 5_000_000 and bps >= 2_500_000:
        return FlowVerdict(attack_class="DoS", confidence=0.8, inferred_service=service)
    if proto == "tcp" and syn >= 800 and total_pkts >= 1500 and ack <= max(10, syn // 80):
        return FlowVerdict(attack_class="DoS", confidence=0.8, inferred_service=service)

    # 3) Exploits-ish: short burst with high byte asymmetry + targeted service
    if dur <= 3.0 and (sbytes >= 200_000 or dbytes >= 200_000) and service in ("http", "ssh", "ftp"):
        return FlowVerdict(attack_class="Exploits", confidence=0.7, inferred_service=service)

    # 4) Worms: spread pattern — many hosts, moderate volume
    if unique_hosts >= 15 and total_pkts >= 300 and dur <= 30.0:
        return FlowVerdict(attack_class="Worms", confidence=0.75, inferred_service=service)

    # 5) Fuzzers: many small packets to one service in very short flow
    if dur <= 1.0 and spkts >= 400 and dpkts <= 50 and pps >= 300:
        return FlowVerdict(attack_class="Fuzzers", confidence=0.7, inferred_service=service)

    # 6) Analysis: low-volume probing (ICMP / DNS-like)
    if dur <= 5.0 and total_pkts <= 80 and total_bytes <= 10_000 and proto in ("icmp", "udp"):
        return FlowVerdict(attack_class="Analysis", confidence=0.65, inferred_service=service)

    # 7) Backdoor: long-lived asymmetric channel on non-standard port
    if dur >= 10.0 and dbytes >= 20_000 and spkts <= 200 and dst_port not in (80, 443, 22, 53):
        return FlowVerdict(attack_class="Backdoor", confidence=0.7, inferred_service=service)

    # 8) Shellcode: tiny response, bursty upload to ftp/ssh
    if dur <= 2.0 and sbytes >= 50_000 and dpkts <= 30 and service in ("ftp", "ssh"):
        return FlowVerdict(attack_class="Shellcode", confidence=0.72, inferred_service=service)

    # 9) Generic noisy: medium PPS with many packets, but no obvious scan telemetry
    if dur <= 10.0 and pps >= 250 and (spkts + dpkts) >= 2000:
        return FlowVerdict(attack_class="Generic", confidence=0.65, inferred_service=service)

    return FlowVerdict(attack_class="Normal", confidence=0.7, inferred_service=service)

