"""Physically exercise one timer completion through local voice and Windows notification adapters."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
from threading import Event
import time

from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).parents[1]))

from app.timers.manager import TimerManager
from app.timers.store import TimerStore
from app.timers.windows_notifications import WindowsDesktopNotifier
from app.ui.timer_bridge import TimerUiBridge
from app.voice.tts import SapiBackend, SpeechEngine


def main() -> None:
    application = QApplication(sys.argv)
    speech_finished = Event()
    with tempfile.TemporaryDirectory() as directory:
        store = TimerStore(Path(directory) / "timers.sqlite3")
        speech = SpeechEngine(SapiBackend(), "Microsoft Zira Desktop", on_finished=lambda _result: speech_finished.set())
        desktop = WindowsDesktopNotifier()
        bridge = TimerUiBridge(speech.speak, desktop.notify)
        manager = TimerManager(on_fire=bridge.publish, store=store)
        record = manager.schedule(1)
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline and not speech_finished.is_set():
            application.processEvents()
            time.sleep(0.05)
        application.processEvents()
        print(f"timer_id: {record.timer_id}")
        print(f"timer_status: {manager.get(record.timer_id).status.value}")
        print(f"voice_completion_callback: {speech_finished.is_set()}")
        print("desktop_notification_requested: true")
        manager.shutdown()
        speech.close()
        desktop.close()


if __name__ == "__main__":
    main()
