"""Settings: provider, API keys, model, overlay & shortcuts, defaults, and privacy."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from app.ai.providers import PROVIDERS, Provider, get_provider
from app.core.config import APP_VERSION, ORGANISATION
from app.core.context import AppContext
from app.core.hotkeys import GlobalHotkeyManager, parse_win_hotkey
from app.core.prompts_store import normalize_shortcut
from app.ui import dialogs
from app.ui.widgets import Alert, Badge, Card, IconTile, PageHeader, field_label
from app.workers.task import Task


class SettingsPage(QWidget):
    settings_changed = Signal()
    open_prompts_requested = Signal()
    toast_requested = Signal(str)

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._task: Task | None = None
        self._task_kind = ""
        self._provider_id = ""
        self._loading = True

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(36, 28, 36, 36)
        layout.setSpacing(18)
        scroll.setWidget(content)

        layout.addWidget(
            PageHeader(
                "Settings",
                "Configure your AI provider, floating overlay shortcuts, capture mode, and local data.",
                eyebrow="PREFERENCES",
            )
        )

        # -------------------------------------------------- screen overlay & hotkeys
        overlay_card = Card(padding=22, spacing=13)
        layout.addWidget(overlay_card)

        o_head = QHBoxLayout()
        o_head.setSpacing(12)
        o_head.addWidget(IconTile("eye", size=38, icon_size=18, tone="cyan"))
        o_titles = QVBoxLayout()
        o_titles.setSpacing(1)
        o_title = QLabel("Screen overlay & shortcuts")
        o_title.setObjectName("h2")
        o_sub = QLabel(
            "Control how the floating companion captures your screen and responds to global key combinations."
        )
        o_sub.setObjectName("muted")
        o_sub.setWordWrap(True)
        o_titles.addWidget(o_title)
        o_titles.addWidget(o_sub)
        o_head.addLayout(o_titles, 1)
        self.hotkey_badge = Badge("Ready", "accent")
        o_head.addWidget(self.hotkey_badge, 0, Qt.AlignmentFlag.AlignTop)
        overlay_card.body.addLayout(o_head)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(18)

        cap_col = QVBoxLayout()
        cap_col.setSpacing(5)
        cap_col.addWidget(field_label("Default capture mode"))
        self.capture_mode_combo = QComboBox()
        self.capture_mode_combo.addItem("Instant full screen (1 shortcut)", "fullscreen")
        self.capture_mode_combo.addItem("Drag region selection", "region")
        cap_col.addWidget(self.capture_mode_combo)
        mode_row.addLayout(cap_col, 1)

        eng_col = QVBoxLayout()
        eng_col.setSpacing(5)
        eng_col.addWidget(field_label("Analysis engine"))
        self.capture_engine_combo = QComboBox()
        self.capture_engine_combo.addItem(
            "Local OCR — fast, text-only (all models)", "ocr"
        )
        self.capture_engine_combo.addItem(
            "AI Vision — sends screenshot (GPT-4o, Gemini, Claude)", "vision"
        )
        eng_col.addWidget(self.capture_engine_combo)
        mode_row.addLayout(eng_col, 1)
        overlay_card.body.addLayout(mode_row)

        keys_row = QHBoxLayout()
        keys_row.setSpacing(14)

        k1 = QVBoxLayout()
        k1.setSpacing(5)
        k1.addWidget(field_label("Capture shortcut"))
        self.hotkey_capture_input = QLineEdit()
        self.hotkey_capture_input.setPlaceholderText("Ctrl+Shift+Space")
        k1.addWidget(self.hotkey_capture_input)
        keys_row.addLayout(k1, 1)

        k2 = QVBoxLayout()
        k2.setSpacing(5)
        k2.addWidget(field_label("Region capture shortcut"))
        self.hotkey_region_input = QLineEdit()
        self.hotkey_region_input.setPlaceholderText("Ctrl+Shift+S")
        k2.addWidget(self.hotkey_region_input)
        keys_row.addLayout(k2, 1)

        k3 = QVBoxLayout()
        k3.setSpacing(5)
        k3.addWidget(field_label("Show / hide overlay shortcut"))
        self.hotkey_toggle_input = QLineEdit()
        self.hotkey_toggle_input.setPlaceholderText("Ctrl+Shift+H")
        k3.addWidget(self.hotkey_toggle_input)
        keys_row.addLayout(k3, 1)
        overlay_card.body.addLayout(keys_row)

        toggles_grid = QGridLayout()
        toggles_grid.setContentsMargins(0, 2, 0, 2)
        toggles_grid.setHorizontalSpacing(24)
        toggles_grid.setVerticalSpacing(8)
        self.invisible_check = QCheckBox(
            'Hide overlay from screen sharing and recordings ("only you see this")'
        )
        self.beam_check = QCheckBox("Show cyan scan beam on full-screen capture")
        self.start_pill_check = QCheckBox("Open overlay as compact standby pill")
        self.tray_check = QCheckBox("Hide to system tray when closing window")
        self.minimize_tray_check = QCheckBox("Also hide to tray when minimizing")
        self.animations_check = QCheckBox("Smooth UI animations and hover glow")
        toggles_grid.addWidget(self.invisible_check, 0, 0)
        toggles_grid.addWidget(self.beam_check, 0, 1)
        toggles_grid.addWidget(self.start_pill_check, 1, 0)
        toggles_grid.addWidget(self.tray_check, 1, 1)
        toggles_grid.addWidget(self.minimize_tray_check, 2, 0)
        toggles_grid.addWidget(self.animations_check, 2, 1)
        toggles_grid.setColumnStretch(0, 1)
        toggles_grid.setColumnStretch(1, 1)
        overlay_card.body.addLayout(toggles_grid)

        opacity_row = QHBoxLayout()
        opacity_row.setSpacing(12)
        opacity_lbl = field_label("Overlay opacity")
        opacity_row.addWidget(opacity_lbl)
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(70, 100)
        self.opacity_slider.setFixedWidth(200)
        self.opacity_slider.valueChanged.connect(
            lambda value: self.opacity_value.setText(f"{value}%")
        )
        opacity_row.addWidget(self.opacity_slider)
        self.opacity_value = QLabel("96%")
        self.opacity_value.setObjectName("monoMeta")
        opacity_row.addWidget(self.opacity_value)
        opacity_row.addStretch(1)

        manage_prompts = QPushButton("Manage custom prompts →")
        manage_prompts.setObjectName("linkButton")
        manage_prompts.setCursor(Qt.CursorShape.PointingHandCursor)
        manage_prompts.clicked.connect(self.open_prompts_requested.emit)
        opacity_row.addWidget(manage_prompts)

        self.save_overlay_button = QPushButton("Save overlay settings")
        self.save_overlay_button.setObjectName("primaryButton")
        self.save_overlay_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_overlay_button.clicked.connect(self._save_overlay_settings)
        opacity_row.addWidget(self.save_overlay_button)
        overlay_card.body.addLayout(opacity_row)

        self.overlay_alert = Alert()
        overlay_card.body.addWidget(self.overlay_alert)

        # ---------------------------------------------------------- provider
        provider_card = Card(padding=22, spacing=12)
        layout.addWidget(provider_card)

        provider_head = QHBoxLayout()
        provider_head.setSpacing(12)
        provider_head.addWidget(IconTile("bolt", size=38, icon_size=18))
        provider_title = QLabel("AI provider")
        provider_title.setObjectName("h2")
        provider_head.addWidget(provider_title)
        provider_head.addStretch(1)
        self.key_badge = Badge("Not configured", "warning")
        provider_head.addWidget(self.key_badge, 0, Qt.AlignmentFlag.AlignVCenter)
        provider_card.body.addLayout(provider_head)

        provider_card.body.addWidget(field_label("Provider"))
        self.provider_combo = QComboBox()
        for provider in PROVIDERS:
            self.provider_combo.addItem(provider.label, provider.id)
        self.provider_combo.setMaximumWidth(460)
        self.provider_combo.currentIndexChanged.connect(self._on_provider_changed)
        provider_card.body.addWidget(self.provider_combo)

        self.provider_hint = QLabel("")
        self.provider_hint.setObjectName("muted")
        self.provider_hint.setWordWrap(True)
        self.provider_hint.setTextFormat(Qt.TextFormat.RichText)
        self.provider_hint.setOpenExternalLinks(True)
        provider_card.body.addWidget(self.provider_hint)

        self.key_status = QLabel("")
        self.key_status.setObjectName("muted")
        self.key_status.setWordWrap(True)
        provider_card.body.addWidget(self.key_status)

        self.key_row = QWidget()
        key_row_layout = QHBoxLayout(self.key_row)
        key_row_layout.setContentsMargins(0, 0, 0, 0)
        key_row_layout.setSpacing(8)
        self.key_input = QLineEdit()
        self.key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_input.setPlaceholderText("Paste API key")
        key_row_layout.addWidget(self.key_input, 1)
        self.show_key_button = QPushButton("Show")
        self.show_key_button.setCheckable(True)
        self.show_key_button.toggled.connect(self._toggle_key_visibility)
        key_row_layout.addWidget(self.show_key_button)
        self.save_key_button = QPushButton("Save key")
        self.save_key_button.setObjectName("primaryButton")
        self.save_key_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_key_button.clicked.connect(self._save_key)
        key_row_layout.addWidget(self.save_key_button)
        provider_card.body.addWidget(self.key_row)

        key_actions = QHBoxLayout()
        key_actions.setSpacing(8)
        self.test_button = QPushButton("Test connection")
        self.test_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.test_button.clicked.connect(self._test_connection)
        key_actions.addWidget(self.test_button)
        self.clear_key_button = QPushButton("Remove key")
        self.clear_key_button.setObjectName("quietButton")
        self.clear_key_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clear_key_button.clicked.connect(self._clear_key)
        key_actions.addWidget(self.clear_key_button)
        key_actions.addStretch(1)
        provider_card.body.addLayout(key_actions)

        self.key_alert = Alert()
        provider_card.body.addWidget(self.key_alert)

        key_note = QLabel(
            "Each provider keeps its own key in the operating system credential store, "
            "never in the database or logs. A provider's environment variable overrides "
            "the saved key."
        )
        key_note.setObjectName("meta")
        key_note.setWordWrap(True)
        provider_card.body.addWidget(key_note)

        # ---------------------------------------------------------- model
        model_card = Card(padding=22, spacing=12)
        layout.addWidget(model_card)
        model_head = QHBoxLayout()
        model_head.setSpacing(12)
        model_head.addWidget(IconTile("settings", size=38, icon_size=18))
        model_title = QLabel("Model and endpoint")
        model_title.setObjectName("h2")
        model_head.addWidget(model_title)
        model_head.addStretch(1)
        model_card.body.addLayout(model_head)

        model_card.body.addWidget(field_label("Model"))
        model_row = QHBoxLayout()
        model_row.setSpacing(8)
        self.model_input = QComboBox()
        self.model_input.setEditable(True)
        self.model_input.setMinimumWidth(280)
        self.model_input.setMaximumWidth(460)
        model_row.addWidget(self.model_input, 1)
        self.load_models_button = QPushButton("Load models")
        self.load_models_button.setToolTip("Ask the provider which models are available")
        self.load_models_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.load_models_button.clicked.connect(self._load_models)
        model_row.addWidget(self.load_models_button)
        model_row.addStretch(1)
        model_card.body.addLayout(model_row)

        model_card.body.addWidget(field_label("API base URL"))
        self.base_url_input = QLineEdit()
        self.base_url_input.setMaximumWidth(620)
        model_card.body.addWidget(self.base_url_input)

        model_actions = QHBoxLayout()
        model_actions.addStretch(1)
        self.save_provider_button = QPushButton("Save settings")
        self.save_provider_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_provider_button.clicked.connect(self._save_provider)
        model_actions.addWidget(self.save_provider_button)
        model_card.body.addLayout(model_actions)

        model_note = QLabel(
            "Works with any endpoint that implements /chat/completions. "
            "Base URL and model are saved separately for each provider."
        )
        model_note.setObjectName("meta")
        model_note.setWordWrap(True)
        model_card.body.addWidget(model_note)

        self.provider_alert = Alert()
        model_card.body.addWidget(self.provider_alert)

        # ---------------------------------------------------------- data
        data_card = Card(padding=22, spacing=12)
        layout.addWidget(data_card)
        data_title = QLabel("Data and privacy")
        data_title.setObjectName("h2")
        data_card.body.addWidget(data_title)

        self.counts_label = QLabel("")
        self.counts_label.setObjectName("muted")
        data_card.body.addWidget(self.counts_label)

        path_row = QHBoxLayout()
        path_row.setSpacing(8)
        self.path_label = QLabel("")
        self.path_label.setObjectName("monoMeta")
        self.path_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.path_label.setWordWrap(True)
        path_row.addWidget(self.path_label, 1)
        open_folder = QPushButton("Open folder")
        open_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        open_folder.clicked.connect(self._open_data_folder)
        path_row.addWidget(open_folder)
        data_card.body.addLayout(path_row)

        privacy = QLabel(
            "Chats, custom prompts, standing instructions, and any saved library data stay in a local SQLite database. "
            "In Local OCR mode, screenshots are read on this device and discarded immediately; only the recognized text "
            "is sent to your chosen provider. In AI Vision mode, the single captured frame is sent directly to your "
            "provider for visual analysis and is never written to the database."
        )
        privacy.setObjectName("meta")
        privacy.setWordWrap(True)
        data_card.body.addWidget(privacy)

        version = QLabel(f"{ORGANISATION}  ·  version {APP_VERSION}")
        version.setObjectName("monoMeta")
        layout.addWidget(version)
        layout.addStretch(1)
        self._initialized = False

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if not self._initialized:
            self.refresh()

    # ---------------------------------------------------------------- state

    def set_hotkey_status(
        self, registered: dict[str, str], failed: dict[str, str]
    ) -> None:
        if not GlobalHotkeyManager.is_supported():
            self.hotkey_badge.setText("In-app shortcuts")
            self.hotkey_badge.set_tone("neutral")
            return
        if failed:
            self.hotkey_badge.setText(f"{len(failed)} conflict")
            self.hotkey_badge.set_tone("warning")
        elif registered:
            self.hotkey_badge.setText(f"{len(registered)} global active")
            self.hotkey_badge.set_tone("success")
        else:
            self.hotkey_badge.setText("No hotkeys")
            self.hotkey_badge.set_tone("neutral")

    def refresh(self) -> None:
        self._initialized = True
        self._loading = True
        provider = self.ctx.provider()
        index = self.provider_combo.findData(provider.id)
        self.provider_combo.setCurrentIndex(index if index >= 0 else 0)
        self._provider_id = provider.id
        self._apply_provider_fields(provider)

        # Overlay & shortcut preferences.
        settings = self.ctx.settings
        mode_idx = self.capture_mode_combo.findData(
            settings.get("capture_mode", "fullscreen")
        )
        if mode_idx >= 0:
            self.capture_mode_combo.setCurrentIndex(mode_idx)
        eng_idx = self.capture_engine_combo.findData(
            settings.get("capture_engine", "ocr")
        )
        if eng_idx >= 0:
            self.capture_engine_combo.setCurrentIndex(eng_idx)
        self.hotkey_capture_input.setText(
            settings.get("hotkey_capture", "Ctrl+Shift+Space")
        )
        self.hotkey_region_input.setText(
            settings.get("hotkey_region", "Ctrl+Shift+S")
        )
        self.hotkey_toggle_input.setText(
            settings.get("hotkey_toggle", "Ctrl+Shift+H")
        )
        self.invisible_check.setChecked(settings.get_bool("overlay_invisible", True))
        self.beam_check.setChecked(settings.get_bool("show_scan_beam", True))
        self.start_pill_check.setChecked(settings.get_bool("overlay_start_pill", False))
        self.tray_check.setChecked(settings.get_bool("minimize_to_tray", True))
        self.minimize_tray_check.setChecked(settings.get_bool("hide_on_minimize", False))
        self.animations_check.setChecked(settings.get_bool("animations_enabled", True))
        opacity = max(70, min(100, settings.get_int("overlay_opacity", 96)))
        self.opacity_slider.setValue(opacity)
        self.opacity_value.setText(f"{opacity}%")
        self.overlay_alert.clear()

        self._loading = False
        self._refresh_key_status()

        stats = self.ctx.attempts.stats()
        chats = self.ctx.chat.conversation_count()
        self.counts_label.setText(
            f"{chats} conversation{'s' if chats != 1 else ''} · "
            f"{stats.quizzes} saved set{'s' if stats.quizzes != 1 else ''} · "
            f"{stats.attempts} attempt{'s' if stats.attempts != 1 else ''} stored"
        )
        path = getattr(self.ctx.db, "path", None)
        self.path_label.setText(
            str(path)
            if path and str(path) != ":memory:"
            else "In-memory database (not persisted)"
        )

    def _apply_provider_fields(self, provider: Provider) -> None:
        hint = provider.hint
        if provider.docs_url:
            hint += f' <a href="{provider.docs_url}">{provider.docs_label}</a>'
        self.provider_hint.setText(hint)

        current_model = self.ctx.settings.ai_model(provider.id, provider.default_model)
        models = list(provider.models)
        if current_model and current_model not in models:
            models.append(current_model)
        self.model_input.clear()
        self.model_input.addItems(models)
        self.model_input.setCurrentText(current_model)
        if self.model_input.lineEdit() is not None:
            self.model_input.lineEdit().setPlaceholderText(
                "Model name" if not models else ""
            )

        self.base_url_input.setText(
            self.ctx.settings.ai_base_url(provider.id, provider.base_url)
        )
        self.base_url_input.setPlaceholderText(provider.base_url or "https://…/v1")

        self.key_row.setVisible(provider.show_key)
        self.clear_key_button.setVisible(provider.show_key)
        self.key_input.clear()
        self.key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.show_key_button.setChecked(False)
        self.key_alert.clear()
        self.provider_alert.clear()

    def _refresh_key_status(self) -> None:
        provider = get_provider(self.provider_combo.currentData() or self._provider_id)
        stored = bool(self.ctx.secrets.get(provider.id))
        source = self.ctx.api_key_source(provider)

        if not provider.show_key:
            self.key_badge.setText("No key needed")
            self.key_badge.set_tone("success")
            self.key_status.setText("No API key required for this provider.")
        elif source == "environment":
            self.key_badge.setText("Configured")
            self.key_badge.set_tone("success")
            self.key_status.setText(
                f"Using {provider.env_var} from the environment. "
                "It overrides any saved key."
            )
        elif stored:
            self.key_badge.setText("Configured")
            self.key_badge.set_tone("success")
            self.key_status.setText(
                "A key is saved in the operating system credential store."
            )
        elif provider.key_optional:
            self.key_badge.setText("Key optional")
            self.key_badge.set_tone("neutral")
            self.key_status.setText(
                "No key saved. The endpoint must allow unauthenticated requests."
            )
        else:
            self.key_badge.setText("Not configured")
            self.key_badge.set_tone("warning")
            self.key_status.setText(
                f"No {provider.label} key saved. Generation is unavailable until you add one."
            )

        if not self.ctx.secrets.available:
            self.key_badge.setText("Unavailable")
            self.key_badge.set_tone("warning")
            self.key_status.setText(
                "Secure credential storage is unavailable on this system. "
                "Set the provider's API-key environment variable instead."
            )

        placeholder = self.ctx.secrets.masked(provider.id)
        self.key_input.setPlaceholderText(placeholder or "Paste API key")
        self.clear_key_button.setEnabled(stored)
        self.test_button.setEnabled(self.ctx.has_api_key)

    def is_busy(self) -> bool:
        return self._task is not None

    def shutdown(self, timeout_ms: int = 5000) -> bool:
        if self._task is None:
            return True
        self._task.requestInterruption()
        return self._task.wait(timeout_ms)

    def force_stop(self) -> None:
        if self._task is not None:
            self._task.terminate()
            self._task.wait(1000)

    # --------------------------------------------------------------- actions

    def _save_overlay_settings(self) -> None:
        pairs = (
            ("hotkey_capture", "Capture shortcut", self.hotkey_capture_input),
            ("hotkey_region", "Region shortcut", self.hotkey_region_input),
            ("hotkey_toggle", "Toggle shortcut", self.hotkey_toggle_input),
        )
        normalized_values: dict[str, str] = {}
        for key, label, field in pairs:
            raw = field.text().strip()
            if not raw:
                normalized_values[key] = ""
                continue
            norm = normalize_shortcut(raw)
            if parse_win_hotkey(norm) is None:
                self.overlay_alert.show_message(
                    f"{label} must include a modifier (Ctrl, Alt, Shift, Win) or be a function key (F1–F12).",
                    "warning",
                )
                return
            normalized_values[key] = norm

        settings = self.ctx.settings
        settings.set("capture_mode", str(self.capture_mode_combo.currentData() or "fullscreen"))
        settings.set("capture_engine", str(self.capture_engine_combo.currentData() or "ocr"))
        for key, _label, field in pairs:
            settings.set(key, normalized_values[key])
            field.setText(normalized_values[key])
        settings.set_bool("overlay_invisible", self.invisible_check.isChecked())
        settings.set_bool("show_scan_beam", self.beam_check.isChecked())
        settings.set_bool("overlay_start_pill", self.start_pill_check.isChecked())
        settings.set_bool("minimize_to_tray", self.tray_check.isChecked())
        settings.set_bool("hide_on_minimize", self.minimize_tray_check.isChecked())
        settings.set_bool("animations_enabled", self.animations_check.isChecked())
        settings.set("overlay_opacity", str(self.opacity_slider.value()))

        self.overlay_alert.show_message("Overlay and shortcut settings saved.", "success")
        self.settings_changed.emit()
        self.toast_requested.emit("Overlay settings saved")

    def _on_provider_changed(self) -> None:
        if self._loading:
            return
        new_id = self.provider_combo.currentData()
        if not new_id or new_id == self._provider_id:
            return

        if self.key_input.text().strip() and not dialogs.confirm(
            self,
            "Unsaved API key",
            "You pasted a key that has not been saved. Switching providers will discard it.",
            confirm_label="Discard key",
            destructive=True,
        ):
            self._loading = True
            index = self.provider_combo.findData(self._provider_id)
            if index >= 0:
                self.provider_combo.setCurrentIndex(index)
            self._loading = False
            return

        self.ctx.settings.set_ai_model(
            self._provider_id, self.model_input.currentText().strip()
        )
        self.ctx.settings.set_ai_base_url(
            self._provider_id, self.base_url_input.text().strip()
        )

        self._provider_id = new_id
        self.ctx.settings.set("provider", new_id)
        provider = get_provider(new_id)
        self._apply_provider_fields(provider)
        self._refresh_key_status()
        self.settings_changed.emit()

    def _toggle_key_visibility(self, visible: bool) -> None:
        self.key_input.setEchoMode(
            QLineEdit.EchoMode.Normal if visible else QLineEdit.EchoMode.Password
        )
        self.show_key_button.setText("Hide" if visible else "Show")

    def _save_key(self) -> None:
        provider = get_provider(self._provider_id)
        value = self.key_input.text().strip()
        if not value:
            self.key_alert.show_message("Paste your API key first.", "warning")
            return
        try:
            self.ctx.secrets.set(value, provider.id)
        except Exception as exc:
            self.key_alert.show_message(str(exc), "error")
            return
        self.key_input.clear()
        self.key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.show_key_button.setChecked(False)
        self._refresh_key_status()
        self.key_alert.show_message(f"{provider.label} key saved securely.", "success")
        self.settings_changed.emit()
        self.toast_requested.emit(f"{provider.label} key saved")

    def _clear_key(self) -> None:
        provider = get_provider(self._provider_id)
        if not dialogs.confirm(
            self,
            "Remove API key",
            f"Remove the saved {provider.label} key? You can add it again at any time.",
            confirm_label="Remove key",
            destructive=True,
        ):
            return
        self.ctx.secrets.clear(provider.id)
        self._refresh_key_status()
        self.key_alert.show_message(f"{provider.label} key removed.", "info")
        self.settings_changed.emit()

    def _save_provider(self) -> None:
        provider = get_provider(self._provider_id)
        model = self.model_input.currentText().strip()
        base_url = self.base_url_input.text().strip() or provider.base_url
        if not model:
            self.provider_alert.show_message("Choose or enter a model name.", "error")
            return
        if not base_url.startswith(("http://", "https://")):
            self.provider_alert.show_message(
                "The base URL must start with http:// or https://.", "error"
            )
            return
        insecure = base_url.startswith("http://") and not _is_local_host(base_url)
        if insecure and not dialogs.confirm(
            self,
            "Unencrypted connection",
            "This endpoint uses http://, so the API key would be sent without "
            "encryption.\n\nUse it anyway?",
            confirm_label="Use this URL",
            destructive=True,
        ):
            return
        self.ctx.settings.set_ai_model(provider.id, model)
        self.ctx.settings.set_ai_base_url(provider.id, base_url.rstrip("/"))
        self.base_url_input.setText(base_url.rstrip("/"))
        self.provider_alert.clear()
        self.settings_changed.emit()
        self.toast_requested.emit(f"{provider.label} settings saved")

    # ------------------------------------------------------------- AI checks

    def _begin_task(self, fn, on_success, kind: str) -> None:
        if self._task is not None:
            return
        provider = get_provider(self._provider_id)
        self._task_kind = kind
        self._task = Task(fn, self)
        self._task.succeeded.connect(on_success)
        self._task.failed.connect(self._on_task_failure)
        self._task.finished.connect(self._on_task_finished)
        self.test_button.setEnabled(False)
        self.load_models_button.setEnabled(False)
        self.provider_combo.setEnabled(False)
        if kind == "test":
            self.test_button.setText("Testing…")
            self.key_alert.show_message(
                f"Testing the connection to {provider.label}…", "info"
            )
        else:
            self.load_models_button.setText("Loading…")
        self._task.start()

    def _test_connection(self) -> None:
        if self._task is not None:
            return
        provider = get_provider(self._provider_id)
        if not self.ctx.has_api_key:
            self.key_alert.show_message(
                f"Add a {provider.label} API key first.", "warning"
            )
            return
        self._begin_task(self._run_connection_test, self._on_test_success, "test")

    def _load_models(self) -> None:
        if self._task is not None:
            return
        provider = get_provider(self._provider_id)
        base_url = self.base_url_input.text().strip() or provider.base_url
        if not base_url:
            self.provider_alert.show_message(
                "Enter the endpoint's base URL before loading models.", "warning"
            )
            return
        self.ctx.settings.set_ai_model(
            provider.id, self.model_input.currentText().strip()
        )
        self.ctx.settings.set_ai_base_url(provider.id, base_url)
        self._begin_task(self._run_list_models, self._on_models_loaded, "models")

    def _run_connection_test(self) -> str:
        client = self.ctx.make_client(require_model=False)
        try:
            return client.test_connection()
        finally:
            client.close()

    def _run_list_models(self) -> list[str]:
        client = self.ctx.make_client(require_model=False)
        try:
            return client.list_models()
        finally:
            client.close()

    def _on_test_success(self, message: str) -> None:
        self.key_alert.show_message(f"{message} Your key is working.", "success")

    def _on_models_loaded(self, models: list[str]) -> None:
        provider = get_provider(self._provider_id)
        if not models:
            self.provider_alert.show_message(
                f"{provider.label} did not return any models.", "warning"
            )
            return
        current = self.model_input.currentText().strip()
        self.model_input.clear()
        self.model_input.addItems(models)
        if current:
            self.model_input.setCurrentText(current)
        else:
            self.model_input.setCurrentText(models[0])
        self.provider_alert.show_message(
            f"Loaded {len(models)} models from {provider.label}. Choose one and save.",
            "success",
        )

    def _on_task_failure(self, message: str) -> None:
        if self._task_kind == "test":
            self.key_alert.show_message(message, "error")
        else:
            self.provider_alert.show_message(message, "error")

    def _on_task_finished(self) -> None:
        self.test_button.setText("Test connection")
        self.load_models_button.setText("Load models")
        self.test_button.setEnabled(self.ctx.has_api_key)
        self.load_models_button.setEnabled(True)
        self.provider_combo.setEnabled(True)
        if self._task is not None:
            self._task.deleteLater()
            self._task = None
        self._task_kind = ""

    def _open_data_folder(self) -> None:
        path = getattr(self.ctx.db, "path", None)
        if not path or str(path) == ":memory:":
            return
        folder = Path(path).resolve().parent
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))


def _is_local_host(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return (
        host in {"localhost", "127.0.0.1", "::1", "0.0.0.0"}
        or host.endswith(".local")
    )
