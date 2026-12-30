import unittest
from unittest.mock import Mock
import time
import ctypes
from ctypes import wintypes

from app.commands.router import CommandService
from app.commands.parser import DeterministicParser
from app.commands.schema import ConfirmationGrant, ExecutionResult, ExecutionStatus, InputSource, Intent, IntentName, PolicyDecision, VerificationResult, VerificationStatus, _issue_confirmation_grant
from app.security.policy import PolicyValidator
from app.system_controls.windows import WindowsSystemControlExecutor, Win32PowerBackend
from app.system_controls.radios import RadioOperationFailed, RadioUnavailable


class FakeVolume:
    def __init__(self) -> None:
        self.level = 0.5
        self.muted = False

    def get_level(self):
        return self.level

    def set_level(self, level):
        self.level = level

    def get_mute(self):
        return self.muted

    def set_mute(self, muted):
        self.muted = muted


class FakePower:
    def __init__(self, accepted=True):
        self.accepted = accepted
        self.scheduled = []

    def schedule_shutdown(self, *, reboot, delay_seconds):
        self.scheduled.append((reboot, delay_seconds))
        return self.accepted

    def cancel_shutdown(self):
        return self.accepted


class FakeWifi:
    def __init__(self, enabled=True):
        self.enabled = enabled
        self.fail_read = None
        self.fail_write = None
    def get_wifi_enabled(self):
        if self.fail_read:
            raise self.fail_read
        return self.enabled
    def get_wifi_status(self):
        if self.fail_read:
            raise self.fail_read
        return ({"description": "Test Wi-Fi", "state": "connected" if self.enabled else "disconnected"},)
    def set_wifi_enabled(self, enabled):
        if self.fail_write:
            raise self.fail_write
        self.enabled = enabled
        return self.get_wifi_enabled()


def confirmation_grant(intent, confirmation_id="a" * 32):
    return _issue_confirmation_grant(confirmation_id, intent)


