"""Queued Qt signal bridge for actual TTS playback state."""

from PySide6.QtCore import QObject, Signal


class TtsUiBridge(QObject):
    started = Signal()
    finished = Signal()
    failed = Signal(str)

    def publish_started(self, _result: object) -> None:
        self.started.emit()

    def publish_finished(self, _result: object) -> None:
        self.finished.emit()

    def publish_failed(self, error: Exception) -> None:
        self.failed.emit(str(error))
