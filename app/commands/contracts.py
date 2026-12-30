"""Executor and verification interfaces with a safe no-op implementation."""

from __future__ import annotations

from typing import Protocol

from app.commands.schema import ExecutionResult, ExecutionStatus, Intent, VerificationResult, VerificationStatus


class Executor(Protocol):
    """An executor receives only policy-approved, typed intents."""

    def execute(self, intent: Intent) -> ExecutionResult: ...


class Verifier(Protocol):
    def verify(self, intent: Intent, execution: ExecutionResult) -> VerificationResult: ...


class UnavailableExecutor:
    """Phase 6 foundation executor: reports unavailable and performs no action."""

    def execute(self, _intent: Intent) -> ExecutionResult:
        return ExecutionResult(
            ExecutionStatus.UNAVAILABLE,
            VerificationResult(VerificationStatus.NOT_RUN, "No Phase 6 executor is installed"),
            "Executor unavailable until the owning later phase",
        )
