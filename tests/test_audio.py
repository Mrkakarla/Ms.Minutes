import unittest

from app.voice.audio import AudioSettings, DisabledWakeWordDetector, PushToTalkController, pcm16_rms
from app.voice.hotkey import PushToTalkHotkey


class FakeAudioInput:
    def __init__(self) -> None:
        self.started = 0
        self.stopped = 0
        self.callback = None

    @property
    def active(self) -> bool:
        return self.started > self.stopped

    def start(self, callback) -> None:
        self.started += 1
        self.callback = callback

    def stop(self) -> None:
        self.stopped += 1
        self.callback = None


class AudioTests(unittest.TestCase):
    def test_ptt_starts_once_and_stops_once(self) -> None:
        backend = FakeAudioInput()
        states = []
        levels = []
        controller = PushToTalkController(backend, states.append, lambda _data, level: levels.append(level))
        controller.press()
        controller.press()
        self.assertTrue(controller.active)
        self.assertEqual(backend.started, 1)
        self.assertEqual(states, ["listening"])
        backend.callback(b"\x00\x00\xff\x7f", pcm16_rms(b"\x00\x00\xff\x7f"))
        self.assertGreater(levels[0], 0.7)
        controller.release()
        controller.release()
        self.assertFalse(controller.active)
        self.assertEqual(backend.stopped, 1)
        self.assertEqual(states, ["listening", "idle"])

    def test_capture_error_returns_to_safe_state(self) -> None:
        class BrokenInput(FakeAudioInput):
            def start(self, callback) -> None:
                raise RuntimeError("no microphone")

        states = []
        controller = PushToTalkController(BrokenInput(), states.append)
        with self.assertRaisesRegex(RuntimeError, "no microphone"):
            controller.press()
        self.assertEqual(states, ["error"])

    def test_rms_is_normalized_without_recording(self) -> None:
        self.assertEqual(pcm16_rms(b""), 0.0)
        self.assertEqual(pcm16_rms(b"\x00\x00"), 0.0)
        self.assertAlmostEqual(pcm16_rms(b"\xff\x7f\x00\x80"), 1.0, places=3)

    def test_wake_word_is_disabled_and_modular(self) -> None:
        detector = DisabledWakeWordDetector()
        self.assertFalse(detector.enabled)
        self.assertFalse(detector.process(b"audio is data, not a command"))

    def test_hotkey_defaults_to_ctrl_alt_s(self) -> None:
        hotkey = PushToTalkHotkey()
        self.assertTrue(hotkey.control)
        self.assertTrue(hotkey.alt)
        self.assertEqual(hotkey.key, "S")
        self.assertEqual(hotkey.virtual_key, ord("S"))

    def test_audio_defaults_are_voice_input_friendly(self) -> None:
        settings = AudioSettings()
        self.assertEqual(settings.sample_rate, 16_000)
        self.assertEqual(settings.channels, 1)
        self.assertEqual(settings.dtype, "int16")


if __name__ == "__main__":
    unittest.main()
