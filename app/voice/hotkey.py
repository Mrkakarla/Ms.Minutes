"""Windows low-level keyboard hook for CTRL+ALT+S push-to-talk."""

from __future__ import annotations

from dataclasses import dataclass
import ctypes
from ctypes import wintypes
import os
from threading import Event, Lock, Thread
from typing import Callable


ULONG_PTR = getattr(wintypes, "ULONG_PTR", wintypes.WPARAM)


@dataclass(frozen=True)
class PushToTalkHotkey:
    control: bool = True
    alt: bool = True
    key: str = "S"

    @property
    def virtual_key(self) -> int:
        if len(self.key) != 1 or not self.key.isascii() or not self.key.isalpha():
            raise ValueError("Push-to-talk key must be one ASCII letter")
        return ord(self.key.upper())


class WindowsPushToTalkHotkey:
    """Deliver key-down/up events without blocking the Qt or audio threads."""

    def __init__(self, on_press: Callable[[], None], on_release: Callable[[], None], hotkey: PushToTalkHotkey | None = None) -> None:
        self.hotkey = hotkey or PushToTalkHotkey()
        self._on_press = on_press
        self._on_release = on_release
        self._thread: Thread | None = None
        self._thread_id = 0
        self._ready = Event()
        self._stop_requested = Event()
        self._active = False
        self._keys: set[int] = set()
        self._lock = Lock()
        self._hook = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if os.name != "nt":
            raise OSError("WindowsPushToTalkHotkey requires Windows")
        if self.running:
            return
        self._stop_requested.clear()
        self._ready.clear()
        self._thread = Thread(target=self._message_loop, name="siri-ptt-hotkey", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout=3):
            self._thread = None
            raise RuntimeError("Windows keyboard hook did not start")

    def stop(self) -> None:
        if not self.running:
            return
        self._stop_requested.set()
        if self._thread_id:
            ctypes.windll.user32.PostThreadMessageW(self._thread_id, 0x0012, 0, 0)
        if self._thread is not None:
            self._thread.join(timeout=3)
        self._thread = None
        with self._lock:
            was_active = self._active
            self._active = False
            self._keys.clear()
        if was_active:
            self._on_release()

    def _message_loop(self) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = kernel32.GetCurrentThreadId()
        callback_type = ctypes.WINFUNCTYPE(wintypes.LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

        @callback_type
        def hook_callback(code: int, message: int, data_pointer: int) -> int:
            if code >= 0 and data_pointer:
                key_data = ctypes.cast(data_pointer, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                self._handle_key(message, int(key_data.vkCode))
            return user32.CallNextHookEx(self._hook, code, message, data_pointer)

        self._hook = user32.SetWindowsHookExW(13, hook_callback, kernel32.GetModuleHandleW(None), 0)
        self._ready.set()
        if not self._hook:
            return
        message = MSG()
        while not self._stop_requested.is_set() and user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(message))
            user32.DispatchMessageW(ctypes.byref(message))
        user32.UnhookWindowsHookEx(self._hook)
        self._hook = None
        self._thread_id = 0

    def _handle_key(self, message: int, virtual_key: int) -> None:
        key_down = message in {0x0100, 0x0104}
        key_up = message in {0x0101, 0x0105}
        if not key_down and not key_up:
            return
        with self._lock:
            if key_down:
                self._keys.add(virtual_key)
            else:
                self._keys.discard(virtual_key)
            modifiers_down = 0xA2 in self._keys or 0xA3 in self._keys
            alt_down = 0xA4 in self._keys or 0xA5 in self._keys
            combination_down = modifiers_down and alt_down and self.hotkey.virtual_key in self._keys
            if combination_down and not self._active:
                self._active = True
                press = True
                release = False
            elif self._active and (not combination_down or key_up and virtual_key == self.hotkey.virtual_key):
                self._active = False
                press = False
                release = True
            else:
                press = release = False
        if press:
            self._on_press()
        elif release:
            self._on_release()


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class MSG(ctypes.Structure):
    _fields_ = [("hwnd", wintypes.HWND), ("message", wintypes.UINT), ("wParam", wintypes.WPARAM), ("lParam", wintypes.LPARAM), ("time", wintypes.DWORD), ("pt", wintypes.POINT)]
