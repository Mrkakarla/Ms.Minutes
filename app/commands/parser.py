"""Deterministic transcript parser with no execution side effects."""

from __future__ import annotations

import re

from app.commands.catalog import APPROVED_APPLICATIONS
from app.commands.schema import InputSource, Intent, IntentName


_OPEN_PATTERN = re.compile(r"open\s+(?P<application>[a-z0-9][a-z0-9 ._-]*)", re.IGNORECASE)
_TIMER_PATTERN = re.compile(r"set\s+(?:a\s+)?timer\s+for\s+(?P<amount>\d{1,5})\s+(?P<unit>second|seconds|minute|minutes|hour|hours)", re.IGNORECASE)
_TIMER_PATTERN_ALT = re.compile(r"set\s+(?:a\s+)?(?P<amount>\d{1,5})\s+(?P<unit>second|seconds|minute|minutes|hour|hours)\s+timer", re.IGNORECASE)
_TIMER_ID_PATTERN = re.compile(r"(?:cancel|pause|resume)\s+(?:my\s+)?timer(?:\s+(?P<timer_id>[0-9a-f]{32}))?", re.IGNORECASE)
_DELETE_PATTERN = re.compile(r"permanently\s+delete\s+(?P<target>.+)", re.IGNORECASE)
_VOLUME_PATTERN = re.compile(r"set\s+volume\s+to\s+(?P<percentage>\d{1,3})\s*%?", re.IGNORECASE)
_CONFIRM_PATTERN = re.compile(r"confirm\s+(?P<confirmation_id>[0-9a-f]{32})", re.IGNORECASE)
_CANCEL_PENDING_PATTERN = re.compile(r"cancel\s+pending\s+(?P<confirmation_id>[0-9a-f]{32})", re.IGNORECASE)


class DeterministicParser:
    """Parse only catalogued forms; unmatched text is never treated as an action."""

    def parse(self, text: str, source: InputSource = InputSource.TRANSCRIPT) -> Intent | None:
        normalized = " ".join(text.strip().split())
        if not normalized:
            return None
        match = _CONFIRM_PATTERN.fullmatch(normalized)
        if match:
            return Intent(IntentName.CONFIRM_ACTION, {"confirmation_id": match.group("confirmation_id").lower()}, source, raw_text=normalized)
        match = _CANCEL_PENDING_PATTERN.fullmatch(normalized)
        if match:
            return Intent(IntentName.CANCEL_PENDING_ACTION, {"confirmation_id": match.group("confirmation_id").lower()}, source, raw_text=normalized)
        if normalized.casefold() in {"emergency stop", "stop siri now"}:
            return Intent(IntentName.EMERGENCY_STOP, source=source, raw_text=normalized)
        if normalized.casefold() in {"show my timers", "show timers", "list my timers"}:
            return Intent(IntentName.SHOW_TIMERS, source=source, raw_text=normalized)
        if normalized.casefold() in {"how much time is left", "how much time is left on my timer", "what time is left"}:
            return Intent(IntentName.TIMER_REMAINING, source=source, raw_text=normalized)
        fixed = {
            "volume up": IntentName.VOLUME_UP, "turn volume up": IntentName.VOLUME_UP,
            "volume down": IntentName.VOLUME_DOWN, "turn volume down": IntentName.VOLUME_DOWN,
            "mute": IntentName.MUTE, "mute volume": IntentName.MUTE,
            "unmute": IntentName.UNMUTE, "unmute volume": IntentName.UNMUTE,
            "lock": IntentName.LOCK_COMPUTER, "lock computer": IntentName.LOCK_COMPUTER, "lock pc": IntentName.LOCK_COMPUTER,
            "sleep": IntentName.SLEEP_COMPUTER, "sleep computer": IntentName.SLEEP_COMPUTER, "put computer to sleep": IntentName.SLEEP_COMPUTER,
            "restart": IntentName.RESTART_COMPUTER, "restart computer": IntentName.RESTART_COMPUTER, "restart pc": IntentName.RESTART_COMPUTER,
            "shut down": IntentName.SHUTDOWN_COMPUTER, "shutdown": IntentName.SHUTDOWN_COMPUTER, "shut down computer": IntentName.SHUTDOWN_COMPUTER, "shutdown computer": IntentName.SHUTDOWN_COMPUTER,
            "cancel shutdown": IntentName.CANCEL_SHUTDOWN,
            "open settings": IntentName.OPEN_SETTINGS, "open task manager": IntentName.OPEN_TASK_MANAGER,
            "bluetooth status": IntentName.BLUETOOTH_STATUS, "is bluetooth enabled": IntentName.BLUETOOTH_STATUS,
            "open bluetooth settings": IntentName.BLUETOOTH_SETTINGS,
            "turn bluetooth on": IntentName.BLUETOOTH_ENABLE, "turn bluetooth off": IntentName.BLUETOOTH_DISABLE,
            "wifi status": IntentName.WIFI_STATUS, "wi-fi status": IntentName.WIFI_STATUS,
            "open wifi settings": IntentName.WIFI_SETTINGS, "open wi-fi settings": IntentName.WIFI_SETTINGS,
            "turn wifi on": IntentName.WIFI_ENABLE, "turn wi-fi on": IntentName.WIFI_ENABLE,
            "turn wifi off": IntentName.WIFI_DISABLE, "turn wi-fi off": IntentName.WIFI_DISABLE,
        }
        if normalized.casefold() in fixed:
            return Intent(fixed[normalized.casefold()], source=source, raw_text=normalized)
        match = _VOLUME_PATTERN.fullmatch(normalized)
        if match:
            return Intent(IntentName.SET_VOLUME, {"percentage": match.group("percentage")}, source, raw_text=normalized)
        match = _OPEN_PATTERN.fullmatch(normalized)
        if match:
            application = match.group("application").strip().casefold()
            if application in APPROVED_APPLICATIONS:
                return Intent(IntentName.OPEN_APPLICATION, {"application": application}, source, raw_text=normalized)
            return None
        match = _TIMER_PATTERN.fullmatch(normalized) or _TIMER_PATTERN_ALT.fullmatch(normalized)
        if match:
            return Intent(IntentName.SET_TIMER, {"amount": match.group("amount"), "unit": match.group("unit").casefold()}, source, raw_text=normalized)
        match = _TIMER_ID_PATTERN.fullmatch(normalized)
        if match:
            action = normalized.casefold().split()[0]
            intent_name = {"cancel": IntentName.CANCEL_TIMER, "pause": IntentName.PAUSE_TIMER, "resume": IntentName.RESUME_TIMER}[action]
            timer_id = match.group("timer_id")
            return Intent(intent_name, {"timer_id": timer_id} if timer_id else {}, source, raw_text=normalized)
        match = _DELETE_PATTERN.fullmatch(normalized)
        if match:
            return Intent(IntentName.DELETE_PERMANENT, {"target": match.group("target").strip()}, source, raw_text=normalized)
        return None
