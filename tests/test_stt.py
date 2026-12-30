import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

from app.voice.stt import FasterWhisperRecognizer, PttTranscriptionSession, TranscriptSegment, TranscriptionResult


class FakeInfo:
    duration = 1.25
    language = "en"


class FakeSegment:
    start = 0.0
    end = 1.25
    text = " local test "


class FakeModel:
    def transcribe(self, audio, **kwargs):
        self.audio = audio
        self.kwargs = kwargs
        return iter((FakeSegment(),)), FakeInfo()


class FakeBackend:
    device = "cpu"

    def transcribe(self, _audio, _sample_rate):
        return TranscriptionResult("worker result", (), "en", 1.0, 0.01)


class STTTests(unittest.TestCase):
    def test_backend_is_replaceable_and_result_is_structured(self) -> None:
        recognizer = FasterWhisperRecognizer("base.en", prefer_gpu=False)
        with patch("faster_whisper.WhisperModel", return_value=FakeModel()):
            load_seconds = recognizer.load()
            result = recognizer.transcribe([0.0] * 20, sample_rate=16)
        self.assertGreaterEqual(load_seconds, 0.0)
        self.assertEqual(recognizer.device, "cpu")
        self.assertEqual(recognizer.compute_type, "int8")
        self.assertEqual(result.text, "local test")
        self.assertEqual(result.language, "en")
        self.assertEqual(result.segments, (TranscriptSegment(0.0, 1.25, "local test"),))

    def test_gpu_failure_falls_back_to_cpu(self) -> None:
        def model_factory(_name, device, compute_type):
            if device == "cuda":
                raise RuntimeError("CUDA unavailable")
            return FakeModel()

        recognizer = FasterWhisperRecognizer(prefer_gpu=True)
        with patch("faster_whisper.WhisperModel", side_effect=model_factory):
            recognizer.load()
        self.assertEqual(recognizer.device, "cpu")
        self.assertEqual(recognizer.compute_type, "int8")
        self.assertIn("CUDA unavailable", recognizer.load_error or "")

    def test_transcription_failure_on_gpu_retries_on_cpu(self) -> None:
        class FailingGpuModel(FakeModel):
            def transcribe(self, audio, **kwargs):
                raise RuntimeError("cublas64_12.dll is not found")

        calls = []

        def model_factory(_name, device, compute_type):
            calls.append((device, compute_type))
            return FailingGpuModel() if device == "cuda" else FakeModel()

        recognizer = FasterWhisperRecognizer(prefer_gpu=True)
        with patch("faster_whisper.WhisperModel", side_effect=model_factory):
            recognizer.load()
            result = recognizer.transcribe([0.0] * 20, sample_rate=16)
        self.assertEqual(calls, [("cuda", "float16"), ("cpu", "int8")])
        self.assertEqual(recognizer.device, "cpu")
        self.assertEqual(result.text, "local test")

    def test_transcription_requires_no_cloud_client(self) -> None:
        source = (Path("app") / "voice" / "stt.py").read_text(encoding="utf-8").lower()
        self.assertNotIn("requests", source)
        self.assertNotIn("httpx", source)
        self.assertNotIn("ollama", source)

    def test_ptt_session_transcribes_off_thread_and_clears_frames(self) -> None:
        finished = Event()
        results = []
        errors = []
        session = PttTranscriptionSession(FakeBackend(), lambda result: (results.append(result), finished.set()), errors.append)
        session.begin()
        session.add_audio(b"\x00\x00" * 80, 0.0)
        session.finish(sample_rate=16)
        self.assertTrue(finished.wait(timeout=2))
        session.close()
        self.assertEqual([result.text for result in results], ["worker result"])
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main()
