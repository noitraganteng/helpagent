"""Custom screen prompts, global shortcut bindings, and standing instructions."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.core.context import AppContext
from app.core.hotkeys import parse_win_hotkey
from app.core.prompts_store import (
    STANDING_TEMPLATES,
    ScreenPrompt,
    get_active_prompt,
    get_standing_instructions,
    load_prompts,
    new_prompt_id,
    normalize_shortcut,
    reset_prompts,
    save_prompts,
    set_active_prompt_id,
    set_standing_instructions,
)
from app.core.window_privacy import apply_dark_titlebar
from app.ui import dialogs
from app.ui.animations import install_card_hover, stagger_fade_in
from app.ui.theme import COLORS, tinted_icon
from app.ui.widgets import (
    Alert,
    Badge,
    Card,
    IconTile,
    PageHeader,
    build_shortcut_row,
    clear_layout,
    field_label,
)

ICON_CHOICES: tuple[tuple[str, str], ...] = (
    ("eye", "Eye — Solve & Vision"),
    ("spark", "Spark — Explain"),
    ("bolt", "Bolt — Debug & Fast Fix"),
    ("list", "List — Summarize"),
    ("keyboard", "Keyboard — Rewrite"),
    ("pin", "Pin — Custom Rule"),
    ("camera", "Camera — Snapshot"),
)


class PromptEditorDialog(QDialog):
    """Modal editor for adding or editing a custom screen prompt."""

    def __init__(
        self,
        prompt: ScreenPrompt | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._editing = prompt
        self.result_prompt: ScreenPrompt | None = None
        self.setWindowTitle("Edit prompt" if prompt else "New custom prompt")
        self.setMinimumWidth(480)
        self.setModal(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(12)

        eyebrow = QLabel("CUSTOM PROMPT")
        eyebrow.setObjectName("eyebrow")
        layout.addWidget(eyebrow)

        heading = QLabel("Edit prompt preset" if prompt else "Create a prompt preset")
        heading.setObjectName("h2")
        layout.addWidget(heading)

        layout.addWidget(field_label("Title"))
        self.title_input = QLineEdit(prompt.title if prompt else "")
        self.title_input.setPlaceholderText("e.g. Explain this error step by step")
        layout.addWidget(self.title_input)

        row = QHBoxLayout()
        row.setSpacing(12)

        icon_col = QVBoxLayout()
        icon_col.setSpacing(5)
        icon_col.addWidget(field_label("Icon"))
        self.icon_combo = QComboBox()
        for kind, label in ICON_CHOICES:
            self.icon_combo.addItem(tinted_icon(kind, COLORS["accent_text"], 15), label, kind)
        if prompt:
            idx = self.icon_combo.findData(prompt.icon)
            if idx >= 0:
                self.icon_combo.setCurrentIndex(idx)
        icon_col.addWidget(self.icon_combo)
        row.addLayout(icon_col, 1)

        key_col = QVBoxLayout()
        key_col.setSpacing(5)
        key_col.addWidget(field_label("Global shortcut (optional)"))
        self.shortcut_input = QLineEdit(prompt.shortcut if prompt else "")
        self.shortcut_input.setPlaceholderText("e.g. Ctrl+Shift+K")
        self.shortcut_input.textChanged.connect(self._update_preview)
        key_col.addWidget(self.shortcut_input)
        row.addLayout(key_col, 1)
        layout.addLayout(row)

        self.key_preview_row = QHBoxLayout()
        self.key_preview_row.setSpacing(6)
        layout.addLayout(self.key_preview_row)

        layout.addWidget(field_label("Prompt instruction"))
        self.instruction_input = QPlainTextEdit(prompt.instruction if prompt else "")
        self.instruction_input.setPlaceholderText(
            "Tell the AI exactly how to respond when this shortcut captures your screen…"
        )
        self.instruction_input.setFixedHeight(112)
        self.instruction_input.setTabChangesFocus(True)
        layout.addWidget(self.instruction_input)

        self.alert = Alert()
        layout.addWidget(self.alert)

        actions = QHBoxLayout()
        actions.addStretch(1)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setObjectName("quietButton")
        cancel_btn.clicked.connect(self.reject)
        actions.addWidget(cancel_btn)

        save_btn = QPushButton("Save prompt")
        save_btn.setObjectName("primaryButton")
        save_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_btn.clicked.connect(self._on_save)
        actions.addWidget(save_btn)
        layout.addLayout(actions)

        self._update_preview()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        apply_dark_titlebar(self, "#0E131F")

    def _update_preview(self) -> None:
        clear_layout(self.key_preview_row)
        raw = self.shortcut_input.text().strip()
        if not raw:
            hint = QLabel("Leave blank to select this prompt from the overlay menu only.")
            hint.setObjectName("meta")
            self.key_preview_row.addWidget(hint)
            self.key_preview_row.addStretch(1)
            return
        normalized = normalize_shortcut(raw)
        valid = parse_win_hotkey(normalized) is not None
        if valid:
            lbl = QLabel("Shortcut preview:")
            lbl.setObjectName("meta")
            self.key_preview_row.addWidget(lbl)
            self.key_preview_row.addWidget(build_shortcut_row(normalized, accent_first=True))
        else:
            warn = QLabel("Include a modifier like Ctrl, Alt, or Shift (or use F1–F12).")
            warn.setObjectName("meta")
            warn.setStyleSheet(f"color: {COLORS['warning']};")
            self.key_preview_row.addWidget(warn)
        self.key_preview_row.addStretch(1)

    def _on_save(self) -> None:
        title = self.title_input.text().strip()
        instruction = self.instruction_input.toPlainText().strip()
        shortcut_raw = self.shortcut_input.text().strip()
        if not title:
            self.alert.show_message("Enter a short title for this prompt.", "warning")
            return
        if not instruction:
            self.alert.show_message("Enter the instruction sent with each capture.", "warning")
            return
        normalized = ""
        if shortcut_raw:
            normalized = normalize_shortcut(shortcut_raw)
            if parse_win_hotkey(normalized) is None:
                self.alert.show_message(
                    "Shortcut must include Ctrl, Alt, Shift, or Win (e.g. Ctrl+Shift+K), "
                    "or a function key (F1–F12).",
                    "warning",
                )
                return

        self.result_prompt = ScreenPrompt(
            id=self._editing.id if self._editing else new_prompt_id(),
            title=title[:80],
            instruction=instruction[:2000],
            shortcut=normalized,
            icon=str(self.icon_combo.currentData() or "eye"),
        )
        self.accept()


class PromptsPage(QWidget):
    """ScreenHelp-style hub for custom prompt shortcuts & standing instructions."""

    prompts_changed = Signal()
    run_prompt_requested = Signal(str)
    toast_requested = Signal(str)

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._prompts: list[ScreenPrompt] = []
        self._active_id = "solve"
        self._failed_hotkeys: dict[str, str] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(36, 28, 36, 36)
        layout.setSpacing(20)
        scroll.setWidget(content)

        header = PageHeader(
            "Prompts & shortcuts",
            "Bind keyboard combinations to instant screen prompts, and save standing rules that ride along automatically.",
            eyebrow="CUSTOM PROMPTS",
        )
        reset_btn = QPushButton("Reset defaults")
        reset_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        reset_btn.clicked.connect(self._reset_defaults)
        new_btn = QPushButton("+ New prompt")
        new_btn.setObjectName("primaryButton")
        new_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        new_btn.clicked.connect(self._create_prompt)
        header.add_action(reset_btn)
        header.add_action(new_btn)
        layout.addWidget(header)

        self.hotkey_alert = Alert()
        layout.addWidget(self.hotkey_alert)

        # ---- Custom Prompt Shortcuts Grid ----
        self.grid_host = QWidget()
        self.grid_host.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum
        )
        self.grid = QGridLayout(self.grid_host)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setHorizontalSpacing(14)
        self.grid.setVerticalSpacing(14)
        layout.addWidget(self.grid_host, 0)

        # ---- Standing Instructions Card ----
        standing_card = Card(padding=22, spacing=12)
        layout.addWidget(standing_card)

        s_head = QHBoxLayout()
        s_head.setSpacing(14)
        s_head.addWidget(IconTile("pin", size=40, icon_size=18, tone="cyan"))
        s_titles = QVBoxLayout()
        s_titles.setSpacing(2)
        s_title = QLabel("Standing instructions")
        s_title.setObjectName("h2")
        s_sub = QLabel(
            "Automatically attached to every screen capture across all prompt shortcuts."
        )
        s_sub.setObjectName("muted")
        s_sub.setWordWrap(True)
        s_titles.addWidget(s_title)
        s_titles.addWidget(s_sub)
        s_head.addLayout(s_titles, 1)
        self.standing_badge = Badge("Optional", "neutral")
        s_head.addWidget(self.standing_badge, 0, Qt.AlignmentFlag.AlignTop)
        standing_card.body.addLayout(s_head)

        chips_row = QHBoxLayout()
        chips_row.setSpacing(7)
        try_lbl = QLabel("Quick presets:")
        try_lbl.setObjectName("meta")
        chips_row.addWidget(try_lbl)
        for label, snippet in STANDING_TEMPLATES:
            chip = QPushButton(label)
            chip.setObjectName("chipButton")
            chip.setCursor(Qt.CursorShape.PointingHandCursor)
            chip.clicked.connect(lambda _=False, text=snippet: self._append_standing(text))
            chips_row.addWidget(chip)
        chips_row.addStretch(1)
        standing_card.body.addLayout(chips_row)

        self.standing_input = QPlainTextEdit()
        self.standing_input.setPlaceholderText(
            "e.g. Keep answers under 4 sentences. Reply in English. Show Python 3.12 code."
        )
        self.standing_input.setFixedHeight(88)
        self.standing_input.setTabChangesFocus(True)
        standing_card.body.addWidget(self.standing_input)

        s_footer = QHBoxLayout()
        s_footer.setSpacing(8)
        note = QLabel("Stored locally in SQLite · applies immediately to the overlay.")
        note.setObjectName("meta")
        s_footer.addWidget(note, 1)

        clear_btn = QPushButton("Clear")
        clear_btn.setObjectName("quietButton")
        clear_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        clear_btn.clicked.connect(self._clear_standing)
        s_footer.addWidget(clear_btn)

        save_standing_btn = QPushButton("Save instructions")
        save_standing_btn.setObjectName("primaryButton")
        save_standing_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        save_standing_btn.clicked.connect(self._save_standing)
        s_footer.addWidget(save_standing_btn)
        standing_card.body.addLayout(s_footer)

        self.standing_card = standing_card
        layout.addStretch(1)
        self._initialized = False

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if not self._initialized:
            self.refresh()

    # ------------------------------------------------------------------ state

    def set_hotkey_failures(self, failed: dict[str, str]) -> None:
        self._failed_hotkeys = dict(failed or {})
        prompt_failures = [
            combo for action, combo in self._failed_hotkeys.items() if action.startswith("prompt:")
        ]
        if prompt_failures:
            joined = ", ".join(prompt_failures)
            self.hotkey_alert.show_message(
                f"Some global shortcuts could not be registered because another app already uses them: {joined}. "
                "Edit the prompt to pick a different combination.",
                "warning",
            )
        else:
            self.hotkey_alert.clear()

    def refresh(self) -> None:
        self._initialized = True
        self._prompts = load_prompts(self.ctx.settings)
        self._active_id = get_active_prompt(self.ctx.settings).id
        standing = get_standing_instructions(self.ctx.settings)
        self.standing_input.setPlainText(standing)
        self._sync_standing_badge(standing)
        self._render_grid()

    def play_entrance(self) -> None:
        cards = [
            self.grid.itemAt(i).widget()
            for i in range(self.grid.count())
            if self.grid.itemAt(i) is not None
        ]
        stagger_fade_in([*cards, self.standing_card], step_ms=42, duration=215, start=0.08)

    def _sync_standing_badge(self, text: str) -> None:
        if text.strip():
            self.standing_badge.setText("Active")
            self.standing_badge.set_tone("success")
        else:
            self.standing_badge.setText("Optional")
            self.standing_badge.set_tone("neutral")

    def _render_grid(self) -> None:
        clear_layout(self.grid)
        card_height = 166
        gap = self.grid.verticalSpacing()
        for index, prompt in enumerate(self._prompts):
            card = self._build_prompt_card(prompt)
            card.setFixedHeight(card_height)
            install_card_hover(
                card,
                color="#38CFFF" if prompt.id == self._active_id else "#3B82F6",
                radius=16.0,
            )
            self.grid.addWidget(card, index // 2, index % 2)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        rows = (len(self._prompts) + 1) // 2
        self.grid_host.setFixedHeight(rows * card_height + max(0, rows - 1) * gap)
        self.grid_host.updateGeometry()

    def _build_prompt_card(self, prompt: ScreenPrompt) -> QFrame:
        is_active = prompt.id == self._active_id
        card = QFrame()
        card.setObjectName("promptCard")
        card.setProperty("active", "true" if is_active else "false")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(18, 15, 18, 14)
        layout.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(12)
        top.addWidget(
            IconTile(
                prompt.icon,
                size=40,
                icon_size=19,
                tone="cyan" if is_active else "accent",
            ),
            0,
            Qt.AlignmentFlag.AlignTop,
        )
        head_text = QVBoxLayout()
        head_text.setContentsMargins(0, 0, 0, 0)
        head_text.setSpacing(6)
        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(8)
        title = QLabel(prompt.title)
        title.setObjectName("h3")
        title_row.addWidget(title, 0, Qt.AlignmentFlag.AlignVCenter)
        title_row.addStretch(1)
        if is_active:
            badge = Badge("Default", "accent")
            badge.setFixedHeight(22)
            title_row.addWidget(badge, 0, Qt.AlignmentFlag.AlignVCenter)
        head_text.addLayout(title_row)

        if prompt.shortcut:
            key_row = QHBoxLayout()
            key_row.setContentsMargins(0, 0, 0, 0)
            key_row.setSpacing(4)
            chips = build_shortcut_row(prompt.shortcut, accent_first=is_active)
            chips.setMinimumHeight(23)
            key_row.addWidget(chips)
            key_row.addStretch(1)
            head_text.addLayout(key_row)
        else:
            no_key = QLabel("Menu only · no hotkey")
            no_key.setObjectName("monoMeta")
            head_text.addWidget(no_key)
        top.addLayout(head_text, 1)
        layout.addLayout(top, 0)

        desc = QLabel(prompt.instruction)
        desc.setObjectName("muted")
        desc.setWordWrap(True)
        desc.setMinimumHeight(38)
        desc.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        desc.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 12.5px;")
        layout.addWidget(desc, 1)

        footer = QHBoxLayout()
        footer.setSpacing(6)

        run_btn = QPushButton("Scan now")
        run_btn.setObjectName("secondaryHeroBtn")
        run_btn.setIcon(tinted_icon("scan", COLORS["accent_text"], 13))
        run_btn.setStyleSheet("padding: 5px 11px; font-size: 12px;")
        run_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        run_btn.clicked.connect(
            lambda _=False, pid=prompt.id: self.run_prompt_requested.emit(pid)
        )
        footer.addWidget(run_btn)

        if not is_active:
            default_btn = QPushButton("Set default")
            default_btn.setObjectName("quietButton")
            default_btn.setCursor(Qt.CursorShape.PointingHandCursor)
            default_btn.clicked.connect(
                lambda _=False, pid=prompt.id: self._set_default(pid)
            )
            footer.addWidget(default_btn)

        footer.addStretch(1)

        edit_btn = QPushButton("Edit")
        edit_btn.setObjectName("quietButton")
        edit_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        edit_btn.clicked.connect(lambda _=False, p=prompt: self._edit_prompt(p))
        footer.addWidget(edit_btn)

        delete_btn = QPushButton("Delete")
        delete_btn.setObjectName("dangerLink")
        delete_btn.setEnabled(len(self._prompts) > 1)
        delete_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        delete_btn.clicked.connect(lambda _=False, p=prompt: self._delete_prompt(p))
        footer.addWidget(delete_btn)
        layout.addLayout(footer)
        return card

    # ---------------------------------------------------------------- actions

    def _create_prompt(self) -> None:
        dialog = PromptEditorDialog(None, self)
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.result_prompt is None:
            return
        self._prompts.append(dialog.result_prompt)
        save_prompts(self.ctx.settings, self._prompts)
        self._render_grid()
        self.prompts_changed.emit()
        self.toast_requested.emit(f'Prompt "{dialog.result_prompt.title}" added')

    def _edit_prompt(self, prompt: ScreenPrompt) -> None:
        dialog = PromptEditorDialog(prompt, self)
        if dialog.exec() != QDialog.DialogCode.Accepted or dialog.result_prompt is None:
            return
        updated = dialog.result_prompt
        self._prompts = [updated if item.id == prompt.id else item for item in self._prompts]
        save_prompts(self.ctx.settings, self._prompts)
        self._render_grid()
        self.prompts_changed.emit()
        self.toast_requested.emit("Prompt updated")

    def _delete_prompt(self, prompt: ScreenPrompt) -> None:
        if len(self._prompts) <= 1:
            return
        if not dialogs.confirm(
            self,
            "Delete prompt",
            f'Delete "{prompt.title}"? This removes its shortcut binding too.',
            confirm_label="Delete prompt",
            destructive=True,
        ):
            return
        self._prompts = [item for item in self._prompts if item.id != prompt.id]
        save_prompts(self.ctx.settings, self._prompts)
        if self._active_id == prompt.id:
            self._active_id = self._prompts[0].id
            set_active_prompt_id(self.ctx.settings, self._active_id)
        self._render_grid()
        self.prompts_changed.emit()
        self.toast_requested.emit("Prompt deleted")

    def _set_default(self, prompt_id: str) -> None:
        self._active_id = prompt_id
        set_active_prompt_id(self.ctx.settings, prompt_id)
        self._render_grid()
        self.prompts_changed.emit()
        self.toast_requested.emit("Default screen prompt updated")

    def _reset_defaults(self) -> None:
        if not dialogs.confirm(
            self,
            "Reset default prompts",
            "Restore the 4 built-in screen prompts and shortcuts? Custom prompts will be replaced.",
            confirm_label="Reset prompts",
            destructive=True,
        ):
            return
        self._prompts = reset_prompts(self.ctx.settings)
        self._active_id = self._prompts[0].id
        self._render_grid()
        self.prompts_changed.emit()
        self.toast_requested.emit("Default prompts restored")

    def _append_standing(self, snippet: str) -> None:
        current = self.standing_input.toPlainText().strip()
        if snippet in current:
            return
        new_text = f"{current}\n{snippet}" if current else snippet
        self.standing_input.setPlainText(new_text)

    def _clear_standing(self) -> None:
        self.standing_input.clear()
        set_standing_instructions(self.ctx.settings, "")
        self._sync_standing_badge("")
        self.prompts_changed.emit()
        self.toast_requested.emit("Standing instructions cleared")

    def _save_standing(self) -> None:
        text = self.standing_input.toPlainText().strip()
        set_standing_instructions(self.ctx.settings, text)
        self._sync_standing_badge(text)
        self.prompts_changed.emit()
        self.toast_requested.emit("Standing instructions saved")
