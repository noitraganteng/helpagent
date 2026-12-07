"""Visual tokens, typography, vector icons, palette, and global stylesheet."""

from __future__ import annotations

from functools import lru_cache
from string import Template

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QApplication

from app.core.config import ASSETS_DIR

COLORS = {
    "assets": ASSETS_DIR.as_posix(),
    # Surfaces (obsidian-navy scale matching ScreenHelp.ai)
    "bg": "#06080F",
    "sunken": "#04060B",
    "panel": "#0A0E1A",
    "surface": "#0E131F",
    "surface_muted": "#0C111D",
    "surface_raised": "#131A2B",
    "surface_high": "#161E32",
    # Hairline blue-slate borders
    "border_subtle": "#141C2E",
    "border": "#1C263D",
    "border_strong": "#2B3A5A",
    "accent_border": "#2A5499",
    # Text hierarchy
    "text": "#EBF1FD",
    "text_muted": "#A4B1CE",
    "text_faint": "#6B7A9B",
    "text_disabled": "#44506C",
    # Electric blue & cyan accents
    "accent": "#3B82F6",
    "accent_hover": "#5491F8",
    "accent_pressed": "#2570EB",
    "accent_text": "#93B4FD",
    "accent_soft": "#101E3A",
    "accent_2": "#38CFFF",
    "accent_2_soft": "#0B2436",
    "cyan": "#38CFFF",
    # Status tones
    "success": "#34D399",
    "success_soft": "#0B2620",
    "danger": "#F87171",
    "danger_soft": "#2A141A",
    "warning": "#FBBF24",
    "warning_soft": "#2B2211",
    # Legacy aliases kept for compatibility
    "sidebar": "#0A0E1A",
    "sidebar_hover": "#131A2B",
    "sidebar_active": "#101E3A",
    "sidebar_text": "#A4B1CE",
    "sidebar_muted": "#6B7A9B",
}


_font_cache: dict[str, str] | None = None


def _pick_font(
    available: set[str], candidates: tuple[str, ...], fallback: str
) -> str:
    for family in candidates:
        if family in available:
            return family
    return fallback


def resolved_fonts() -> dict[str, str]:
    """Select and cache the sharpest display, body, and monospace fonts."""
    global _font_cache
    if _font_cache is not None:
        return _font_cache
    if QApplication.instance() is None:
        return {
            "font_display": "Segoe UI",
            "font_ui": "Segoe UI",
            "font_mono": "Consolas",
        }
    try:
        available = set(QFontDatabase.families())
    except Exception:  # noqa: BLE001
        available = set()
    _font_cache = {
        "font_display": _pick_font(
            available,
            ("Space Grotesk", "Segoe UI Variable Display", "Inter", "Segoe UI"),
            "Segoe UI",
        ),
        "font_ui": _pick_font(
            available,
            ("Onest", "Segoe UI Variable Text", "Inter", "Segoe UI"),
            "Segoe UI",
        ),
        "font_mono": _pick_font(
            available,
            ("JetBrains Mono", "Cascadia Mono", "Cascadia Code", "Consolas"),
            "Consolas",
        ),
    }
    return _font_cache


