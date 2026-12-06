"""Settings: provider, API keys, model, generation defaults and data info."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import urlparse

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.ai.providers import PROVIDERS, Provider, get_provider
from app.core.config import APP_VERSION, DIFFICULTIES, ORGANISATION
from app.core.context import AppContext
from app.ui import dialogs
from app.ui.widgets import Alert, Badge, Card, PageHeader, field_label
from app.workers.task import Task


class SettingsPage(QWidget):
    settings_changed = Signal()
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
        layout.setContentsMargins(32, 28, 32, 32)
        layout.setSpacing(16)
        scroll.setWidget(content)

        layout.addWidget(
            PageHeader(
                "Settings",
                "Choose an AI provider, save its key, and review what stays on this device.",
                eyebrow="Preferences",
            )
        )

        # ---------------------------------------------------------- provider
        provider_card = Card(padding=22, spacing=12)
        layout.addWidget(provider_card)

        provider_head = QHBoxLayout()
        provider_title = QLabel("AI provider")
        provider_title.setObjectName("h2")
        provider_head.addWidget(provider_title)
        provider_head.addStretch(1)
        self.key_badge = Badge("Not configured", "warning")
        provider_head.addWidget(self.key_badge, 0, Qt.AlignmentFlag.AlignTop)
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
        self.save_key_button.clicked.connect(self._save_key)
        key_row_layout.addWidget(self.save_key_button)
        provider_card.body.addWidget(self.key_row)

        key_actions = QHBoxLayout()
        key_actions.setSpacing(8)
        self.test_button = QPushButton("Test connection")
        self.test_button.clicked.connect(self._test_connection)
        key_actions.addWidget(self.test_button)
        self.clear_key_button = QPushButton("Remove key")
        self.clear_key_button.setObjectName("quietButton")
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
        model_title = QLabel("Model and endpoint")
        model_title.setObjectName("h2")
        model_card.body.addWidget(model_title)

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

        # ---------------------------------------------------------- defaults
        defaults_card = Card(padding=22, spacing=12)
        layout.addWidget(defaults_card)
        defaults_title = QLabel("Generation defaults")
        defaults_title.setObjectName("h2")
        defaults_card.body.addWidget(defaults_title)

        defaults_row = QHBoxLayout()
        defaults_row.setSpacing(22)

        count_column = QVBoxLayout()
        count_column.setSpacing(6)
        count_column.addWidget(field_label("Questions per quiz"))
        self.default_count = QSpinBox()
        self.default_count.setRange(1, 30)
        self.default_count.setFixedWidth(120)
        count_column.addWidget(self.default_count)
        defaults_row.addLayout(count_column)

        difficulty_column = QVBoxLayout()
        difficulty_column.setSpacing(6)
        difficulty_column.addWidget(field_label("Difficulty"))
        self.default_difficulty = QComboBox()
        for value in DIFFICULTIES:
            self.default_difficulty.addItem(value.title(), value)
        self.default_difficulty.setFixedWidth(150)
        difficulty_column.addWidget(self.default_difficulty)
        defaults_row.addLayout(difficulty_column)
        defaults_row.addStretch(1)

        save_defaults = QPushButton("Save defaults")
        save_defaults.clicked.connect(self._save_defaults)
        defaults_row.addWidget(save_defaults, 0, Qt.AlignmentFlag.AlignBottom)
        defaults_card.body.addLayout(defaults_row)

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
        self.path_label.setObjectName("meta")
        self.path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.path_label.setWordWrap(True)
        path_row.addWidget(self.path_label, 1)
        open_folder = QPushButton("Open folder")
        open_folder.clicked.connect(self._open_data_folder)
        path_row.addWidget(open_folder)
        data_card.body.addLayout(path_row)

        privacy = QLabel(
            "Quizzes, attempts, chats and messages stay in a local SQLite database. When you "
            "generate a quiz or chat, the text you type and the relevant conversation context "
            "are sent to the AI provider you configured. Attached documents are read on this "
            "device; their extracted text is stored and sent with your question. The original "
            "file is never uploaded. Screen captures are read locally and discarded; the "
            "recognized text is added to the chat and sent to the provider automatically."
        )
        privacy.setObjectName("meta")
        privacy.setWordWrap(True)
        data_card.body.addWidget(privacy)

        version = QLabel(f"{ORGANISATION} · version {APP_VERSION}")
        version.setObjectName("meta")
        layout.addWidget(version)
        layout.addStretch(1)

        self.refresh()

    # ---------------------------------------------------------------- state

    def refresh(self) -> None:
        self._loading = True
        provider = self.ctx.provider()
        index = self.provider_combo.findData(provider.id)
        self.provider_combo.setCurrentIndex(index if index >= 0 else 0)
        self._provider_id = provider.id
        self._apply_provider_fields(provider)
        self._loading = False
        self._refresh_key_status()

        self.default_count.setValue(self.ctx.settings.get_int("default_question_count", 8))
        difficulty = self.ctx.settings.get("default_difficulty", "medium")
        diff_index = self.default_difficulty.findData(difficulty)
        if diff_index >= 0:
            self.default_difficulty.setCurrentIndex(diff_index)

        stats = self.ctx.attempts.stats()
        self.counts_label.setText(
            f"{stats.quizzes} quizzes · {stats.questions} questions · {stats.attempts} attempts stored"
        )
        path = getattr(self.ctx.db, "path", None)
        self.path_label.setText(
            str(path) if path and str(path) != ":memory:" else "In-memory database (not persisted)"
        )

    def _apply_provider_fields(self, provider: Provider) -> None:
        hint = provider.hint
        if provider.docs_url:
            hint += (
                f' <a href="{provider.docs_url}">{provider.docs_label}</a>'
            )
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

        # Keep the current provider's endpoint and model before switching.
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

    def _save_defaults(self) -> None:
        self.ctx.settings.set("default_question_count", str(self.default_count.value()))
        self.ctx.settings.set(
            "default_difficulty", self.default_difficulty.currentData()
        )
        self.settings_changed.emit()
        self.toast_requested.emit("Defaults saved")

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
        # Use whatever is currently typed, not the previously saved values.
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
