from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from sqlalchemy import Column, JSON
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ConversationStatus(str, Enum):
    active = "active"
    handoff_requested = "handoff_requested"
    closed = "closed"


class MessageRole(str, Enum):
    user = "user"
    assistant = "assistant"


class UserProfile(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)

    external_user_id: str | None = Field(default=None, index=True)
    username: str | None = Field(default=None, index=True)

    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class Conversation(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)

    user_profile_id: str | None = Field(
        default=None,
        foreign_key="userprofile.id",
    )

    status: ConversationStatus = Field(default=ConversationStatus.active)

    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class ChatMessage(SQLModel, table=True):
    id: str = Field(default_factory=lambda: str(uuid4()), primary_key=True)

    conversation_id: str = Field(index=True, foreign_key="conversation.id")

    role: MessageRole
    content: str

    detected_route_id: str | None = None
    detected_route_name: str | None = None

    retrieved_documents: list[dict] = Field(
        default_factory=list,
        sa_column=Column(JSON),
    )

    action_result: dict | None = Field(
        default=None,
        sa_column=Column(JSON),
    )

    user_rating: int | None = None

    handoff_requested: bool = False
    handed_to_agent: bool = False

    created_at: datetime = Field(default_factory=utc_now)