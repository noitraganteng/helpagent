"""Offscreen UI smoke tests for the main flows."""

from __future__ import annotations

import json
import time
from types import SimpleNamespace

import pytest

from app.core.errors import NotFoundError
from app.quiz.schemas import OptionDraft, QuestionDraft, QuizDraft


def _quiz_draft(title="UI quiz"):
    return QuizDraft(
        title=title,
        description="Created by a test",
        questions=[
            QuestionDraft(
                "mcq",
                "Which option is correct?",
                "Because it is.",
                [
                    OptionDraft("Wrong", False),
                    OptionDraft("Right", True),
                ],
            ),
            QuestionDraft(
                "true_false",
                "This statement is false.",
                "",
                [OptionDraft("True", False), OptionDraft("False", True)],
            ),
        ],
    )


@pytest.fixture()
def window(qapp, ctx):
    from app.ui.main_window import MainWindow

    win = MainWindow(ctx)
    win.show()
    qapp.processEvents()
    yield win
    win.player._finished = True
    win.editor._dirty = False
    win.close()


def test_editor_saves_new_draft(window, ctx):
    page = window.editor
    page.load_new_draft(_quiz_draft())
    assert page.is_dirty()
    assert page.save() is True
    assert not page.is_dirty()
    assert ctx.quizzes.count() == 1
    assert page.status_badge.text() == "Saved"


def test_editor_blocks_invalid_draft(window, ctx):
    page = window.editor
    draft = _quiz_draft("")
    draft.questions[0].options[1].is_correct = False
    page.load_new_draft(draft)
    assert page.save() is False
    assert "Fix these before saving" in page.alert.text_label.text()
    assert ctx.quizzes.count() == 0


def test_player_scores_and_records_attempt(window, ctx, qapp):
    quiz = ctx.quizzes.save(_quiz_draft())
    page = window.player
    page.load(quiz)
    page._answers = {
        quiz.questions[0].id: quiz.questions[0].correct_option.id,
        quiz.questions[1].id: quiz.questions[1].options[0].id,
    }
    received = []
    page.submitted.connect(received.append)
    page._submit()

    assert received, "submit should emit the new attempt id"
    attempt = ctx.attempts.get(received[0])
    assert attempt.score == 1
    assert attempt.total_questions == 2
    assert attempt.duration_seconds >= 0


def test_results_page_renders_attempt(window, ctx):
    quiz = ctx.quizzes.save(_quiz_draft())
    from app.database.models import utcnow
    from app.quiz.scoring import grade_quiz

    result = grade_quiz(quiz, {quiz.questions[0].id: quiz.questions[0].correct_option.id})
    attempt = ctx.attempts.record(quiz.id, result, utcnow())

    page = window.results
    assert page.load(attempt.id) is True
    assert page.ring._percentage == 50
    assert "1 of 2" in page.detail_label.text()


def test_history_lists_and_deletes_quiz(window, ctx, monkeypatch):
    quiz = ctx.quizzes.save(_quiz_draft())
    page = window.history
    page.refresh()
    assert page.quizzes_table.rowCount() == 1

    page.quizzes_table.selectRow(0)
    assert page.edit_button.isEnabled()

    from app.ui import dialogs

    monkeypatch.setattr(dialogs, "confirm", lambda *args, **kwargs: True)
    page._delete_quiz()
    assert page.quizzes_table.rowCount() == 0
    with pytest.raises(NotFoundError):
        ctx.quizzes.get(quiz.id)


def test_generator_surfaces_missing_key(window):
    page = window.generator
    window._navigate(1, force=True)
    page.topic_input.setPlainText("A valid topic")
    page._start_generation()
    assert "API key" in page.alert.text_label.text()


