"""Measure local base.en loading and one in-memory microphone transcription."""

from __future__ import annotations

import argparse
from pathlib import Path
import os
import subprocess
import sys
import time

import numpy as np
import sounddevice as sd

sys.path.insert(0, str(Path(__file__).parents[1]))

from app.voice.stt import FasterWhisperRecognizer


SAMPLE_RATE = 16_000


def working_set_mib() -> float | None:
    completed = subprocess.run(
        ["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {os.getpid()}).WorkingSet64"],
        capture_output=True,
        text=True,
        check=False,
    )
    try:
        return int(completed.stdout.strip()) / (1024 * 1024)
    except ValueError:
        return None


def gpu_memory_used_mib() -> str:
    completed = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
        check=False,
    )
    return completed.stdout.strip() or "unavailable"


def main() -> None:
    parser = argparse.ArgumentParser(description="Measure local Faster-Whisper STT")
    parser.add_argument("--seconds", type=float, default=4.0)
    args = parser.parse_args()
    if not 1.0 <= args.seconds <= 15.0:
        raise SystemExit("--seconds must be between 1 and 15")

    recognizer = FasterWhisperRecognizer("base.en", prefer_gpu=True)
    recognizer.load()
    print(f"model_load_seconds: {recognizer.load_seconds:.3f}")
    print(f"working_set_mib_after_load: {working_set_mib()}")
    print(f"gpu_memory_used_after_load_mib: {gpu_memory_used_mib()}")

    print(f"recording_seconds: {args.seconds:.1f}")
    started = time.perf_counter()
    samples = sd.rec(int(args.seconds * SAMPLE_RATE), samplerate=SAMPLE_RATE, channels=1, dtype="float32")
    sd.wait()
    capture_seconds = time.perf_counter() - started
    result = recognizer.transcribe(np.asarray(samples[:, 0]), SAMPLE_RATE)
    print(f"device: {recognizer.device}")
    print(f"compute_type: {recognizer.compute_type}")
    if recognizer.load_error:
        print(f"gpu_or_fallback_error: {recognizer.load_error}")
    print(f"capture_seconds: {capture_seconds:.3f}")
    print(f"transcription_seconds: {result.inference_seconds:.3f}")
    print(f"working_set_mib_after_transcription: {working_set_mib()}")
    print(f"gpu_memory_used_after_transcription_mib: {gpu_memory_used_mib()}")
    print(f"audio_duration_seconds: {result.audio_duration:.3f}")
    print(f"language: {result.language}")
    print(f"text: {result.text}")
    print("raw_audio_persisted: no")


if __name__ == "__main__":
    main()
