from __future__ import annotations

from src.xai.feature_groups import aggregate_by_group, display_name, domain_consistency_score


def test_display_name_aliases():
    assert display_name("dur") == "flow_duration"
    assert display_name("sinpkt") == "flow_iat_src"
    assert display_name("unknown_feat") == "unknown_feat"


def test_aggregate_by_group():
    contrib = {"dur": 0.5, "sinpkt": 0.3, "other": 0.1}
    groups = {
        "flow_duration": ["dur", "flow_duration"],
        "iat": ["sinpkt", "dinpkt"],
    }
    agg = aggregate_by_group(contrib, groups)
    assert agg["flow_duration"] == 0.5
    assert agg["iat"] == 0.3
    assert agg["other"] == 0.1


def test_domain_consistency():
    groups = {
        "flow_duration": ["dur"],
        "iat": ["sinpkt"],
        "packet_rate": ["rate"],
    }
    score = domain_consistency_score(["dur", "sinpkt", "noise"], groups)
    assert 0.0 < score <= 1.0
