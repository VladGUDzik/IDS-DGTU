from __future__ import annotations


# Алиасы UNSW ↔ термины статьи (CICFlowMeter): flow_duration, IAT, rst_count
FEATURE_ALIASES = {
    "dur": "flow_duration",
    "sinpkt": "flow_iat_src",
    "dinpkt": "flow_iat_dst",
    "inter_pkt_gap": "flow_iat_gap",
    "rate": "flow_packets_per_sec",
    "sbytes": "tot_fwd_bytes",
    "dbytes": "tot_bwd_bytes",
    "spkts": "tot_fwd_pkts",
    "dpkts": "tot_bwd_pkts",
    "ct_state_ttl": "state_ttl_ctx",
}


def display_name(feature: str) -> str:
    return FEATURE_ALIASES.get(feature, feature)


def aggregate_by_group(
    contributions: dict[str, float],
    groups: dict[str, list[str]],
) -> dict[str, float]:
    """Агрегация вкладов по смысловым группам (статья, разд. 7)."""
    used: set[str] = set()
    out: dict[str, float] = {}
    for gname, members in groups.items():
        total = 0.0
        for m in members:
            if m in contributions:
                total += abs(contributions[m])
                used.add(m)
        if total > 0:
            out[gname] = total
    for feat, val in contributions.items():
        if feat not in used:
            out[feat] = abs(val)
    return dict(sorted(out.items(), key=lambda x: x[1], reverse=True))


def domain_consistency_score(
    top_features: list[str],
    groups: dict[str, list[str]],
    expected_groups: list[str] | None = None,
) -> float:
    """
    Доля топ-признаков, попавших в ожидаемые группы механизма DDoS
    (темп, IAT, длительность, TCP-флаги) — гипотеза H4 / согласованность с ПО.
    """
    if not top_features:
        return 0.0
    expected = expected_groups or ["flow_duration", "iat", "tcp_flags", "packet_rate", "sizes"]
    member_to_group: dict[str, str] = {}
    for g, members in groups.items():
        for m in members:
            member_to_group[m] = g
    hits = 0
    for f in top_features:
        g = member_to_group.get(f)
        if g in expected or f in FEATURE_ALIASES:
            hits += 1
    return hits / len(top_features)
