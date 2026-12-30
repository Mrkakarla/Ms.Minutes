"""Threaded, persisted timer lifecycle with explicit cancellation and pause/resume."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from threading import Lock, Timer
import time
from typing import Callable
from uuid import uuid4


class TimerStatus(str, Enum):
    SCHEDULED = "SCHEDULED"
    PAUSED = "PAUSED"
    FIRED = "FIRED"
    CANCELLED = "CANCELLED"


@dataclass(frozen=True)
class TimerRecord:
    timer_id: str
    duration_seconds: int
    created_epoch: float
    status: TimerStatus
    remaining_seconds: float
    label: str = ""

    @property
    def remaining_whole_seconds(self) -> int:
        return max(0, int(self.remaining_seconds + 0.999))


TimerCallback = Callable[[TimerRecord], None]


class TimerManager:
    """Own timer threads and SQLite-backed state without blocking callers."""

    MAX_DURATION_SECONDS = 24 * 60 * 60

    def __init__(self, on_fire: TimerCallback | None = None, store=None) -> None:
        self._on_fire = on_fire or (lambda _record: None)
        self._store = store
        self._lock = Lock()
        self._records: dict[str, TimerRecord] = {}
        self._timers: dict[str, Timer] = {}
        self._restore()

    def schedule(self, duration_seconds: int, label: str = "") -> TimerRecord:
        self._validate_duration(duration_seconds)
        record = TimerRecord(uuid4().hex, duration_seconds, time.time(), TimerStatus.SCHEDULED, float(duration_seconds), label.strip())
        self._install(record, duration_seconds)
        return record

    def cancel(self, timer_id: str | None = None) -> TimerRecord | None:
        record = self._select(timer_id)
        if record is None or record.status not in {TimerStatus.SCHEDULED, TimerStatus.PAUSED}:
            return record
        timer = self._remove_timer(record.timer_id)
        cancelled = self._replace(record, TimerStatus.CANCELLED, self._remaining(record))
        if timer is not None:
            timer.cancel()
        return cancelled

    def pause(self, timer_id: str | None = None) -> TimerRecord | None:
        record = self._select(timer_id)
        if record is None or record.status != TimerStatus.SCHEDULED:
            return record
        remaining = self._remaining(record)
        timer = self._remove_timer(record.timer_id)
        if timer is not None:
            timer.cancel()
        return self._replace(record, TimerStatus.PAUSED, remaining)

    def resume(self, timer_id: str | None = None) -> TimerRecord | None:
        record = self._select(timer_id)
        if record is None or record.status != TimerStatus.PAUSED:
            return record
        remaining = max(0.001, record.remaining_seconds)
        resumed = self._replace(record, TimerStatus.SCHEDULED, remaining)
        self._install(resumed, remaining)
        return resumed

    def remaining(self, timer_id: str | None = None) -> TimerRecord | None:
        record = self._select(timer_id)
        if record is None or record.status != TimerStatus.SCHEDULED:
            return record
        return self._replace(record, TimerStatus.SCHEDULED, self._remaining(record), persist=False)

    def get(self, timer_id: str) -> TimerRecord | None:
        with self._lock:
            return self._records.get(timer_id)

    def active(self) -> tuple[TimerRecord, ...]:
        with self._lock:
            records = tuple(self._records.values())
        return tuple(self.remaining(record.timer_id) or record for record in records if record.status in {TimerStatus.SCHEDULED, TimerStatus.PAUSED})

    def shutdown(self) -> None:
        with self._lock:
            timers = tuple(self._timers.values())
            self._timers.clear()
        for timer in timers:
            timer.cancel()

    def _install(self, record: TimerRecord, delay: float) -> None:
        timer = Timer(max(0.001, delay), self._fire, args=(record.timer_id,))
        timer.daemon = True
        with self._lock:
            self._records[record.timer_id] = record
            self._timers[record.timer_id] = timer
        self._persist(record)
        timer.start()

    def _fire(self, timer_id: str) -> None:
        with self._lock:
            record = self._records.get(timer_id)
            if record is None or record.status != TimerStatus.SCHEDULED:
                return
            self._timers.pop(timer_id, None)
        fired = self._replace(record, TimerStatus.FIRED, 0.0)
        self._on_fire(fired)

    def _replace(self, record: TimerRecord, status: TimerStatus, remaining: float, persist: bool = True) -> TimerRecord:
        updated = TimerRecord(record.timer_id, record.duration_seconds, record.created_epoch, status, max(0.0, remaining), record.label)
        with self._lock:
            self._records[record.timer_id] = updated
        if persist:
            self._persist(updated)
        return updated

    def _select(self, timer_id: str | None) -> TimerRecord | None:
        if timer_id:
            return self.get(timer_id)
        with self._lock:
            active = tuple(record for record in self._records.values() if record.status in {TimerStatus.SCHEDULED, TimerStatus.PAUSED})
        return active[0] if len(active) == 1 else None

    def _remaining(self, record: TimerRecord) -> float:
        if record.status != TimerStatus.SCHEDULED:
            return record.remaining_seconds
        return max(0.0, record.created_epoch + record.duration_seconds - time.time())

    def _remove_timer(self, timer_id: str) -> Timer | None:
        with self._lock:
            return self._timers.pop(timer_id, None)

    def _persist(self, record: TimerRecord) -> None:
        if self._store is not None:
            self._store.save(record)

    def _restore(self) -> None:
        if self._store is None:
            return
        for record in self._store.load():
            if record.status == TimerStatus.SCHEDULED:
                remaining = record.created_epoch + record.duration_seconds - time.time()
                if remaining <= 0:
                    self._records[record.timer_id] = TimerRecord(record.timer_id, record.duration_seconds, record.created_epoch, TimerStatus.FIRED, 0.0, record.label)
                    self._persist(self._records[record.timer_id])
                    continue
                restored = TimerRecord(record.timer_id, record.duration_seconds, record.created_epoch, TimerStatus.SCHEDULED, remaining, record.label)
                self._install(restored, remaining)
            else:
                self._records[record.timer_id] = record

    @classmethod
    def _validate_duration(cls, duration_seconds: int) -> None:
        if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, int) or not 1 <= duration_seconds <= cls.MAX_DURATION_SECONDS:
            raise ValueError("timer duration must be an integer between 1 second and 24 hours")


@dataclass(frozen=True)
class TimerDuration:
    seconds: int

    @classmethod
    def from_intent_parameters(cls, parameters: dict[str, str]) -> "TimerDuration":
        try:
            amount = int(parameters["amount"])
            unit = parameters["unit"].casefold()
        except (KeyError, ValueError) as exc:
            raise ValueError("timer parameters are invalid") from exc
        multiplier = {"second": 1, "seconds": 1, "minute": 60, "minutes": 60, "hour": 3600, "hours": 3600}.get(unit)
        if multiplier is None:
            raise ValueError("timer unit is invalid")
        seconds = amount * multiplier
        TimerManager._validate_duration(seconds)
        return cls(seconds)
