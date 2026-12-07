"""Tests for ScreenHelp-style companion features: prompts, hotkeys, vision, overlay."""

from __future__ import annotations

import time
from types import SimpleNamespace

from PySide6.QtGui import QColor, QPixmap

from app.chat.context import build_chat_messages
from app.core.hotkeys import MOD_CONTROL, MOD_NOREPEAT, MOD_SHIFT, parse_win_hotkey
from app.core.prompts_store import (
    DEFAULT_PROMPTS,
    ScreenPrompt,
    compose_screen_context,
    get_active_prompt,
    get_standing_instructions,
    load_prompts,
    normalize_shortcut,
    reset_prompts,
    save_prompts,
    set_active_prompt_id,
    set_standing_instructions,
    shortcut_tokens,
)
from app.ui.screen_capture import pixmap_to_jpeg_data_url


def test_shortcut_normalization_and_win_parsing():
    assert normalize_shortcut("shift + ctrl + space") == "Ctrl+Shift+Space"
    assert normalize_shortcut("alt+f4") == "Alt+F4"
    assert shortcut_tokens("shift+ctrl+e") == ["Ctrl", "Shift", "E"]

    parsed = parse_win_hotkey("Ctrl+Shift+Space")
    assert parsed == (MOD_CONTROL | MOD_SHIFT | MOD_NOREPEAT, 0x20)
    assert parse_win_hotkey("A") is None  # bare letter rejected
    assert parse_win_hotkey("F9") is not None


def test_prompts_persistence_and_standing_instructions(ctx):
    defaults = load_prompts(ctx.settings)
    assert len(defaults) == len(DEFAULT_PROMPTS)
    assert get_active_prompt(ctx.settings).id == "solve"

    custom = ScreenPrompt(
        id="translate",
        title="Translate to English",
        instruction="Translate naturally.",
        shortcut="ctrl+shift+t",
        icon="spark",
    )
    save_prompts(ctx.settings, [*defaults, custom])
    set_active_prompt_id(ctx.settings, "translate")
    set_standing_instructions(ctx.settings, "Be concise.")

    reloaded = load_prompts(ctx.settings)
    assert any(p.id == "translate" and p.shortcut == "Ctrl+Shift+T" for p in reloaded)
    assert get_active_prompt(ctx.settings).id == "translate"
    assert get_standing_instructions(ctx.settings) == "Be concise."

    ctx_text = compose_screen_context("Bonjour", custom, "Be concise.")
    assert "Translate to English" in ctx_text
    assert "Be concise." in ctx_text
    assert "Bonjour" in ctx_text

    restored = reset_prompts(ctx.settings)
    assert len(restored) == len(DEFAULT_PROMPTS)
    assert get_active_prompt(ctx.settings).id == "solve"


def test_build_chat_messages_attaches_pending_vision_image():
    conv = SimpleNamespace(system_instruction="")
    history = [
        SimpleNamespace(role="user", content="Solve this", status="complete"),
    ]
    data_url = "data:image/jpeg;base64,AAAA"
    result = build_chat_messages(conv, history, pending_image_url=data_url)
    user_content = result[-1]["content"]
    assert isinstance(user_content, list)
    assert user_content[0] == {"type": "text", "text": "Solve this"}
    assert user_content[1] == {"type": "image_url", "image_url": {"url": data_url}}


def test_pixmap_to_jpeg_data_url(qapp):
    px = QPixmap(64, 48)
    px.fill(QColor("#06080F"))
    url = pixmap_to_jpeg_data_url(px)
    assert url.startswith("data:image/jpeg;base64,")
    assert len(url) > 64


def test_overlay_pill_privacy_drawer_and_followup(qapp):
    from app.ui.screen_overlay import ScreenReaderOverlay

    overlay = ScreenReaderOverlay()
    assert overlay.stage_stack.currentIndex() == 0
    assert overlay.source_drawer.isHidden()

    # Toggle source drawer
    overlay.source_toggle.setChecked(True)
    assert not overlay.source_drawer.isHidden()
    overlay.source_toggle.setChecked(False)
    assert overlay.source_drawer.isHidden()

    # Privacy toggle emits and updates label
    toggled = []
    overlay.privacy_toggled.connect(toggled.append)
    assert overlay.privacy_button.text() == "only you see this"
    overlay._toggle_privacy()
    assert toggled == [False]
    assert overlay.privacy_button.text() == "screen visible"

    # Follow-up submission emits text and clears box
    followups = []
    overlay.followup_submitted.connect(followups.append)
    overlay.followup_input.setText("Why factor by 2?")
    overlay._submit_followup()
    assert followups == ["Why factor by 2?"]
    assert overlay.followup_input.text() == ""

    # Standby pill collapse & restore
    overlay.show_pill()
    assert overlay._collapsed is True
    assert overlay.size() == overlay.COLLAPSED_SIZE
    assert overlay.pill_bar.isVisibleTo(overlay)
    overlay._expand()
    assert overlay._collapsed is False
    assert overlay.card_shell.isVisibleTo(overlay)
    overlay.close()


