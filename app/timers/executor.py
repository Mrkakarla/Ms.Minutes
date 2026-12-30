"""Typed timer commands behind the Phase 6 policy boundary."""

from app.commands.schema import ExecutionResult, ExecutionStatus, Intent, IntentName, VerificationResult, VerificationStatus
from app.timers.manager import TimerDuration, TimerManager, TimerRecord


class TimerExecutor:
    def __init__(self, manager: TimerManager) -> None:
        self._manager = manager

    def execute(self, intent: Intent) -> ExecutionResult:
        handlers = {
            IntentName.SET_TIMER: self._set,
            IntentName.CANCEL_TIMER: self._cancel,
            IntentName.SHOW_TIMERS: self._show,
            IntentName.TIMER_REMAINING: self._remaining,
            IntentName.PAUSE_TIMER: self._pause,
            IntentName.RESUME_TIMER: self._resume,
        }
        handler = handlers.get(intent.name)
        if handler is None:
            return self._blocked("Intent is not a timer operation")
        return handler(intent)

    def _set(self, intent: Intent) -> ExecutionResult:
        if set(intent.parameters) != {"amount", "unit"}:
            return self._blocked("SET_TIMER parameters are invalid")
        try:
            duration = TimerDuration.from_intent_parameters(dict(intent.parameters))
            record = self._manager.schedule(duration.seconds)
        except ValueError as exc:
            return self._failed(str(exc))
        return self._success("Timer scheduled", record, {"timer_id": record.timer_id, "duration_seconds": str(record.duration_seconds)})

    def _cancel(self, intent: Intent) -> ExecutionResult:
        if set(intent.parameters) - {"timer_id"}:
            return self._blocked("CANCEL_TIMER parameters are invalid")
        record = self._manager.cancel(intent.parameters.get("timer_id"))
        if record is None:
            return self._failed("No unambiguous active timer was found")
        if record.status.value != "CANCELLED":
            return self._failed("Timer is not active")
        return self._success("Timer cancelled", record, {"timer_id": record.timer_id})

    def _show(self, intent: Intent) -> ExecutionResult:
        if intent.parameters:
            return self._blocked("SHOW_TIMERS does not accept parameters")
        records = self._manager.active()
        data = tuple(self._view(record) for record in records)
        return ExecutionResult(ExecutionStatus.COMPLETED, VerificationResult(VerificationStatus.VERIFIED, "Active timers enumerated"), f"{len(data)} active timer(s)", {"count": str(len(data))}, data)

    def _remaining(self, intent: Intent) -> ExecutionResult:
        if set(intent.parameters) - {"timer_id"}:
            return self._blocked("TIMER_REMAINING parameters are invalid")
        record = self._manager.remaining(intent.parameters.get("timer_id"))
        if record is None:
            return self._failed("No unambiguous active timer was found")
        return self._success(f"{record.remaining_whole_seconds} seconds remaining", record, {"timer_id": record.timer_id, "remaining_seconds": str(record.remaining_whole_seconds)})

    def _pause(self, intent: Intent) -> ExecutionResult:
        if set(intent.parameters) - {"timer_id"}:
            return self._blocked("PAUSE_TIMER parameters are invalid")
        record = self._manager.pause(intent.parameters.get("timer_id"))
        if record is None or record.status.value != "PAUSED":
            return self._failed("No unambiguous scheduled timer was found")
        return self._success("Timer paused", record, {"timer_id": record.timer_id, "remaining_seconds": str(record.remaining_whole_seconds)})

    def _resume(self, intent: Intent) -> ExecutionResult:
        if set(intent.parameters) - {"timer_id"}:
            return self._blocked("RESUME_TIMER parameters are invalid")
        record = self._manager.resume(intent.parameters.get("timer_id"))
        if record is None or record.status.value != "SCHEDULED":
            return self._failed("No unambiguous paused timer was found")
        return self._success("Timer resumed", record, {"timer_id": record.timer_id})

    @staticmethod
    def _view(record: TimerRecord) -> dict[str, object]:
        return {"timer_id": record.timer_id, "status": record.status.value, "remaining_seconds": record.remaining_whole_seconds, "duration_seconds": record.duration_seconds, "label": record.label}

    @staticmethod
    def _success(detail: str, record: TimerRecord, metadata: dict[str, str]) -> ExecutionResult:
        return ExecutionResult(ExecutionStatus.COMPLETED, VerificationResult(VerificationStatus.VERIFIED, "Timer state verified"), detail, metadata, TimerExecutor._view(record))

    @staticmethod
    def _failed(detail: str) -> ExecutionResult:
        return ExecutionResult(ExecutionStatus.FAILED, VerificationResult(VerificationStatus.FAILED, detail), detail)

    @staticmethod
    def _blocked(detail: str) -> ExecutionResult:
        return ExecutionResult(ExecutionStatus.BLOCKED, VerificationResult(VerificationStatus.NOT_RUN, detail), detail)
