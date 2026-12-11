import pytest

from src.realtime.heuristics import attack_selftest_cases, classify_flow_event


def test_flow_heuristic_normal_not_dos():
    e = {
        "proto": "tcp",
        "dst_port": 443,
        "dur": 0.8,
        "spkts": 40,
        "dpkts": 55,
        "sbytes": 20_000,
        "dbytes": 65_000,
    }
    v = classify_flow_event(e)
    assert v.attack_class == "Normal"


def test_flow_heuristic_dos_triggers_on_high_pps_and_volume():
    e = {
        "proto": "udp",
        "dst_port": 80,
        "dur": 1.2,
        "spkts": 3000,
        "dpkts": 500,
        "sbytes": 4_000_000,
        "dbytes": 50_000,
        "service": "http",
    }
    v = classify_flow_event(e)
    assert v.attack_class == "DoS"


def test_flow_heuristic_fuzzers():
    e = {"proto": "tcp", "dur": 0.4, "spkts": 500, "dpkts": 15, "sbytes": 100_000, "dbytes": 1000}
    assert classify_flow_event(e).attack_class == "Fuzzers"


def test_flow_heuristic_recon_triggers_on_unique_ports():
    e = {
        "proto": "tcp",
        "dur": 1.0,
        "spkts": 400,
        "dpkts": 40,
        "sbytes": 50_000,
        "dbytes": 5_000,
        "unique_dst_ports": 40,
    }
    v = classify_flow_event(e)
    assert v.attack_class == "Reconnaissance"


@pytest.mark.parametrize(
    ("event", "expected_class"),
    [(event, expected) for _, event, expected in attack_selftest_cases() if expected != "Normal"],
)
def test_flow_heuristic_detects_each_attack_type_on_test_sample(event, expected_class):
    # Тесты полностью синтетические: не требуют VM и реального сканирования.
    verdict = classify_flow_event(event)
    assert verdict.attack_class == expected_class

