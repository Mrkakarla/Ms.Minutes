import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from app.ui.orb import OrbState, OrbWidget
from app.ui.window import MainWindow


class UITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.application = QApplication.instance() or QApplication(sys.argv)

    def test_orb_constructs_and_renders_every_state(self) -> None:
        orb = OrbWidget()
        orb.resize(320, 320)
        for state in OrbState:
            with self.subTest(state=state):
                orb.set_state(state)
                image = QImage(320, 320, QImage.Format.Format_ARGB32)
                image.fill(0)
                orb.render(image)
                self.assertFalse(image.isNull())
                self.assertGreater(len(image.constBits()), 0)

    def test_reduced_motion_stops_animation_timer(self) -> None:
        orb = OrbWidget(reduced_motion=True)
        orb.show()
        self.application.processEvents()
        self.assertFalse(orb._timer.isActive())
        orb.set_state(OrbState.PROCESSING)
        self.assertFalse(orb._timer.isActive())

    def test_fps_governor_uses_idle_and_active_limits(self) -> None:
        orb = OrbWidget(max_fps=50, idle_fps=25)
        orb.show()
        self.application.processEvents()
        self.assertEqual(orb.animation_interval_ms, 40)
        orb.set_state(OrbState.PROCESSING)
        self.assertEqual(orb.animation_interval_ms, 20)

    def test_window_uses_siri_branding(self) -> None:
        window = MainWindow()
        self.assertEqual(window.windowTitle(), "Siri")
        self.assertEqual(window.orb.state, OrbState.IDLE)

    def test_confirmation_buttons_emit_only_the_bound_action_id(self) -> None:
        window = MainWindow()
        emitted = []
        window.confirmation_action.connect(lambda action, token: emitted.append((action, token)))
        window.show_confirmation("Confirm this pending action", "a" * 32)
        window.confirm_button.click()
        window.cancel_button.click()
        self.assertEqual(emitted, [("confirm", "a" * 32), ("cancel", "a" * 32)])
        window.clear_confirmation()
        self.assertEqual(window._confirmation_id, "")


if __name__ == "__main__":
    unittest.main()