def test_vision_capture_streams_multimodal_payload(qapp, ctx, monkeypatch):
    from app.ui.main_window import MainWindow

    ctx.secrets.set("sk-test", "openai")
    win = MainWindow(ctx)
    win.show()
    qapp.processEvents()
    try:
        captured_messages = []

        class StubClient:
            config = SimpleNamespace(model="gpt-4o-mini")

            def stream_chat(self, messages, on_delta, cancel_check=None):
                captured_messages.extend(messages)
                on_delta("x = 1 or x = 3")
                return "x = 1 or x = 3"

            def close(self):
                pass

        monkeypatch.setattr(ctx, "make_client", lambda *a, **k: StubClient())
        win.chat._ensure_overlay()
        win.chat._on_vision_capture(
            "data:image/jpeg;base64,/9j/4AAQ", "1440×900", "solve"
        )

        deadline = time.time() + 3
        while time.time() < deadline:
            qapp.processEvents()
            if win.chat._task is None and len(win.chat._messages) >= 2:
                break
            time.sleep(0.01)

        assert win.chat._task is None
        last_user = [m for m in captured_messages if m["role"] == "user"][-1]
        assert isinstance(last_user["content"], list)
        assert last_user["content"][1]["type"] == "image_url"
        assert "x = 1 or x = 3" in win.chat._screen_overlay.answer.toPlainText()
        # Base64 payload is NOT persisted in the SQLite message content.
        conv = ctx.chat.get_conversation(win.chat._conversation.id)
        assert "base64" not in conv.messages[0].content
    finally:
        win.close()


def test_settings_saves_overlay_preferences_and_prompts_page(qapp, ctx):
    from app.ui.main_window import PAGE_PROMPTS, PAGE_SETTINGS, MainWindow

    win = MainWindow(ctx)
    win.show()
    qapp.processEvents()
    try:
        win._navigate(PAGE_SETTINGS, force=True)
        sp = win.settings_page
        sp.capture_mode_combo.setCurrentIndex(sp.capture_mode_combo.findData("region"))
        sp.capture_engine_combo.setCurrentIndex(sp.capture_engine_combo.findData("vision"))
        sp.hotkey_capture_input.setText("shift+alt+space")
        sp.invisible_check.setChecked(False)
        sp.opacity_slider.setValue(88)
        sp._save_overlay_settings()

        assert ctx.settings.get("capture_mode") == "region"
        assert ctx.settings.get("capture_engine") == "vision"
        assert ctx.settings.get("hotkey_capture") == "Alt+Shift+Space"
        assert ctx.settings.get_bool("overlay_invisible") is False
        assert ctx.settings.get_int("overlay_opacity") == 88

        win._navigate(PAGE_PROMPTS, force=True)
        win.prompts_page.standing_input.setPlainText("Reply in crisp bullets.")
        win.prompts_page._save_standing()
        assert get_standing_instructions(ctx.settings) == "Reply in crisp bullets."
        assert win.prompts_page.standing_badge.text() == "Active"
    finally:
        win.close()


