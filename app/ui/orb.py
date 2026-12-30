"""Custom-painted orb widget for Siri's Phase 2 UI."""

from __future__ import annotations

from enum import Enum
import math
import time

from PySide6.QtCore import QEvent, QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget


class OrbState(str, Enum):
    IDLE = "IDLE"
    LISTENING = "LISTENING"
    PROCESSING = "PROCESSING"
    SPEAKING = "SPEAKING"
    ERROR = "ERROR"
    DISABLED = "DISABLED"


_STATE_COLORS = {
    OrbState.IDLE: QColor("#55d8ff"),
    OrbState.LISTENING: QColor("#31f2ca"),
    OrbState.PROCESSING: QColor("#6b8cff"),
    OrbState.SPEAKING: QColor("#75b9ff"),
    OrbState.ERROR: QColor("#ff6b6b"),
    OrbState.DISABLED: QColor("#78818a"),
}


class OrbWidget(QWidget):
    """A self-contained QPainter orb with a bounded animation timer."""

    def __init__(self, parent: QWidget | None = None, *, reduced_motion: bool = False, max_fps: int = 60, idle_fps: int = 30) -> None:
        super().__init__(parent)
        self.setMinimumSize(220, 220)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._state = OrbState.IDLE
        self._audio_level = 0.0
        self._message = "Ready"
        self._reduced_motion = reduced_motion
        self._max_fps = max(1, min(max_fps, 240))
        self._idle_fps = max(1, min(idle_fps, self._max_fps))
        self._phase = 0.0
        self._state_started = time.monotonic()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._update_timer()

    @property
    def state(self) -> OrbState:
        return self._state

    @property
    def animation_interval_ms(self) -> int:
        return self._timer.interval()

    def set_state(self, state: OrbState, message: str | None = None) -> None:
        if not isinstance(state, OrbState):
            state = OrbState(state)
        self._state = state
        self._state_started = time.monotonic()
        self._message = message or self._default_message(state)
        self._update_timer()
        self.update()

    def set_audio_level(self, level: float) -> None:
        self._audio_level = max(0.0, min(float(level), 1.0))
        self.update()

    def set_reduced_motion(self, enabled: bool) -> None:
        self._reduced_motion = bool(enabled)
        self._update_timer()
        self.update()

    def set_fps_limits(self, max_fps: int, idle_fps: int) -> None:
        self._max_fps = max(1, min(int(max_fps), 240))
        self._idle_fps = max(1, min(int(idle_fps), self._max_fps))
        self._update_timer()

    def showEvent(self, event: QEvent) -> None:
        super().showEvent(event)
        self._update_timer()

    def hideEvent(self, event: QEvent) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self._update_timer()

    def paintEvent(self, _event: QEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor("#10161b"))
        center = QPointF(self.width() / 2, self.height() / 2 - 8)
        radius = min(self.width(), self.height()) * 0.24
        color = QColor(_STATE_COLORS[self._state])
        if self._state == OrbState.DISABLED:
            color = QColor("#626b73")
        pulse = self._motion_value()
        radius *= 1.0 + pulse * 0.08
        for glow_size, opacity in ((2.0, 0.06), (1.55, 0.10), (1.25, 0.16)):
            glow = QColor(color)
            glow.setAlphaF(opacity)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(center, radius * glow_size, radius * glow_size)
        painter.setPen(QPen(color, 2.0))
        painter.setBrush(QColor("#17252d"))
        painter.drawEllipse(center, radius, radius)
        if self._state == OrbState.PROCESSING:
            self._paint_processing(painter, center, radius, color)
        elif self._state in {OrbState.LISTENING, OrbState.SPEAKING}:
            self._paint_rings(painter, center, radius, color)
        elif self._state == OrbState.ERROR:
            self._paint_error(painter, center, radius, color)
        painter.setPen(QColor("#d6e5eb"))
        painter.drawText(QRectF(0, self.height() - 45, self.width(), 24), Qt.AlignmentFlag.AlignCenter, self._message)
        painter.setPen(QColor("#71818b"))
        painter.drawText(QRectF(0, self.height() - 24, self.width(), 18), Qt.AlignmentFlag.AlignCenter, self._state.value)

    def _tick(self) -> None:
        elapsed = time.monotonic() - self._state_started
        self._phase = elapsed * 2.0 * math.pi
        self.update()

    def _motion_value(self) -> float:
        if self._reduced_motion or self._state == OrbState.DISABLED:
            return 0.0
        if self._state == OrbState.IDLE:
            return (math.sin(self._phase * 0.35) + 1.0) / 2.0
        if self._state == OrbState.LISTENING:
            return self._audio_level
        if self._state == OrbState.SPEAKING:
            return (math.sin(self._phase * 1.4) + 1.0) / 2.0
        if self._state == OrbState.ERROR:
            return max(0.0, 1.0 - (time.monotonic() - self._state_started) * 2.5)
        return 0.0

    def _paint_processing(self, painter: QPainter, center: QPointF, radius: float, color: QColor) -> None:
        painter.setPen(QPen(color, 3.0))
        start = int((self._phase * 180 / math.pi) % 360 * 16)
        painter.drawArc(QRectF(center.x() - radius * 1.35, center.y() - radius * 1.35, radius * 2.7, radius * 2.7), start, 105 * 16)

    def _paint_rings(self, painter: QPainter, center: QPointF, radius: float, color: QColor) -> None:
        painter.setPen(QPen(color, 1.5))
        amplitude = self._audio_level if self._state == OrbState.LISTENING else self._motion_value() * 0.45
        for factor in (1.28, 1.5):
            painter.drawEllipse(center, radius * (factor + amplitude * 0.25), radius * (factor + amplitude * 0.25))

    def _paint_error(self, painter: QPainter, center: QPointF, radius: float, color: QColor) -> None:
        painter.setPen(QPen(color, 3.0))
        painter.drawLine(center.x() - radius * 0.35, center.y() - radius * 0.35, center.x() + radius * 0.35, center.y() + radius * 0.35)
        painter.drawLine(center.x() + radius * 0.35, center.y() - radius * 0.35, center.x() - radius * 0.35, center.y() + radius * 0.35)

    def _update_timer(self) -> None:
        if self._reduced_motion or not self.isVisible() or self.window().isMinimized():
            self._timer.stop()
            return
        fps = self._idle_fps if self._state == OrbState.IDLE else self._max_fps
        self._timer.start(max(1, round(1000 / fps)))

    @staticmethod
    def _default_message(state: OrbState) -> str:
        return {
            OrbState.IDLE: "Ready",
            OrbState.LISTENING: "Listening",
            OrbState.PROCESSING: "Working",
            OrbState.SPEAKING: "Speaking",
            OrbState.ERROR: "Something went wrong",
            OrbState.DISABLED: "Microphone off",
        }[state]
