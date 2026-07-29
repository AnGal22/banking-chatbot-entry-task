from datetime import datetime

from pydantic import BaseModel

from api.db_models import ConversationStatus, MessageRole


class RetrievedDocumentDto(BaseModel):
    source: str
    chunk_index: int | str | None = None
    preview: str | None = None


class UserDto(BaseModel):
    id: str
    external_user_id: str | None = None
    username: str | None = None


class ConversationCreateRequest(BaseModel):
    user_id: str | None = None
    username: str | None = None


class MessageDto(BaseModel):
    id: str
    role: MessageRole
    content: str

    detected_route_id: str | None = None
    detected_route_name: str | None = None

    retrieved_documents: list[RetrievedDocumentDto] = []

    action_result: dict | None = None

    user_rating: int | None = None

    handoff_requested: bool = False
    handed_to_agent: bool = False

    created_at: datetime


class ConversationCreateResponse(BaseModel):
    conversation_id: str
    status: ConversationStatus
    user: UserDto | None = None
    welcome_message: MessageDto


class ConversationDto(BaseModel):
    id: str
    status: ConversationStatus
    user: UserDto | None = None
    created_at: datetime
    updated_at: datetime
    messages: list[MessageDto]


class SendMessageRequest(BaseModel):
    message: str


class SendMessageResponse(BaseModel):
    conversation_id: str
    user_message: MessageDto
    assistant_message: MessageDto
    handoff_requested: bool


class RateMessageRequest(BaseModel):
    rating: int