def test_settings_switches_provider_and_keeps_keys(window, ctx, qapp):
    page = window.settings_page
    window._navigate(3, force=True)

    page.provider_combo.setCurrentIndex(page.provider_combo.findData("groq"))
    qapp.processEvents()

    assert ctx.settings.get("provider") == "groq"
    assert page.base_url_input.text() == "https://api.groq.com/openai/v1"
    assert page.key_badge.text() == "Not configured"

    ctx.secrets.set("gsk-test", "groq")
    page.refresh()
    assert page.key_badge.text() == "Configured"
    assert ctx.has_api_key

    # Back to OpenAI: its key is independent.
    page.provider_combo.setCurrentIndex(page.provider_combo.findData("openai"))
    qapp.processEvents()
    assert ctx.settings.get("provider") == "openai"
    assert page.key_badge.text() == "Not configured"

    # Ollama needs no key and hides the key field.
    page.provider_combo.setCurrentIndex(page.provider_combo.findData("ollama"))
    qapp.processEvents()
    assert page.key_badge.text() == "No key needed"
    assert page.key_row.isHidden()
    assert ctx.has_api_key
    assert "llama3.1" in page.model_input.currentText()


def test_navigation_guard_prompt_can_cancel(window, monkeypatch):
    page = window.editor
    window._navigate(4, force=True)
    page.load_new_draft(_quiz_draft())
    from app.ui import dialogs

    monkeypatch.setattr(dialogs, "three_way_save", lambda *a, **k: "cancel")
    assert window._navigate(0) is False
    assert window.stack.currentWidget() is page

    monkeypatch.setattr(dialogs, "three_way_save", lambda *a, **k: "discard")
    assert window._navigate(0) is True


def test_generated_draft_opens_in_editor(window):
    from app.ai.generator import GenerationOutcome

    outcome = GenerationOutcome(draft=_quiz_draft("Generated"), issues=("One was skipped.",))
    window._navigate(1, force=True)
    window._open_generated_draft(outcome)
    assert window.stack.currentWidget() is window.editor
    assert window.editor.title_input.text() == "Generated"
    assert "skipped" in window.editor.alert.text_label.text()


def test_app_opens_on_chat(window):
    assert window.stack.currentWidget() is window.chat


def test_chat_requires_a_key(window, ctx):
    window._navigate(7, force=True)
    page = window.chat
    page.new_chat()
    page.composer.setPlainText("Hello")
    page._send()

    assert ctx.chat.list_conversations() == []
    assert "API key" in page.key_banner.text_label.text()


def test_chat_streams_and_persists(window, ctx, qapp, monkeypatch):
    ctx.secrets.set("sk-test", "openai")
    window._navigate(7, force=True)
    page = window.chat
    page.new_chat()

    class StubClient:
        config = SimpleNamespace(model="stub-model")

        def stream_chat(self, _messages, on_delta, cancel_check=None):
            if cancel_check and cancel_check():
                return ""
            for piece in ("Hello", " from", " the assistant"):
                on_delta(piece)
            return "Hello from the assistant"

        def close(self):
            pass

    monkeypatch.setattr(ctx, "make_client", lambda *args, **kwargs: StubClient())
    page.composer.setPlainText("Hi")
    page._send()

    deadline = time.time() + 3
    while time.time() < deadline:
        qapp.processEvents()
        if page._task is None and len(page._messages) >= 2:
            break
        time.sleep(0.01)

    assert page._task is None
    assert [message.role for message in page._messages] == ["user", "assistant"]
    assert page._messages[-1].content == "Hello from the assistant"

    conversation = ctx.chat.get_conversation(page._conversation.id)
    assert conversation.messages[-1].status == "complete"
    assert conversation.messages[-1].content == "Hello from the assistant"
    assert conversation.model == "gpt-4o-mini"
    assert conversation.title == "Hi"


def test_chat_new_chat_clears_history(window, ctx, qapp):
    ctx.secrets.set("sk-test", "openai")
    conversation = ctx.chat.create_conversation("Existing", "openai", "gpt-4o-mini")
    ctx.chat.add_message(conversation.id, "user", "Earlier question")

    window._navigate(7, force=True)
    page = window.chat
    page.refresh()
    page.new_chat()

    assert page._conversation is None
    assert page._messages == []
    assert page.welcome.isVisibleTo(page)
    assert page.title_label.text() == "New chat"


