"""Typed data contracts for routing, policy, execution, and verification."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, IntEnum
from types import MappingProxyType
from typing import Mapping


class IntentName(str, Enum):
    OPEN_APPLICATION = "OPEN_APPLICATION"
    SET_TIMER = "SET_TIMER"
    CANCEL_TIMER = "CANCEL_TIMER"
    SHOW_TIMERS = "SHOW_TIMERS"
    TIMER_REMAINING = "TIMER_REMAINING"
    PAUSE_TIMER = "PAUSE_TIMER"
    RESUME_TIMER = "RESUME_TIMER"
    VOLUME_UP = "VOLUME_UP"
    VOLUME_DOWN = "VOLUME_DOWN"
    SET_VOLUME = "SET_VOLUME"
    MUTE = "MUTE"
    UNMUTE = "UNMUTE"
    LOCK_COMPUTER = "LOCK_COMPUTER"
    SLEEP_COMPUTER = "SLEEP_COMPUTER"
    RESTART_COMPUTER = "RESTART_COMPUTER"
    SHUTDOWN_COMPUTER = "SHUTDOWN_COMPUTER"
    CANCEL_SHUTDOWN = "CANCEL_SHUTDOWN"
    OPEN_SETTINGS = "OPEN_SETTINGS"
    OPEN_TASK_MANAGER = "OPEN_TASK_MANAGER"
    BLUETOOTH_STATUS = "BLUETOOTH_STATUS"
    BLUETOOTH_SETTINGS = "BLUETOOTH_SETTINGS"
    BLUETOOTH_ENABLE = "BLUETOOTH_ENABLE"
    BLUETOOTH_DISABLE = "BLUETOOTH_DISABLE"
    WIFI_STATUS = "WIFI_STATUS"
    WIFI_SETTINGS = "WIFI_SETTINGS"
    WIFI_ENABLE = "WIFI_ENABLE"
    WIFI_DISABLE = "WIFI_DISABLE"
    CONFIRM_ACTION = "CONFIRM_ACTION"
    CANCEL_PENDING_ACTION = "CANCEL_PENDING_ACTION"
    DELETE_PERMANENT = "DELETE_PERMANENT"
    EMERGENCY_STOP = "EMERGENCY_STOP"


class InputSource(str, Enum):
    TRANSCRIPT = "TRANSCRIPT"
    UI = "UI"
    MODEL_PROPOSAL = "MODEL_PROPOSAL"


class RiskLevel(IntEnum):
    SAFE = 0
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


class ConfirmationKind(str, Enum):
    NONE = "NONE"
    SINGLE = "SINGLE"
    DOUBLE = "DOUBLE"
    NEVER = "NEVER"


class PolicyDecision(str, Enum):
    ALLOW = "ALLOW"
    ASK_CLARIFICATION = "ASK_CLARIFICATION"
    REQUIRE_CONFIRMATION = "REQUIRE_CONFIRMATION"
    DENY = "DENY"


class ExecutionStatus(str, Enum):
    NOT_RUN = "NOT_RUN"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    UNAVAILABLE = "UNAVAILABLE"
    BLOCKED = "BLOCKED"


class VerificationStatus(str, Enum):
    NOT_RUN = "NOT_RUN"
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True)
class Intent:
    name: IntentName
    parameters: Mapping[str, str] = field(default_factory=dict)
    source: InputSource = InputSource.TRANSCRIPT
    confidence: float = 1.0
    raw_text: str = field(default="", repr=False)

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("intent confidence must be between 0 and 1")
        object.__setattr__(self, "parameters", MappingProxyType(dict(self.parameters)))


_CONFIRMATION_ISSUER = object()


@dataclass(frozen=True)
class ConfirmationGrant:
    confirmation_id: str
    intent_name: IntentName
    parameters: Mapping[str, str]
    _issuer: object = field(default=None, repr=False, compare=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "parameters", MappingProxyType(dict(self.parameters)))

    def matches(self, intent: Intent) -> bool:
        return self._issuer is _CONFIRMATION_ISSUER and self.intent_name == intent.name and dict(self.parameters) == dict(intent.parameters) and len(self.confirmation_id) == 32


def _issue_confirmation_grant(confirmation_id: str, intent: Intent) -> ConfirmationGrant:
    return ConfirmationGrant(confirmation_id, intent.name, intent.parameters, _CONFIRMATION_ISSUER)


@dataclass(frozen=True)
class PolicyResult:
    decision: PolicyDecision
    risk: RiskLevel
    confirmation: ConfirmationKind
    reason: str


@dataclass(frozen=True)
class VerificationResult:
    status: VerificationStatus
    detail: str


@dataclass(frozen=True)
class ExecutionResult:
    status: ExecutionStatus
    verification: VerificationResult
    detail: str
    metadata: Mapping[str, str] = field(default_factory=dict)
    data: object | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))


@dataclass(frozen=True)
class CommandResult:
    intent: Intent | None
    policy: PolicyResult
    execution: ExecutionResult
    user_message: str


@dataclass(frozen=True)
class CommandSpec:
    name: IntentName
    risk: RiskLevel
    confirmation: ConfirmationKind
    description: str
