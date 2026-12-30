"""Local timer completion notification adapters."""

from __future__ import annotations

from typing import Callable

from app.timers.manager import TimerRecord


class TimerNotificationService:
    """Fan one timer completion event to local voice and desktop callbacks."""

    def __init__(self, speak: Callable[[str], object] | None = None, desktop_notify: Callable[[str, str], object] | None = None) -> None:
        self._speak = speak or (lambda _text: None)
        self._desktop_notify = desktop_notify or (lambda _title, _text: None)

    def notify_completed(self, record: TimerRecord) -> None:
        minutes, seconds = divmod(record.duration_seconds, 60)
        duration = f"{minutes} minutes" if minutes and not seconds else f"{seconds} seconds"
        text = f"Your {duration} timer is finished."
        self._speak(text)
        self._desktop_notify("Siri timer", text)
