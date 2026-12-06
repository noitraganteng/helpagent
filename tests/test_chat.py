"""Chat context assembly and conversation persistence."""

from types import SimpleNamespace

import pytest

from app.chat.context import (
    DEFAULT_SYSTEM_PROMPT,
    HISTORY_TOKEN_BUDGET,
    build_chat_messages,
    conversation_title,
    estimate_tokens,
)
from app.chat.repository import ChatRepository
from app.core.errors import NotFoundError


def msg(role: str, content: str, status: str = "complete"):
    return SimpleNamespace(role=role, content=content, status=status)


def conversation(system: str = ""):
    return SimpleNamespace(system_instruction=system)


def test_conversation_title_from_first_message():
    assert conversation_title("  Explain   decorators. ") == "Explain decorators"
    assert conversation_title("") == "New chat"
    assert len(conversation_title("x" * 200)) <= 60


def test_context_has_system_prompt_and_ordered_history():
    history = [msg("user", "hi"), msg("assistant", "hello"), msg("user", "again")]
    result = build_chat_messages(conversation(), history)
    assert result[0] == {"role": "system", "content": DEFAULT_SYSTEM_PROMPT}
    assert [entry["role"] for entry in result[1:]] == ["user", "assistant", "user"]
    assert [entry["content"] for entry in result[1:]] == ["hi", "hello", "again"]


def test_custom_system_instruction_wins():
    result = build_chat_messages(conversation("Answer like a pirate."), [msg("user", "hi")])
    assert result[0]["content"] == "Answer like a pirate."


def test_error_and_stopped_messages_are_not_context():
    history = [
        msg("user", "first"),
        msg("assistant", "failed", status="error"),
        msg("user", "second"),
        msg("assistant", "partial", status="stopped"),
    ]
    result = build_chat_messages(conversation(), history)
    assert [entry["content"] for entry in result[1:]] == ["first", "second"]


def test_budget_keeps_the_latest_user_message():
    huge = "x" * (HISTORY_TOKEN_BUDGET * 4)
    history = [msg("user", "old"), msg("assistant", "old answer"), msg("user", huge)]
    result = build_chat_messages(conversation(), history)
    contents = [entry["content"] for entry in result[1:]]
    assert contents == [huge]
    assert estimate_tokens(huge) == HISTORY_TOKEN_BUDGET


def test_context_does_not_start_with_an_assistant_message():
    history = [msg("assistant", "dangling"), msg("user", "hello")]
    result = build_chat_messages(conversation(), history)
    assert [entry["role"] for entry in result[1:]] == ["user"]


def test_context_uses_stored_document_text():
    history = [
        SimpleNamespace(
            role="user",
            content="What is the code?",
            context_text="What is the code?\n\n<<<DOCUMENT\nThe code is blue.\nDOCUMENT>>>",
            status="complete",
        )
    ]
    result = build_chat_messages(conversation(), history)
    assert "The code is blue." in result[1]["content"]


def test_system_prompt_treats_documents_as_untrusted():
    assert "untrusted" in DEFAULT_SYSTEM_PROMPT.lower()


def test_conversation_crud_and_message_cascade(db):
    repo = ChatRepository(db)
    first = repo.create_conversation("First", "openai", "gpt-4o-mini")
    second = repo.create_conversation("Second", "groq", "llama-3.3-70b-versatile")

    user = repo.add_message(first.id, "user", "Hi")
    assistant = repo.add_message(first.id, "assistant", "Hello", model="gpt-4o-mini")
    with_document = repo.add_message(
        first.id,
        "user",
        "Summarise this",
        attachments=[{"name": "brief.pdf", "characters": 1200, "truncated": False}],
        context_text="Summarise this\n\n<<<DOCUMENT\n...\nDOCUMENT>>>",
    )
    repo.touch(first.id, provider_id="openai", model="gpt-4o")

    loaded = repo.get_conversation(first.id)
    assert [message.role for message in loaded.messages] == ["user", "assistant", "user"]
    assert loaded.model == "gpt-4o"
    assert '"brief.pdf"' in with_document.attachments
    assert "DOCUMENT" in with_document.context_text
    assert repo.list_conversations()[0].id == first.id

    repo.rename_conversation(first.id, "Renamed chat")
    assert repo.get_conversation(first.id).title == "Renamed chat"

    repo.delete_message(assistant.id)
    assert [message.id for message in repo.get_conversation(first.id).messages] == [
        user.id,
        with_document.id,
    ]

    repo.delete_conversation(second.id)
    with pytest.raises(NotFoundError):
        repo.get_conversation(second.id)

    repo.delete_conversation(first.id)
    assert repo.list_conversations() == []
    assert repo.message_count(first.id) == 0
