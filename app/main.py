"""Siri desktop entry point."""

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.core.config import AppConfig, load_config
from app.commands.schema import PolicyDecision
from app.ui.audio_bridge import AudioUiBridge
from app.ui.tts_bridge import TtsUiBridge
from app.ui.timer_bridge import TimerUiBridge
from app.ui.window import MainWindow
from app.ui.orb import OrbState
from app.voice.audio import PushToTalkController, SoundDeviceInput
from app.voice.hotkey import WindowsPushToTalkHotkey
from app.voice.stt import FasterWhisperRecognizer, PttTranscriptionSession
from app.voice.tts import SapiBackend, SpeechEngine
from app.timers.service import create_command_service
from app.timers.store import TimerStore
from app.timers.windows_notifications import WindowsDesktopNotifier


def main() -> None:
    """Start the visual shell without starting device or network services."""
    application = QApplication(sys.argv)
    config_path = Path("config.toml")
    config = load_config(config_path) if config_path.is_file() else AppConfig()
    window = MainWindow()
    bridge = AudioUiBridge()
    bridge.state_changed.connect(lambda state: window.set_state(OrbState(state)))
    bridge.level_changed.connect(window.orb.set_audio_level)
    bridge.stt_error.connect(lambda error: window.set_state(OrbState.ERROR, error))
    tts_bridge = TtsUiBridge()
    tts_bridge.started.connect(lambda: window.set_state(OrbState.SPEAKING, "Speaking"))
    tts_bridge.finished.connect(lambda: window.set_state(OrbState.IDLE, "Ready"))
    tts_bridge.failed.connect(lambda error: window.set_state(OrbState.ERROR, error))
    speech_engine = SpeechEngine(SapiBackend(), config.tts.voice_name, config.tts.rate, config.tts.volume, on_started=tts_bridge.publish_started, on_finished=tts_bridge.publish_finished, on_error=tts_bridge.publish_failed)
    desktop_notifier = WindowsDesktopNotifier(window)
    timer_bridge = TimerUiBridge(speech_engine.speak, desktop_notifier.notify, window)
    command_service, timer_manager = create_command_service(store=TimerStore(Path("siri_timers.sqlite3")), on_fire=timer_bridge.publish)

    def handle_transcript(text: str) -> None:
        window.transcript.setText(text)
        result = command_service.handle(text)
        if result.policy.decision == PolicyDecision.REQUIRE_CONFIRMATION:
            confirmation_id = result.execution.metadata.get("confirmation_id", "")
            window.response.setText("Confirmation required")
            window.show_confirmation(result.user_message, confirmation_id)
            speech_engine.speak("Please review the pending action on screen.")
            return
        window.clear_confirmation()
        window.response.setText(result.user_message)
        speech_engine.speak(result.user_message)

    def handle_confirmation(action: str, confirmation_id: str) -> None:
        phrase = f"confirm {confirmation_id}" if action == "confirm" else f"cancel pending {confirmation_id}"
        result = command_service.handle(phrase)
        if result.policy.decision == PolicyDecision.REQUIRE_CONFIRMATION:
            next_id = result.execution.metadata.get("confirmation_id", "")
            window.response.setText("Additional confirmation required")
            window.show_confirmation(result.user_message, next_id)
            speech_engine.speak("A second confirmation is required. Review the same action on screen.")
            return
        window.clear_confirmation()
        window.response.setText(result.user_message)
        speech_engine.speak(result.user_message)

    bridge.transcript_available.connect(handle_transcript)
    window.confirmation_action.connect(handle_confirmation)
    audio_input = SoundDeviceInput()
    session = PttTranscriptionSession(FasterWhisperRecognizer("base.en", prefer_gpu=True), bridge.publish_transcript, bridge.publish_stt_error)
    controller = PushToTalkController(audio_input, bridge.publish_state, session.add_audio, session.begin, session.finish)
    hotkey = WindowsPushToTalkHotkey(controller.press, controller.release)
    hotkey.start()
    application.aboutToQuit.connect(controller.cancel)
    application.aboutToQuit.connect(hotkey.stop)
    application.aboutToQuit.connect(session.close)
    application.aboutToQuit.connect(speech_engine.close)
    application.aboutToQuit.connect(timer_manager.shutdown)
    application.aboutToQuit.connect(desktop_notifier.close)
    window.show()
    sys.exit(application.exec())


if __name__ == "__main__":
    main()
