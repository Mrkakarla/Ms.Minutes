"""SQLite persistence for timer lifecycle state."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.timers.manager import TimerRecord, TimerStatus


class TimerStore:
    """Small local store; callers own the path and can ignore persistence with None."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS timers (timer_id TEXT PRIMARY KEY, duration_seconds INTEGER NOT NULL, created_epoch REAL NOT NULL, status TEXT NOT NULL, remaining_seconds REAL NOT NULL, label TEXT NOT NULL)")

    def save(self, record: TimerRecord) -> None:
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO timers(timer_id,duration_seconds,created_epoch,status,remaining_seconds,label) VALUES(?,?,?,?,?,?) ON CONFLICT(timer_id) DO UPDATE SET duration_seconds=excluded.duration_seconds,created_epoch=excluded.created_epoch,status=excluded.status,remaining_seconds=excluded.remaining_seconds,label=excluded.label",
                (record.timer_id, record.duration_seconds, record.created_epoch, record.status.value, record.remaining_seconds, record.label),
            )
            connection.commit()

    def load(self) -> tuple[TimerRecord, ...]:
        with self._connection() as connection:
            rows = connection.execute("SELECT timer_id,duration_seconds,created_epoch,status,remaining_seconds,label FROM timers ORDER BY created_epoch").fetchall()
        return tuple(TimerRecord(row[0], row[1], row[2], TimerStatus(row[3]), row[4], row[5]) for row in rows)

    @contextmanager
    def _connection(self):
        connection = sqlite3.connect(self.path)
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()
