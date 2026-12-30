import ctypes
import unittest
from ctypes import wintypes
from types import SimpleNamespace

from app.system_controls.radios import (
    GUID,
    NativeWindowsBluetoothRadioBackend,
    NativeWindowsWifiRadioBackend,
    RadioOperationFailed,
    RadioUnavailable,
    WLAN_INTERFACE_INFO,
    WLAN_INTERFACE_INFO_LIST,
    WLAN_PHY_RADIO_STATE,
    WLAN_RADIO_STATE,
)


class FakeWlanApi:
    def __init__(self, *, enabled=True, number_of_phys=1, open_status=0, query_status=0, set_status=0, apply_set=True):
        self.enabled = enabled
        self.number_of_phys = number_of_phys
        self.open_status = open_status
        self.query_status = query_status
        self.set_status = set_status
        self.apply_set = apply_set
        self.buffers = []
        self.set_calls = 0
        self.closed = 0
        self.freed = 0

    def WlanOpenHandle(self, _version, _reserved, negotiated_ptr, handle_ptr):
        ctypes.cast(negotiated_ptr, ctypes.POINTER(wintypes.DWORD))[0] = wintypes.DWORD(2)
        ctypes.cast(handle_ptr, ctypes.POINTER(wintypes.HANDLE))[0] = wintypes.HANDLE(88)
        return self.open_status

    def WlanCloseHandle(self, _handle, _reserved):
        self.closed += 1
        return 0

    def WlanEnumInterfaces(self, _handle, _reserved, output_ptr):
        size = WLAN_INTERFACE_INFO_LIST.InterfaceInfo.offset + ctypes.sizeof(WLAN_INTERFACE_INFO)
        buffer = ctypes.create_string_buffer(size)
        info = ctypes.cast(buffer, ctypes.POINTER(WLAN_INTERFACE_INFO_LIST)).contents
        info.NumberOfItems = 1
        info.InterfaceInfo[0].InterfaceGuid.Data1 = 123
        info.InterfaceInfo[0].State = 1
        self.buffers.append(buffer)
        ctypes.cast(output_ptr, ctypes.POINTER(ctypes.c_void_p))[0] = ctypes.c_void_p(ctypes.addressof(buffer))
        return 0

    def WlanQueryInterface(self, _handle, _guid, _opcode, _reserved, size_ptr, data_ptr, opcode_ptr):
        if self.query_status:
            return self.query_status
        count = self.number_of_phys
        size = ctypes.sizeof(wintypes.DWORD) + count * ctypes.sizeof(WLAN_PHY_RADIO_STATE)
        buffer = ctypes.create_string_buffer(size)
        state = ctypes.cast(buffer, ctypes.POINTER(WLAN_RADIO_STATE)).contents
        state.NumberOfPhys = count
        entries = ctypes.cast(ctypes.addressof(buffer) + WLAN_RADIO_STATE.PhyRadioState.offset, ctypes.POINTER(WLAN_PHY_RADIO_STATE))
        for index in range(count):
            entries[index].PhyIndex = index
            entries[index].SoftwareRadioState = 1 if self.enabled else 0
            entries[index].HardwareRadioState = 1
        self.buffers.append(buffer)
        ctypes.cast(size_ptr, ctypes.POINTER(wintypes.DWORD))[0] = wintypes.DWORD(size)
        ctypes.cast(data_ptr, ctypes.POINTER(ctypes.c_void_p))[0] = ctypes.c_void_p(ctypes.addressof(buffer))
        ctypes.cast(opcode_ptr, ctypes.POINTER(wintypes.DWORD))[0] = wintypes.DWORD(2)
        return 0

    def WlanSetInterface(self, _handle, _guid, _opcode, _size, buffer, _reserved):
        self.set_calls += 1
        if self.set_status:
            return self.set_status
        if self.apply_set:
            count = ctypes.cast(buffer, ctypes.POINTER(wintypes.DWORD))[0]
            entries = ctypes.cast(ctypes.addressof(buffer) + WLAN_RADIO_STATE.PhyRadioState.offset, ctypes.POINTER(WLAN_PHY_RADIO_STATE))
            if count:
                self.enabled = entries[0].SoftwareRadioState == 1
        return 0

    def WlanFreeMemory(self, _pointer):
        self.freed += 1


class FakeWinRTRadioApi:
    def __init__(self, radios=(), *, enumeration_error=None):
        self.radios = radios
        self.enumeration_error = enumeration_error
        self.enumeration_calls = 0
        self.access_calls = 0
        self.radio_state = SimpleNamespace(ON=1, OFF=2, DISABLED=3, NOT_PRESENT=4, UNKNOWN=5)

        class FakeRadio:
            @staticmethod
            async def get_radios_async():
                api.enumeration_calls += 1
                if api.enumeration_error:
                    raise api.enumeration_error
                return api.radios

            @staticmethod
            async def request_access_async():
                api.access_calls += 1
                return "denied"

        api = self
        self.projection = SimpleNamespace(
            Radio=FakeRadio,
            RadioKind=SimpleNamespace(BLUETOOTH="bluetooth", WIFI="wifi"),
            RadioState=self.radio_state,
        )


