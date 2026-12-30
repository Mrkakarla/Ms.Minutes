"""Native Windows WLAN radio status and software-radio controls."""

from __future__ import annotations

import asyncio
import ctypes
from ctypes import wintypes
from importlib import import_module


WLAN_INTF_OPCODE_RADIO_STATE = 3
DOT11_RADIO_STATE_OFF = 0
DOT11_RADIO_STATE_ON = 1
DOT11_RADIO_STATE_UNKNOWN = 2


class RadioUnavailable(RuntimeError):
    """The Windows WLAN API or a usable radio is unavailable."""


class RadioOperationFailed(RuntimeError):
    """Windows rejected a radio operation or readback did not match."""


class NativeWindowsBluetoothRadioBackend:
    """Read Bluetooth radio states through the optional Python/WinRT projection."""

    def __init__(self, radio_api=None) -> None:
        if radio_api is None:
            radio_api = import_module("winrt.windows.devices.radios")
        self._api = radio_api

    def get_bluetooth_status(self) -> tuple[dict[str, str], ...]:
        try:
            radios = asyncio.run(self._api.Radio.get_radios_async())
        except PermissionError as exc:
            raise RadioUnavailable("Windows denied access to Bluetooth radio enumeration") from exc
        except Exception as exc:
            raise RadioOperationFailed("Windows Bluetooth radio enumeration failed") from exc

        try:
            bluetooth_radios = tuple(
                radio for radio in radios
                if radio.kind == self._api.RadioKind.BLUETOOTH
            )
        except Exception as exc:
            raise RadioOperationFailed("Windows returned invalid Bluetooth radio data") from exc
        if not bluetooth_radios:
            raise RadioUnavailable("Windows reports no Bluetooth radios")

        results = []
        for radio in bluetooth_radios:
            try:
                state = self._parse_state(radio.state)
            except RadioUnavailable:
                raise
            except Exception as exc:
                raise RadioOperationFailed("Windows Bluetooth radio state could not be read") from exc
            results.append({"state": state})
        return tuple(results)

    def _parse_state(self, state) -> str:
        radio_state = self._api.RadioState
        known_states = {
            radio_state.ON: "on",
            radio_state.OFF: "off",
            radio_state.DISABLED: "disabled",
        }
        if state in known_states:
            return known_states[state]
        if state == radio_state.NOT_PRESENT:
            raise RadioUnavailable("Windows reports no present Bluetooth radio")
        raise RadioUnavailable("Windows could not determine Bluetooth radio state")


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class WLAN_INTERFACE_INFO(ctypes.Structure):
    _fields_ = [("InterfaceGuid", GUID), ("Description", wintypes.WCHAR * 256), ("State", wintypes.DWORD)]


class WLAN_INTERFACE_INFO_LIST(ctypes.Structure):
    _fields_ = [("NumberOfItems", wintypes.DWORD), ("Index", wintypes.DWORD), ("InterfaceInfo", WLAN_INTERFACE_INFO * 1)]


class WLAN_PHY_RADIO_STATE(ctypes.Structure):
    _fields_ = [("PhyIndex", wintypes.DWORD), ("SoftwareRadioState", wintypes.DWORD), ("HardwareRadioState", wintypes.DWORD)]


class WLAN_RADIO_STATE(ctypes.Structure):
    _fields_ = [("NumberOfPhys", wintypes.DWORD), ("PhyRadioState", WLAN_PHY_RADIO_STATE * 1)]


