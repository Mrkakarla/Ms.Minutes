"""Modular microphone capture for push-to-talk activation."""

from __future__ import annotations

from dataclasses import dataclass
import math
import struct
from threading import Lock
from typing import Callable, Protocol


AudioCallback = Callable[[bytes, float], None]
StateCallback = Callable[[str], None]


@dataclass(frozen=True)
class AudioSettings:
    sample_rate: int = 16_000
    channels: int = 1
    block_size: int = 1_600
    dtype: str = "int16"


class AudioInput(Protocol):
    @property
    def active(self) -> bool: ...

    def start(self, callback: AudioCallback) -> None: ...

    def stop(self) -> None: ...


class SoundDeviceInput:
    """PortAudio-backed input; frames exist only while the PTT session runs."""

    def __init__(self, settings: AudioSettings | None = None) -> None:
        self.settings = settings or AudioSettings()
        self._stream = None
        self._callback: AudioCallback | None = None

    @property
    def active(self) -> bool:
        return self._stream is not None

    def start(self, callback: AudioCallback) -> None:
        if self.active:
            return
        import sounddevice as sd

        self._callback = callback
        self._stream = sd.RawInputStream(
            samplerate=self.settings.sample_rate,
            blocksize=self.settings.block_size,
            channels=self.settings.channels,
            dtype=self.settings.dtype,
            callback=self._on_audio,
        )
        try:
            self._stream.start()
        except Exception:
            self._stream.close()
            self._stream = None
            self._callback = None
            raise

    def stop(self) -> None:
        stream, self._stream = self._stream, None
        self._callback = None
        if stream is not None:
            stream.stop()
            stream.close()

    def _on_audio(self, data: object, _frames: int, _timing: object, _status: object) -> None:
        callback = self._callback
        if callback is None:
            return
        raw = bytes(data)
        callback(raw, pcm16_rms(raw))


def pcm16_rms(data: bytes) -> float:
    """Return a normalized level without retaining or logging microphone data."""
    if not data or len(data) < 2:
        return 0.0
    sample_count = len(data) // 2
    samples = struct.unpack(f"<{sample_count}h", data[: sample_count * 2])
    mean_square = sum(sample * sample for sample in samples) / sample_count
    return min(1.0, math.sqrt(mean_square) / 32768.0)


class PushToTalkController:
    """Own the capture session lifecycle and expose sanitized level updates."""

    def __init__(self, audio_input: AudioInput, on_state: StateCallback | None = None, on_audio: AudioCallback | None = None, on_session_start: Callable[[], None] | None = None, on_session_end: Callable[[], None] | None = None) -> None:
        self._audio_input = audio_input
        self._on_state = on_state or (lambda _state: None)
        self._on_audio = on_audio or (lambda _data, _level: None)
        self._on_session_start = on_session_start or (lambda: None)
        self._on_session_end = on_session_end or (lambda: None)
        self._lock = Lock()
        self._pressed = False

    @property
    def active(self) -> bool:
        return self._audio_input.active

    def press(self) -> None:
        with self._lock:
            if self._pressed:
                return
            self._pressed = True
            self._on_session_start()
            try:
                self._audio_input.start(self._on_audio_frame)
            except Exception:
                self._pressed = False
                self._on_session_end()
                self._on_state("error")
                raise
        self._on_state("listening")

    def release(self) -> None:
        with self._lock:
            if not self._pressed:
                return
            self._pressed = False
            self._audio_input.stop()
            self._on_session_end()
        self._on_state("idle")

    def cancel(self) -> None:
        with self._lock:
            self._pressed = False
            self._audio_input.stop()
        self._on_state("idle")

    def _on_audio_frame(self, data: bytes, level: float) -> None:
        self._on_audio(data, max(0.0, min(level, 1.0)))


class WakeWordDetector(Protocol):
    """Future detector seam; implementations must be independently verified."""

    @property
    def enabled(self) -> bool: ...

    def process(self, data: bytes) -> bool: ...


class DisabledWakeWordDetector:
    """Explicit safe default until a verified Hey Siri model exists."""

    enabled = False

    def process(self, _data: bytes) -> bool:
        return False
