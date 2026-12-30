"""Replaceable local text-to-speech backends and non-blocking playback."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Event, Lock, Thread
import queue
import time
from typing import Callable, Protocol


@dataclass(frozen=True)
class VoiceInfo:
    name: str
    description: str
    gender: str | None
    age: str | None
    language: str | None
    vendor: str | None
    version: str | None


@dataclass(frozen=True)
class SpeechResult:
    text: str
    voice_name: str
    status: str
    synthesis_seconds: float
    playback_seconds: float


class TTSBackend(Protocol):
    def list_voices(self) -> tuple[VoiceInfo, ...]: ...

    def speak_blocking(self, text: str, voice_name: str, rate: int, volume: int, cancel: Event, on_started: Callable[[], None]) -> SpeechResult: ...


class SapiBackend:
    """Windows SAPI backend; COM objects are created and used in the worker."""

    def list_voices(self) -> tuple[VoiceInfo, ...]:
        pythoncom, voice = self._create_voice()
        try:
            tokens = voice.GetVoices()
            return tuple(self._voice_info(tokens.Item(index)) for index in range(tokens.Count))
        finally:
            if "tokens" in locals():
                del tokens
            del voice
            pythoncom.CoUninitialize()

    def speak_blocking(self, text: str, voice_name: str, rate: int, volume: int, cancel: Event, on_started: Callable[[], None]) -> SpeechResult:
        if not text.strip():
            return SpeechResult(text, voice_name, "empty", 0.0, 0.0)
        pythoncom, voice = self._create_voice()
        try:
            token = self._find_voice(voice.GetVoices(), voice_name)
            if token is not None:
                voice.Voice = token
            voice.Rate = max(-10, min(rate, 10))
            voice.Volume = max(0, min(volume, 100))
            started_at = time.perf_counter()
            voice.Speak(text, 1)
            on_started()
            playback_started = time.perf_counter()
            while True:
                if cancel.wait(0.05):
                    voice.Skip("Sentence", -1)
                    return SpeechResult(text, voice_name, "interrupted", started_at - started_at, time.perf_counter() - playback_started)
                if voice.WaitUntilDone(50):
                    break
            return SpeechResult(text, voice_name, "completed", playback_started - started_at, time.perf_counter() - playback_started)
        finally:
            del voice
            pythoncom.CoUninitialize()

    @staticmethod
    def _create_voice():
        import pythoncom
        import win32com.client

        pythoncom.CoInitialize()
        try:
            return pythoncom, win32com.client.Dispatch("SAPI.SpVoice")
        except Exception:
            pythoncom.CoUninitialize()
            raise

    @staticmethod
    def _find_voice(tokens, voice_name: str):
        for index in range(tokens.Count):
            token = tokens.Item(index)
            if token.GetDescription() == voice_name or token.GetAttribute("Name") == voice_name:
                return token
        return None

    @staticmethod
    def _voice_info(token) -> VoiceInfo:
        def attribute(name: str) -> str | None:
            try:
                return token.GetAttribute(name) or None
            except Exception:
                return None

        description = token.GetDescription()
        return VoiceInfo(description, description, attribute("Gender"), attribute("Age"), attribute("Language"), attribute("Vendor"), attribute("Version"))


class SpeechEngine:
    """One worker owns playback; new speech replaces pending work and interrupts current speech."""

    def __init__(self, backend: TTSBackend, voice_name: str, rate: int = 0, volume: int = 100, on_started: Callable[[SpeechResult], None] | None = None, on_finished: Callable[[SpeechResult], None] | None = None, on_error: Callable[[Exception], None] | None = None) -> None:
        self._backend = backend
        self.voice_name = voice_name
        self.rate = rate
        self.volume = volume
        self._on_started = on_started or (lambda _result: None)
        self._on_finished = on_finished or (lambda _result: None)
        self._on_error = on_error or (lambda _error: None)
        self._lock = Lock()
        self._pending: str | None = None
        self._current_cancel: Event | None = None
        self._wake = Event()
        self._closed = False
        self._thread = Thread(target=self._run, name="siri-tts", daemon=True)
        self._thread.start()

    def speak(self, text: str) -> bool:
        if not text.strip():
            return False
        with self._lock:
            if self._closed:
                raise RuntimeError("Speech engine is closed")
            self._pending = text
            if self._current_cancel is not None:
                self._current_cancel.set()
            self._wake.set()
        return True

    def stop(self) -> None:
        with self._lock:
            self._pending = None
            if self._current_cancel is not None:
                self._current_cancel.set()
            self._wake.set()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._pending = None
            if self._current_cancel is not None:
                self._current_cancel.set()
            self._wake.set()
        self._thread.join(timeout=3)

    def _run(self) -> None:
        while True:
            self._wake.wait()
            self._wake.clear()
            with self._lock:
                if self._closed and self._pending is None:
                    return
                text = self._pending
                self._pending = None
                cancel = Event()
                self._current_cancel = cancel if text else None
            if not text:
                continue
            try:
                started_at = time.perf_counter()
                started = Event()

                def notify_started() -> None:
                    started.set()
                    self._on_started(SpeechResult(text, self.voice_name, "started", time.perf_counter() - started_at, 0.0))

                result = self._backend.speak_blocking(text, self.voice_name, self.rate, self.volume, cancel, notify_started)
                self._on_finished(result)
            except Exception as exc:
                self._on_error(exc)
            finally:
                with self._lock:
                    self._current_cancel = None
                    if self._pending is not None:
                        self._wake.set()
