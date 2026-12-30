"""Queued Qt signal bridge from audio threads to the UI thread."""

from PySide6.QtCore import QObject, Signal


class AudioUiBridge(QObject):
    state_changed = Signal(str)
    level_changed = Signal(float)
    frame_available = Signal(bytes, float)
    transcript_available = Signal(str)
    stt_error = Signal(str)

    def publish_state(self, state: str) -> None:
        self.state_changed.emit(state)

    def publish_audio(self, data: bytes, level: float) -> None:
        self.level_changed.emit(level)
        self.frame_available.emit(data, level)

    def publish_transcript(self, result: object) -> None:
        self.transcript_available.emit(result.text)

    def publish_stt_error(self, error: Exception) -> None:
        self.stt_error.emit(str(error))