def test_hide_to_tray_and_quit_lifecycle(qapp, ctx):
    from PySide6.QtGui import QCloseEvent

    from app.ui.main_window import MainWindow

    assert ctx.settings.get_bool("minimize_to_tray", False) is True

    win = MainWindow(ctx)
    win.show()
    qapp.processEvents()

    class StubTray:
        def __init__(self) -> None:
            self.messages: list[tuple[str, str]] = []
            self.hidden = False

        def showMessage(self, title, body, *_args):  # noqa: N802 - Qt API
            self.messages.append((title, body))

        def hide(self) -> None:
            self.hidden = True

        def deleteLater(self) -> None:  # noqa: N802 - Qt API
            pass

    tray = StubTray()
    win._tray = tray
    win._build_tray_menu()
    try:
        assert win.has_tray is True

        # Clicking close hides into the tray instead of exiting.
        close_ev = QCloseEvent()
        win._allow_offscreen_tray = True
        win.closeEvent(close_ev)
        assert close_ev.isAccepted() is False
        assert win.isVisible() is False
        assert len(tray.messages) == 1

        # Menu reflects hidden state and privacy flag.
        win._sync_tray_menu()
        assert "Show" in win._tray_toggle_win_action.text()
        assert win._tray_privacy_action.isChecked() is True

        # Restoring brings window back and updates menu label.
        win.restore_from_tray()
        qapp.processEvents()
        assert win.isVisible() is True
        win._sync_tray_menu()
        assert "Hide" in win._tray_toggle_win_action.text()

        # Second hide_to_tray does not spam the balloon notification.
        assert win.hide_to_tray(notify=True) is True
        assert win.isVisible() is False
        assert len(tray.messages) == 1

        # Explicit quit closes & hides the tray icon.
        win._quitting = True
        quit_ev = QCloseEvent()
        win.closeEvent(quit_ev)
        assert quit_ev.isAccepted() is True
        assert tray.hidden is True
    finally:
        win._quitting = True
        win._tray = None
        win.close()


def test_secret_store_caches_reads_and_invalidates_on_mutation_or_backend_swap():
    from app.core.secrets import SecretStore

    class CountingKeyring:
        def __init__(self, initial: dict[tuple[str, str], str] | None = None) -> None:
            self.data = dict(initial or {})
            self.get_calls = 0

        def get_password(self, service: str, key: str):
            self.get_calls += 1
            return self.data.get((service, key))

        def set_password(self, service: str, key: str, value: str) -> None:
            self.data[(service, key)] = value

        def delete_password(self, service: str, key: str) -> None:
            self.data.pop((service, key), None)

    store = SecretStore()
    first = CountingKeyring({("HelpAgent", "api_key:openai"): "sk-cached-1"})
    store._keyring = first

    assert store.get("openai") == "sk-cached-1"
    calls_after_first = first.get_calls
    assert calls_after_first == 1
    # Subsequent reads hit the in-memory cache rather than credential manager IPC.
    assert store.get("openai") == "sk-cached-1"
    assert store.stored("openai") is True
    assert store.masked("openai").startswith("sk-c")
    assert first.get_calls == calls_after_first

    # Mutations update/invalidate the cache immediately.
    store.set("sk-updated-2", "openai")
    assert store.get("openai") == "sk-updated-2"
    assert first.get_calls == calls_after_first

    store.clear("openai")
    assert store.get("openai") == ""
    assert first.get_calls == calls_after_first

    # Swapping the backend invalidates stale cached entries.
    second = CountingKeyring({("HelpAgent", "api_key:openai"): "sk-other-3"})
    store._keyring = second
    assert store.get("openai") == "sk-other-3"
    assert second.get_calls == 1


def test_chat_repository_counts_and_animations_setting(qapp, ctx):
    from app.ui import animations
    from app.ui.main_window import PAGE_SETTINGS, MainWindow

    assert ctx.chat.conversation_count() == 0
    c1 = ctx.chat.create_conversation("First", "openai", "gpt-4o-mini")
    c2 = ctx.chat.create_conversation("Second", "openai", "gpt-4o-mini")
    ctx.chat.add_message(c1.id, "user", "Hello")
    ctx.chat.add_message(c1.id, "assistant", "Hi there")
    assert ctx.chat.conversation_count() == 2
    assert ctx.chat.message_count(c1.id) == 2
    assert ctx.chat.message_count(c2.id) == 0

    # Offscreen test runner always keeps animations inactive for deterministic tests.
    assert animations.animations_active() is False

    win = MainWindow(ctx)
    win.show()
    qapp.processEvents()
    try:
        win._navigate(PAGE_SETTINGS, force=True)
        sp = win.settings_page
        assert sp.animations_check.isChecked() is True
        sp.animations_check.setChecked(False)
        sp._save_overlay_settings()
        assert ctx.settings.get_bool("animations_enabled", True) is False
        assert animations.animations_active() is False

        sp.refresh()
        assert sp.animations_check.isChecked() is False
    finally:
        win.close()
        animations.set_animations_enabled(True)
