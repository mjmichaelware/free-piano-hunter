from datetime import datetime, timezone
from zoneinfo import ZoneInfoNotFoundError

from free_piano_hunter import timeutil
from free_piano_hunter.timeutil import now_iso, zone


def test_zone_utc_and_named_zone():
    utc = zone("UTC")
    denver = zone("America/Denver")
    assert datetime.now(utc).tzinfo is not None
    assert datetime.now(denver).tzinfo is not None
    assert now_iso("America/Denver")


def test_zone_falls_back_when_tzdata_is_missing(monkeypatch):
    def missing(name):
        raise ZoneInfoNotFoundError(name)

    monkeypatch.setattr(timeutil, "ZoneInfo", missing)
    tz = zone("America/Denver")
    assert tz is timezone.utc
    stamped = datetime.now(tz)
    assert stamped.tzinfo is timezone.utc
    assert now_iso("America/Denver")