def mono_font(size: int = 9, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    font = QFont(resolved_fonts()["font_mono"], size)
    font.setWeight(weight)
    return font


def display_font(size: int = 18, weight: QFont.Weight = QFont.Weight.DemiBold) -> QFont:
    font = QFont(resolved_fonts()["font_display"], size)
    font.setWeight(weight)
    return font


_QSS = Template(
    """
* {
    font-family: "${font_ui}", "Segoe UI", sans-serif;
}
QWidget {
    color: ${text};
    font-size: 13.5px;
}
QMainWindow {
    background: ${bg};
}
QWidget#appRoot {
    background: transparent;
}
QToolTip {
    background: ${surface_high};
    color: ${text};
    border: 1px solid ${border_strong};
    padding: 7px 10px;
    border-radius: 8px;
    font-size: 12px;
}
QDialog {
    background: ${surface};
}

/* ---------------------------------------------------------------- top navbar */
QFrame#topBar {
    background: rgba(10, 14, 26, 232);
    border: none;
    border-bottom: 1px solid rgba(140, 165, 225, 28);
}
QLabel#brandName {
    color: ${text};
    font-family: "${font_display}", "Segoe UI";
    font-size: 16px;
    font-weight: 700;
    letter-spacing: -0.3px;
}
QLabel#brandAccent {
    color: ${accent_text};
    font-family: "${font_display}", "Segoe UI";
    font-size: 16px;
    font-weight: 700;
    letter-spacing: -0.3px;
}
QLabel#brandTag {
    color: ${text_faint};
    font-size: 11px;
    font-weight: 500;
}
QPushButton#navButton {
    color: ${text_muted};
    background: transparent;
    border: 1px solid transparent;
    border-radius: 9px;
    padding: 7px 14px;
    font-size: 13px;
    font-weight: 500;
}
QPushButton#navButton:hover {
    background: rgba(140, 165, 225, 16);
    color: ${text};
}
QPushButton#navButton:checked {
    background: rgba(59, 130, 246, 36);
    color: ${text};
    border: 1px solid rgba(59, 130, 246, 98);
    font-weight: 600;
}
QPushButton#navButton[sliding="true"]:checked {
    background: transparent;
    border: 1px solid transparent;
    color: #FFFFFF;
    font-weight: 600;
}
QPushButton#navButton[sliding="true"]:checked:hover {
    background: transparent;
}
QPushButton#statusPill {
    background: ${surface};
    border: 1px solid rgba(140, 165, 225, 32);
    border-radius: 14px;
    padding: 5px 13px;
    font-size: 12px;
    font-weight: 500;
    color: ${text_muted};
}
QPushButton#statusPill:hover {
    background: ${surface_raised};
    border-color: rgba(140, 165, 225, 58);
    color: ${text};
}
QPushButton#statusPill[ok="true"] {
    color: ${text_muted};
}
QPushButton#statusPill[ok="false"] {
    background: rgba(251, 191, 36, 18);
    border-color: rgba(251, 191, 36, 78);
    color: #FDE68A;
}
QPushButton#overlayLaunchBtn {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #4A8DF8, stop:1 #2B74EE);
    border: 1px solid #6BA4FA;
    border-radius: 9px;
    padding: 7px 14px;
    color: #FFFFFF;
    font-size: 12.5px;
    font-weight: 600;
}
QPushButton#overlayLaunchBtn:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #5C9BFA, stop:1 #3B82F6);
    border-color: #93B4FD;
}
QPushButton#overlayLaunchBtn:pressed {
    background: #2570EB;
}
QPushButton#overlayLaunchBtn[active="true"] {
    background: rgba(52, 211, 153, 28);
    border: 1px solid rgba(52, 211, 153, 120);
    color: #6EE7B7;
}
QPushButton#overlayLaunchBtn[active="true"]:hover {
    background: rgba(52, 211, 153, 42);
}

/* ---------------------------------------------------------------- typography */
QLabel#h1 {
    font-family: "${font_display}", "Segoe UI";
    font-size: 28px;
    font-weight: 600;
    letter-spacing: -0.6px;
    color: ${text};
}
QLabel#h2 {
    font-family: "${font_display}", "Segoe UI";
    font-size: 17px;
    font-weight: 600;
    letter-spacing: -0.25px;
    color: ${text};
}
QLabel#h3 {
    font-size: 14px;
    font-weight: 600;
    color: ${text};
}
QLabel#eyebrow {
    color: ${accent_text};
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 1.4px;
}
QLabel#stepNumber {
    color: ${accent_text};
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.6px;
}
QLabel#monoMeta {
    color: ${text_faint};
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 11px;
}
QLabel#muted {
    color: ${text_muted};
}
QLabel#meta {
    color: ${text_faint};
    font-size: 12px;
}
QLabel#fieldLabel {
    color: ${text_muted};
    font-size: 11.5px;
    font-weight: 600;
    letter-spacing: 0.2px;
}
QLabel#fieldHint {
    color: ${text_faint};
    font-size: 12px;
}
QLabel#statValue {
    font-family: "${font_display}", "Segoe UI";
    font-size: 30px;
    font-weight: 600;
    letter-spacing: -0.6px;
    color: ${text};
}
QLabel#statLabel {
    color: ${text_muted};
    font-size: 12.5px;
}
QLabel#emptyGlyph {
    color: ${accent_text};
    font-size: 24px;
    font-weight: 600;
    background: transparent;
}
QLabel#promptText {
    font-family: "${font_display}", "Segoe UI";
    font-size: 22px;
    font-weight: 600;
    letter-spacing: -0.3px;
    color: ${text};
}
QLabel#keyCap {
    background: ${surface_raised};
    border: 1px solid rgba(140, 165, 225, 52);
    border-bottom: 2px solid rgba(140, 165, 225, 36);
    border-radius: 6px;
    padding: 2px 7px;
    color: ${text};
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 11px;
    font-weight: 600;
}
QLabel#keyCap[accent="true"] {
    background: rgba(59, 130, 246, 36);
    border: 1px solid rgba(59, 130, 246, 130);
    border-bottom: 2px solid rgba(59, 130, 246, 160);
    color: ${accent_text};
}

/* ---------------------------------------------------------------- surfaces */
QFrame#card {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #111828, stop:1 #0B101C);
    border: 1px solid rgba(140, 165, 225, 30);
    border-radius: 16px;
}
QFrame#heroBanner {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #111C34, stop:0.55 #0D1426, stop:1 #0B1324);
    border: 1px solid rgba(59, 130, 246, 86);
    border-radius: 18px;
}
QFrame#stepCard {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #0F1524, stop:1 #0A0E1A);
    border: 1px solid rgba(140, 165, 225, 26);
    border-radius: 14px;
}
QFrame#stepCard:hover {
    border-color: rgba(59, 130, 246, 84);
}
QFrame#promptCard {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #111828, stop:1 #0B101C);
    border: 1px solid rgba(140, 165, 225, 28);
    border-radius: 16px;
}
QFrame#promptCard[active="true"] {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #122140, stop:1 #0C1529);
    border: 1px solid rgba(59, 130, 246, 128);
}
QFrame#iconTile {
    background: rgba(59, 130, 246, 34);
    border: 1px solid rgba(59, 130, 246, 98);
    border-radius: 11px;
}
QFrame#iconTile[tone="cyan"] {
    background: rgba(56, 207, 255, 26);
    border: 1px solid rgba(56, 207, 255, 92);
}
QFrame#iconTile[tone="success"] {
    background: rgba(52, 211, 153, 24);
    border: 1px solid rgba(52, 211, 153, 88);
}
QFrame#statCard {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #111828, stop:1 #0C111E);
    border: 1px solid rgba(140, 165, 225, 28);
    border-radius: 16px;
}
QFrame#questionCard {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #101726, stop:1 #0B101C);
    border: 1px solid rgba(140, 165, 225, 28);
    border-radius: 16px;
}
QFrame#questionCard:hover {
    border-color: rgba(140, 165, 225, 52);
}
QFrame#listRow {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 12px;
}
QFrame#listRow[hover="true"] {
    background: rgba(19, 26, 43, 210);
    border-color: rgba(140, 165, 225, 34);
}
QLabel#chevron {
    color: ${text_faint};
    font-size: 18px;
}
QFrame#divider {
    background: rgba(140, 165, 225, 24);
    border: none;
    max-height: 1px;
    min-height: 1px;
}
QFrame#softPanel {
    background: ${surface_muted};
    border: 1px solid rgba(140, 165, 225, 24);
    border-radius: 12px;
}
QFrame#emptyCircle {
    background: rgba(59, 130, 246, 30);
    border: 1px solid rgba(59, 130, 246, 96);
    border-radius: 20px;
}
QWidget#pageVeil {
    background: ${bg};
}

/* ---------------------------------------------------------------- badges */
QFrame#badge {
    border: 1px solid transparent;
    border-radius: 10px;
}
QLabel#badgeText {
    background: transparent;
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 0.3px;
}
QFrame#badge[tone="accent"] {
    background: rgba(59, 130, 246, 36);
    border-color: rgba(59, 130, 246, 102);
}
QFrame#badge[tone="accent"] QLabel#badgeText {
    color: ${accent_text};
}
QFrame#badge[tone="neutral"] {
    background: rgba(19, 26, 43, 180);
    border-color: rgba(140, 165, 225, 34);
}
QFrame#badge[tone="neutral"] QLabel#badgeText {
    color: ${text_muted};
}
QFrame#badge[tone="success"] {
    background: rgba(52, 211, 153, 26);
    border-color: rgba(52, 211, 153, 86);
}
QFrame#badge[tone="success"] QLabel#badgeText {
    color: #6EE7B7;
}
QFrame#badge[tone="danger"] {
    background: rgba(248, 113, 113, 26);
    border-color: rgba(248, 113, 113, 88);
}
QFrame#badge[tone="danger"] QLabel#badgeText {
    color: #FCA5A5;
}
QFrame#badge[tone="warning"] {
    background: rgba(251, 191, 36, 24);
    border-color: rgba(251, 191, 36, 86);
}
QFrame#badge[tone="warning"] QLabel#badgeText {
    color: #FDE68A;
}
QFrame#badge[tone="dark"] {
    background: ${surface_raised};
    border-color: ${border_strong};
}
QFrame#badge[tone="dark"] QLabel#badgeText {
    color: ${text};
}

/* ---------------------------------------------------------------- buttons */
QPushButton {
    background: ${surface_raised};
    border: 1px solid rgba(140, 165, 225, 38);
    border-radius: 10px;
    padding: 8px 15px;
    font-size: 13px;
    font-weight: 500;
    color: ${text};
}
QPushButton:hover {
    background: ${surface_high};
    border-color: rgba(140, 165, 225, 68);
}
QPushButton:pressed {
    background: ${surface};
}
QPushButton:disabled {
    color: ${text_disabled};
    background: ${panel};
    border-color: rgba(140, 165, 225, 16);
}
QPushButton#primaryButton {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #4A8DF8, stop:1 #2B74EE);
    border: 1px solid #6BA4FA;
    border-radius: 10px;
    color: #FFFFFF;
    font-weight: 600;
    font-size: 13px;
}
QPushButton#primaryButton:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #5C9BFA, stop:1 #3B82F6);
    border-color: #93B4FD;
}
QPushButton#primaryButton:pressed {
    background: ${accent_pressed};
}
QPushButton#primaryButton:disabled {
    background: ${surface_raised};
    border-color: rgba(140, 165, 225, 20);
    color: ${text_disabled};
}
QPushButton#secondaryHeroBtn {
    background: rgba(19, 26, 43, 210);
    border: 1px solid rgba(140, 165, 225, 48);
    border-radius: 10px;
    padding: 9px 16px;
    color: ${text};
    font-size: 13px;
    font-weight: 600;
}
QPushButton#secondaryHeroBtn:hover {
    background: ${surface_high};
    border-color: rgba(59, 130, 246, 110);
}
QPushButton#dangerButton {
    background: rgba(248, 113, 113, 24);
    border: 1px solid rgba(248, 113, 113, 92);
    color: #FCA5A5;
    font-weight: 600;
}
QPushButton#dangerButton:hover {
    background: rgba(248, 113, 113, 38);
    border-color: rgba(248, 113, 113, 140);
}
QPushButton#quietButton {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    color: ${text_muted};
    padding: 6px 10px;
    font-size: 12px;
    font-weight: 500;
}
QPushButton#quietButton:hover {
    background: rgba(140, 165, 225, 20);
    color: ${text};
}
QPushButton#quietButton:disabled {
    color: ${text_disabled};
    background: transparent;
}
QPushButton#linkButton {
    background: transparent;
    border: none;
    color: ${accent_text};
    padding: 2px 3px;
    font-weight: 600;
    font-size: 12.5px;
}
QPushButton#linkButton:hover {
    color: #BFD5FE;
}
QPushButton#dangerLink {
    background: transparent;
    border: none;
    color: ${danger};
    padding: 5px 9px;
    font-size: 12px;
    font-weight: 500;
}
QPushButton#dangerLink:hover {
    background: rgba(248, 113, 113, 24);
    border-radius: 8px;
}
QPushButton#dangerLink:disabled {
    color: ${text_disabled};
    background: transparent;
}
QPushButton#chipButton {
    background: ${surface_muted};
    border: 1px solid rgba(140, 165, 225, 34);
    border-radius: 13px;
    padding: 5px 12px;
    font-size: 11.5px;
    font-weight: 500;
    color: ${text_muted};
}
QPushButton#chipButton:hover {
    border-color: rgba(59, 130, 246, 128);
    color: ${accent_text};
    background: rgba(59, 130, 246, 32);
}
QPushButton#chipButton:checked {
    border-color: rgba(59, 130, 246, 150);
    color: ${text};
    background: rgba(59, 130, 246, 48);
}

/* ---------------------------------------------------------------- inputs */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QComboBox {
    background: ${surface_muted};
    border: 1px solid rgba(140, 165, 225, 34);
    border-radius: 10px;
    padding: 8px 12px;
    color: ${text};
    selection-background-color: ${accent};
    selection-color: #FFFFFF;
}
QLineEdit:hover, QPlainTextEdit:hover, QTextEdit:hover, QSpinBox:hover, QComboBox:hover {
    border-color: rgba(140, 165, 225, 62);
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid ${accent};
    background: #0E1525;
}
QLineEdit:disabled, QPlainTextEdit:disabled, QTextEdit:disabled, QSpinBox:disabled, QComboBox:disabled {
    background: ${panel};
    color: ${text_disabled};
    border-color: rgba(140, 165, 225, 16);
}
QLineEdit#titleInput {
    font-family: "${font_display}", "Segoe UI";
    font-size: 24px;
    font-weight: 600;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 4px 8px;
    background: transparent;
}
QLineEdit#titleInput:hover {
    border-color: rgba(140, 165, 225, 34);
    background: ${surface_muted};
}
QLineEdit#titleInput:focus {
    border-color: ${accent};
    background: ${surface_muted};
}
QComboBox::drop-down {
    border: none;
    width: 28px;
}
QComboBox::down-arrow {
    image: url("${assets}/chevron-down.svg");
    width: 10px;
    height: 6px;
}
QComboBox QAbstractItemView {
    background: ${surface_high};
    border: 1px solid rgba(140, 165, 225, 48);
    border-radius: 10px;
    padding: 6px;
    selection-background-color: rgba(59, 130, 246, 52);
    selection-color: ${text};
    outline: none;
}
QSpinBox {
    padding-right: 26px;
}
QSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 22px;
    height: 17px;
    border: none;
    background: transparent;
    border-top-right-radius: 10px;
}
QSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 22px;
    height: 17px;
    border: none;
    background: transparent;
    border-bottom-right-radius: 10px;
}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background: rgba(140, 165, 225, 24);
}
QSpinBox::up-arrow {
    image: url("${assets}/chevron-up.svg");
    width: 9px;
    height: 6px;
}
QSpinBox::down-arrow {
    image: url("${assets}/chevron-down.svg");
    width: 9px;
    height: 6px;
}
QSlider::groove:horizontal {
    height: 5px;
    background: ${surface_high};
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 ${accent}, stop:1 ${cyan});
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #EBF1FD;
    border: 2px solid ${accent};
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 8px;
}
QCheckBox {
    spacing: 9px;
    color: ${text_muted};
}
QCheckBox:hover {
    color: ${text};
}
QCheckBox:disabled {
    color: ${text_disabled};
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border: 1px solid rgba(140, 165, 225, 56);
    border-radius: 5px;
    background: ${surface_muted};
}
QCheckBox::indicator:hover {
    border-color: ${accent_hover};
}
QCheckBox::indicator:checked {
    background: ${accent};
    border-color: #6BA4FA;
    image: url("${assets}/check.svg");
}
QCheckBox::indicator:disabled {
    background: ${panel};
    border-color: rgba(140, 165, 225, 20);
}
QRadioButton::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid rgba(140, 165, 225, 56);
    border-radius: 8px;
    background: ${surface_muted};
}
QRadioButton::indicator:hover {
    border-color: ${accent_hover};
}
QRadioButton::indicator:checked {
    border: 1px solid #6BA4FA;
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 #38CFFF, stop:0.36 #3B82F6, stop:0.44 #0C111D, stop:1 #0C111D);
}
QRadioButton::indicator:disabled {
    background: ${panel};
    border-color: rgba(140, 165, 225, 20);
}
QRadioButton#optionRadio {
    background: rgba(12, 17, 29, 210);
    border: 1px solid rgba(140, 165, 225, 32);
    border-radius: 12px;
    padding: 13px 16px;
    spacing: 12px;
    color: ${text};
    font-size: 14px;
}
QRadioButton#optionRadio:hover {
    border-color: rgba(140, 165, 225, 62);
    background: ${surface_raised};
}
QRadioButton#optionRadio:checked {
    border: 1px solid ${accent};
    background: rgba(59, 130, 246, 34);
    color: #FFFFFF;
    font-weight: 600;
}

/* ---------------------------------------------------------------- alerts */
QFrame#alert {
    border-radius: 12px;
    border: 1px solid rgba(140, 165, 225, 28);
    background: ${surface_muted};
}
QFrame#alert[tone="error"] {
    background: rgba(248, 113, 113, 22);
    border-color: rgba(248, 113, 113, 86);
}
QFrame#alert[tone="warning"] {
    background: rgba(251, 191, 36, 20);
    border-color: rgba(251, 191, 36, 82);
}
QFrame#alert[tone="success"] {
    background: rgba(52, 211, 153, 20);
    border-color: rgba(52, 211, 153, 82);
}
QFrame#alert[tone="info"] {
    background: rgba(59, 130, 246, 24);
    border-color: rgba(59, 130, 246, 86);
}
QLabel#alertText {
    color: ${text_muted};
    font-size: 13px;
}
QLabel#alertText[tone="error"] {
    color: #FCA5A5;
}
QLabel#alertText[tone="warning"] {
    color: #FDE68A;
}
QLabel#alertText[tone="success"] {
    color: #6EE7B7;
}
QLabel#alertText[tone="info"] {
    color: #BFD5FE;
}

/* ---------------------------------------------------------------- scrolling */
QScrollArea {
    border: none;
    background: transparent;
}
QScrollArea > QWidget > QWidget {
    background: transparent;
}
QScrollBar:vertical {
    background: transparent;
    width: 7px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: rgba(140, 165, 225, 42);
    border-radius: 3px;
    min-height: 32px;
}
QScrollBar::handle:vertical:hover {
    background: rgba(140, 165, 225, 76);
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QScrollBar:horizontal {
    background: transparent;
    height: 7px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: rgba(140, 165, 225, 42);
    border-radius: 3px;
    min-width: 32px;
}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
    width: 0;
}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {
    background: transparent;
}

/* ---------------------------------------------------------------- progress */
QProgressBar {
    background: ${surface_raised};
    border: none;
    border-radius: 4px;
    min-height: 6px;
    max-height: 6px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 ${accent}, stop:1 ${cyan});
    border-radius: 4px;
}

/* ---------------------------------------------------------------- tables */
QTableWidget {
    background: transparent;
    border: none;
    gridline-color: transparent;
    selection-background-color: rgba(59, 130, 246, 38);
    selection-color: ${text};
    alternate-background-color: transparent;
    outline: none;
}
QTableWidget::item {
    padding: 10px 10px;
    border-bottom: 1px solid rgba(140, 165, 225, 18);
}
QTableWidget::item:selected {
    background: rgba(59, 130, 246, 38);
    color: #FFFFFF;
}
QHeaderView::section {
    background: transparent;
    color: ${text_faint};
    border: none;
    border-bottom: 1px solid rgba(140, 165, 225, 28);
    padding: 10px 10px;
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.9px;
}
QTableCornerButton::section {
    background: transparent;
    border: none;
}

/* ---------------------------------------------------------------- tabs */
QTabWidget::pane {
    border: none;
    background: transparent;
}
QTabBar {
    background: transparent;
}
QTabBar::tab {
    background: transparent;
    color: ${text_muted};
    padding: 8px 16px;
    margin-right: 4px;
    border: 1px solid transparent;
    border-radius: 9px;
    font-weight: 600;
    font-size: 13px;
}
QTabBar::tab:hover {
    background: rgba(140, 165, 225, 16);
    color: ${text};
}
QTabBar::tab:selected {
    background: rgba(59, 130, 246, 36);
    border: 1px solid rgba(59, 130, 246, 98);
    color: ${accent_text};
}

/* ---------------------------------------------------------------- dialogs */
QMessageBox {
    background: ${surface};
}
QMessageBox QLabel {
    color: ${text};
    font-size: 13px;
}
QMessageBox QPushButton {
    min-width: 84px;
}
QMenu {
    background: ${surface_high};
    border: 1px solid rgba(140, 165, 225, 48);
    border-radius: 10px;
    padding: 5px;
}
QMenu::item {
    padding: 7px 16px;
    border-radius: 6px;
    color: ${text};
}
QMenu::item:selected {
    background: rgba(59, 130, 246, 48);
    color: #FFFFFF;
}
QMenu::separator {
    height: 1px;
    background: rgba(140, 165, 225, 26);
    margin: 4px 8px;
}

/* ---------------------------------------------------------------- toast */
QLabel#toast {
    background: ${surface_high};
    color: ${text};
    border: 1px solid rgba(59, 130, 246, 130);
    border-radius: 12px;
    padding: 10px 16px;
    font-size: 12.5px;
    font-weight: 600;
}

/* ---------------------------------------------------------------- chat */
QWidget#chatListPanel {
    background: rgba(10, 14, 26, 204);
    border-right: 1px solid rgba(140, 165, 225, 24);
}
QListWidget#chatList {
    background: transparent;
    border: none;
    outline: none;
    padding: 2px;
}
QListWidget#chatList::item {
    padding: 9px 11px;
    margin-bottom: 2px;
    border-radius: 9px;
    border: 1px solid transparent;
    color: ${text_muted};
    font-size: 13px;
}
QListWidget#chatList::item:hover {
    background: rgba(19, 26, 43, 190);
    color: ${text};
}
QListWidget#chatList::item:selected {
    background: rgba(59, 130, 246, 36);
    border: 1px solid rgba(59, 130, 246, 86);
    color: ${text};
    font-weight: 600;
}
QLabel#chatTitle {
    font-family: "${font_display}", "Segoe UI";
    font-size: 18px;
    font-weight: 600;
    letter-spacing: -0.25px;
}
QLabel#chatWelcomeTitle {
    font-family: "${font_display}", "Segoe UI";
    font-size: 34px;
    font-weight: 600;
    letter-spacing: -1.0px;
    color: ${text};
}
QLabel#chatWelcomeSub {
    color: ${text_muted};
    font-size: 14px;
}
QFrame#heroBadge {
    background: rgba(19, 26, 43, 218);
    border: 1px solid rgba(140, 165, 225, 44);
    border-radius: 13px;
}
QFrame#chatHeader {
    background: transparent;
    border: none;
    border-bottom: 1px solid rgba(140, 165, 225, 18);
}
QFrame#codeHeader {
    background: rgba(14, 19, 31, 145);
    border: none;
    border-bottom: 1px solid rgba(140, 165, 225, 20);
    border-top-left-radius: 10px;
    border-top-right-radius: 10px;
}
QLabel#avatarText {
    color: #FFFFFF;
    font-size: 9.5px;
    font-weight: 800;
    background: transparent;
}
QFrame#avatar {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #38CFFF, stop:1 #2570EB);
    border-radius: 14px;
}
QFrame#assistantBubble {
    background: rgba(14, 19, 31, 226);
    border: 1px solid rgba(140, 165, 225, 28);
    border-radius: 16px;
}
QFrame#userBubble {
    background: rgba(18, 35, 68, 224);
    border: 1px solid rgba(59, 130, 246, 84);
    border-radius: 16px;
}
QFrame#errorBubble {
    background: rgba(42, 20, 26, 220);
    border: 1px solid rgba(248, 113, 113, 88);
    border-radius: 16px;
}
QLabel#attachmentChip {
    background: rgba(6, 8, 15, 200);
    border: 1px solid rgba(59, 130, 246, 68);
    border-radius: 7px;
    padding: 3px 8px;
    color: ${accent_text};
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 10.5px;
}
QFrame#attachmentChip {
    background: ${surface_muted};
    border: 1px solid rgba(140, 165, 225, 36);
    border-radius: 8px;
}
QLabel#attachmentName {
    color: ${text_muted};
    font-size: 11px;
    background: transparent;
}
QLabel#streamingText {
    font-size: 13.5px;
    color: ${text};
}
QLabel#chatErrorText {
    color: #FCA5A5;
    font-size: 12px;
    font-weight: 600;
}
QFrame#codeBlock {
    background: ${sunken};
    border: 1px solid rgba(140, 165, 225, 28);
    border-radius: 11px;
}
QLabel#codeLang {
    color: ${text_faint};
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#codeText {
    color: #DDE8FA;
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 12px;
}
QPushButton#codeCopyButton {
    background: transparent;
    border: none;
    color: ${text_muted};
    font-size: 11px;
    padding: 2px 7px;
}
QPushButton#codeCopyButton:hover {
    background: rgba(140, 165, 225, 24);
    border-radius: 5px;
    color: ${text};
}
QFrame#composerFrame {
    background: rgba(12, 17, 29, 236);
    border: 1px solid rgba(140, 165, 225, 42);
    border-radius: 16px;
}
QPlainTextEdit#composerInput {
    background: transparent;
    border: none;
    padding: 10px 6px;
    font-size: 13.5px;
}
QPlainTextEdit#composerInput:hover, QPlainTextEdit#composerInput:focus {
    border: none;
    background: transparent;
}
QPushButton#exampleCard {
    background: rgba(14, 19, 31, 204);
    border: 1px solid rgba(140, 165, 225, 28);
    border-radius: 12px;
    padding: 11px 15px;
    text-align: left;
    color: ${text_muted};
    font-size: 12.5px;
}
QPushButton#exampleCard:hover {
    border-color: rgba(59, 130, 246, 110);
    background: rgba(19, 30, 56, 220);
    color: ${text};
}

/* ---------------------------------------------------------------- screen overlay */
QWidget#screenOverlay {
    background: transparent;
}
QFrame#overlayHeader {
    background: transparent;
    border: none;
    border-bottom: 1px solid rgba(140, 165, 225, 24);
}
QFrame#overlayFooter {
    background: rgba(6, 8, 15, 115);
    border: none;
    border-top: 1px solid rgba(140, 165, 225, 20);
    border-bottom-left-radius: 18px;
    border-bottom-right-radius: 18px;
}
QLabel#overlayTitle {
    color: ${text};
    font-family: "${font_display}", "Segoe UI";
    font-size: 13px;
    font-weight: 600;
}
QPushButton#overlayPromptBtn {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 7px;
    padding: 3px 6px;
    color: ${text};
    font-family: "${font_display}", "Segoe UI";
    font-size: 13px;
    font-weight: 600;
    text-align: left;
}
QPushButton#overlayPromptBtn:hover {
    background: rgba(140, 165, 225, 18);
    border-color: rgba(140, 165, 225, 34);
}
QFrame#overlayAiBadge {
    background: rgba(59, 130, 246, 36);
    border: 1px solid rgba(59, 130, 246, 108);
    border-radius: 10px;
}
QLabel#overlayAiBadgeText {
    color: ${accent_text};
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 10.5px;
    font-weight: 700;
    background: transparent;
}
QPushButton#overlayButton {
    background: transparent;
    border: 1px solid transparent;
    color: ${text_muted};
    padding: 2px;
    border-radius: 7px;
    font-size: 13px;
}
QPushButton#overlayButton:hover {
    background: rgba(140, 165, 225, 26);
    color: #FFFFFF;
}
QPushButton#overlayCapture {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #4A8DF8, stop:1 #2B74EE);
    border: 1px solid #6BA4FA;
    border-radius: 8px;
    color: #FFFFFF;
    padding: 4px 11px;
    font-size: 11.5px;
    font-weight: 600;
}
QPushButton#overlayCapture:hover {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #5C9BFA, stop:1 #3B82F6);
}
QPushButton#overlayCapture:disabled {
    background: ${surface_raised};
    border-color: rgba(140, 165, 225, 22);
    color: ${text_disabled};
}
QPushButton#overlayMiniBtn {
    background: rgba(19, 26, 43, 190);
    border: 1px solid rgba(140, 165, 225, 36);
    border-radius: 7px;
    color: ${text_muted};
    padding: 3px 9px;
    font-size: 11px;
    font-weight: 500;
}
QPushButton#overlayMiniBtn:hover {
    background: ${surface_high};
    border-color: rgba(59, 130, 246, 102);
    color: ${text};
}
QPushButton#overlayMiniBtn:checked {
    background: rgba(59, 130, 246, 36);
    border-color: rgba(59, 130, 246, 118);
    color: ${accent_text};
}
QPushButton#overlayPrivacyBtn {
    background: transparent;
    border: none;
    border-radius: 6px;
    padding: 2px 6px;
    color: ${text_faint};
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 10.5px;
}
QPushButton#overlayPrivacyBtn:hover {
    background: rgba(140, 165, 225, 18);
    color: ${text_muted};
}
QPushButton#overlayPrivacyBtn[private="true"] {
    color: #7AA2E8;
}
QLabel#overlayFooterMeta {
    color: ${text_faint};
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 10.5px;
    background: transparent;
}
QFrame#overlaySourceDrawer {
    background: rgba(6, 8, 15, 155);
    border: 1px solid rgba(140, 165, 225, 26);
    border-radius: 12px;
}
QLabel#overlayPreview {
    background: ${sunken};
    border: 1px dashed rgba(140, 165, 225, 48);
    border-radius: 10px;
    color: ${text_faint};
    font-size: 11.5px;
}
QLabel#overlayStatus {
    color: ${text_muted};
    font-family: "${font_mono}", "Consolas", monospace;
    font-size: 11px;
}
QPlainTextEdit#overlayEditor {
    background: ${sunken};
    border: 1px solid rgba(140, 165, 225, 28);
    border-radius: 9px;
    font-size: 12.5px;
    color: ${text};
    padding: 7px 9px;
}
QTextBrowser#overlayAnswer {
    background: transparent;
    border: none;
    padding: 2px 2px;
    color: #DCE5F8;
    font-size: 13.5px;
    selection-background-color: ${accent};
    selection-color: #FFFFFF;
}
QFrame#overlayFollowupFrame {
    background: rgba(6, 8, 15, 165);
    border: 1px solid rgba(140, 165, 225, 34);
    border-radius: 11px;
}
QLineEdit#overlayFollowupInput {
    background: transparent;
    border: none;
    padding: 6px 8px;
    color: ${text};
    font-size: 12.5px;
}
QLineEdit#overlayFollowupInput:focus, QLineEdit#overlayFollowupInput:hover {
    border: none;
    background: transparent;
}
QPushButton#overlayStop {
    background: rgba(248, 113, 113, 28);
    border: 1px solid rgba(248, 113, 113, 102);
    border-radius: 7px;
    color: #FCA5A5;
    padding: 3px 10px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#overlayStop:hover {
    background: rgba(248, 113, 113, 44);
}
QLabel#pillLabel {
    color: ${text};
    font-family: "${font_display}", "Segoe UI";
    font-size: 12.5px;
    font-weight: 600;
    background: transparent;
}
QSplitter::handle {
    background: rgba(140, 165, 225, 26);
    border-radius: 2px;
}
QSplitter::handle:hover {
    background: rgba(59, 130, 246, 120);
}
"""
)


def stylesheet() -> str:
    tokens = {**COLORS, **resolved_fonts()}
    return _QSS.substitute(tokens)


def palette() -> QPalette:
    result = QPalette()
    result.setColor(QPalette.ColorRole.Window, QColor(COLORS["bg"]))
    result.setColor(QPalette.ColorRole.WindowText, QColor(COLORS["text"]))
    result.setColor(QPalette.ColorRole.Base, QColor(COLORS["surface_muted"]))
    result.setColor(QPalette.ColorRole.AlternateBase, QColor(COLORS["surface"]))
    result.setColor(QPalette.ColorRole.Text, QColor(COLORS["text"]))
    result.setColor(QPalette.ColorRole.Button, QColor(COLORS["surface_raised"]))
    result.setColor(QPalette.ColorRole.ButtonText, QColor(COLORS["text"]))
    result.setColor(QPalette.ColorRole.Highlight, QColor(COLORS["accent"]))
    result.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    result.setColor(QPalette.ColorRole.ToolTipBase, QColor(COLORS["surface_high"]))
    result.setColor(QPalette.ColorRole.ToolTipText, QColor(COLORS["text"]))
    result.setColor(QPalette.ColorRole.PlaceholderText, QColor(COLORS["text_faint"]))
    result.setColor(QPalette.ColorRole.Mid, QColor(COLORS["border_strong"]))
    result.setColor(QPalette.ColorRole.Light, QColor(COLORS["surface_raised"]))
    result.setColor(QPalette.ColorRole.Dark, QColor(COLORS["border_strong"]))
    result.setColor(QPalette.ColorRole.Link, QColor(COLORS["accent_text"]))
    result.setColor(QPalette.ColorRole.LinkVisited, QColor(COLORS["accent_text"]))
    result.setColor(
        QPalette.ColorGroup.Disabled,
        QPalette.ColorRole.Text,
        QColor(COLORS["text_disabled"]),
    )
    result.setColor(
        QPalette.ColorGroup.Disabled,
        QPalette.ColorRole.ButtonText,
        QColor(COLORS["text_disabled"]),
    )
    return result


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    app.setPalette(palette())
    fonts = resolved_fonts()
    font = QFont(fonts["font_ui"], 10)
    font.setHintingPreference(QFont.HintingPreference.PreferDefaultHinting)
    app.setFont(font)
    app.setStyleSheet(stylesheet())
    app.setWindowIcon(app_icon())


def _draw_eye_mark(painter: QPainter, rect: QRectF, stroke: float, color: QColor, iris: QColor) -> None:
    cx, cy = rect.center().x(), rect.center().y()
    rx = rect.width() * 0.44
    ry = rect.height() * 0.31

    path = QPainterPath()
    path.moveTo(cx - rx, cy)
    path.cubicTo(cx - rx * 0.52, cy - ry * 1.48, cx + rx * 0.52, cy - ry * 1.48, cx + rx, cy)
    path.cubicTo(cx + rx * 0.52, cy + ry * 1.48, cx - rx * 0.52, cy + ry * 1.48, cx - rx, cy)

    pen = QPen(color, stroke)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)

    iris_r = min(rect.width(), rect.height()) * 0.165
    painter.setPen(QPen(iris, stroke * 0.92))
    painter.drawEllipse(QPointF(cx, cy), iris_r, iris_r)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(iris)
    painter.drawEllipse(QPointF(cx, cy), iris_r * 0.44, iris_r * 0.44)


