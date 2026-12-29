"""Long-running scheduler: every 30 minutes by day, a few times at night."""

from __future__ import annotations

import time
from datetime import datetime, timedelta

from free_piano_hunter.config import AppConfig
from free_piano_hunter.scan import run_scan
from free_piano_hunter.timeutil import zone


def next_run_at(cfg: AppConfig, now: datetime | None = None) -> datetime:
    schedule = cfg.section("schedule")
    tz = zone(cfg.location.timezone)
    current = now.astimezone(tz) if now else datetime.now(tz)
    day_start = int(schedule.get("day_start_hour") or 8)
    day_end = int(schedule.get("day_end_hour") or 21)
    interval = int(schedule.get("day_interval_minutes") or 30)
    night_hours = [int(h) for h in (schedule.get("night_hours") or [0, 3, 6])]

    candidate = current.replace(second=0, microsecond=0) + timedelta(minutes=1)
    for _ in range(48 * 60):
        hour = candidate.hour
        minute = candidate.minute
        in_day = day_start <= hour <= day_end
        if in_day and minute % interval == 0:
            return candidate
        if (not in_day) and hour in night_hours and minute == 0:
            return candidate
        candidate += timedelta(minutes=1)
    return current + timedelta(minutes=interval)


def run_forever(cfg: AppConfig) -> int:
    tz = zone(cfg.location.timezone)
    while True:
        nxt = next_run_at(cfg)
        delay = max(1.0, (nxt - datetime.now(tz)).total_seconds())
        time.sleep(delay)
        run_scan(cfg)
    return 0
