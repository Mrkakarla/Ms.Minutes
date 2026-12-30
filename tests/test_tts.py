import unittest
from threading import Event
import time

from app.voice.tts import SpeechEngine, SpeechResult, VoiceInfo


class FakeBackend:
    def __init__(self) -> None:
        self.calls = []
        self.started = Event()
        self.release = Event()

    def list_voices(self):
        return (VoiceInfo("Test Voice", "Test Voice", "Female", "Adult", "409", "Test", "1"),)

    def speak_blocking(self, text, voice_name, rate, volume, cancel, on_started):
        self.calls.append((text, voice_name, rate, volume))
        on_started()
        self.started.set()
        while not self.release.is_set() and not cancel.wait(0.01):
            pass
        status = "interrupted" if cancel.is_set() else "completed"
        return SpeechResult(text, voice_name, status, 0.01, 0.01)


class TTSTests(unittest.TestCase):
    def test_empty_text_is_ignored(self) -> None:
        backend = FakeBackend()
        engine = SpeechEngine(backend, "Test Voice")
        self.assertFalse(engine.speak("   "))
        time.sleep(0.03)
        self.assertEqual(backend.calls, [])
        engine.close()

    def test_speech_runs_off_thread_and_finishes(self) -> None:
        backend = FakeBackend()
        started = Event()
        finished = Event()
        results = []
        engine = SpeechEngine(backend, "Test Voice", on_started=lambda result: started.set(), on_finished=lambda result: (results.append(result), finished.set()))
        self.assertTrue(engine.speak("hello"))
        self.assertTrue(started.wait(1))
        backend.release.set()
        self.assertTrue(finished.wait(1))
        engine.close()
        self.assertEqual(results[0].status, "completed")
        self.assertEqual(backend.calls[0][0], "hello")

    def test_new_request_interrupts_current_speech(self) -> None:
        backend = FakeBackend()
        finished = []
        engine = SpeechEngine(backend, "Test Voice", on_finished=finished.append)
        engine.speak("first")
        self.assertTrue(backend.started.wait(1))
        engine.speak("second")
        deadline = time.time() + 1
        while len(backend.calls) < 2 and time.time() < deadline:
            time.sleep(0.01)
        backend.release.set()
        engine.close()
        self.assertEqual([call[0] for call in backend.calls], ["first", "second"])
        self.assertEqual(finished[0].status, "interrupted")

    def test_voice_inventory_is_replaceable(self) -> None:
        voices = FakeBackend().list_voices()
        self.assertEqual(voices[0].gender, "Female")
        self.assertEqual(voices[0].language, "409")


if __name__ == "__main__":
    unittest.main()