class SystemControlTests(unittest.TestCase):
    def test_parser_maps_every_phase9_command(self) -> None:
        phrases = {
            "volume up": IntentName.VOLUME_UP,
            "volume down": IntentName.VOLUME_DOWN,
            "set volume to 50%": IntentName.SET_VOLUME,
            "mute": IntentName.MUTE,
            "unmute": IntentName.UNMUTE,
            "lock computer": IntentName.LOCK_COMPUTER,
            "sleep computer": IntentName.SLEEP_COMPUTER,
            "restart computer": IntentName.RESTART_COMPUTER,
            "shutdown computer": IntentName.SHUTDOWN_COMPUTER,
            "cancel shutdown": IntentName.CANCEL_SHUTDOWN,
            "open settings": IntentName.OPEN_SETTINGS,
            "open task manager": IntentName.OPEN_TASK_MANAGER,
            "bluetooth status": IntentName.BLUETOOTH_STATUS,
            "open bluetooth settings": IntentName.BLUETOOTH_SETTINGS,
            "turn bluetooth on": IntentName.BLUETOOTH_ENABLE,
            "turn bluetooth off": IntentName.BLUETOOTH_DISABLE,
            "wifi status": IntentName.WIFI_STATUS,
            "open wifi settings": IntentName.WIFI_SETTINGS,
            "turn wifi on": IntentName.WIFI_ENABLE,
            "turn wifi off": IntentName.WIFI_DISABLE,
        }
        parser = DeterministicParser()
        for phrase, expected in phrases.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(parser.parse(phrase).name, expected)

    def test_volume_and_mute_are_verified_with_readback(self) -> None:
        volume = FakeVolume()
        executor = WindowsApplicationExecutor = WindowsSystemControlExecutor(volume_backend=volume)
        set_result = executor.execute(Intent(IntentName.SET_VOLUME, {"percentage": "75"}))
        self.assertEqual(set_result.status, ExecutionStatus.COMPLETED)
        self.assertEqual(set_result.verification.status, VerificationStatus.VERIFIED)
        mute_result = executor.execute(Intent(IntentName.MUTE))
        self.assertEqual(mute_result.status, ExecutionStatus.COMPLETED)
        self.assertTrue(volume.muted)

    def test_dangerous_power_operations_require_confirmation(self) -> None:
        expected = {
            IntentName.LOCK_COMPUTER: (2, "SINGLE"),
            IntentName.SLEEP_COMPUTER: (2, "SINGLE"),
            IntentName.RESTART_COMPUTER: (3, "SINGLE"),
            IntentName.SHUTDOWN_COMPUTER: (3, "SINGLE"),
            IntentName.BLUETOOTH_ENABLE: (2, "SINGLE"),
            IntentName.BLUETOOTH_DISABLE: (2, "SINGLE"),
            IntentName.WIFI_ENABLE: (2, "SINGLE"),
            IntentName.WIFI_DISABLE: (2, "SINGLE"),
        }
        for name, (risk, confirmation) in expected.items():
            policy = PolicyValidator().validate(Intent(name))
            self.assertEqual(policy.decision, PolicyDecision.REQUIRE_CONFIRMATION)
            self.assertEqual(int(policy.risk), risk)
            self.assertEqual(policy.confirmation.value, confirmation)

    def test_low_risk_controls_do_not_require_confirmation(self) -> None:
        for name in (IntentName.VOLUME_UP, IntentName.VOLUME_DOWN, IntentName.SET_VOLUME, IntentName.MUTE, IntentName.UNMUTE, IntentName.CANCEL_SHUTDOWN, IntentName.OPEN_SETTINGS, IntentName.OPEN_TASK_MANAGER, IntentName.BLUETOOTH_STATUS, IntentName.BLUETOOTH_SETTINGS, IntentName.WIFI_STATUS, IntentName.WIFI_SETTINGS):
            intent = Intent(name, {"percentage": "50"} if name == IntentName.SET_VOLUME else {})
            with self.subTest(name=name):
                self.assertEqual(PolicyValidator().validate(intent).decision, PolicyDecision.ALLOW)

    def test_radio_disable_confirmation_warns_about_connectivity(self) -> None:
        wifi = CommandService().handle("turn wifi off")
        bluetooth = CommandService().handle("turn bluetooth off")
        self.assertIn("may cut network connectivity", wifi.user_message)
        self.assertIn("may disconnect Bluetooth devices", bluetooth.user_message)

    def test_command_service_exposes_action_bound_confirmation(self) -> None:
        recorder = Mock()
        recorder.preflight = None
        recorder.execute_confirmed.return_value = ExecutionResult(
            ExecutionStatus.COMPLETED,
            VerificationResult(VerificationStatus.NOT_RUN, "request accepted"),
            "Restart requested",
        )
        service = CommandService(executors={IntentName.RESTART_COMPUTER: recorder})
        pending = service.handle("restart computer")
        self.assertEqual(pending.policy.decision, PolicyDecision.REQUIRE_CONFIRMATION)
        confirmation_id = pending.execution.metadata["confirmation_id"]
        self.assertEqual(len(confirmation_id), 32)
        self.assertIn("60-second grace period", pending.user_message)
        self.assertIn("cancel shutdown", pending.user_message)
        self.assertEqual(service.handle("yes").execution.status, ExecutionStatus.NOT_RUN)
        confirmed = service.handle(f"confirm {confirmation_id}")
        self.assertEqual(confirmed.execution.status, ExecutionStatus.COMPLETED)
        recorder.execute_confirmed.assert_called_once()

    def test_pending_confirmation_can_be_cancelled_by_its_id(self) -> None:
        service = CommandService(confirmation_ttl_seconds=1)
        pending = service.handle("sleep computer")
        confirmation_id = pending.execution.metadata["confirmation_id"]
        cancelled = service.handle(f"cancel pending {confirmation_id}")
        self.assertEqual(cancelled.execution.status, ExecutionStatus.NOT_RUN)
        self.assertEqual(cancelled.execution.detail, "Pending action cancelled before execution")
        self.assertEqual(service.handle(f"confirm {confirmation_id}").execution.status, ExecutionStatus.BLOCKED)

    def test_double_confirmation_policy_needs_two_distinct_tokens(self) -> None:
        service = CommandService(confirmation_ttl_seconds=2)
        pending = service.handle("permanently delete C:\\Users\\Public\\example.txt")
        first_id = pending.execution.metadata["confirmation_id"]
        first_confirmation = service.handle(f"confirm {first_id}")
        self.assertEqual(first_confirmation.execution.status, ExecutionStatus.NOT_RUN)
        self.assertEqual(first_confirmation.execution.metadata["confirmations_remaining"], "1")
        second_id = first_confirmation.execution.metadata["confirmation_id"]
        second_confirmation = service.handle(f"confirm {second_id}")
        self.assertEqual(second_confirmation.execution.status, ExecutionStatus.UNAVAILABLE)

    def test_unsupported_radio_controls_fail_closed(self) -> None:
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), wifi_backend=None)
        for name in (IntentName.BLUETOOTH_STATUS, IntentName.BLUETOOTH_ENABLE, IntentName.BLUETOOTH_DISABLE, IntentName.WIFI_STATUS, IntentName.WIFI_ENABLE, IntentName.WIFI_DISABLE):
            intent = Intent(name)
            result = executor.execute_confirmed(intent, confirmation_grant(intent)) if name in executor.CONFIRM_REQUIRED else executor.execute(intent)
            self.assertEqual(result.status, ExecutionStatus.UNAVAILABLE)
            self.assertEqual(result.verification.status, VerificationStatus.NOT_RUN)

    def test_unavailable_radio_toggle_fails_before_confirmation(self) -> None:
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume())
        service = CommandService(executors={IntentName.WIFI_DISABLE: executor})
        result = service.handle("turn wifi off")
        self.assertEqual(result.execution.status, ExecutionStatus.UNAVAILABLE)
        self.assertNotIn("confirmation_id", result.execution.metadata)

    def test_wifi_native_status_and_confirmed_state_change_are_read_back(self) -> None:
        wifi = FakeWifi(enabled=True)
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), wifi_backend=wifi)
        service = CommandService(executors={IntentName.WIFI_STATUS: executor, IntentName.WIFI_DISABLE: executor})
        status = service.handle("wifi status")
        self.assertEqual(status.execution.verification.status, VerificationStatus.VERIFIED)
        self.assertEqual(status.execution.metadata["connected"], "true")
        pending = service.handle("turn wifi off")
        confirmed = service.handle(f"confirm {pending.execution.metadata['confirmation_id']}")
        self.assertEqual(confirmed.execution.verification.status, VerificationStatus.VERIFIED)
        self.assertEqual(confirmed.execution.metadata["enabled"], "false")

    def test_wifi_permission_failure_and_missing_adapter_fail_closed(self) -> None:
        denied = FakeWifi()
        denied.fail_read = RadioUnavailable("WLAN access denied")
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), wifi_backend=denied)
        result = CommandService(executors={IntentName.WIFI_STATUS: executor}).handle("wifi status")
        self.assertEqual(result.execution.status, ExecutionStatus.UNAVAILABLE)
        no_adapter = WindowsSystemControlExecutor(volume_backend=FakeVolume(), wifi_backend=None)
        result = CommandService(executors={IntentName.WIFI_STATUS: no_adapter}).handle("wifi status")
        self.assertEqual(result.execution.status, ExecutionStatus.UNAVAILABLE)

    def test_bluetooth_status_uses_command_service_and_reports_verified_state(self) -> None:
        class FakeBluetooth:
            def __init__(self):
                self.calls = 0
            def get_bluetooth_status(self):
                self.calls += 1
                return ({"state": "on"},)

        bluetooth = FakeBluetooth()
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), bluetooth_backend=bluetooth)
        result = CommandService(executors={IntentName.BLUETOOTH_STATUS: executor}).handle("bluetooth status")
        self.assertEqual(result.execution.status, ExecutionStatus.COMPLETED)
        self.assertEqual(result.execution.verification.status, VerificationStatus.VERIFIED)
        self.assertEqual(result.execution.data, ({"state": "on"},))
        self.assertIn("on", result.user_message)
        self.assertGreaterEqual(bluetooth.calls, 1)

    def test_bluetooth_status_permission_denial_is_not_reported_as_radio_state(self) -> None:
        class DeniedBluetooth:
            def get_bluetooth_status(self):
                raise RadioUnavailable("Windows denied access to Bluetooth radio enumeration")

        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), bluetooth_backend=DeniedBluetooth())
        result = CommandService(executors={IntentName.BLUETOOTH_STATUS: executor}).handle("bluetooth status")
        self.assertEqual(result.execution.status, ExecutionStatus.UNAVAILABLE)
        self.assertEqual(result.execution.verification.status, VerificationStatus.NOT_RUN)
        self.assertIsNone(result.execution.data)

    def test_bluetooth_status_rejects_empty_or_unknown_adapter_readback(self) -> None:
        class FakeBluetooth:
            def __init__(self, radios):
                self.radios = radios
            def get_bluetooth_status(self):
                return self.radios

        for radios in ((), ({"state": "unknown"},)):
            with self.subTest(radios=radios):
                executor = WindowsSystemControlExecutor(
                    volume_backend=FakeVolume(),
                    bluetooth_backend=FakeBluetooth(radios),
                )
                result = CommandService(executors={IntentName.BLUETOOTH_STATUS: executor}).handle("bluetooth status")
                self.assertEqual(result.execution.status, ExecutionStatus.UNAVAILABLE)
                self.assertEqual(result.execution.verification.status, VerificationStatus.NOT_RUN)
                self.assertIsNone(result.execution.data)

    def test_wifi_write_failure_and_readback_mismatch_fail(self) -> None:
        wifi = FakeWifi()
        wifi.fail_write = RadioOperationFailed("driver rejected radio change")
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), wifi_backend=wifi)
        result = executor.execute_confirmed(Intent(IntentName.WIFI_DISABLE), confirmation_grant(Intent(IntentName.WIFI_DISABLE)))
        self.assertEqual(result.status, ExecutionStatus.FAILED)
        self.assertEqual(result.verification.status, VerificationStatus.FAILED)

    def test_wifi_timeout_returns_failure_without_blocking_caller(self) -> None:
        import time as clock

        class HungWifi:
            def get_wifi_status(self):
                clock.sleep(0.1)
                return ({"description": "Test Wi-Fi", "state": "connected"},)
            def get_wifi_enabled(self):
                clock.sleep(0.1)
                return True
            def set_wifi_enabled(self, enabled):
                clock.sleep(0.1)
                return enabled

        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), wifi_backend=HungWifi())
        executor.RADIO_TIMEOUT_SECONDS = 0.01
        started = clock.monotonic()
        result = CommandService(executors={IntentName.WIFI_STATUS: executor}).handle("wifi status")
        self.assertLess(clock.monotonic() - started, 0.08)
        self.assertEqual(result.execution.status, ExecutionStatus.FAILED)
        self.assertIn("timed out", result.execution.detail)

    def test_fixed_settings_and_task_manager_targets_use_shell_execute_adapter(self) -> None:
        shell = Mock(return_value=33)
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), shell_execute=shell)
        self.assertEqual(executor.execute(Intent(IntentName.OPEN_SETTINGS)).status, ExecutionStatus.COMPLETED)
        self.assertEqual(executor.execute(Intent(IntentName.OPEN_TASK_MANAGER)).status, ExecutionStatus.COMPLETED)
        self.assertEqual([call.args[0] for call in shell.call_args_list], ["ms-settings:", "taskmgr.exe"])

    def test_all_fixed_settings_targets(self) -> None:
        shell = Mock(return_value=33)
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), shell_execute=shell)
        for name in (IntentName.OPEN_SETTINGS, IntentName.BLUETOOTH_SETTINGS, IntentName.WIFI_SETTINGS):
            self.assertEqual(executor.execute(Intent(name)).status, ExecutionStatus.COMPLETED)
        self.assertEqual([call.args[0] for call in shell.call_args_list], ["ms-settings:", "ms-settings:bluetooth", "ms-settings:network-wifi"])

    def test_all_volume_operations_success_and_readback(self) -> None:
        volume = FakeVolume()
        executor = WindowsSystemControlExecutor(volume_backend=volume)
        for name in (IntentName.VOLUME_UP, IntentName.VOLUME_DOWN, IntentName.MUTE, IntentName.UNMUTE):
            result = executor.execute(Intent(name))
            self.assertEqual(result.status, ExecutionStatus.COMPLETED)
            self.assertEqual(result.verification.status, VerificationStatus.VERIFIED)
        result = executor.execute(Intent(IntentName.SET_VOLUME, {"percentage": "73"}))
        self.assertEqual(result.metadata["percentage"], "73")

    def test_volume_and_fixed_target_failures_are_reported(self) -> None:
        class BrokenVolume(FakeVolume):
            def set_level(self, _level):
                raise OSError("audio endpoint unavailable")
        executor = WindowsSystemControlExecutor(volume_backend=BrokenVolume(), shell_execute=lambda _target: 31)
        volume_result = executor.execute(Intent(IntentName.SET_VOLUME, {"percentage": "20"}))
        settings_result = executor.execute(Intent(IntentName.OPEN_SETTINGS))
        self.assertEqual(volume_result.status, ExecutionStatus.FAILED)
        self.assertEqual(settings_result.status, ExecutionStatus.FAILED)

    def test_power_and_lock_api_failures_are_reported(self) -> None:
        user32 = Mock()
        user32.LockWorkStation.return_value = 0
        powrprof = Mock()
        powrprof.SetSuspendState.return_value = 0
        power = FakePower(accepted=False)
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), user32=user32, powrprof=powrprof, power_backend=power)
        for name, token in ((IntentName.LOCK_COMPUTER, "a"), (IntentName.SLEEP_COMPUTER, "b"), (IntentName.RESTART_COMPUTER, "c"), (IntentName.SHUTDOWN_COMPUTER, "d")):
            intent = Intent(name)
            self.assertEqual(executor.execute_confirmed(intent, confirmation_grant(intent, token * 32)).status, ExecutionStatus.FAILED)
        self.assertEqual(executor.execute(Intent(IntentName.CANCEL_SHUTDOWN)).status, ExecutionStatus.FAILED)

    def test_native_power_requests_include_grace_and_report_requested(self) -> None:
        power = FakePower()
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), power_backend=power)
        intent = Intent(IntentName.RESTART_COMPUTER)
        result = executor.execute_confirmed(intent, confirmation_grant(intent))
        self.assertEqual(result.verification.status, VerificationStatus.NOT_RUN)
        self.assertIn("60 seconds", result.detail)
        self.assertIn("cancel shutdown", result.detail)
        self.assertEqual(power.scheduled, [(True, 60)])

    def test_win32_power_backend_uses_native_shutdown_api_and_restores_privilege(self) -> None:
        class FakeKernel:
            def __init__(self):
                self.last_error = 0
                self.closed = 0
            def GetCurrentProcess(self): return 1
            def SetLastError(self, value): self.last_error = value
            def GetLastError(self): return self.last_error
            def CloseHandle(self, _handle): self.closed += 1

        class FakeAdvapi:
            def __init__(self):
                self.shutdown_calls = []
                self.adjust_calls = 0
            def OpenProcessToken(self, _process, _rights, token_ptr):
                ctypes.cast(token_ptr, ctypes.POINTER(wintypes.HANDLE))[0] = wintypes.HANDLE(7)
                return 1
            def LookupPrivilegeValueW(self, _system, _name, luid_ptr):
                class LUID(ctypes.Structure):
                    _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]
                ctypes.cast(luid_ptr, ctypes.POINTER(LUID))[0].LowPart = 4
                return 1
            def AdjustTokenPrivileges(self, _token, _disable, _new_state, _length, _previous, returned):
                self.adjust_calls += 1
                if returned:
                    ctypes.cast(returned, ctypes.POINTER(wintypes.DWORD))[0] = wintypes.DWORD(16)
                return 1
            def InitiateSystemShutdownExW(self, *args):
                self.shutdown_calls.append(args)
                return 1
            def AbortSystemShutdownW(self, _machine): return 1

        kernel = FakeKernel()
        advapi = FakeAdvapi()
        backend = Win32PowerBackend(advapi32=advapi, kernel32=kernel)
        self.assertTrue(backend.schedule_shutdown(reboot=True, delay_seconds=60))
        call = advapi.shutdown_calls[0]
        self.assertEqual(call[2], 60)
        self.assertFalse(call[3])
        self.assertTrue(call[4])
        self.assertEqual(kernel.closed, 1)
        self.assertEqual(advapi.adjust_calls, 2)
        self.assertTrue(backend.cancel_shutdown())

    def test_extra_parameters_are_blocked(self) -> None:
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume())
        result = executor.execute(Intent(IntentName.MUTE, {"command": "unsafe"}))
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)

    def test_confirmation_grant_for_another_intent_is_blocked(self) -> None:
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), power_backend=FakePower())
        shutdown = Intent(IntentName.SHUTDOWN_COMPUTER)
        restart = Intent(IntentName.RESTART_COMPUTER)
        result = executor.execute_confirmed(shutdown, confirmation_grant(restart))
        self.assertEqual(result.status, ExecutionStatus.BLOCKED)

    def test_caller_constructed_confirmation_grant_is_not_authoritative(self) -> None:
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), power_backend=FakePower())
        intent = Intent(IntentName.RESTART_COMPUTER)
        forged = ConfirmationGrant("a" * 32, intent.name, intent.parameters)
        self.assertEqual(executor.execute_confirmed(intent, forged).status, ExecutionStatus.BLOCKED)

    def test_power_api_calls_are_isolated_and_structured(self) -> None:
        user32 = Mock()
        user32.LockWorkStation.return_value = 1
        user32.ExitWindowsEx.return_value = 1
        powrprof = Mock()
        powrprof.SetSuspendState.return_value = 1
        power = FakePower()
        executor = WindowsSystemControlExecutor(volume_backend=FakeVolume(), user32=user32, powrprof=powrprof, power_backend=power)
        self.assertEqual(executor.execute(Intent(IntentName.LOCK_COMPUTER)).status, ExecutionStatus.BLOCKED)
        lock_intent = Intent(IntentName.LOCK_COMPUTER)
        lock = executor.execute_confirmed(lock_intent, confirmation_grant(lock_intent))
        self.assertEqual(lock.status, ExecutionStatus.COMPLETED)
        self.assertEqual(lock.verification.status, VerificationStatus.NOT_RUN)
        self.assertEqual(executor.execute(Intent(IntentName.CANCEL_SHUTDOWN)).status, ExecutionStatus.COMPLETED)
        sleep_intent = Intent(IntentName.SLEEP_COMPUTER)
        sleep = executor.execute_confirmed(sleep_intent, confirmation_grant(sleep_intent, "b" * 32))
        self.assertEqual(sleep.status, ExecutionStatus.COMPLETED)
        self.assertEqual(sleep.verification.status, VerificationStatus.NOT_RUN)
        restart_intent = Intent(IntentName.RESTART_COMPUTER)
        shutdown_intent = Intent(IntentName.SHUTDOWN_COMPUTER)
        restart = executor.execute_confirmed(restart_intent, confirmation_grant(restart_intent, "c" * 32))
        shutdown = executor.execute_confirmed(shutdown_intent, confirmation_grant(shutdown_intent, "d" * 32))
        self.assertEqual(restart.metadata["grace_seconds"], "60")
        self.assertIn("cancel shutdown", restart.detail)
        self.assertIn((True, 60), power.scheduled)
        self.assertIn((False, 60), power.scheduled)

    def test_confirmation_is_bound_expiring_single_use_and_not_bare_yes(self) -> None:
        class ConfirmedRecorder:
            def __init__(self):
                self.actions = []

            def execute(self, intent):
                raise AssertionError("dangerous action must only use confirmed route")

            def execute_confirmed(self, intent, grant):
                self.actions.append((intent.name, grant.confirmation_id))
                from app.commands.schema import ExecutionResult, VerificationResult
                return ExecutionResult(ExecutionStatus.COMPLETED, VerificationResult(VerificationStatus.NOT_RUN, "request accepted"), "requested")

        recorder = ConfirmedRecorder()
        service = CommandService(executors={IntentName.RESTART_COMPUTER: recorder}, confirmation_ttl_seconds=1)
        pending = service.handle("restart computer")
        token = pending.execution.metadata["confirmation_id"]
        self.assertEqual(pending.policy.decision, PolicyDecision.REQUIRE_CONFIRMATION)
        self.assertEqual(service.handle("yes").execution.status, ExecutionStatus.NOT_RUN)
        confirmed = service.handle(f"confirm {token}")
        self.assertEqual(confirmed.execution.status, ExecutionStatus.COMPLETED)
        self.assertEqual(recorder.actions[0][0], IntentName.RESTART_COMPUTER)
        self.assertEqual(service.handle(f"confirm {token}").execution.status, ExecutionStatus.BLOCKED)

    def test_expired_confirmation_and_wrong_id_never_execute(self) -> None:
        class Recorder:
            def __init__(self):
                self.calls = 0
            def execute_confirmed(self, intent, grant):
                self.calls += 1
                from app.commands.schema import ExecutionResult, VerificationResult
                return ExecutionResult(ExecutionStatus.COMPLETED, VerificationResult(VerificationStatus.NOT_RUN, "requested"), "requested")

        recorder = Recorder()
        service = CommandService(executors={IntentName.SHUTDOWN_COMPUTER: recorder}, confirmation_ttl_seconds=0.01)
        pending = service.handle("shutdown computer")
        wrong = service.handle("confirm " + "0" * 32)
        self.assertEqual(wrong.execution.status, ExecutionStatus.BLOCKED)
        time.sleep(0.02)
        expired = service.handle("confirm " + pending.execution.metadata["confirmation_id"])
        self.assertEqual(expired.execution.status, ExecutionStatus.BLOCKED)
        self.assertEqual(recorder.calls, 0)

    def test_volume_input_invalid_values_are_blocked_by_policy(self) -> None:
        for value in ("-1", "101", "10.5", "1;shutdown"):
            with self.subTest(value=value):
                result = CommandService().handle("set volume to " + value)
                self.assertIn(result.policy.decision, (PolicyDecision.ASK_CLARIFICATION, PolicyDecision.DENY))


if __name__ == "__main__":
    unittest.main()