def test_chat_attaches_a_document(window, ctx, qapp, monkeypatch, tmp_path):
    ctx.secrets.set("sk-test", "openai")
    window._navigate(7, force=True)
    page = window.chat
    page.new_chat()

    path = tmp_path / "brief.txt"
    path.write_text("The launch code is blue.", encoding="utf-8")

    class StubClient:
        config = SimpleNamespace(model="stub")

        def __init__(self):
            self.messages = None

        def stream_chat(self, messages, on_delta, cancel_check=None):
            self.messages = messages
            on_delta("Blue.")
            return "Blue."

        def close(self):
            pass

    stub = StubClient()
    monkeypatch.setattr(ctx, "make_client", lambda *args, **kwargs: stub)

    page.add_documents([str(path)])
    deadline = time.time() + 3
    while time.time() < deadline:
        qapp.processEvents()
        if page._file_task is None and page._attachments:
            break
        time.sleep(0.01)

    assert page._attachments, page.file_alert.text_label.text()
    assert page.attachments_row.isVisibleTo(page)

    page.composer.setPlainText("What is the launch code?")
    page._send()

    deadline = time.time() + 3
    while time.time() < deadline:
        qapp.processEvents()
        if page._task is None and len(page._messages) >= 2:
            break
        time.sleep(0.01)

    assert stub.messages is not None
    user_contents = [m["content"] for m in stub.messages if m["role"] == "user"]
    assert any("launch code is blue" in content for content in user_contents)

    conversation = ctx.chat.get_conversation(page._conversation.id)
    user_message = conversation.messages[0]
    attachments = json.loads(user_message.attachments)
    assert attachments[0]["name"] == "brief.txt"
    assert "launch code is blue" in user_message.context_text
    assert page._messages[-1].content == "Blue."


def test_screen_reader_overlay_result_and_actions(qapp):
    from PySide6.QtGui import QPixmap

    from app.ui.screen_overlay import ScreenReaderOverlay

    overlay = ScreenReaderOverlay()
    overlay._apply_result(
        QPixmap(10, 10),
        "What is 2 + 2?",
        "Header\nWhat is 2 + 2?\nA. 3\nB. 4",
        4,
        0.95,
    )
    assert overlay.editor.toPlainText() == "What is 2 + 2?"
    assert overlay.send_button.isEnabled()

    received = []
    overlay.send_text.connect(received.append)
    overlay._send()
    assert received == ["What is 2 + 2?"]

    overlay.all_check.setChecked(True)
    assert "Header" in overlay.editor.toPlainText()

    overlay.begin_answer()
    assert not overlay.capture_button.isEnabled()
    overlay.append_answer("Paris ")
    overlay.append_answer("is the capital.")
    overlay.finish_answer("Paris is the capital.", "complete", "")
    assert "Paris is the capital." in overlay.answer.toPlainText()
    assert overlay.capture_button.isEnabled()

    from PySide6.QtCore import QSize

    overlay.resize(700, 800)
    qapp.processEvents()
    assert overlay.size() == QSize(700, 800)
    overlay._collapse()
    assert overlay.size() == overlay.COLLAPSED_SIZE
    overlay._expand()
    assert overlay.width() == 700
    overlay.close()


def test_screen_reader_overlay_captures_and_reads(qapp, monkeypatch):
    from PySide6.QtGui import QPixmap

    from app.core.screen_reader import OcrResult
    from app.ui import screen_overlay as overlay_module

    monkeypatch.setattr(
        overlay_module,
        "capture_screen_region",
        lambda parent=None: (QPixmap(40, 20), ""),
    )
    monkeypatch.setattr(
        overlay_module,
        "recognize_array",
        lambda image: OcrResult("What is 2 + 2?\nA. 3\nB. 4", 3, 0.9),
    )

    overlay = overlay_module.ScreenReaderOverlay()
    received = []
    overlay.send_text.connect(received.append)
    overlay.capture()
    deadline = time.time() + 5
    while time.time() < deadline:
        qapp.processEvents()
        if overlay._task is None and overlay.editor.toPlainText():
            break
        time.sleep(0.01)

    assert overlay._task is None
    assert "What is 2 + 2?" in overlay.editor.toPlainText()
    assert received == ["What is 2 + 2?\nA. 3\nB. 4"]
    overlay.close()


