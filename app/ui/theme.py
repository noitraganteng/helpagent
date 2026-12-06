"""Visual tokens, application palette and the global stylesheet."""

from __future__ import annotations

from string import Template

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QApplication

from app.core.config import ASSETS_DIR

COLORS = {
    "assets": ASSETS_DIR.as_posix(),
    "bg": "#0D1017",
    "surface": "#151926",
    "surface_muted": "#1A1E2C",
    "surface_high": "#23283A",
    "border": "#262C3B",
    "border_strong": "#3A4154",
    "text": "#EEF1F8",
    "text_muted": "#A7B0C4",
    "text_faint": "#7E889E",
    "accent": "#FE7188",
    "accent_hover": "#FF8FA3",
    "accent_pressed": "#E85D77",
    "accent_soft": "#2C1B26",
    "accent_2": "#A78BFA",
    "accent_2_soft": "#201B30",
    "success": "#34D399",
    "success_soft": "#122A22",
    "danger": "#FF8A8E",
    "danger_soft": "#2A1A1E",
    "warning": "#E8C07A",
    "warning_soft": "#2A2418",
    "sidebar": "#11141D",
    "sidebar_hover": "#1B1F2D",
    "sidebar_active": "#2A1C26",
    "sidebar_text": "#A7B0C4",
    "sidebar_muted": "#7E889E",
}

