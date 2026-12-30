"""Queue timer completion notifications onto the Qt UI thread."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal, Slot

from app.timers.manager import TimerRecord


class TimerUiBridge(QObject):
    completed = Signal(object)

    def __init__(self, speak, desktop_notify, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._speak = speak
        self._desktop_notify = desktop_notify
        self.completed.connect(self._notify)

    def publish(self, record: TimerRecord) -> None:
        self.completed.emit(record)

    @Slot(object)
    def _notify(self, record: TimerRecord) -> None:
        minutes, seconds = divmod(record.duration_seconds, 60)
        duration = f"{minutes} minutes" if minutes and not seconds else f"{seconds} seconds"
        text = f"Your {duration} timer is finished."
        self._speak(text)
        self._desktop_notify("Siri timer", text)
