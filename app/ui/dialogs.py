"""Shared modal dialogs with consistent wording and button roles."""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QWidget

from app.core.window_privacy import apply_dark_titlebar


def _prepare(box: QMessageBox) -> QMessageBox:
    box.winId()
    apply_dark_titlebar(box, "#0E131F")
    return box


def confirm(
    parent: QWidget | None,
    title: str,
    text: str,
    confirm_label: str = "Continue",
    destructive: bool = False,
    cancel_label: str = "Cancel",
) -> bool:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setIcon(QMessageBox.Icon.Warning if destructive else QMessageBox.Icon.Question)
    box.setText(text)
    accept = box.addButton(confirm_label, QMessageBox.ButtonRole.AcceptRole)
    if destructive:
        accept.setObjectName("dangerButton")
    else:
        accept.setObjectName("primaryButton")
    reject = box.addButton(cancel_label, QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(reject if destructive else accept)
    _prepare(box).exec()
    return box.clickedButton() is accept


def three_way_save(
    parent: QWidget | None, title: str, text: str
) -> str:
    """Return 'save', 'discard' or 'cancel'."""
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setIcon(QMessageBox.Icon.Question)
    box.setText(text)
    save = box.addButton("Save", QMessageBox.ButtonRole.AcceptRole)
    save.setObjectName("primaryButton")
    discard = box.addButton("Discard", QMessageBox.ButtonRole.DestructiveRole)
    discard.setObjectName("dangerButton")
    box.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(save)
    _prepare(box).exec()
    clicked = box.clickedButton()
    if clicked is save:
        return "save"
    if clicked is discard:
        return "discard"
    return "cancel"


def info(parent: QWidget | None, title: str, text: str) -> None:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setIcon(QMessageBox.Icon.Information)
    box.setText(text)
    ok = box.addButton("OK", QMessageBox.ButtonRole.AcceptRole)
    ok.setObjectName("primaryButton")
    _prepare(box).exec()


def error(parent: QWidget | None, title: str, text: str) -> None:
    box = QMessageBox(parent)
    box.setWindowTitle(title)
    box.setIcon(QMessageBox.Icon.Critical)
    box.setText(text)
    ok = box.addButton("OK", QMessageBox.ButtonRole.AcceptRole)
    ok.setObjectName("primaryButton")
    _prepare(box).exec()
