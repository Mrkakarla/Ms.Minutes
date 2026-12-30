"""Windows desktop notification adapter using the existing Qt runtime."""

from __future__ import annotations

from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import QSystemTrayIcon, QWidget


class WindowsDesktopNotifier:
    """Show a local Windows notification without shelling out or adding a service."""

    def __init__(self, parent: QWidget | None = None) -> None:
        icon = QIcon.fromTheme("dialog-information")
        if icon.isNull():
            pixmap = QPixmap(16, 16)
            pixmap.fill(QColor("#55d8ff"))
            icon = QIcon(pixmap)
        self._tray = QSystemTrayIcon(icon, parent)
        self._tray.setToolTip("Siri")
        self._tray.setVisible(True)

    def notify(self, title: str, message: str) -> None:
        self._tray.showMessage(title, message, QSystemTrayIcon.MessageIcon.Information, 5_000)

    def close(self) -> None:
        self._tray.hide()
