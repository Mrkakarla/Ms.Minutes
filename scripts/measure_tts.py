"""Measure local Windows SAPI voice selection and playback callbacks."""

from __future__ import annotations

from pathlib import Path
import sys
from threading import Event
import time

sys.path.insert(0, str(Path(__file__).parents[1]))

from app.voice.tts import SapiBackend, SpeechEngine


def main() -> None:
    backend = SapiBackend()
    started = Event()
    finished = Event()
    failures = []
    results = []
    voices = backend.list_voices()
    print("voices:")
    for voice in voices:
        print(f"- {voice.description} | gender={voice.gender} | language={voice.language} | vendor={voice.vendor} | version={voice.version}")
    selected = next((voice.name for voice in voices if voice.gender == "Female" and voice.language == "409"), voices[0].name if voices else "")
    if not selected:
        raise SystemExit("No SAPI voice is installed")
    print(f"selected_voice: {selected}")
    requested_at = time.perf_counter()
    start_latency = []

    def handle_started(result) -> None:
        start_latency.append(time.perf_counter() - requested_at)
        print(f"started_callback_seconds: {result.synthesis_seconds:.3f}")
        started.set()

    engine = SpeechEngine(backend, selected, on_started=handle_started, on_finished=lambda result: (results.append(result), finished.set()), on_error=failures.append)
    engine.speak("This is a local Siri speech test.")
    if not finished.wait(timeout=15):
        engine.close()
        raise SystemExit("SAPI playback did not complete within 15 seconds")
    engine.close()
    result = results[0]
    print(f"request_to_started_seconds: {start_latency[0]:.3f}")
    print(f"status: {result.status}")
    print(f"voice_name: {result.voice_name}")
    print(f"synthesis_seconds: {result.synthesis_seconds:.3f}")
    print(f"playback_seconds: {result.playback_seconds:.3f}")
    print(f"errors: {len(failures)}")
    print("audio_persisted: no")


if __name__ == "__main__":
    main()