_QSS = Template(
    """
* {
    font-family: "Segoe UI";
}
QWidget {
    color: ${text};
    font-size: 14px;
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
    padding: 8px 10px;
    border-radius: 8px;
    font-size: 12px;
}
QDialog {
    background: ${surface};
}

/* ---------------------------------------------------------------- sidebar */
QWidget#sidebar {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #151827, stop:1 #10131E);
    border-right: 1px solid ${border};
}
QLabel#brandName {
    color: #FFFFFF;
    font-family: "Segoe UI";
    font-size: 18px;
    font-weight: 700;
    letter-spacing: -0.2px;
}
QLabel#brandTag {
    color: ${sidebar_muted};
    font-family: "Segoe UI";
    font-size: 11px;
    font-weight: 400;
    letter-spacing: 0px;
}
QPushButton#navButton {
    color: ${sidebar_text};
    background: transparent;
    border: 1px solid transparent;
    border-radius: 12px;
    padding: 10px 12px;
    text-align: left;
    font-size: 13.5px;
    font-weight: 500;
}
QPushButton#navButton:hover {
    background: ${sidebar_hover};
    color: #EEF1F8;
}
QPushButton#navButton:checked {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0.4,
        stop:0 #1B3030, stop:1 #17242A);
    color: #EEF1F8;
    border: 1px solid #5A3342;
    font-weight: 600;
}
QFrame#sidebarCard {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 ${surface}, stop:1 #11151F);
    border: 1px solid ${border};
    border-radius: 14px;
}
QLabel#sidebarStatus {
    color: ${sidebar_text};
    font-size: 12px;
    font-weight: 600;
}
QLabel#sidebarStatusMuted {
    color: ${sidebar_muted};
    font-size: 11px;
}
QLabel#versionLabel {
    color: #5F687A;
    font-size: 10.5px;
    padding-left: 4px;
}
QLabel#statusDot[ok="true"] {
    color: ${success};
    font-size: 12px;
}
QLabel#statusDot[ok="false"] {
    color: ${warning};
    font-size: 12px;
}
QPushButton#sidebarLink {
    color: #FFA8B6;
    background: transparent;
    border: none;
    padding: 0;
    font-size: 12px;
    font-weight: 700;
    text-align: left;
}
QPushButton#sidebarLink:hover {
    color: #FFC7D0;
}

/* ---------------------------------------------------------------- typography */
QLabel#h1 {
    font-family: "Segoe UI";
    font-size: 28px;
    font-weight: 600;
    letter-spacing: -0.5px;
    color: ${text};
}
QLabel#h2 {
    font-family: "Segoe UI";
    font-size: 18px;
    font-weight: 600;
    letter-spacing: -0.2px;
}
QLabel#h3 {
    font-size: 14px;
    font-weight: 600;
}
QLabel#eyebrow {
    color: ${accent};
    font-family: "Segoe UI";
    font-size: 10.5px;
    font-weight: 600;
    letter-spacing: 1.5px;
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
    font-family: "Segoe UI";
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 0.2px;
}
QLabel#fieldHint {
    color: ${text_faint};
    font-size: 12px;
}
QLabel#statValue {
    font-family: "Segoe UI";
    font-size: 30px;
    font-weight: 600;
    letter-spacing: -0.4px;
}
QLabel#statLabel {
    color: ${text_muted};
    font-size: 12.5px;
}
QLabel#emptyGlyph {
    color: ${accent};
    font-size: 26px;
    font-weight: 600;
    background: transparent;
}
QLabel#promptText {
    font-size: 22px;
    font-weight: 600;
    letter-spacing: -0.2px;
}
QLabel#ringCaption {
    color: ${text_muted};
    font-size: 12px;
    font-weight: 600;
}

/* ---------------------------------------------------------------- surfaces */
QFrame#card {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 #171B28, stop:1 #131722);
    border: 1px solid ${border};
    border-radius: 20px;
}
QFrame#statCard {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #171B28, stop:1 #151926);
    border: 1px solid ${border};
    border-radius: 20px;
}
QFrame#questionCard {
    background: ${surface};
    border: 1px solid ${border};
    border-radius: 16px;
}
QFrame#questionCard:hover {
    border-color: ${border_strong};
}
QFrame#listRow {
    background: transparent;
    border: 1px solid transparent;
    border-radius: 14px;
}
QFrame#listRow[hover="true"] {
    background: ${surface_muted};
    border-color: ${border};
}
QLabel#chevron {
    color: ${text_faint};
    font-size: 18px;
}
QFrame#divider {
    background: ${border};
    border: none;
    max-height: 1px;
    min-height: 1px;
}
QFrame#softPanel {
    background: ${surface_muted};
    border: 1px solid ${border};
    border-radius: 14px;
}
QFrame#emptyCircle {
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.85,
        stop:0 ${accent_soft}, stop:1 ${surface});
    border: 1px solid #5A3342;
    border-radius: 27px;
}
QWidget#pageVeil {
    background: ${bg};
}

/* ---------------------------------------------------------------- badges */
QFrame#badge {
    border: 1px solid transparent;
    border-radius: 999px;
}
QLabel#badgeText {
    background: transparent;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.3px;
}
QFrame#badge[tone="accent"] {
    background: ${accent_soft};
    border-color: #5A3342;
}
QFrame#badge[tone="accent"] QLabel#badgeText {
    color: #FFA8B6;
}
QFrame#badge[tone="neutral"] {
    background: #141821;
    border-color: ${border};
}
QFrame#badge[tone="neutral"] QLabel#badgeText {
    color: ${text_muted};
}
QFrame#badge[tone="success"] {
    background: ${success_soft};
    border-color: #1F4A33;
}
QFrame#badge[tone="success"] QLabel#badgeText {
    color: #6FE39A;
}
QFrame#badge[tone="danger"] {
    background: ${danger_soft};
    border-color: #5A2A32;
}
QFrame#badge[tone="danger"] QLabel#badgeText {
    color: #FFB3B6;
}
QFrame#badge[tone="warning"] {
    background: ${warning_soft};
    border-color: #5A4520;
}
QFrame#badge[tone="warning"] QLabel#badgeText {
    color: #F0D3A4;
}
QFrame#badge[tone="dark"] {
    background: #1E2333;
    border-color: #2E3548;
}
QFrame#badge[tone="dark"] QLabel#badgeText {
    color: #DDE3EF;
}

/* ---------------------------------------------------------------- buttons */
QPushButton {
    background: #1A1E2C;
    border: 1px solid #303748;
    border-radius: 12px;
    padding: 9px 16px;
    font-size: 13px;
    font-weight: 500;
    color: #E4E9F2;
}
QPushButton:hover {
    background: #222738;
    border-color: #3A4154;
}
QPushButton:pressed {
    background: #141821;
}
QPushButton:disabled {
    color: #626B7E;
    background: #131722;
    border-color: #262C3B;
}
QPushButton#primaryButton {
    background: #FE7188;
    border: 1px solid #FF9AAF;
    color: #FFFFFF;
    font-weight: 600;
    font-size: 13.5px;
}
QPushButton#primaryButton:hover {
    background: #FF8FA3;
    border-color: #FFB3C0;
}
QPushButton#primaryButton:pressed {
    background: #E85D77;
}
QPushButton#primaryButton:disabled {
    background: #1A1E2C;
    border-color: #262C3B;
    color: #626B7E;
}
QPushButton#dangerButton {
    background: #21181C;
    border: 1px solid #5A2A32;
    color: #FF8A8E;
    font-weight: 600;
}
QPushButton#dangerButton:hover {
    background: #2A1A1E;
    border-color: #6A3A42;
}
QPushButton#quietButton {
    background: transparent;
    border: none;
    border-radius: 8px;
    color: ${text_muted};
    padding: 6px 10px;
    font-size: 12px;
}
QPushButton#quietButton:hover {
    background: #202433;
    color: #E4E9F2;
}
QPushButton#quietButton:disabled {
    color: #4F586A;
    background: transparent;
}
QPushButton#linkButton {
    background: transparent;
    border: none;
    color: ${accent_hover};
    padding: 2px 2px;
    font-weight: 700;
    font-size: 13px;
}
QPushButton#linkButton:hover {
    color: #FFB3C0;
}
QPushButton#dangerLink {
    background: transparent;
    border: none;
    color: #FF8A8E;
    padding: 5px 9px;
    font-size: 12px;
}
QPushButton#dangerLink:hover {
    background: #2A1A1E;
    border-radius: 8px;
}
QPushButton#dangerLink:disabled {
    color: #626B7E;
    background: transparent;
}
QPushButton#chipButton {
    background: #141821;
    border: 1px solid #303748;
    border-radius: 999px;
    padding: 6px 14px;
    font-size: 12px;
    color: ${text_muted};
}
QPushButton#chipButton:hover {
    border-color: ${accent};
    color: #FFA8B6;
    background: #241A25;
}

/* ---------------------------------------------------------------- inputs */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QComboBox {
    background: #171B28;
    border: 1px solid #2A3042;
    border-radius: 10px;
    padding: 9px 12px;
    color: #E4E9F2;
    selection-background-color: ${accent};
    selection-color: #FFFFFF;
}
QLineEdit:hover, QPlainTextEdit:hover, QTextEdit:hover, QSpinBox:hover, QComboBox:hover {
    border-color: #3A4154;
}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus, QComboBox:focus {
    border: 1px solid #FE7188;
}
QLineEdit:disabled, QPlainTextEdit:disabled, QTextEdit:disabled, QSpinBox:disabled, QComboBox:disabled {
    background: #131722;
    color: #626B7E;
    border-color: #262C3B;
}
QLineEdit#titleInput {
    font-family: "Segoe UI";
    font-size: 24px;
    font-weight: 600;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 4px 8px;
    background: transparent;
}
QLineEdit#titleInput:hover {
    border-color: ${border};
    background: #141822;
}
QLineEdit#titleInput:focus {
    border-color: ${accent};
    background: #141822;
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
    background: #171B28;
    border: 1px solid #2A3042;
    border-radius: 10px;
    padding: 6px;
    selection-background-color: ${accent_soft};
    selection-color: #FFA8B6;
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
    border-top-right-radius: 11px;
}
QSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 22px;
    height: 17px;
    border: none;
    background: transparent;
    border-bottom-right-radius: 11px;
}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {
    background: #202433;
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
QCheckBox {
    spacing: 8px;
    color: ${text_muted};
}
QCheckBox:disabled {
    color: #626B7E;
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border: 1px solid #3A4154;
    border-radius: 5px;
    background: #12151F;
}
QCheckBox::indicator:hover {
    border-color: ${accent_hover};
}
QCheckBox::indicator:checked {
    background: ${accent};
    border-color: #FF9AAF;
    image: url("${assets}/check.svg");
}
QCheckBox::indicator:disabled {
    background: #131722;
    border-color: #262C3B;
}
QRadioButton::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #3A4154;
    border-radius: 8px;
    background: #12151F;
}
QRadioButton::indicator:hover {
    border-color: ${accent_hover};
}
QRadioButton::indicator:checked {
    border: 1px solid #FF9AAF;
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 #FE7188, stop:0.34 #FE7188, stop:0.4 #12151F, stop:1 #12151F);
}
QRadioButton::indicator:disabled {
    background: #131722;
    border-color: #262C3B;
}
QRadioButton#optionRadio {
    background: #141822;
    border: 1px solid #2A3042;
    border-radius: 14px;
    padding: 14px 16px;
    spacing: 10px;
    color: #E4E9F2;
}
QRadioButton#optionRadio:hover {
    border-color: #3A4154;
    background: #1B1F2D;
}
QRadioButton#optionRadio:checked {
    border: 1px solid ${accent};
    background: #2C1B26;
    font-weight: 600;
}

/* ---------------------------------------------------------------- alerts */
QFrame#alert {
    border-radius: 14px;
    border: 1px solid ${border};
    background: ${surface_muted};
}
QFrame#alert[tone="error"] {
    background: #2A1A1E;
    border-color: #5A2A32;
}
QFrame#alert[tone="warning"] {
    background: #2A2418;
    border-color: #5A4520;
}
QFrame#alert[tone="success"] {
    background: #132A22;
    border-color: #1F5140;
}
QFrame#alert[tone="info"] {
    background: #241A25;
    border-color: #5A3342;
}
QLabel#alertText {
    color: ${text_muted};
    font-size: 13px;
}
QLabel#alertText[tone="error"] {
    color: #FFB3B6;
}
QLabel#alertText[tone="warning"] {
    color: #F0D3A4;
}
QLabel#alertText[tone="success"] {
    color: #7BE7C0;
}
QLabel#alertText[tone="info"] {
    color: #FFB3C0;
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
    width: 8px;
    margin: 2px;
}
QScrollBar::handle:vertical {
    background: #303748;
    border-radius: 4px;
    min-height: 32px;
}
QScrollBar::handle:vertical:hover {
    background: #485068;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: transparent;
}
QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 2px;
}
QScrollBar::handle:horizontal {
    background: #303748;
    border-radius: 4px;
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
    background: #23283A;
    border: none;
    border-radius: 6px;
    min-height: 8px;
    max-height: 8px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 ${accent_hover}, stop:1 ${accent});
    border-radius: 6px;
}

/* ---------------------------------------------------------------- tables */
QTableWidget {
    background: ${surface};
    border: none;
    gridline-color: transparent;
    selection-background-color: ${accent_soft};
    selection-color: #FFA8B6;
    alternate-background-color: ${surface};
    outline: none;
}
QTableWidget::item {
    padding: 10px 8px;
    border-bottom: 1px solid #262C3B;
}
QTableWidget::item:selected {
    background: ${accent_soft};
    color: #FFA8B6;
}
QHeaderView::section {
    background: transparent;
    color: ${text_faint};
    border: none;
    border-bottom: 1px solid ${border};
    padding: 10px 8px;
    font-family: "Segoe UI";
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.8px;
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
    border-radius: 10px;
    font-weight: 600;
    font-size: 13px;
}
QTabBar::tab:hover {
    background: ${surface_muted};
    color: ${text};
}
QTabBar::tab:selected {
    background: ${accent_soft};
    color: #FFA8B6;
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
    background: #171B28;
    border: 1px solid #2A3042;
    border-radius: 10px;
    padding: 6px;
}
QMenu::item {
    padding: 8px 18px;
    border-radius: 6px;
}
QMenu::item:selected {
    background: ${accent_soft};
    color: #FFA8B6;
}

/* ---------------------------------------------------------------- toast */
QLabel#toast {
    background: #1A1E2C;
    color: ${text};
    border: 1px solid ${accent};
    border-radius: 14px;
    padding: 12px 18px;
    font-size: 13px;
    font-weight: 600;
}

/* ---------------------------------------------------------------- chat */
QWidget#chatListPanel {
    background: #0F121A;
    border-right: 1px solid ${border};
}
QListWidget#chatList {
    background: transparent;
    border: none;
    outline: none;
    padding: 2px;
}
QListWidget#chatList::item {
    padding: 10px 12px;
    border-radius: 10px;
    color: ${text_muted};
}
QListWidget#chatList::item:hover {
    background: #1B1F2D;
    color: ${text};
}
QListWidget#chatList::item:selected {
    background: ${accent_soft};
    color: #FFA8B6;
    font-weight: 600;
}
QLabel#chatTitle {
    font-family: "Segoe UI";
    font-size: 20px;
    font-weight: 600;
}
QLabel#chatWelcomeTitle {
    font-family: "Segoe UI";
    font-size: 32px;
    font-weight: 600;
    letter-spacing: -0.6px;
}
QLabel#avatarText {
    color: #FFFFFF;
    font-size: 10px;
    font-weight: 800;
    background: transparent;
}
QFrame#avatar {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #FF8FA3, stop:1 #E85D77);
    border-radius: 14px;
}
QFrame#assistantBubble {
    background: #171B28;
    border: 1px solid #262C3B;
    border-radius: 18px;
}
QFrame#userBubble {
    background: #2A1B24;
    border: 1px solid #5A3342;
    border-radius: 18px;
}
QFrame#errorBubble {
    background: #21181C;
    border: 1px solid #5A2A32;
    border-radius: 18px;
}
QLabel#attachmentChip {
    background: #11151F;
    border: 1px solid #2A3042;
    border-radius: 8px;
    padding: 3px 9px;
    color: ${text_muted};
    font-size: 11px;
}
QFrame#attachmentChip {
    background: #11151F;
    border: 1px solid #2A3042;
    border-radius: 9px;
}
QLabel#attachmentName {
    color: ${text_muted};
    font-size: 11px;
    background: transparent;
}
QLabel#streamingText {
    font-size: 14px;
    color: ${text};
}
QLabel#chatErrorText {
    color: #FF8A8E;
    font-size: 12px;
    font-weight: 600;
}
QFrame#codeBlock {
    background: #0D1017;
    border: 1px solid #262C3B;
    border-radius: 12px;
}
QLabel#codeLang {
    color: #7E889E;
    font-family: "Consolas";
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#codeText {
    color: #DDE3EF;
    font-family: "Consolas";
    font-size: 12px;
}
QPushButton#codeCopyButton {
    background: transparent;
    border: none;
    color: ${text_muted};
    font-size: 11px;
    padding: 2px 6px;
}
QPushButton#codeCopyButton:hover {
    background: #222738;
    border-radius: 5px;
    color: ${text};
}
QFrame#composerFrame {
    background: #161A26;
    border: 1px solid #303748;
    border-radius: 20px;
}
QPlainTextEdit#composerInput {
    background: transparent;
    border: none;
    padding: 10px 6px;
    font-size: 14px;
}
QPlainTextEdit#composerInput:hover, QPlainTextEdit#composerInput:focus {
    border: none;
}
QPushButton#exampleCard {
    background: ${surface};
    border: 1px solid #2A3042;
    border-radius: 12px;
    padding: 12px 16px;
    text-align: left;
    color: #DDE3EF;
    font-size: 13px;
}
QPushButton#exampleCard:hover {
    border-color: ${accent};
    background: #241A25;
    color: #FFC7D0;
}

/* ---------------------------------------------------------------- screen overlay */
QWidget#screenOverlay {
    background: ${surface};
    border: 1px solid ${border};
}
QFrame#overlayHeader {
    background: #0A0D12;
    border: none;
    border-bottom: 1px solid #262C3B;
}
QLabel#overlayTitle {
    color: #FFFFFF;
    font-family: "Segoe UI";
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 0.3px;
}
QLabel#overlayDot {
    color: ${accent};
    font-size: 11px;
}
QPushButton#overlayButton {
    background: transparent;
    border: none;
    color: #C4CCD9;
    padding: 2px;
    border-radius: 6px;
    font-size: 14px;
}
QPushButton#overlayButton:hover {
    background: #202433;
    color: #FFFFFF;
}
QPushButton#overlayCapture {
    background: #FE7188;
    border: 1px solid #FF9AAF;
    border-radius: 10px;
    color: #FFFFFF;
    padding: 6px 14px;
    font-size: 12px;
    font-weight: 600;
}
QPushButton#overlayCapture:hover {
    background: #FF8FA3;
    border-color: #FFB3C0;
}
QPushButton#overlayCapture:disabled {
    background: #1A1E2C;
    border-color: #262C3B;
    color: #626B7E;
}
QLabel#overlayPreview {
    background: #0F121A;
    border: 1px dashed #3A4154;
    border-radius: 12px;
    color: ${text_faint};
    font-size: 12px;
}
QLabel#overlayStatus {
    color: ${text_muted};
    font-size: 11px;
}
QPlainTextEdit#overlayEditor {
    font-size: 13px;
    color: ${text};
}
QLabel#overlayAnswerTitle {
    color: ${text};
    font-size: 12px;
    font-weight: 700;
}
QTextBrowser#overlayAnswer {
    background: #12151F;
    border: 1px solid #2A3042;
    border-radius: 12px;
    padding: 4px;
    color: ${text};
}
QPushButton#overlayStop {
    background: ${danger_soft};
    border: 1px solid #5A2A32;
    border-radius: 8px;
    color: #FF8A8E;
    padding: 4px 12px;
    font-size: 11px;
    font-weight: 600;
}
QPushButton#overlayStop:hover {
    border-color: #6A3A42;
}
QSplitter::handle {
    background: #262C3B;
}
QSplitter::handle:hover {
    background: #3A4154;
}
"""
)


