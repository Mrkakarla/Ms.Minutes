"""Fixed-path Windows system controls with honest result verification."""

from __future__ import annotations

import ctypes
from threading import Event, Thread
from ctypes import wintypes
from typing import Callable

from app.commands.schema import ConfirmationGrant, ExecutionResult, ExecutionStatus, Intent, IntentName, VerificationResult, VerificationStatus
from app.system_controls.radios import NativeWindowsBluetoothRadioBackend, NativeWindowsWifiRadioBackend, RadioOperationFailed, RadioUnavailable

_AUTO_WIFI_BACKEND = object()
_AUTO_BLUETOOTH_BACKEND = object()


class WindowsSystemControlExecutor:
    """Use native APIs and fixed targets; never accept shell command strings."""

    SETTINGS_URIS = {
        IntentName.OPEN_SETTINGS: "ms-settings:",
        IntentName.BLUETOOTH_SETTINGS: "ms-settings:bluetooth",
        IntentName.WIFI_SETTINGS: "ms-settings:network-wifi",
    }
    CONFIRM_REQUIRED = frozenset({
        IntentName.LOCK_COMPUTER,
        IntentName.SLEEP_COMPUTER,
        IntentName.RESTART_COMPUTER,
        IntentName.SHUTDOWN_COMPUTER,
        IntentName.BLUETOOTH_ENABLE,
        IntentName.BLUETOOTH_DISABLE,
        IntentName.WIFI_ENABLE,
        IntentName.WIFI_DISABLE,
    })
    SHUTDOWN_GRACE_SECONDS = 60

    RADIO_TIMEOUT_SECONDS = 5.0

    def __init__(self, *, volume_backend=None, shell_execute: Callable[[str], int] | None = None, user32=None, powrprof=None, power_backend=None, wifi_backend=_AUTO_WIFI_BACKEND, bluetooth_backend=_AUTO_BLUETOOTH_BACKEND) -> None:
        self._volume = volume_backend or CoreAudioVolumeBackend()
        self._shell_execute = shell_execute or self._default_shell_execute
        self._user32 = user32 or ctypes.windll.user32
        self._powrprof = powrprof or ctypes.windll.powrprof
        self._power = power_backend or Win32PowerBackend()
        if wifi_backend is _AUTO_WIFI_BACKEND:
            try:
                wifi_backend = NativeWindowsWifiRadioBackend()
            except (OSError, AttributeError):
                wifi_backend = None
        self._wifi = wifi_backend
        if bluetooth_backend is _AUTO_BLUETOOTH_BACKEND:
            try:
                bluetooth_backend = NativeWindowsBluetoothRadioBackend()
            except (ImportError, OSError, AttributeError):
                bluetooth_backend = None
        self._bluetooth = bluetooth_backend
        self._set_signature(self._user32, "LockWorkStation", [], ctypes.c_int)
        self._set_signature(self._powrprof, "SetSuspendState", [ctypes.c_int, ctypes.c_int, ctypes.c_int], ctypes.c_int)

    def execute(self, intent: Intent) -> ExecutionResult:
        if intent.name in self.CONFIRM_REQUIRED:
            return self._blocked("This operation requires an action-bound confirmation")
        return self._execute_approved(intent)

    def preflight(self, intent: Intent) -> ExecutionResult | None:
        if intent.name == IntentName.BLUETOOTH_STATUS:
            if self._bluetooth is None:
                return self._unavailable("Windows Bluetooth radio projection is unavailable")
            try:
                self._run_radio_call(self._bluetooth.get_bluetooth_status)
            except RadioUnavailable as exc:
                return self._unavailable(str(exc))
            except TimeoutError:
                return self._failed("Windows Bluetooth status query timed out")
            except Exception as exc:
                return self._failed(f"Windows Bluetooth status query failed: {type(exc).__name__}")
        if intent.name in {IntentName.BLUETOOTH_ENABLE, IntentName.BLUETOOTH_DISABLE}:
            return self._unavailable("Bluetooth radio control is not implemented")
        if intent.name in {IntentName.WIFI_STATUS, IntentName.WIFI_ENABLE, IntentName.WIFI_DISABLE}:
            if self._wifi is None:
                return self._unavailable("Windows WLAN API is unavailable")
            try:
                if intent.name == IntentName.WIFI_STATUS:
                    self._run_radio_call(self._wifi.get_wifi_status)
                else:
                    self._run_radio_call(self._wifi.get_wifi_enabled)
            except RadioUnavailable as exc:
                return self._unavailable(str(exc))
            except TimeoutError:
                return self._failed("Windows WLAN status query timed out")
            except Exception as exc:
                return self._failed(f"Windows WLAN status query failed: {type(exc).__name__}")
        return None

    def execute_confirmed(self, intent: Intent, grant: ConfirmationGrant) -> ExecutionResult:
        if intent.name not in self.CONFIRM_REQUIRED or not isinstance(grant, ConfirmationGrant) or not grant.matches(intent):
            return self._blocked("A valid confirmation is required for this operation")
        return self._execute_approved(intent)

    def _execute_approved(self, intent: Intent) -> ExecutionResult:
        expected_parameters = {"percentage"} if intent.name == IntentName.SET_VOLUME else set()
        if set(intent.parameters) != expected_parameters:
            return self._blocked("System-control parameters do not match the fixed command schema")
        handlers = {
            IntentName.VOLUME_UP: lambda: self._volume_step(up=True),
            IntentName.VOLUME_DOWN: lambda: self._volume_step(up=False),
            IntentName.SET_VOLUME: lambda: self._set_volume(intent),
            IntentName.MUTE: lambda: self._set_mute(True),
            IntentName.UNMUTE: lambda: self._set_mute(False),
            IntentName.LOCK_COMPUTER: self._lock,
            IntentName.SLEEP_COMPUTER: self._sleep,
            IntentName.RESTART_COMPUTER: lambda: self._schedule_power(reboot=True),
            IntentName.SHUTDOWN_COMPUTER: lambda: self._schedule_power(reboot=False),
            IntentName.CANCEL_SHUTDOWN: self._cancel_shutdown,
            IntentName.OPEN_SETTINGS: lambda: self._open_fixed_target(self.SETTINGS_URIS[IntentName.OPEN_SETTINGS]),
            IntentName.OPEN_TASK_MANAGER: lambda: self._open_fixed_target("taskmgr.exe"),
            IntentName.BLUETOOTH_SETTINGS: lambda: self._open_fixed_target(self.SETTINGS_URIS[IntentName.BLUETOOTH_SETTINGS]),
            IntentName.WIFI_SETTINGS: lambda: self._open_fixed_target(self.SETTINGS_URIS[IntentName.WIFI_SETTINGS]),
            IntentName.BLUETOOTH_STATUS: self._bluetooth_status,
            IntentName.BLUETOOTH_ENABLE: lambda: self._unavailable("Bluetooth radio control requires a verified Windows radio API adapter"),
            IntentName.BLUETOOTH_DISABLE: lambda: self._unavailable("Bluetooth radio control requires a verified Windows radio API adapter"),
            IntentName.WIFI_STATUS: self._wifi_status,
            IntentName.WIFI_ENABLE: lambda: self._set_wifi(True),
            IntentName.WIFI_DISABLE: lambda: self._set_wifi(False),
        }
        handler = handlers.get(intent.name)
        return handler() if handler else self._blocked("Unsupported system-control intent")

    def _wifi_status(self) -> ExecutionResult:
        if self._wifi is None:
            return self._unavailable("Windows WLAN API is unavailable")
        try:
            interfaces = self._run_radio_call(self._wifi.get_wifi_status)
            connected = any(interface["state"] == "connected" for interface in interfaces)
            data = tuple(interfaces)
            return ExecutionResult(ExecutionStatus.COMPLETED, VerificationResult(VerificationStatus.VERIFIED, "Wi-Fi interface connection state read back; radio enabled state is not exposed"), "Wi-Fi interface status read", {"connected": str(connected).lower(), "interface_count": str(len(interfaces))}, data)
        except RadioUnavailable as exc:
            return self._unavailable(str(exc))
        except TimeoutError:
            return self._failed("Windows WLAN status query timed out")
        except Exception as exc:
            return self._failed(f"Windows WLAN status query failed: {type(exc).__name__}")

    def _bluetooth_status(self) -> ExecutionResult:
        if self._bluetooth is None:
            return self._unavailable("Windows Bluetooth radio projection is unavailable")
        try:
            radios = self._run_radio_call(self._bluetooth.get_bluetooth_status)
            states = tuple(radio.get("state") for radio in radios if isinstance(radio, dict))
            if not radios or len(states) != len(radios) or any(state not in {"on", "off", "disabled"} for state in states):
                return self._unavailable("Windows could not determine Bluetooth radio state")
            return ExecutionResult(
                ExecutionStatus.COMPLETED,
                VerificationResult(VerificationStatus.VERIFIED, "Bluetooth radio state read back from Windows"),
                f"Bluetooth radio states: {', '.join(states)}",
                {"radio_count": str(len(radios))},
                tuple(radios),
            )
        except RadioUnavailable as exc:
            return self._unavailable(str(exc))
        except TimeoutError:
            return self._failed("Windows Bluetooth status query timed out; state is unknown")
        except Exception as exc:
            return self._failed(f"Windows Bluetooth status query failed: {type(exc).__name__}")

    def _set_wifi(self, enabled: bool) -> ExecutionResult:
        if self._wifi is None:
            return self._unavailable("Windows WLAN API is unavailable")
        try:
            actual = self._run_radio_call(self._wifi.set_wifi_enabled, enabled)
            return self._verified("Wi-Fi radio state changed and read back", {"enabled": str(actual).lower()}, actual == enabled)
        except RadioUnavailable as exc:
            return self._unavailable(str(exc))
        except TimeoutError:
            return self._failed("Windows WLAN radio change timed out; state is unknown")
        except RadioOperationFailed as exc:
            return self._failed(str(exc))
        except Exception as exc:
            return self._failed(f"Windows WLAN radio change failed: {type(exc).__name__}")

    def _run_radio_call(self, callback: Callable, *args):
        completed = Event()
        output = {}

        def invoke() -> None:
            try:
                output["value"] = callback(*args)
            except Exception as exc:
                output["error"] = exc
            finally:
                completed.set()

        worker = Thread(target=invoke, name="siri-radio-operation", daemon=True)
        worker.start()
        if not completed.wait(self.RADIO_TIMEOUT_SECONDS):
            raise TimeoutError("WLAN operation exceeded its bounded wait")
        if "error" in output:
            raise output["error"]
        return output.get("value")

    def _volume_step(self, *, up: bool) -> ExecutionResult:
        try:
            before = self._volume.get_level()
            target = min(1.0, before + 0.05) if up else max(0.0, before - 0.05)
            self._volume.set_level(target)
            actual = self._volume.get_level()
            return self._verified("Volume updated and read back", {"percentage": str(round(actual * 100))}, abs(actual - target) <= 0.02)
        except Exception as exc:
            return self._failed(f"Volume operation failed: {type(exc).__name__}")

    def _set_volume(self, intent: Intent) -> ExecutionResult:
        try:
            percentage_text = intent.parameters["percentage"]
            if not percentage_text.isdecimal():
                return self._blocked("Volume percentage must be an integer from 0 to 100")
            percentage = int(percentage_text)
            if not 0 <= percentage <= 100:
                return self._blocked("Volume percentage must be an integer from 0 to 100")
            self._volume.set_level(percentage / 100)
            actual = self._volume.get_level()
            return self._verified("Volume set and read back", {"percentage": str(round(actual * 100))}, abs(actual - percentage / 100) <= 0.02)
        except Exception as exc:
            return self._failed(f"Volume operation failed: {type(exc).__name__}")

    def _set_mute(self, muted: bool) -> ExecutionResult:
        try:
            self._volume.set_mute(muted)
            actual = self._volume.get_mute()
            return self._verified("Mute state read back", {"muted": str(actual).lower()}, actual == muted)
        except Exception as exc:
            return self._failed(f"Mute operation failed: {type(exc).__name__}")

    def _lock(self) -> ExecutionResult:
        if not self._user32.LockWorkStation():
            return self._failed("LockWorkStation request failed")
        return self._requested("Windows accepted the lock request; locked state cannot be read back")

    def _sleep(self) -> ExecutionResult:
        if not self._powrprof.SetSuspendState(False, False, False):
            return self._failed("SetSuspendState request failed")
        return self._requested("Windows accepted the sleep request; sleep state cannot be read back")

    def _schedule_power(self, *, reboot: bool) -> ExecutionResult:
        operation = "restart" if reboot else "shutdown"
        try:
            accepted = self._power.schedule_shutdown(reboot=reboot, delay_seconds=self.SHUTDOWN_GRACE_SECONDS)
        except Exception as exc:
            return self._failed(f"{operation.title()} request failed: {type(exc).__name__}")
        if not accepted:
            return self._failed(f"{operation.title()} request failed")
        return self._requested(f"{operation.title()} requested in {self.SHUTDOWN_GRACE_SECONDS} seconds. Say cancel shutdown to cancel.", {"grace_seconds": str(self.SHUTDOWN_GRACE_SECONDS)})

    def _cancel_shutdown(self) -> ExecutionResult:
        try:
            accepted = self._power.cancel_shutdown()
        except Exception as exc:
            return self._failed(f"Cancel shutdown request failed: {type(exc).__name__}")
        if not accepted:
            return self._failed("No pending shutdown was cancelled")
        return self._requested("Windows accepted the cancellation request; cancellation state cannot be independently read back")

    def _open_fixed_target(self, target: str) -> ExecutionResult:
        result = self._shell_execute(target)
        if result <= 32:
            return self._failed(f"Windows rejected the fixed target ({result})")
        return self._requested(f"Windows accepted the request to open {target}", {"target": target})

    @staticmethod
    def _default_shell_execute(target: str) -> int:
        function = ctypes.windll.shell32.ShellExecuteW
        function.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int]
        function.restype = ctypes.c_void_p
        return int(function(None, "open", target, None, None, 1) or 0)

    @staticmethod
    def _set_signature(library, name: str, argument_types: list, result_type) -> None:
        try:
            function = getattr(library, name)
            function.argtypes = argument_types
            function.restype = result_type
        except (AttributeError, TypeError):
            pass

    @staticmethod
    def _verified(detail: str, metadata: dict[str, str], verified: bool) -> ExecutionResult:
        status = VerificationStatus.VERIFIED if verified else VerificationStatus.FAILED
        execution = ExecutionStatus.COMPLETED if verified else ExecutionStatus.FAILED
        return ExecutionResult(execution, VerificationResult(status, detail), detail, metadata)

    @staticmethod
    def _requested(detail: str, metadata: dict[str, str] | None = None) -> ExecutionResult:
        return ExecutionResult(ExecutionStatus.COMPLETED, VerificationResult(VerificationStatus.NOT_RUN, detail), detail, metadata or {})

    @staticmethod
    def _failed(detail: str) -> ExecutionResult:
        return ExecutionResult(ExecutionStatus.FAILED, VerificationResult(VerificationStatus.FAILED, detail), detail)

    @staticmethod
    def _blocked(detail: str) -> ExecutionResult:
        return ExecutionResult(ExecutionStatus.BLOCKED, VerificationResult(VerificationStatus.NOT_RUN, detail), detail)

    @staticmethod
    def _unavailable(detail: str) -> ExecutionResult:
        return ExecutionResult(ExecutionStatus.UNAVAILABLE, VerificationResult(VerificationStatus.NOT_RUN, detail), detail)