class NativeWindowsWifiRadioBackend:
    """Query/toggle only the WLAN software radio state, then verify by readback."""

    CLIENT_VERSION = 2
    WLAN_INTERFACE_STATE_CONNECTED = 1
    WLAN_INTERFACE_STATE_DISCONNECTED = 4
    INTERFACE_STATES = {
        0: "not_ready",
        1: "connected",
        2: "ad_hoc",
        3: "disconnecting",
        4: "disconnected",
        5: "associating",
        6: "discovering",
        7: "authenticating",
    }

    def __init__(self, wlanapi=None) -> None:
        self._api = wlanapi or ctypes.WinDLL("wlanapi.dll", use_last_error=True)
        self._set_signature("WlanOpenHandle", [wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(wintypes.HANDLE)], wintypes.DWORD)
        self._set_signature("WlanCloseHandle", [wintypes.HANDLE, ctypes.c_void_p], wintypes.DWORD)
        self._set_signature("WlanEnumInterfaces", [wintypes.HANDLE, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)], wintypes.DWORD)
        self._set_signature("WlanQueryInterface", [wintypes.HANDLE, ctypes.POINTER(GUID), wintypes.DWORD, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.DWORD)], wintypes.DWORD)
        self._set_signature("WlanSetInterface", [wintypes.HANDLE, ctypes.POINTER(GUID), wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p], wintypes.DWORD)
        self._set_signature("WlanFreeMemory", [ctypes.c_void_p], None)

    def get_wifi_enabled(self) -> bool:
        with self._client() as handle:
            interface_ptr = self._enumerate(handle)
            try:
                interfaces = self._interfaces(interface_ptr)
                if not interfaces:
                    raise RadioUnavailable("Windows reports no WLAN interfaces")
                states = []
                for interface in interfaces:
                    states.extend(self._query_radio_states(handle, interface.InterfaceGuid))
                if not states or any(soft == DOT11_RADIO_STATE_UNKNOWN or hard == DOT11_RADIO_STATE_UNKNOWN for _, soft, hard in states):
                    raise RadioUnavailable("Windows could not determine WLAN radio state")
                return any(soft == DOT11_RADIO_STATE_ON and hard == DOT11_RADIO_STATE_ON for _, soft, hard in states)
            finally:
                self._api.WlanFreeMemory(interface_ptr)

    def get_wifi_status(self) -> tuple[dict[str, str], ...]:
        """Return connection state only; it does not infer a radio switch state."""
        with self._client() as handle:
            interface_ptr = self._enumerate(handle)
            try:
                interfaces = self._interfaces(interface_ptr)
                if not interfaces:
                    raise RadioUnavailable("Windows reports no WLAN interfaces")
                return tuple({"description": interface.Description, "state": self.INTERFACE_STATES.get(int(interface.State), "unknown")} for interface in interfaces)
            finally:
                self._api.WlanFreeMemory(interface_ptr)

    def set_wifi_enabled(self, enabled: bool) -> bool:
        desired = DOT11_RADIO_STATE_ON if enabled else DOT11_RADIO_STATE_OFF
        with self._client() as handle:
            interface_ptr = self._enumerate(handle)
            try:
                interfaces = self._interfaces(interface_ptr)
                if not interfaces:
                    raise RadioUnavailable("Windows reports no WLAN interfaces")
                changed = 0
                for interface in interfaces:
                    states = self._query_radio_states(handle, interface.InterfaceGuid)
                    self._set_interface_radio_state(handle, interface.InterfaceGuid, states, desired)
                    changed += 1
                if not changed:
                    raise RadioUnavailable("No WLAN radio could be controlled")
            finally:
                self._api.WlanFreeMemory(interface_ptr)
        actual = self.get_wifi_enabled()
        if actual != enabled:
            raise RadioOperationFailed("WLAN radio readback did not match the requested state")
        return actual

    def _set_interface_radio_state(self, handle, interface_guid: GUID, states, desired: int) -> None:
        buffer_size = ctypes.sizeof(wintypes.DWORD) + len(states) * ctypes.sizeof(WLAN_PHY_RADIO_STATE)
        buffer = ctypes.create_string_buffer(buffer_size)
        count_ptr = ctypes.cast(buffer, ctypes.POINTER(wintypes.DWORD))
        count_ptr[0] = len(states)
        entries = ctypes.cast(ctypes.addressof(buffer) + ctypes.sizeof(wintypes.DWORD), ctypes.POINTER(WLAN_PHY_RADIO_STATE))
        for index, (phy_index, _software, hardware) in enumerate(states):
            entries[index].PhyIndex = phy_index
            entries[index].SoftwareRadioState = desired
            entries[index].HardwareRadioState = hardware
        status = self._api.WlanSetInterface(handle, ctypes.byref(interface_guid), WLAN_INTF_OPCODE_RADIO_STATE, buffer_size, buffer, None)
        if status != 0:
            raise RadioOperationFailed(f"WlanSetInterface failed with Windows error {status}")

    def _query_radio_states(self, handle, interface_guid: GUID):
        data_size = wintypes.DWORD()
        data = ctypes.c_void_p()
        opcode_value = wintypes.DWORD()
        status = self._api.WlanQueryInterface(handle, ctypes.byref(interface_guid), WLAN_INTF_OPCODE_RADIO_STATE, None, ctypes.byref(data_size), ctypes.byref(data), ctypes.byref(opcode_value))
        if status != 0:
            if status in {5, 1168, 1314}:
                raise RadioUnavailable(f"WlanQueryInterface is unavailable or not permitted ({status})")
            raise RadioOperationFailed(f"WlanQueryInterface failed with Windows error {status}")
        try:
            state = ctypes.cast(data, ctypes.POINTER(WLAN_RADIO_STATE)).contents
            if state.NumberOfPhys == 0:
                raise RadioUnavailable("WLAN interface has no physical radios")
            entries = ctypes.cast(data.value + WLAN_RADIO_STATE.PhyRadioState.offset, ctypes.POINTER(WLAN_PHY_RADIO_STATE))
            return tuple((entries[index].PhyIndex, entries[index].SoftwareRadioState, entries[index].HardwareRadioState) for index in range(state.NumberOfPhys))
        finally:
            self._api.WlanFreeMemory(data)

    def _enumerate(self, handle):
        interfaces = ctypes.c_void_p()
        status = self._api.WlanEnumInterfaces(handle, None, ctypes.byref(interfaces))
        if status != 0:
            if status in {5, 1062, 1168, 1314}:
                raise RadioUnavailable(f"WlanEnumInterfaces unavailable or not permitted ({status})")
            raise RadioOperationFailed(f"WlanEnumInterfaces failed with Windows error {status}")
        return interfaces

    @staticmethod
    def _interfaces(interface_ptr):
        header = ctypes.cast(interface_ptr, ctypes.POINTER(WLAN_INTERFACE_INFO_LIST)).contents
        if header.NumberOfItems == 0:
            return ()
        entries = ctypes.cast(interface_ptr.value + WLAN_INTERFACE_INFO_LIST.InterfaceInfo.offset, ctypes.POINTER(WLAN_INTERFACE_INFO))
        return tuple(entries[index] for index in range(header.NumberOfItems))

    class _ClientHandle:
        def __init__(self, api, handle) -> None:
            self.api = api
            self.handle = handle
        def __enter__(self):
            return self.handle
        def __exit__(self, _type, _value, _traceback):
            self.api.WlanCloseHandle(self.handle, None)

    def _client(self):
        negotiated = wintypes.DWORD()
        handle = wintypes.HANDLE()
        status = self._api.WlanOpenHandle(self.CLIENT_VERSION, None, ctypes.byref(negotiated), ctypes.byref(handle))
        if status != 0:
            if status in {5, 1062, 1314}:
                raise RadioUnavailable(f"WLAN service unavailable or not permitted ({status})")
            raise RadioOperationFailed(f"WlanOpenHandle failed with Windows error {status}")
        return self._ClientHandle(self._api, handle)

    def _set_signature(self, name: str, argument_types: list, result_type) -> None:
        try:
            function = getattr(self._api, name)
            function.argtypes = argument_types
            function.restype = result_type
        except (AttributeError, TypeError):
            pass