def stylesheet() -> str:
    return _QSS.substitute(COLORS)


def palette() -> QPalette:
    result = QPalette()
    result.setColor(QPalette.ColorRole.Window, QColor(COLORS["bg"]))
    result.setColor(QPalette.ColorRole.WindowText, QColor(COLORS["text"]))
    result.setColor(QPalette.ColorRole.Base, QColor("#141822"))
    result.setColor(QPalette.ColorRole.AlternateBase, QColor(COLORS["surface_muted"]))
    result.setColor(QPalette.ColorRole.Text, QColor(COLORS["text"]))
    result.setColor(QPalette.ColorRole.Button, QColor(COLORS["surface"]))
    result.setColor(QPalette.ColorRole.ButtonText, QColor(COLORS["text"]))
    result.setColor(QPalette.ColorRole.Highlight, QColor(COLORS["accent"]))
    result.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    result.setColor(QPalette.ColorRole.ToolTipBase, QColor(COLORS["surface_high"]))
    result.setColor(QPalette.ColorRole.ToolTipText, QColor(COLORS["text"]))
    result.setColor(QPalette.ColorRole.PlaceholderText, QColor(COLORS["text_faint"]))
    result.setColor(QPalette.ColorRole.Mid, QColor(COLORS["border_strong"]))
    result.setColor(QPalette.ColorRole.Light, QColor(COLORS["surface"]))
    result.setColor(QPalette.ColorRole.Dark, QColor(COLORS["border_strong"]))
    result.setColor(QPalette.ColorRole.Link, QColor(COLORS["accent_hover"]))
    result.setColor(QPalette.ColorRole.LinkVisited, QColor(COLORS["accent_hover"]))
    result.setColor(
        QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(COLORS["text_faint"])
    )
    result.setColor(
        QPalette.ColorGroup.Disabled,
        QPalette.ColorRole.ButtonText,
        QColor(COLORS["text_faint"]),
    )
    return result


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    app.setPalette(palette())
    font = QFont("Segoe UI", 10)
    font.setHintingPreference(QFont.HintingPreference.PreferDefaultHinting)
    app.setFont(font)
    app.setStyleSheet(stylesheet())
    app.setWindowIcon(app_icon())


