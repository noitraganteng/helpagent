"""System-wide Windows hotkey registration via documented RegisterHotKey."""

from __future__ import annotations

import contextlib
import ctypes
import logging
import os
import sys
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal
from PySide6.QtWidgets import QApplication

from app.core.prompts_store import normalize_shortcut

logger = logging.getLogger("quizai.hotkeys")

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

_MODIFIER_FLAGS = {
    "Alt": MOD_ALT,
    "Ctrl": MOD_CONTROL,
    "Shift": MOD_SHIFT,
    "Win": MOD_WIN,
}

_VK_MAP = {
    "Space": 0x20,
    "Enter": 0x0D,
    "Tab": 0x09,
    "Esc": 0x1B,
    "Backspace": 0x08,
    "Delete": 0x2E,
    "Insert": 0x2D,
    "Home": 0x24,
    "End": 0x23,
    "PageUp": 0x21,
    "PageDown": 0x22,
    "Left": 0x25,
    "Up": 0x26,
    "Right": 0x27,
    "Down": 0x28,
}
for _fn in range(1, 13):
    _VK_MAP[f"F{_fn}"] = 0x6F + _fn


def parse_win_hotkey(shortcut: str) -> tuple[int, int] | None:
    """Convert a shortcut like 'Ctrl+Shift+Space' to (modifiers, virtual_key)."""
    normalized = normalize_shortcut(shortcut)
    if not normalized:
        return None
    parts = normalized.split("+")
    key = parts[-1]
    mods = 0
    for token in parts[:-1]:
        flag = _MODIFIER_FLAGS.get(token)
        if flag is None:
            return None
        mods |= flag

    if key in _VK_MAP:
        vk = _VK_MAP[key]
    elif len(key) == 1 and key.isascii() and key.isalnum():
        vk = ord(key.upper())
    else:
        return None

    # Require at least one modifier (or a function key) so normal typing isn't stolen.
    if mods == 0 and not key.startswith("F"):
        return None
    return mods | MOD_NOREPEAT, vk


class _WinHotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, on_hotkey) -> None:
        super().__init__()
        self._on_hotkey = on_hotkey

    def nativeEventFilter(self, event_type, message):  # noqa: N802 - Qt API
        if sys.platform != "win32":
            return False, 0
        if bytes(event_type) not in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            return False, 0
        try:
            msg = wintypes.MSG.from_address(int(message))
        except (TypeError, ValueError, OSError):
            return False, 0
        if msg.message == WM_HOTKEY:
            self._on_hotkey(int(msg.wParam))
            return True, 0
        return False, 0


class GlobalHotkeyManager(QObject):
    """Registers global Windows shortcuts and emits ``triggered(action_id)``."""

    triggered = Signal(str)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._id_to_action: dict[int, str] = {}
        self._registered: dict[str, str] = {}
        self._failed: dict[str, str] = {}
        self._next_id = 0x4100
        self._filter: _WinHotkeyFilter | None = None
        self._installed = False

    @staticmethod
    def is_supported() -> bool:
        if sys.platform != "win32":
            return False
        platform = os.environ.get("QT_QPA_PLATFORM", "").lower()
        return platform not in {"offscreen", "minimal"}

    @property
    def registered(self) -> dict[str, str]:
        return dict(self._registered)

    @property
    def failed(self) -> dict[str, str]:
        return dict(self._failed)

    def _ensure_filter(self) -> None:
        if self._installed or not self.is_supported():
            return
        app = QApplication.instance()
        if app is None:
            return
        self._filter = _WinHotkeyFilter(self._dispatch)
        app.installNativeEventFilter(self._filter)
        self._installed = True

    def _dispatch(self, hotkey_id: int) -> None:
        action = self._id_to_action.get(hotkey_id)
        if action:
            self.triggered.emit(action)

    def sync(self, bindings: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
        """Replace all registered global hotkeys with ``{action_id: shortcut}``."""
        self.clear()
        if not self.is_supported():
            return {}, {}

        self._ensure_filter()
        user32 = ctypes.windll.user32
        seen_combos: set[tuple[int, int]] = set()

        for action_id, raw_shortcut in bindings.items():
            normalized = normalize_shortcut(raw_shortcut)
            if not normalized:
                continue
            parsed = parse_win_hotkey(normalized)
            if parsed is None:
                self._failed[action_id] = normalized
                continue
            if parsed in seen_combos:
                # Duplicate binding inside the app — keep the first owner.
                continue
            hotkey_id = self._next_id
            self._next_id += 1
            mods, vk = parsed
            ok = bool(user32.RegisterHotKey(None, hotkey_id, mods, vk))
            if ok:
                self._id_to_action[hotkey_id] = action_id
                self._registered[action_id] = normalized
                seen_combos.add(parsed)
            else:
                self._failed[action_id] = normalized
                logger.info("Could not register global hotkey %s for %s", normalized, action_id)
        return self.registered, self.failed

    def clear(self) -> None:
        if sys.platform == "win32" and self._id_to_action:
            user32 = ctypes.windll.user32
            for hotkey_id in list(self._id_to_action):
                with contextlib.suppress(Exception):
                    user32.UnregisterHotKey(None, hotkey_id)
        self._id_to_action.clear()
        self._registered.clear()
        self._failed.clear()

    def shutdown(self) -> None:
        self.clear()
        if self._installed and self._filter is not None:
            app = QApplication.instance()
            if app is not None:
                app.removeNativeEventFilter(self._filter)
            self._installed = False
            self._filter = None
