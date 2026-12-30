import unittest
from threading import Event
from pathlib import Path
import tempfile
import time

from app.commands.schema import ExecutionStatus, IntentName
from app.timers.executor import TimerExecutor
from app.timers.manager import TimerManager, TimerRecord, TimerStatus, TimerDuration
from app.timers.notifications import TimerNotificationService
from app.timers.store import TimerStore
from app.timers.service import create_command_service


class TimerTests(unittest.TestCase):
    def test_duration_conversion_and_limits(self) -> None:
        self.assertEqual(TimerDuration.from_intent_parameters({"amount": "2", "unit": "minutes"}).seconds, 120)
        with self.assertRaises(ValueError):
            TimerDuration.from_intent_parameters({"amount": "0", "unit": "minutes"})
        with self.assertRaises(ValueError):
            TimerDuration.from_intent_parameters({"amount": "25", "unit": "hours"})

    def test_executor_schedules_structured_timer_result(self) -> None:
        manager = TimerManager()
        result = TimerExecutor(manager).execute(__import__("app.commands.schema", fromlist=["Intent"]).Intent(IntentName.SET_TIMER, {"amount": "1", "unit": "second"}))
        self.assertEqual(result.status, ExecutionStatus.COMPLETED)
        self.assertEqual(result.verification.status.value, "VERIFIED")
        self.assertIn("timer_id", result.metadata)
        manager.shutdown()

    def test_timer_fires_on_real_thread(self) -> None:
        fired = Event()
        records = []
        manager = TimerManager(lambda record: (records.append(record), fired.set()))
        record = manager.schedule(1)
        self.assertTrue(fired.wait(timeout=2))
        self.assertEqual(manager.get(record.timer_id).status, TimerStatus.FIRED)
        self.assertEqual(records[0].timer_id, record.timer_id)
        manager.shutdown()

    def test_cancel_prevents_callback(self) -> None:
        fired = Event()
        manager = TimerManager(fired.set)
        record = manager.schedule(1)
        cancelled = manager.cancel(record.timer_id)
        self.assertEqual(cancelled.status, TimerStatus.CANCELLED)
        self.assertFalse(fired.wait(timeout=1.2))
        manager.shutdown()

    def test_router_reaches_timer_executor_without_bypassing_policy(self) -> None:
        service, manager = create_command_service()
        result = service.handle("set a timer for 1 second")
        self.assertEqual(result.intent.name, IntentName.SET_TIMER)
        self.assertEqual(result.execution.status, ExecutionStatus.COMPLETED)
        manager.shutdown()

    def test_timer_executor_rejects_extra_parameters(self) -> None:
        from app.commands.schema import Intent
        manager = TimerManager()
        result = TimerExecutor(manager).execute(Intent(IntentName.SET_TIMER, {"amount": "1", "unit": "second", "command": "unsafe"}))
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)
        manager.shutdown()

    def test_multiple_timers_have_stable_ids_and_ambiguous_commands_fail(self) -> None:
        manager = TimerManager()
        first = manager.schedule(60)
        second = manager.schedule(60)
        self.assertNotEqual(first.timer_id, second.timer_id)
        self.assertIsNone(manager.cancel())
        manager.shutdown()

    def test_pause_resume_and_remaining_time(self) -> None:
        manager = TimerManager()
        record = manager.schedule(2)
        time.sleep(0.1)
        paused = manager.pause(record.timer_id)
        self.assertEqual(paused.status, TimerStatus.PAUSED)
        self.assertGreater(paused.remaining_seconds, 0)
        resumed = manager.resume(record.timer_id)
        self.assertEqual(resumed.status, TimerStatus.SCHEDULED)
        remaining = manager.remaining(record.timer_id)
        self.assertGreaterEqual(remaining.remaining_whole_seconds, 1)
        manager.cancel(record.timer_id)
        manager.shutdown()

    def test_persistence_restores_active_timer(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = TimerStore(Path(directory) / "timers.sqlite3")
            first_manager = TimerManager(store=store)
            record = first_manager.schedule(30)
            first_manager.shutdown()
            second_manager = TimerManager(store=store)
            restored = second_manager.get(record.timer_id)
            self.assertIsNotNone(restored)
            self.assertEqual(restored.status, TimerStatus.SCHEDULED)
            second_manager.cancel(record.timer_id)
            second_manager.shutdown()

    def test_command_forms_for_timer_queries_and_cancellation(self) -> None:
        service, manager = create_command_service()
        set_result = service.handle("set a timer for 30 seconds")
        timer_id = set_result.execution.metadata["timer_id"]
        show_result = service.handle("show my timers")
        self.assertEqual(show_result.intent.name, IntentName.SHOW_TIMERS)
        self.assertEqual(show_result.execution.status, ExecutionStatus.COMPLETED)
        remaining_result = service.handle("how much time is left",)
        self.assertEqual(remaining_result.intent.name, IntentName.TIMER_REMAINING)
        cancel_result = service.handle(f"cancel my timer {timer_id}")
        self.assertEqual(cancel_result.execution.status, ExecutionStatus.COMPLETED)
        manager.shutdown()

    def test_completion_notification_fanout_is_local(self) -> None:
        spoken = []
        desktop = []
        service = TimerNotificationService(spoken.append, lambda title, text: desktop.append((title, text)))
        record = TimerRecord("a" * 32, 1, time.time(), TimerStatus.FIRED, 0.0)
        service.notify_completed(record)
        self.assertEqual(len(spoken), 1)
        self.assertEqual(desktop[0][0], "Siri timer")


if __name__ == "__main__":
    unittest.main()