def app_icon() -> QIcon:
    """Draw the app mark so the project needs no binary assets."""
    pixmap = QPixmap(256, 256)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    gradient = QLinearGradient(20, 20, 236, 236)
    gradient.setColorAt(0.0, QColor("#FFA3B2"))
    gradient.setColorAt(0.55, QColor("#FE7188"))
    gradient.setColorAt(1.0, QColor("#E85D77"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(8, 8, 240, 240, 64, 64)

    painter.setPen(QColor("#FFFFFF"))
    font = QFont("Segoe UI", 120)
    font.setBold(True)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "Q")
    painter.end()
    return QIcon(pixmap)


def nav_icon(kind: str) -> QIcon:
    """Small line icons matching the sidebar's quiet, rounded style."""
    icon = QIcon()
    for state, color in (
        (QIcon.State.Off, QColor(COLORS["sidebar_text"])),
        (QIcon.State.On, QColor(COLORS["accent"])),
    ):
        pixmap = QPixmap(40, 40)
        pixmap.fill(Qt.GlobalColor.transparent)
        pixmap.setDevicePixelRatio(2.0)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(color, 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if kind == "chat":
            bubble = QPainterPath()
            bubble.addRoundedRect(QRectF(3, 3.5, 14, 11), 3.5, 3.5)
            painter.drawPath(bubble)
            painter.drawLine(QPointF(7.2, 14.5), QPointF(6, 17))
            painter.drawLine(QPointF(6, 17), QPointF(10, 14.5))
        elif kind == "dashboard":
            painter.drawRoundedRect(QRectF(3, 3, 6, 6), 1.5, 1.5)
            painter.drawRoundedRect(QRectF(11, 3, 6, 6), 1.5, 1.5)
            painter.drawRoundedRect(QRectF(3, 11, 6, 6), 1.5, 1.5)
            painter.drawRoundedRect(QRectF(11, 11, 6, 6), 1.5, 1.5)
        elif kind == "create":
            painter.drawEllipse(QRectF(3, 3, 14, 14))
            painter.drawLine(QPointF(10, 7.2), QPointF(10, 12.8))
            painter.drawLine(QPointF(7.2, 10), QPointF(12.8, 10))
        elif kind == "history":
            painter.drawEllipse(QRectF(3, 3, 14, 14))
            painter.drawLine(QPointF(10, 5.8), QPointF(10, 10.4))
            painter.drawLine(QPointF(10, 10.4), QPointF(13, 12))
        elif kind == "settings":
            for y in (5.4, 10.0, 14.6):
                painter.drawLine(QPointF(3, y), QPointF(17, y))
            painter.drawEllipse(QPointF(7.2, 5.4), 2.1, 2.1)
            painter.drawEllipse(QPointF(13.0, 10.0), 2.1, 2.1)
            painter.drawEllipse(QPointF(8.4, 14.6), 2.1, 2.1)

        painter.end()
        icon.addPixmap(pixmap, QIcon.Mode.Normal, state)
        icon.addPixmap(pixmap, QIcon.Mode.Active, state)
    return icon
