"""Explicit entry point for the isolated orb gallery mode."""

import sys

from PySide6.QtWidgets import QApplication

from app.ui.gallery import GalleryWidget


if __name__ == "__main__":
    application = QApplication(sys.argv)
    gallery = GalleryWidget()
    gallery.show()
    sys.exit(application.exec())
