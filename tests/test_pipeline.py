from src.pipeline.level5_notification import notification_sla


def test_notification_sla():
    assert notification_sla("P1") == 15
    assert notification_sla("P2") == 60
    assert notification_sla("P4") == 1440
