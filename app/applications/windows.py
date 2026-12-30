"""Strict Windows application discovery and launch executors."""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import subprocess
from typing import Callable, Iterable

from app.commands.schema import ExecutionResult, ExecutionStatus, Intent, IntentName, VerificationResult, VerificationStatus


@dataclass(frozen=True)
class ApplicationTarget:
    name: str
    executable: Path


class WindowsApplicationDiscovery:
    """Discover only approved executable locations; never search arbitrary PATH entries."""

    def __init__(self, roots: Iterable[Path] | None = None) -> None:
        self._roots = tuple(roots or self._default_roots())

    def discover(self, application: str) -> ApplicationTarget | None:
        if application.casefold() != "edge":
            return None
        for root in self._roots:
            candidate = root / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            try:
                resolved_root = root.resolve(strict=True)
                resolved_candidate = candidate.resolve(strict=True)
                resolved_candidate.relative_to(resolved_root)
            except (OSError, ValueError):
                continue
            if resolved_candidate.is_file() and resolved_candidate.name.casefold() == "msedge.exe":
                return ApplicationTarget("edge", resolved_candidate)
        return None

    @staticmethod
    def _default_roots() -> tuple[Path, ...]:
        roots = []
        for environment_name in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
            value = os.environ.get(environment_name)
            if value:
                roots.append(Path(value))
        return tuple(roots)


class WindowsApplicationExecutor:
    """Launch the approved target without shell parsing or caller-provided arguments."""

    def __init__(self, discovery: WindowsApplicationDiscovery | None = None, popen: Callable[..., object] = subprocess.Popen) -> None:
        self._discovery = discovery or WindowsApplicationDiscovery()
        self._popen = popen

    def execute(self, intent: Intent) -> ExecutionResult:
        if intent.name != IntentName.OPEN_APPLICATION or set(intent.parameters) != {"application"}:
            return self._blocked("Only the catalogued Edge application intent is accepted")
        application = intent.parameters["application"].casefold()
        target = self._discovery.discover(application)
        if target is None:
            return self._failed("Approved Edge executable was not found")
        try:
            flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0
            process = self._popen([str(target.executable)], shell=False, close_fds=True, creationflags=flags)
        except (OSError, ValueError) as exc:
            return self._failed(f"Edge launch failed: {type(exc).__name__}")
        process_id = getattr(process, "pid", "unknown")
        return ExecutionResult(
            ExecutionStatus.COMPLETED,
            VerificationResult(VerificationStatus.VERIFIED, f"Created Edge process {process_id}"),
            "Edge launch requested",
        )

    @staticmethod
    def _failed(detail: str) -> ExecutionResult:
        return ExecutionResult(ExecutionStatus.FAILED, VerificationResult(VerificationStatus.FAILED, detail), detail)

    @staticmethod
    def _blocked(detail: str) -> ExecutionResult:
        return ExecutionResult(ExecutionStatus.BLOCKED, VerificationResult(VerificationStatus.NOT_RUN, detail), detail)
