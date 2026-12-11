from __future__ import annotations

from collections import Counter


def summarize_soar(alerts) -> dict[str, int]:
    c = Counter()
    for alert in alerts:
        for action in alert.soar_actions:
            c[action] += 1
    return dict(c)