@lru_cache(maxsize=16)
def eye_pixmap(size: int = 24, tile: bool = False) -> QPixmap:
    """Crisp retina-scaled glowing eye brand mark inspired by ScreenHelp."""
    dpr = 2
    px = size * dpr
    pixmap = QPixmap(px, px)
    pixmap.fill(Qt.GlobalColor.transparent)
    pixmap.setDevicePixelRatio(float(dpr))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    if tile:
        bg = QLinearGradient(0, 0, size, size)
        bg.setColorAt(0.0, QColor(59, 130, 246, 56))
        bg.setColorAt(1.0, QColor(14, 22, 42, 240))
        painter.setBrush(bg)
        painter.setPen(QPen(QColor(96, 165, 250, 128), 1.0))
        radius = size * 0.28
        painter.drawRoundedRect(QRectF(0.75, 0.75, size - 1.5, size - 1.5), radius, radius)

        glow = QRadialGradient(QPointF(size * 0.5, size * 0.5), size * 0.46)
        glow.setColorAt(0.0, QColor(56, 207, 255, 64))
        glow.setColorAt(1.0, QColor(56, 207, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(size * 0.5, size * 0.5), size * 0.44, size * 0.44)
        inset = size * 0.15
    else:
        glow = QRadialGradient(QPointF(size * 0.5, size * 0.5), size * 0.48)
        glow.setColorAt(0.0, QColor(59, 130, 246, 72))
        glow.setColorAt(1.0, QColor(59, 130, 246, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(size * 0.5, size * 0.5), size * 0.48, size * 0.48)
        inset = size * 0.04

    _draw_eye_mark(
        painter,
        QRectF(inset, inset, size - inset * 2, size - inset * 2),
        stroke=max(1.4, size * 0.082),
        color=QColor("#5491F8"),
        iris=QColor("#38CFFF"),
    )
    painter.end()
    return pixmap


@lru_cache(maxsize=1)
def app_icon() -> QIcon:
    """Draw the glowing electric-blue eye app icon (no binary assets needed)."""
    pixmap = QPixmap(256, 256)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    bg = QLinearGradient(12, 12, 244, 244)
    bg.setColorAt(0.0, QColor("#101D38"))
    bg.setColorAt(0.55, QColor("#0A1224"))
    bg.setColorAt(1.0, QColor("#060A15"))
    painter.setBrush(bg)
    painter.setPen(QPen(QColor(59, 130, 246, 175), 6))
    painter.drawRoundedRect(10, 10, 236, 236, 62, 62)

    glow = QRadialGradient(QPointF(128, 128), 108)
    glow.setColorAt(0.0, QColor(56, 207, 255, 88))
    glow.setColorAt(0.52, QColor(59, 130, 246, 46))
    glow.setColorAt(1.0, QColor(59, 130, 246, 0))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(glow)
    painter.drawEllipse(QPointF(128, 128), 108, 108)

    _draw_eye_mark(
        painter,
        QRectF(36, 36, 184, 184),
        stroke=14.0,
        color=QColor("#5491F8"),
        iris=QColor("#38CFFF"),
    )
    painter.end()
    return QIcon(pixmap)


def _paint_icon(kind: str, color: QColor, size: int = 20, stroke: float = 1.65) -> QPixmap:
    dpr = 2
    pixmap = QPixmap(size * dpr, size * dpr)
    pixmap.fill(Qt.GlobalColor.transparent)
    pixmap.setDevicePixelRatio(float(dpr))
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    scale = size / 20.0
    painter.scale(scale, scale)

    pen = QPen(color, stroke)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if kind == "eye":
        _draw_eye_mark(painter, QRectF(1.5, 1.5, 17, 17), stroke=stroke, color=color, iris=color)
    elif kind == "eye_off":
        path = QPainterPath()
        path.moveTo(2.4, 10)
        path.cubicTo(5.8, 5.0, 14.2, 5.0, 17.6, 10)
        path.cubicTo(14.2, 15.0, 5.8, 15.0, 2.4, 10)
        painter.drawPath(path)
        painter.drawEllipse(QPointF(10, 10), 2.3, 2.3)
        painter.drawLine(QPointF(3.2, 3.2), QPointF(16.8, 16.8))
    elif kind == "camera":
        painter.drawRoundedRect(QRectF(2.5, 5.5, 15, 10.5), 2.4, 2.4)
        hood = QPainterPath()
        hood.moveTo(6.6, 5.5)
        hood.lineTo(8.0, 3.5)
        hood.lineTo(12.0, 3.5)
        hood.lineTo(13.4, 5.5)
        painter.drawPath(hood)
        painter.drawEllipse(QPointF(10, 10.8), 2.6, 2.6)
    elif kind == "spark":
        star = QPainterPath()
        star.moveTo(10, 2.6)
        star.quadTo(10.6, 9.4, 17.4, 10)
        star.quadTo(10.6, 10.6, 10, 17.4)
        star.quadTo(9.4, 10.6, 2.6, 10)
        star.quadTo(9.4, 9.4, 10, 2.6)
        painter.drawPath(star)
    elif kind == "bolt":
        bolt = QPainterPath()
        bolt.moveTo(11.4, 2.5)
        bolt.lineTo(4.8, 10.8)
        bolt.lineTo(9.8, 10.8)
        bolt.lineTo(8.6, 17.5)
        bolt.lineTo(15.2, 9.2)
        bolt.lineTo(10.2, 9.2)
        bolt.closeSubpath()
        painter.drawPath(bolt)
    elif kind == "keyboard":
        painter.drawRoundedRect(QRectF(2.2, 5.0, 15.6, 10.0), 2.4, 2.4)
        for x in (5.2, 8.2, 11.2, 14.2):
            painter.drawPoint(QPointF(x, 8.2))
        painter.drawLine(QPointF(6.2, 11.8), QPointF(13.8, 11.8))
    elif kind == "prompts" or kind == "pin":
        painter.drawLine(QPointF(6.5, 3.5), QPointF(13.5, 3.5))
        painter.drawLine(QPointF(7.6, 3.5), QPointF(6.8, 9.5))
        painter.drawLine(QPointF(12.4, 3.5), QPointF(13.2, 9.5))
        painter.drawLine(QPointF(5.0, 11.2), QPointF(15.0, 11.2))
        painter.drawLine(QPointF(6.8, 9.5), QPointF(5.0, 11.2))
        painter.drawLine(QPointF(13.2, 9.5), QPointF(15.0, 11.2))
        painter.drawLine(QPointF(10.0, 11.2), QPointF(10.0, 17.2))
    elif kind == "scan" or kind == "region":
        # Four viewfinder brackets.
        for x, y, dx, dy in (
            (3, 3, 3.6, 3.6),
            (17, 3, -3.6, 3.6),
            (3, 17, 3.6, -3.6),
            (17, 17, -3.6, -3.6),
        ):
            painter.drawLine(QPointF(x, y), QPointF(x + dx, y))
            painter.drawLine(QPointF(x, y), QPointF(x, y + dy))
        if kind == "scan":
            painter.drawLine(QPointF(4.2, 10), QPointF(15.8, 10))
        else:
            painter.drawRoundedRect(QRectF(6.8, 6.8, 6.4, 6.4), 1.0, 1.0)
    elif kind == "send":
        plane = QPainterPath()
        plane.moveTo(17.0, 3.2)
        plane.lineTo(9.8, 16.8)
        plane.lineTo(8.0, 11.4)
        plane.lineTo(2.8, 9.6)
        plane.closeSubpath()
        painter.drawPath(plane)
        painter.drawLine(QPointF(17.0, 3.2), QPointF(8.0, 11.4))
    elif kind == "list":
        for y in (5.5, 10.0, 14.5):
            painter.drawPoint(QPointF(4.0, y))
            painter.drawLine(QPointF(7.2, y), QPointF(16.2, y))
    elif kind == "sidebar":
        painter.drawRoundedRect(QRectF(2.8, 3.6, 14.4, 12.8), 2.4, 2.4)
        painter.drawLine(QPointF(7.4, 3.8), QPointF(7.4, 16.2))
    elif kind == "chat":
        bubble = QPainterPath()
        bubble.addRoundedRect(QRectF(3, 3.5, 14, 10.8), 3.4, 3.4)
        painter.drawPath(bubble)
        painter.drawLine(QPointF(7.0, 14.3), QPointF(5.8, 16.9))
        painter.drawLine(QPointF(5.8, 16.9), QPointF(9.8, 14.3))
    elif kind == "dashboard":
        painter.drawRoundedRect(QRectF(3, 3, 6, 6), 1.5, 1.5)
        painter.drawRoundedRect(QRectF(11, 3, 6, 6), 1.5, 1.5)
        painter.drawRoundedRect(QRectF(3, 11, 6, 6), 1.5, 1.5)
        painter.drawRoundedRect(QRectF(11, 11, 6, 6), 1.5, 1.5)
    elif kind == "create" or kind == "plus":
        painter.drawEllipse(QRectF(3, 3, 14, 14))
        painter.drawLine(QPointF(10, 7.0), QPointF(10, 13.0))
        painter.drawLine(QPointF(7.0, 10), QPointF(13.0, 10))
    elif kind == "history":
        painter.drawEllipse(QRectF(3, 3, 14, 14))
        painter.drawLine(QPointF(10, 5.8), QPointF(10, 10.4))
        painter.drawLine(QPointF(10, 10.4), QPointF(13.0, 12.0))
    elif kind == "settings":
        for y in (5.4, 10.0, 14.6):
            painter.drawLine(QPointF(3, y), QPointF(17, y))
        painter.drawEllipse(QPointF(7.2, 5.4), 2.1, 2.1)
        painter.drawEllipse(QPointF(13.0, 10.0), 2.1, 2.1)
        painter.drawEllipse(QPointF(8.4, 14.6), 2.1, 2.1)
    elif kind == "paperclip":
        clip = QPainterPath()
        clip.moveTo(14.6, 8.6)
        clip.lineTo(8.4, 14.8)
        clip.quadTo(5.2, 18.0, 2.8, 15.6)
        clip.quadTo(0.4, 13.2, 3.6, 10.0)
        clip.lineTo(10.8, 2.8)
        clip.quadTo(13.0, 0.6, 14.8, 2.4)
        clip.quadTo(16.6, 4.2, 14.4, 6.4)
        clip.lineTo(7.4, 13.4)
        clip.quadTo(6.3, 14.5, 5.4, 13.6)
        clip.quadTo(4.5, 12.7, 5.6, 11.6)
        clip.lineTo(11.6, 5.6)
        painter.drawPath(clip)
    elif kind == "copy":
        painter.drawRoundedRect(QRectF(7.2, 7.2, 9.6, 9.6), 1.8, 1.8)
        back = QPainterPath()
        back.moveTo(7.2, 12.6)
        back.lineTo(4.8, 12.6)
        back.quadTo(3.2, 12.6, 3.2, 11.0)
        back.lineTo(3.2, 4.8)
        back.quadTo(3.2, 3.2, 4.8, 3.2)
        back.lineTo(11.0, 3.2)
        back.quadTo(12.6, 3.2, 12.6, 4.8)
        back.lineTo(12.6, 7.2)
        painter.drawPath(back)
    elif kind == "tray":
        # Open tray receptacle with arrow pointing down into it.
        tray = QPainterPath()
        tray.moveTo(3.0, 11.6)
        tray.lineTo(3.0, 14.8)
        tray.quadTo(3.0, 16.6, 4.8, 16.6)
        tray.lineTo(15.2, 16.6)
        tray.quadTo(17.0, 16.6, 17.0, 14.8)
        tray.lineTo(17.0, 11.6)
        painter.drawPath(tray)
        painter.drawLine(QPointF(10.0, 3.4), QPointF(10.0, 12.2))
        painter.drawLine(QPointF(6.8, 9.2), QPointF(10.0, 12.4))
        painter.drawLine(QPointF(13.2, 9.2), QPointF(10.0, 12.4))
    else:
        painter.drawEllipse(QPointF(10, 10), 5.5, 5.5)

    painter.end()
    return pixmap


@lru_cache(maxsize=128)
def glyph_pixmap(
    kind: str, color: str = "#93B4FD", size: int = 18, stroke: float = 1.7
) -> QPixmap:
    """Single-color crisp vector pixmap (memoized) for icon tiles and labels."""
    return _paint_icon(kind, QColor(color), size=size, stroke=stroke)


@lru_cache(maxsize=128)
def tinted_icon(
    kind: str, color: str = "#FFFFFF", size: int = 16, stroke: float = 1.75
) -> QIcon:
    """Single-color cached QIcon for buttons and menu items."""
    icon = QIcon()
    px = _paint_icon(kind, QColor(color), size=size, stroke=stroke)
    icon.addPixmap(px, QIcon.Mode.Normal, QIcon.State.Off)
    icon.addPixmap(px, QIcon.Mode.Active, QIcon.State.Off)
    return icon


@lru_cache(maxsize=64)
def nav_icon(kind: str) -> QIcon:
    """Cached thin-stroke outline icon that brightens when selected."""
    icon = QIcon()
    for state, color in (
        (QIcon.State.Off, QColor(COLORS["text_muted"])),
        (QIcon.State.On, QColor(COLORS["accent_text"])),
    ):
        px = _paint_icon(kind, color, size=18, stroke=1.65)
        icon.addPixmap(px, QIcon.Mode.Normal, state)
        icon.addPixmap(px, QIcon.Mode.Active, state)
    return icon