class CoreAudioVolumeBackend:
    """pycaw backend for the default Windows render endpoint."""

    def __init__(self) -> None:
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        device = AudioUtilities.GetSpeakers()
        self._endpoint = getattr(device, "EndpointVolume", None)
        if self._endpoint is None:
            from comtypes import CLSCTX_ALL, POINTER, cast
            self._endpoint = cast(device.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume))

    def get_level(self) -> float:
        return float(self._endpoint.GetMasterVolumeLevelScalar())

    def set_level(self, level: float) -> None:
        self._endpoint.SetMasterVolumeLevelScalar(max(0.0, min(level, 1.0)), None)

    def get_mute(self) -> bool:
        return bool(self._endpoint.GetMute())

    def set_mute(self, muted: bool) -> None:
        self._endpoint.SetMute(1 if muted else 0, None)


class Win32PowerBackend:
    """Native InitiateSystemShutdownEx and AbortSystemShutdown with scoped privilege."""

    TOKEN_QUERY = 0x0008
    TOKEN_ADJUST_PRIVILEGES = 0x0020
    SE_PRIVILEGE_ENABLED = 0x00000002
    ERROR_NOT_ALL_ASSIGNED = 1300
    SHUTDOWN_REASON = 0x80000000 | 0x00040000

    def __init__(self, advapi32=None, kernel32=None) -> None:
        self._advapi = advapi32 or ctypes.windll.advapi32
        self._kernel = kernel32 or ctypes.windll.kernel32
        self._set_signature(self._advapi, "InitiateSystemShutdownExW", [ctypes.c_wchar_p, ctypes.c_wchar_p, wintypes.DWORD, ctypes.c_int, ctypes.c_int, wintypes.DWORD], ctypes.c_int)
        self._set_signature(self._advapi, "AbortSystemShutdownW", [ctypes.c_wchar_p], ctypes.c_int)
        self._set_signature(self._advapi, "OpenProcessToken", [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)], ctypes.c_int)
        self._set_signature(self._advapi, "LookupPrivilegeValueW", [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_void_p], ctypes.c_int)
        self._set_signature(self._advapi, "AdjustTokenPrivileges", [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p], ctypes.c_int)
        self._set_signature(self._kernel, "GetCurrentProcess", [], wintypes.HANDLE)
        self._set_signature(self._kernel, "SetLastError", [wintypes.DWORD], None)
        self._set_signature(self._kernel, "GetLastError", [], wintypes.DWORD)
        self._set_signature(self._kernel, "CloseHandle", [wintypes.HANDLE], ctypes.c_int)

    @staticmethod
    def _set_signature(library, name: str, argument_types: list, result_type) -> None:
        try:
            function = getattr(library, name)
            function.argtypes = argument_types
            function.restype = result_type
        except (AttributeError, TypeError):
            pass

    def schedule_shutdown(self, *, reboot: bool, delay_seconds: int) -> bool:
        if not 30 <= delay_seconds <= 60:
            raise ValueError("shutdown grace must be between 30 and 60 seconds")
        def initiate() -> bool:
            return bool(self._advapi.InitiateSystemShutdownExW(None, "Requested by Siri", delay_seconds, False, reboot, self.SHUTDOWN_REASON))
        return self._with_shutdown_privilege(initiate)

    def cancel_shutdown(self) -> bool:
        return self._with_shutdown_privilege(lambda: bool(self._advapi.AbortSystemShutdownW(None)))

    def _with_shutdown_privilege(self, operation: Callable[[], bool]) -> bool:
        class LUID(ctypes.Structure):
            _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]

        class LUID_AND_ATTRIBUTES(ctypes.Structure):
            _fields_ = [("Luid", LUID), ("Attributes", wintypes.DWORD)]

        class TOKEN_PRIVILEGES(ctypes.Structure):
            _fields_ = [("PrivilegeCount", wintypes.DWORD), ("Privileges", LUID_AND_ATTRIBUTES * 1)]

        token = wintypes.HANDLE()
        process = self._kernel.GetCurrentProcess()
        if not self._advapi.OpenProcessToken(process, self.TOKEN_QUERY | self.TOKEN_ADJUST_PRIVILEGES, ctypes.byref(token)):
            return False
        previous = TOKEN_PRIVILEGES()
        returned = wintypes.DWORD()
        try:
            luid = LUID()
            if not self._advapi.LookupPrivilegeValueW(None, "SeShutdownPrivilege", ctypes.byref(luid)):
                return False
            enabled = TOKEN_PRIVILEGES()
            enabled.PrivilegeCount = 1
            enabled.Privileges[0].Luid = luid
            enabled.Privileges[0].Attributes = self.SE_PRIVILEGE_ENABLED
            self._kernel.SetLastError(0)
            if not self._advapi.AdjustTokenPrivileges(token, False, ctypes.byref(enabled), ctypes.sizeof(previous), ctypes.byref(previous), ctypes.byref(returned)):
                return False
            if self._kernel.GetLastError() == self.ERROR_NOT_ALL_ASSIGNED:
                return False
            return operation()
        finally:
            if returned.value:
                self._advapi.AdjustTokenPrivileges(token, False, ctypes.byref(previous), 0, None, None)
            self._kernel.CloseHandle(token)
