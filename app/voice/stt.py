"""Replaceable local speech-to-text backends."""

from __future__ import annotations

from dataclasses import dataclass
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Lock
import time
from typing import Callable, Protocol


@dataclass(frozen=True)
class TranscriptSegment:
    start: float
    end: float
    text: str


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    segments: tuple[TranscriptSegment, ...]
    language: str | None
    audio_duration: float
    inference_seconds: float


class STTBackend(Protocol):
    @property
    def device(self) -> str: ...

    def load(self) -> float: ...

    def transcribe(self, audio: object, sample_rate: int = 16_000) -> TranscriptionResult: ...


class FasterWhisperRecognizer:
    """Local Faster-Whisper recognizer with measured CUDA-to-CPU fallback."""

    def __init__(self, model_name: str = "base.en", *, prefer_gpu: bool = True) -> None:
        self.model_name = model_name
        self.prefer_gpu = prefer_gpu
        self._model = None
        self._device = "unloaded"
        self._compute_type = "unloaded"
        self._load_error: str | None = None
        self._load_seconds: float | None = None

    @property
    def device(self) -> str:
        return self._device

    @property
    def compute_type(self) -> str:
        return self._compute_type

    @property
    def load_error(self) -> str | None:
        return self._load_error

    @property
    def load_seconds(self) -> float | None:
        return self._load_seconds

    def load(self) -> float:
        if self._model is not None:
            return self._load_seconds or 0.0
        from faster_whisper import WhisperModel

        started = time.perf_counter()
        self._load_error = None
        if self.prefer_gpu:
            try:
                self._model = WhisperModel(self.model_name, device="cuda", compute_type="float16")
                self._device = "cuda"
                self._compute_type = "float16"
            except Exception as exc:
                self._load_error = f"{type(exc).__name__}: {exc}"
        if self._model is None:
            self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
            self._device = "cpu"
            self._compute_type = "int8"
        self._load_seconds = time.perf_counter() - started
        return self._load_seconds

    def transcribe(self, audio: object, sample_rate: int = 16_000) -> TranscriptionResult:
        if self._model is None:
            self.load()
        try:
            return self._transcribe_once(audio, sample_rate)
        except Exception as exc:
            if self._device != "cuda":
                raise
            self._load_error = f"{type(exc).__name__}: {exc}"
            self._switch_to_cpu()
            return self._transcribe_once(audio, sample_rate)

    def _transcribe_once(self, audio: object, sample_rate: int) -> TranscriptionResult:
        started = time.perf_counter()
        segments, info = self._model.transcribe(
            audio,
            language="en",
            beam_size=5,
            vad_filter=True,
            condition_on_previous_text=False,
        )
        collected = tuple(
            TranscriptSegment(float(segment.start), float(segment.end), segment.text.strip())
            for segment in segments
        )
        text = " ".join(segment.text for segment in collected).strip()
        duration = float(getattr(info, "duration", 0.0) or 0.0)
        if duration <= 0 and hasattr(audio, "__len__"):
            duration = len(audio) / sample_rate
        return TranscriptionResult(
            text=text,
            segments=collected,
            language=getattr(info, "language", None),
            audio_duration=duration,
            inference_seconds=time.perf_counter() - started,
        )

    def _switch_to_cpu(self) -> None:
        from faster_whisper import WhisperModel

        self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8")
        self._device = "cpu"
        self._compute_type = "int8"


class PttTranscriptionSession:
    """Buffer one PTT utterance in memory and transcribe it off the UI thread."""

    def __init__(self, backend: STTBackend, on_result: Callable[[TranscriptionResult], None], on_error: Callable[[Exception], None]) -> None:
        self._backend = backend
        self._on_result = on_result
        self._on_error = on_error
        self._frames = bytearray()
        self._lock = Lock()
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="siri-stt")
        self._future: Future[TranscriptionResult] | None = None

    def begin(self) -> None:
        with self._lock:
            self._frames.clear()

    def add_audio(self, data: bytes, _level: float) -> None:
        with self._lock:
            self._frames.extend(data)

    def finish(self, sample_rate: int = 16_000) -> None:
        with self._lock:
            raw = bytes(self._frames)
            self._frames.clear()
        if not raw:
            return
        self._future = self._executor.submit(self._recognize, raw, sample_rate)

    def close(self) -> None:
        self._executor.shutdown(wait=False, cancel_futures=True)

    def _recognize(self, raw: bytes, sample_rate: int) -> TranscriptionResult:
        try:
            import numpy as np

            audio = np.frombuffer(raw, dtype="<i2").astype("float32") / 32768.0
            result = self._backend.transcribe(audio, sample_rate)
            self._on_result(result)
            return result
        except Exception as exc:
            self._on_error(exc)
            raise
