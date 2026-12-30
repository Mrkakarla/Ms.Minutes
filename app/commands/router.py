"""Command service pipeline: parse, validate, confirm, execute, verify, result."""

from __future__ import annotations

from dataclasses import dataclass
import secrets
from threading import Lock
import time
from typing import Mapping

from app.commands.catalog import CATALOG
from app.commands.contracts import Executor, UnavailableExecutor
from app.commands.parser import DeterministicParser
from app.commands.schema import CommandResult, ConfirmationKind, ExecutionResult, ExecutionStatus, InputSource, Intent, IntentName, PolicyDecision, PolicyResult, VerificationResult, VerificationStatus, _issue_confirmation_grant
from app.security.policy import PolicyValidator


class CommandService:
    """Route untrusted text without giving parsing or models execution authority."""

    def __init__(self, parser: DeterministicParser | None = None, policy: PolicyValidator | None = None, executors: Mapping | None = None, confirmation_ttl_seconds: float = 30.0) -> None:
        self._parser = parser or DeterministicParser()
        self._policy = policy or PolicyValidator()
        self._executors = dict(executors or {})
        self._confirmation_ttl = confirmation_ttl_seconds
        self._pending: dict[str, _PendingAction] = {}
        self._pending_lock = Lock()

    def handle(self, text: str, source: InputSource = InputSource.TRANSCRIPT) -> CommandResult:
        intent = self._parser.parse(text, source)
        if intent is None:
            policy = PolicyResult(PolicyDecision.ASK_CLARIFICATION, 0, ConfirmationKind.NONE, "No catalogued intent matched the untrusted input")
            return CommandResult(None, policy, self._not_run("No action was selected"), "I need clarification")
        policy = self._policy.validate(intent)
        if intent.name == IntentName.CONFIRM_ACTION:
            if policy.decision != PolicyDecision.ALLOW:
                return CommandResult(intent, policy, self._blocked(policy.reason), "That confirmation is invalid")
            return self._confirm(intent.parameters.get("confirmation_id", ""))
        if intent.name == IntentName.CANCEL_PENDING_ACTION:
            if policy.decision != PolicyDecision.ALLOW:
                return CommandResult(intent, policy, self._blocked(policy.reason), "That cancellation is invalid")
            return self._cancel_pending(intent.parameters.get("confirmation_id", ""))
        if policy.decision == PolicyDecision.DENY:
            return CommandResult(intent, policy, self._blocked(policy.reason), "I cannot perform that action")
        if policy.decision == PolicyDecision.ASK_CLARIFICATION:
            return CommandResult(intent, policy, self._not_run(policy.reason), "Please clarify the request")
        executor = self._executors.get(intent.name)
        preflight = getattr(executor, "preflight", None)
        if preflight is not None:
            unavailable = preflight(intent)
            if unavailable is not None:
                unavailable_policy = PolicyResult(PolicyDecision.DENY, policy.risk, ConfirmationKind.NEVER, unavailable.detail)
                return CommandResult(intent, unavailable_policy, unavailable, unavailable.detail)
        if policy.decision == PolicyDecision.REQUIRE_CONFIRMATION:
            confirmation_id = secrets.token_hex(16)
            required_confirmations = 2 if policy.confirmation == ConfirmationKind.DOUBLE else 1
            with self._pending_lock:
                self._purge_expired_locked()
                self._pending[confirmation_id] = _PendingAction(intent, time.monotonic() + self._confirmation_ttl, required_confirmations, 0)
            metadata = {"confirmation_id": confirmation_id, "expires_in_seconds": str(int(self._confirmation_ttl)), "confirmations_remaining": str(required_confirmations)}
            execution = ExecutionResult(ExecutionStatus.NOT_RUN, VerificationResult(VerificationStatus.NOT_RUN, "Waiting for confirmation of this specific action"), "Confirmation required", metadata)
            warning = self._confirmation_warning(intent.name, required_confirmations)
            return CommandResult(intent, policy, execution, f"{warning} Confirm this action with ID {confirmation_id} within {int(self._confirmation_ttl)} seconds")
        executor = self._executors.get(intent.name)
        if executor is None:
            executor = UnavailableExecutor()
        execution = executor.execute(intent)
        return CommandResult(intent, policy, execution, execution.detail)

    def _confirm(self, confirmation_id: str) -> CommandResult:
        with self._pending_lock:
            self._purge_expired_locked()
            pending = self._pending.pop(confirmation_id, None)
        if pending is None:
            policy = PolicyResult(PolicyDecision.DENY, 0, ConfirmationKind.NEVER, "Confirmation is missing, expired, mismatched, or already used")
            return CommandResult(None, policy, self._blocked(policy.reason), "That confirmation is no longer valid")
        policy = self._policy.validate(pending.intent)
        if policy.decision != PolicyDecision.REQUIRE_CONFIRMATION:
            return CommandResult(pending.intent, policy, self._blocked("Pending action no longer requires confirmation"), "The action could not be confirmed")
        confirmed_count = pending.confirmations_received + 1
        if confirmed_count < pending.confirmations_required:
            next_id = secrets.token_hex(16)
            updated = _PendingAction(pending.intent, pending.expires_at, pending.confirmations_required, confirmed_count)
            with self._pending_lock:
                self._pending[next_id] = updated
            remaining = pending.confirmations_required - confirmed_count
            metadata = {"confirmation_id": next_id, "expires_in_seconds": str(max(0, int(pending.expires_at - time.monotonic()))), "confirmations_remaining": str(remaining)}
            execution = ExecutionResult(ExecutionStatus.NOT_RUN, VerificationResult(VerificationStatus.NOT_RUN, "An additional independent confirmation is required"), "Additional confirmation required", metadata)
            return CommandResult(pending.intent, policy, execution, f"Confirm this same action again with ID {next_id}")
        executor = self._executors.get(pending.intent.name)
        if executor is None:
            executor = UnavailableExecutor()
        confirmed_execute = getattr(executor, "execute_confirmed", None)
        if confirmed_execute is not None:
            grant = _issue_confirmation_grant(confirmation_id, pending.intent)
            execution = confirmed_execute(pending.intent, grant)
        else:
            execution = executor.execute(pending.intent)
        return CommandResult(pending.intent, policy, execution, execution.detail)

    def _cancel_pending(self, confirmation_id: str) -> CommandResult:
        with self._pending_lock:
            self._purge_expired_locked()
            pending = self._pending.pop(confirmation_id, None)
        if pending is None:
            policy = PolicyResult(PolicyDecision.DENY, 0, ConfirmationKind.NEVER, "Pending action is missing or expired")
            return CommandResult(None, policy, self._blocked(policy.reason), "There is no matching pending action")
        policy = PolicyResult(PolicyDecision.ALLOW, 0, ConfirmationKind.NONE, "Pending action cancelled")
        execution = self._not_run("Pending action cancelled before execution")
        return CommandResult(pending.intent, policy, execution, "Cancelled")

    def _purge_expired_locked(self) -> None:
        now = time.monotonic()
        expired = [key for key, value in self._pending.items() if value.expires_at <= now]
        for key in expired:
            self._pending.pop(key, None)

    @staticmethod
    def _confirmation_warning(intent_name: IntentName, required_confirmations: int) -> str:
        warning = {
            IntentName.LOCK_COMPUTER: "This will lock the computer.",
            IntentName.SLEEP_COMPUTER: "This will put the computer to sleep.",
            IntentName.RESTART_COMPUTER: "After confirmation, restart is scheduled with a 60-second grace period; say cancel shutdown to cancel.",
            IntentName.SHUTDOWN_COMPUTER: "After confirmation, shutdown is scheduled with a 60-second grace period; say cancel shutdown to cancel.",
            IntentName.BLUETOOTH_DISABLE: "Turning Bluetooth off may disconnect Bluetooth devices.",
            IntentName.WIFI_DISABLE: "Turning Wi-Fi off may cut network connectivity.",
        }.get(intent_name, "This system operation requires confirmation.")
        if required_confirmations == 2:
            warning += " Two separate confirmations are required."
        return warning

    @staticmethod
    def _not_run(detail: str) -> ExecutionResult:
        return ExecutionResult(ExecutionStatus.NOT_RUN, VerificationResult(VerificationStatus.NOT_RUN, detail), detail)

    @staticmethod
    def _blocked(detail: str) -> ExecutionResult:
        return ExecutionResult(ExecutionStatus.BLOCKED, VerificationResult(VerificationStatus.NOT_RUN, detail), detail)


@dataclass(frozen=True)
class _PendingAction:
    intent: Intent
    expires_at: float
    confirmations_required: int = 1
    confirmations_received: int = 0