def test_chat_auto_sends_screen_text(window, ctx, qapp, monkeypatch):
    ctx.secrets.set("sk-test", "openai")
    window._navigate(7, force=True)
    page = window.chat
    page.new_chat()

    class StubClient:
        config = SimpleNamespace(model="stub")

        def stream_chat(self, messages, on_delta, cancel_check=None):
            on_delta("4")
            return "4"

        def close(self):
            pass

    monkeypatch.setattr(ctx, "make_client", lambda *args, **kwargs: StubClient())
    page._on_screen_text("What is 2 + 2?")

    deadline = time.time() + 3
    while time.time() < deadline:
        qapp.processEvents()
        if page._task is None and len(page._messages) >= 2:
            break
        time.sleep(0.01)

    assert page._task is None
    conversation = ctx.chat.get_conversation(page._conversation.id)
    assert [message.role for message in conversation.messages] == ["user", "assistant"]
    assert conversation.messages[0].content == "What is 2 + 2?"
    assert conversation.messages[-1].content == "4"
    assert page.composer.toPlainText() == ""


def test_screen_answer_streams_into_overlay(window, ctx, qapp, monkeypatch):
    from app.ui.screen_overlay import ScreenReaderOverlay

    ctx.secrets.set("sk-test", "openai")
    window._navigate(7, force=True)
    page = window.chat
    page.new_chat()
    overlay = ScreenReaderOverlay()
    page._screen_overlay = overlay

    class StubClient:
        config = SimpleNamespace(model="stub")

        def stream_chat(self, messages, on_delta, cancel_check=None):
            on_delta("Paris ")
            on_delta("is the capital.")
            return "Paris is the capital."

        def close(self):
            pass

    monkeypatch.setattr(ctx, "make_client", lambda *args, **kwargs: StubClient())
    page._on_screen_text("What is the capital of France?")

    deadline = time.time() + 3
    while time.time() < deadline:
        qapp.processEvents()
        if page._task is None and page._messages and page._messages[-1].role == "assistant":
            break
        time.sleep(0.01)

    assert page._task is None
    assert "Paris is the capital." in overlay.answer.toPlainText()
    assert not overlay._answering
    assert overlay.capture_button.isEnabled()
    overlay.close()


def test_chat_shutdown_closes_the_screen_overlay(window, qapp):
    from app.ui.screen_overlay import ScreenReaderOverlay

    page = window.chat
    overlay = ScreenReaderOverlay()
    page._screen_overlay = overlay
    overlay.show()
    qapp.processEvents()

    assert page.is_busy() is True
    assert page.shutdown(1000) is True
    assert overlay.isVisible() is False


def test_toast_appears(window, qapp):
    window.toast("Saved")
    qapp.processEvents()
    assert window._toast.isVisible()
    assert window._toast.text() == "Saved"


def test_screen_reader_overlay_opens_without_capturing(qapp, monkeypatch):
    from app.ui import screen_overlay as overlay_module

    calls = []
    monkeypatch.setattr(
        overlay_module,
        "capture_screen_region",
        lambda *args, **kwargs: calls.append(1) or (None, ""),
    )

    overlay = overlay_module.ScreenReaderOverlay()
    overlay.show_overlay()
    deadline = time.time() + 0.35
    while time.time() < deadline:
        qapp.processEvents()
        time.sleep(0.01)

    assert calls == []
    assert overlay.isVisible()
    overlay.close()


def test_screen_reader_overlay_does_not_take_focus(qapp):
    from PySide6.QtCore import Qt

    from app.ui.screen_overlay import ScreenReaderOverlay

    overlay = ScreenReaderOverlay()
    flags = overlay.windowFlags()
    assert flags & Qt.WindowType.WindowDoesNotAcceptFocus
    assert flags & Qt.WindowType.Tool
    assert overlay.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    overlay.deleteLater()


def test_capture_dialog_does_not_take_focus(qapp):
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPixmap

    from app.ui.screen_capture import ScreenCaptureDialog

    dialog = ScreenCaptureDialog(QPixmap(20, 20))
    flags = dialog.windowFlags()
    assert flags & Qt.WindowType.WindowDoesNotAcceptFocus
    assert flags & Qt.WindowType.Tool
    assert dialog.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    dialog.deleteLater()


def test_screen_capture_maps_selection_for_high_dpi(qapp):
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QPixmap

    from app.ui.screen_capture import ScreenCaptureDialog

    dialog = ScreenCaptureDialog(QPixmap(200, 100))
    dialog.resize(100, 50)
    assert dialog._source_rect(QRect(10, 10, 20, 20)) == QRect(20, 20, 40, 40)
