"""Clearly labelled, separate Phase 2 orb gallery mode."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from app.ui.orb import OrbState, OrbWidget


class GalleryWidget(QWidget):
    """Cycle through every orb state with synthetic levels for visual testing."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Siri - Demo Gallery")
        self.setMinimumSize(440, 560)
        self.setStyleSheet("QWidget { background: #10161b; color: #d6e5eb; }")
        self.orb = OrbWidget()
        self.label = QLabel("DEMO / GALLERY MODE - synthetic audio only")
        self.label.setStyleSheet("color: #ffcf66; font-weight: bold;")
        layout = QVBoxLayout(self)
        layout.addWidget(self.label)
        layout.addWidget(self.orb, 1)
        self._states = list(OrbState)
        self._index = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._next_state)
        self._timer.start(2200)
        self._next_state()

    def _next_state(self) -> None:
        state = self._states[self._index % len(self._states)]
        self._index += 1
        self.orb.set_state(state)
        self.orb.set_audio_level((self._index % 10) / 10)
