"""Documented OS window helpers: screen-share privacy and dark title bar."""

from __future__ import annotations

import ctypes
import os
import sys

WDA_NONE = 0x00000000
WDA_EXCLUDEFROMCAPTURE = 0x00000011

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_USE_IMMERSIVE_DARK_MODE_OLD = 19
DWMWA_CAPTION_COLOR = 35
DWMWA_BORDER_COLOR = 34


def _is_offscreen_qt() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").lower() in {"offscreen", "minimal"}


def is_privacy_supported() -> bool:
    """Return True when the platform supports hiding windows from capture."""
    return sys.platform == "win32" and not _is_offscreen_qt()


def apply_window_privacy(widget, excluded: bool) -> bool:
    """Apply or clear Windows WDA_EXCLUDEFROMCAPTURE on a top-level QWidget.

    Returns True when the OS confirmed the call, False otherwise (for example
    on non-Windows platforms or in headless tests).
    """
    if not is_privacy_supported() or widget is None:
        return False
    try:
        hwnd = int(widget.winId())
        if not hwnd:
            return False
        affinity = WDA_EXCLUDEFROMCAPTURE if excluded else WDA_NONE
        result = ctypes.windll.user32.SetWindowDisplayAffinity(
            ctypes.c_void_p(hwnd),
            ctypes.c_uint(affinity),
        )
        return bool(result)
    except Exception:  # noqa: BLE001 - best-effort OS decoration
        return False


def _hex_to_colorref(hex_color: str) -> int:
    value = hex_color.lstrip("#")
    r = int(value[0:2], 16)
    g = int(value[2:4], 16)
    b = int(value[4:6], 16)
    return r | (g << 8) | (b << 16)


def apply_dark_titlebar(
    widget,
    caption_hex: str = "#06080F",
    border_hex: str = "#1B2438",
) -> bool:
    """Enable Windows 10/11 dark window chrome matching the obsidian theme."""
    if sys.platform != "win32" or _is_offscreen_qt() or widget is None:
        return False
    try:
        hwnd = int(widget.winId())
        if not hwnd:
            return False
        dwmapi = ctypes.windll.dwmapi
        enabled = ctypes.c_int(1)
        for attr in (DWMWA_USE_IMMERSIVE_DARK_MODE, DWMWA_USE_IMMERSIVE_DARK_MODE_OLD):
            dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(enabled), ctypes.sizeof(enabled)
            )
        caption = ctypes.c_int(_hex_to_colorref(caption_hex))
        dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_CAPTION_COLOR, ctypes.byref(caption), ctypes.sizeof(caption)
        )
        border = ctypes.c_int(_hex_to_colorref(border_hex))
        dwmapi.DwmSetWindowAttribute(
            hwnd, DWMWA_BORDER_COLOR, ctypes.byref(border), ctypes.sizeof(border)
        )
        return True
    except Exception:  # noqa: BLE001 - best-effort OS decoration
        return False
