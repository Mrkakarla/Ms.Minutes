"""Independent policy validation before any executor can receive an intent."""

from __future__ import annotations

import re

from app.commands.catalog import command_spec
from app.commands.schema import ConfirmationKind, InputSource, Intent, IntentName, PolicyDecision, PolicyResult, RiskLevel


_PROTECTED_TARGETS = re.compile(r"^(?:[a-z]:\\windows(?:\\|$)|[a-z]:\\program files(?: \(x86\))?(?:\\|$)|[a-z]:\\programdata(?:\\|$)|registry:|hkey_|.*[/\\](?:\.ssh|wallet|credentials|passwords)(?:[/\\]|$))", re.IGNORECASE)


class PolicyValidator:
    """Reject malformed, untrusted, protected, and unconfirmed actions."""

    def validate(self, intent: Intent) -> PolicyResult:
        try:
            spec = command_spec(intent.name)
        except (KeyError, TypeError):
            return PolicyResult(PolicyDecision.DENY, RiskLevel.CRITICAL, ConfirmationKind.NEVER, "Intent is not registered in the command catalog")
        if intent.confidence < 0.75:
            return PolicyResult(PolicyDecision.ASK_CLARIFICATION, spec.risk, spec.confirmation, "Intent confidence is below the action threshold")
        if intent.name in {IntentName.CONFIRM_ACTION, IntentName.CANCEL_PENDING_ACTION}:
            if intent.source == InputSource.MODEL_PROPOSAL:
                return PolicyResult(PolicyDecision.DENY, spec.risk, ConfirmationKind.NEVER, "Model proposals cannot confirm or cancel user actions")
            if set(intent.parameters) != {"confirmation_id"} or not re.fullmatch(r"[0-9a-f]{32}", intent.parameters.get("confirmation_id", "")):
                return PolicyResult(PolicyDecision.ASK_CLARIFICATION, spec.risk, spec.confirmation, "A valid pending confirmation ID is required")
            return PolicyResult(PolicyDecision.ALLOW, spec.risk, spec.confirmation, "Confirmation token schema is valid")
        if intent.source == InputSource.MODEL_PROPOSAL and intent.name == IntentName.DELETE_PERMANENT:
            return PolicyResult(PolicyDecision.DENY, spec.risk, ConfirmationKind.NEVER, "Model proposals cannot authorize permanent deletion")
        if intent.name == IntentName.OPEN_APPLICATION and intent.parameters.get("application") != "edge":
            return PolicyResult(PolicyDecision.DENY, spec.risk, ConfirmationKind.NEVER, "Application target is not in the approved catalog")
        if intent.name == IntentName.SET_TIMER:
            if not self._valid_timer(intent):
                return PolicyResult(PolicyDecision.ASK_CLARIFICATION, spec.risk, spec.confirmation, "Timer parameters are invalid")
        if intent.name in {IntentName.CANCEL_TIMER, IntentName.TIMER_REMAINING, IntentName.PAUSE_TIMER, IntentName.RESUME_TIMER}:
            if set(intent.parameters) not in (set(), {"timer_id"}):
                return PolicyResult(PolicyDecision.ASK_CLARIFICATION, spec.risk, spec.confirmation, "Timer identifier parameters are invalid")
            if "timer_id" in intent.parameters and not re.fullmatch(r"[0-9a-f]{32}", intent.parameters["timer_id"], re.IGNORECASE):
                return PolicyResult(PolicyDecision.ASK_CLARIFICATION, spec.risk, spec.confirmation, "Timer identifier is invalid")
        if intent.name == IntentName.SET_VOLUME:
            value = intent.parameters.get("percentage", "")
            percentage = int(value) if value.isascii() and value.isdecimal() else -1
            if set(intent.parameters) != {"percentage"} or not 0 <= percentage <= 100:
                return PolicyResult(PolicyDecision.ASK_CLARIFICATION, spec.risk, spec.confirmation, "Volume percentage must be between 0 and 100")
        if intent.name in {IntentName.VOLUME_UP, IntentName.VOLUME_DOWN, IntentName.MUTE, IntentName.UNMUTE, IntentName.LOCK_COMPUTER, IntentName.SLEEP_COMPUTER, IntentName.RESTART_COMPUTER, IntentName.SHUTDOWN_COMPUTER, IntentName.CANCEL_SHUTDOWN, IntentName.OPEN_SETTINGS, IntentName.OPEN_TASK_MANAGER, IntentName.BLUETOOTH_STATUS, IntentName.BLUETOOTH_SETTINGS, IntentName.BLUETOOTH_ENABLE, IntentName.BLUETOOTH_DISABLE, IntentName.WIFI_STATUS, IntentName.WIFI_SETTINGS, IntentName.WIFI_ENABLE, IntentName.WIFI_DISABLE} and intent.parameters:
            return PolicyResult(PolicyDecision.ASK_CLARIFICATION, spec.risk, spec.confirmation, "System-control commands do not accept parameters")
        if intent.name == IntentName.DELETE_PERMANENT:
            target = intent.parameters.get("target", "")
            if not target or _PROTECTED_TARGETS.search(target):
                return PolicyResult(PolicyDecision.DENY, spec.risk, ConfirmationKind.NEVER, "Target is missing or protected")
            return PolicyResult(PolicyDecision.REQUIRE_CONFIRMATION, spec.risk, ConfirmationKind.DOUBLE, "Permanent deletion requires two independent confirmations")
        if spec.confirmation == ConfirmationKind.SINGLE:
            return PolicyResult(PolicyDecision.REQUIRE_CONFIRMATION, spec.risk, spec.confirmation, "This system-control operation requires explicit confirmation")
        return PolicyResult(PolicyDecision.ALLOW, spec.risk, spec.confirmation, "Intent is permitted by the Phase 6 policy boundary")

    @staticmethod
    def _valid_timer(intent: Intent) -> bool:
        try:
            amount = int(intent.parameters["amount"])
        except (KeyError, ValueError):
            return False
        multiplier = {"second": 1, "seconds": 1, "minute": 60, "minutes": 60, "hour": 3600, "hours": 3600}.get(intent.parameters.get("unit", ""))
        if multiplier is None:
            return False
        return 1 <= amount * multiplier <= 24 * 60 * 60
