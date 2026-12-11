from __future__ import annotations


def notification_sla(priority: str) -> int:
    mapping = {"P1": 15, "P2": 60, "P3": 240, "P4": 1440}
    return mapping.get(priority, 1440)
