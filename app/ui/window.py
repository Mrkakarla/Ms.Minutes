"""The Phase 2 compact desktop window."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMainWindow, QPushButton, QVBoxLayout, QWidget

from app.ui.orb import OrbState, OrbWidget


class MainWindow(QMainWindow):
    """Non-blocking visual shell; device and assistant services arrive later."""

    confirmation_action = Signal(str, str)

    def __init__(self, *, reduced_motion: bool = False, max_fps: int = 60, idle_fps: int = 30) -> None:
        super().__init__()
        self.setWindowTitle("Siri")
        self.setMinimumSize(420, 540)
        self.setStyleSheet("QMainWindow, QWidget { background: #10161b; color: #d6e5eb; } QLabel { font-size: 14px; }")
        self.orb = OrbWidget(reduced_motion=reduced_motion, max_fps=max_fps, idle_fps=idle_fps)
        self.transcript = QLabel("Transcript will appear here")
        self.response = QLabel("Siri is ready")
        self.confirmation_message = QLabel("")
        self.confirmation_message.setWordWrap(True)
        self.confirm_button = QPushButton("Confirm")
        self.cancel_button = QPushButton("Cancel")
        self.confirm_button.clicked.connect(lambda: self.confirmation_action.emit("confirm", self._confirmation_id))
        self.cancel_button.clicked.connect(lambda: self.confirmation_action.emit("cancel", self._confirmation_id))
        self._confirmation_id = ""
        self.transcript.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.response.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.transcript.setStyleSheet("color: #71818b;")
        self.response.setStyleSheet("color: #d6e5eb; font-size: 16px;")
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.addWidget(self.orb, 1)
        layout.addWidget(self.transcript)
        layout.addWidget(self.response)
        layout.addWidget(self.confirmation_message)
        confirmation_buttons = QHBoxLayout()
        confirmation_buttons.addWidget(self.confirm_button)
        confirmation_buttons.addWidget(self.cancel_button)
        layout.addLayout(confirmation_buttons)
        self.clear_confirmation()
        self.setCentralWidget(content)

    def set_state(self, state: OrbState, message: str | None = None) -> None:
        self.orb.set_state(state, message)
        self.response.setText(message or self.response.text())

    def show_confirmation(self, message: str, confirmation_id: str) -> None:
        self._confirmation_id = confirmation_id
        self.confirmation_message.setText(message)
        self.confirmation_message.show()
        self.confirm_button.show()
        self.cancel_button.show()

    def clear_confirmation(self) -> None:
        self._confirmation_id = ""
        self.confirmation_message.clear()
        self.confirmation_message.hide()
        self.confirm_button.hide()
        self.cancel_button.hide()
