from datetime import datetime

from money_tracker_backend.pipeline.scheduler import seconds_until


def test_waits_until_the_hour_today() -> None:
    assert seconds_until(6, datetime(2026, 12, 12, 5, 30)) == 30 * 60


def test_waits_until_tomorrow_once_the_hour_is_past() -> None:
    assert seconds_until(6, datetime(2026, 12, 12, 6, 0)) == 24 * 3600
