"""Conversation persistence for the assistant."""

from __future__ import annotations

import json

from sqlalchemy import func, select

from app.core.errors import NotFoundError
from app.database.db import Database
from app.database.models import Conversation, Message, utcnow


class ChatRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    # --------------------------------------------------------- conversations

    def list_conversations(self) -> list[Conversation]:
        with self._db.session() as session:
            conversations = session.scalars(
                select(Conversation).order_by(
                    Conversation.updated_at.desc(), Conversation.id.desc()
                )
            ).all()
            return list(conversations)

    def get_conversation(self, conversation_id: int) -> Conversation:
        with self._db.session() as session:
            conversation = session.get(Conversation, conversation_id)
            if conversation is None:
                raise NotFoundError("That conversation no longer exists.")
            _ = conversation.messages
            return conversation

    def create_conversation(
        self,
        title: str,
        provider_id: str = "",
        model: str = "",
        system_instruction: str = "",
    ) -> Conversation:
        with self._db.session() as session:
            conversation = Conversation(
                title=title.strip()[:200] or "New chat",
                provider_id=provider_id,
                model=model,
                system_instruction=system_instruction,
            )
            session.add(conversation)
            session.flush()
            return conversation

    def rename_conversation(self, conversation_id: int, title: str) -> Conversation:
        with self._db.session() as session:
            conversation = session.get(Conversation, conversation_id)
            if conversation is None:
                raise NotFoundError("That conversation no longer exists.")
            conversation.title = title.strip()[:200] or "New chat"
            conversation.updated_at = utcnow()
            session.flush()
            return conversation

    def touch(
        self, conversation_id: int, provider_id: str | None = None, model: str | None = None
    ) -> None:
        with self._db.session() as session:
            conversation = session.get(Conversation, conversation_id)
            if conversation is None:
                raise NotFoundError("That conversation no longer exists.")
            conversation.updated_at = utcnow()
            if provider_id is not None:
                conversation.provider_id = provider_id
            if model is not None:
                conversation.model = model

    def delete_conversation(self, conversation_id: int) -> None:
        with self._db.session() as session:
            conversation = session.get(Conversation, conversation_id)
            if conversation is None:
                raise NotFoundError("That conversation no longer exists.")
            session.delete(conversation)

    # -------------------------------------------------------------- messages

    def add_message(
        self,
        conversation_id: int,
        role: str,
        content: str,
        *,
        status: str = "complete",
        error: str = "",
        model: str = "",
        token_usage: int | None = None,
        attachments: list[dict] | None = None,
        context_text: str = "",
    ) -> Message:
        with self._db.session() as session:
            conversation = session.get(Conversation, conversation_id)
            if conversation is None:
                raise NotFoundError("That conversation no longer exists.")
            message = Message(
                conversation_id=conversation_id,
                role=role,
                content=content,
                status=status,
                error=error,
                model=model,
                token_usage=token_usage,
                attachments=json.dumps(attachments or [], ensure_ascii=False),
                context_text=context_text,
            )
            session.add(message)
            conversation.updated_at = utcnow()
            session.flush()
            return message

    def delete_message(self, message_id: int) -> None:
        with self._db.session() as session:
            message = session.get(Message, message_id)
            if message is None:
                raise NotFoundError("That message no longer exists.")
            conversation_id = message.conversation_id
            session.delete(message)
            conversation = session.get(Conversation, conversation_id)
            if conversation is not None:
                conversation.updated_at = utcnow()

    def conversation_count(self) -> int:
        with self._db.session() as session:
            return int(session.scalar(select(func.count(Conversation.id))) or 0)

    def message_count(self, conversation_id: int) -> int:
        with self._db.session() as session:
            return int(
                session.scalar(
                    select(func.count(Message.id)).where(
                        Message.conversation_id == conversation_id
                    )
                )
                or 0
            )
