"""Safely verify non-destructive Phase 9 controls on Windows and restore audio state."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parents[1]))

from app.commands.router import CommandService
from app.commands.schema import IntentName
from app.system_controls.windows import CoreAudioVolumeBackend, WindowsSystemControlExecutor


def main() -> None:
    audio = CoreAudioVolumeBackend()
    original_level = audio.get_level()
    original_mute = audio.get_mute()
    executor = WindowsSystemControlExecutor(volume_backend=audio)
    service = CommandService(executors={name: executor for name in (
        IntentName.VOLUME_UP, IntentName.VOLUME_DOWN, IntentName.SET_VOLUME,
        IntentName.MUTE, IntentName.UNMUTE, IntentName.OPEN_SETTINGS,
        IntentName.OPEN_TASK_MANAGER, IntentName.BLUETOOTH_SETTINGS,
        IntentName.WIFI_SETTINGS,
    )})
    try:
        print("original_volume_percent:", round(original_level * 100))
        print("original_muted:", original_mute)
        for phrase in ("volume up", "volume down", f"set volume to {round(original_level * 100)}", "mute", "unmute"):
            result = service.handle(phrase)
            print("command:", phrase, "|", result.execution.status.value, "|", result.execution.verification.status.value, "|", dict(result.execution.metadata))
        for phrase in ("open settings", "open task manager", "open bluetooth settings", "open wi-fi settings"):
            result = service.handle(phrase)
            print("command:", phrase, "|", result.execution.status.value, "|", result.execution.verification.status.value, "|", result.execution.detail)
    finally:
        audio.set_level(original_level)
        audio.set_mute(original_mute)
        print("restored_volume_percent:", round(audio.get_level() * 100))
        print("restored_muted:", audio.get_mute())


if __name__ == "__main__":
    main()