class RadioAdapterTests(unittest.TestCase):
    def test_winrt_bluetooth_status_reads_only_enumerated_bluetooth_radio_states(self) -> None:
        api = FakeWinRTRadioApi([
            SimpleNamespace(kind="bluetooth", state=1),
            SimpleNamespace(kind="wifi", state=2),
        ])
        status = NativeWindowsBluetoothRadioBackend(api.projection).get_bluetooth_status()
        self.assertEqual(status, ({"state": "on"},))
        self.assertEqual(api.enumeration_calls, 1)
        self.assertEqual(api.access_calls, 0)

    def test_winrt_bluetooth_permission_denial_fails_closed(self) -> None:
        api = FakeWinRTRadioApi(enumeration_error=PermissionError("access denied"))
        with self.assertRaises(RadioUnavailable):
            NativeWindowsBluetoothRadioBackend(api.projection).get_bluetooth_status()
        self.assertEqual(api.access_calls, 0)

    def test_winrt_bluetooth_missing_hardware_fails_closed(self) -> None:
        api = FakeWinRTRadioApi([SimpleNamespace(kind="wifi", state=2)])
        with self.assertRaises(RadioUnavailable):
            NativeWindowsBluetoothRadioBackend(api.projection).get_bluetooth_status()

    def test_winrt_bluetooth_api_failures_are_reported(self) -> None:
        api = FakeWinRTRadioApi(enumeration_error=OSError("WinRT unavailable"))
        with self.assertRaises(RadioOperationFailed):
            NativeWindowsBluetoothRadioBackend(api.projection).get_bluetooth_status()

    def test_winrt_bluetooth_state_parsing_reports_known_states_and_rejects_unknown(self) -> None:
        api = FakeWinRTRadioApi([
            SimpleNamespace(kind="bluetooth", state=state)
            for state in (1, 2, 3)
        ])
        backend = NativeWindowsBluetoothRadioBackend(api.projection)
        self.assertEqual(
            backend.get_bluetooth_status(),
            ({"state": "on"}, {"state": "off"}, {"state": "disabled"}),
        )
        api.radios = [SimpleNamespace(kind="bluetooth", state=api.radio_state.UNKNOWN)]
        with self.assertRaises(RadioUnavailable):
            backend.get_bluetooth_status()

    def test_native_wlan_status_reads_actual_api_state(self) -> None:
        api = FakeWlanApi(enabled=True)
        self.assertTrue(NativeWindowsWifiRadioBackend(api).get_wifi_enabled())
        api.enabled = False
        self.assertFalse(NativeWindowsWifiRadioBackend(api).get_wifi_enabled())
        self.assertEqual(api.closed, 2)

    def test_native_wlan_connection_status_is_read_only(self) -> None:
        api = FakeWlanApi(enabled=True)
        interfaces = NativeWindowsWifiRadioBackend(api).get_wifi_status()
        self.assertEqual(interfaces[0]["state"], "connected")
        self.assertEqual(api.set_calls, 0)

    def test_native_wlan_toggle_sets_and_verifies_state(self) -> None:
        api = FakeWlanApi(enabled=True)
        backend = NativeWindowsWifiRadioBackend(api)
        self.assertFalse(backend.set_wifi_enabled(False))
        self.assertEqual(api.set_calls, 1)
        self.assertTrue(backend.set_wifi_enabled(True))

    def test_no_interfaces_or_no_radios_fail_closed(self) -> None:
        class EmptyInterfaces(FakeWlanApi):
            def WlanEnumInterfaces(self, _handle, _reserved, output_ptr):
                size = WLAN_INTERFACE_INFO_LIST.InterfaceInfo.offset
                buffer = ctypes.create_string_buffer(size)
                ctypes.cast(buffer, ctypes.POINTER(WLAN_INTERFACE_INFO_LIST)).contents.NumberOfItems = 0
                self.buffers.append(buffer)
                ctypes.cast(output_ptr, ctypes.POINTER(ctypes.c_void_p))[0] = ctypes.c_void_p(ctypes.addressof(buffer))
                return 0

        with self.assertRaises(RadioUnavailable):
            NativeWindowsWifiRadioBackend(EmptyInterfaces()).get_wifi_enabled()
        with self.assertRaises(RadioUnavailable):
            NativeWindowsWifiRadioBackend(FakeWlanApi(number_of_phys=0)).get_wifi_enabled()

    def test_permission_and_query_failures_are_reported(self) -> None:
        with self.assertRaises(RadioUnavailable):
            NativeWindowsWifiRadioBackend(FakeWlanApi(open_status=5)).get_wifi_enabled()
        with self.assertRaises(RadioUnavailable):
            NativeWindowsWifiRadioBackend(FakeWlanApi(query_status=5)).get_wifi_enabled()
        with self.assertRaises(RadioOperationFailed):
            NativeWindowsWifiRadioBackend(FakeWlanApi(set_status=5)).set_wifi_enabled(False)

    def test_readback_mismatch_is_not_success(self) -> None:
        api = FakeWlanApi(enabled=True, apply_set=False)
        with self.assertRaises(RadioOperationFailed):
            NativeWindowsWifiRadioBackend(api).set_wifi_enabled(False)


if __name__ == "__main__":
    unittest.main()
