from datetime import datetime
from zoneinfo import ZoneInfo

from free_piano_hunter.schedule import next_run_at


def test_next_run_daytime_half_hour(cfg):
    now = datetime(2026, 6, 1, 10, 7, tzinfo=ZoneInfo("UTC"))
    nxt = next_run_at(cfg, now)
    assert nxt.hour == 10
    assert nxt.minute == 30


def test_next_run_night_slot(cfg):
    now = datetime(2026, 6, 1, 22, 10, tzinfo=ZoneInfo("UTC"))
    nxt = next_run_at(cfg, now)
    assert nxt.hour == 0
    assert nxt.minute == 0
    assert nxt.day == 2
