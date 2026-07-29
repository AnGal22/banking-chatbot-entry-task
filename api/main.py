from contextlib import asynccontextmanager
from datetime import datetime, timezone
from io import BytesIO

from fastapi import Body, Depends, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from api.database import create_db_and_tables, get_session
from api.db_models import ChatMessage, Conversation, UserProfile
from api.excel_export import build_conversations_workbook
from api.repositories import (
    add_assistant_message,
    add_user_message,
    add_welcome_message,
    create_conversation,
    get_conversation_messages,
    get_conversation_or_none,
    get_or_create_user_profile,
    list_conversations,
    rate_message,
)
from api.schemas import (
    ConversationCreateRequest,
    ConversationCreateResponse,
    ConversationDto,
    MessageDto,
    RateMessageRequest,
    SendMessageRequest,
    SendMessageResponse,
    UserDto,
)
from core.chat_engine import ChatEngine
from core.models import ActionUserContext, ChatRuntimeContext


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    app.state.chat_engine = ChatEngine.from_bot_dir("bot")
    yield


app = FastAPI(
    title="Banking Chatbot API",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)


def get_chat_engine() -> ChatEngine:
    return app.state.chat_engine


def to_user_dto(user: UserProfile | None) -> UserDto | None:
    if user is None:
        return None

    return UserDto(
        id=user.id,
        external_user_id=user.external_user_id,
        username=user.username,
    )


def to_message_dto(message: ChatMessage) -> MessageDto:
    return MessageDto(
        id=message.id,
        role=message.role,
        content=message.content,
        detected_route_id=message.detected_route_id,
        detected_route_name=message.detected_route_name,
        retrieved_documents=message.retrieved_documents or [],
        action_result=message.action_result,
        user_rating=message.user_rating,
        handoff_requested=message.handoff_requested,
        handed_to_agent=message.handed_to_agent,
        created_at=message.created_at,
    )

def action_result_to_dict(response) -> dict | None:
    if response.action_result is None:
        return None

    return response.action_result.model_dump()


def to_conversation_dto(
    conversation: Conversation,
    messages: list[ChatMessage],
    user: UserProfile | None = None,
) -> ConversationDto:
    return ConversationDto(
        id=conversation.id,
        status=conversation.status,
        user=to_user_dto(user),
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
        messages=[to_message_dto(message) for message in messages],
    )


def retrieved_documents_to_dicts(response) -> list[dict]:
    return [
        document.model_dump()
        for document in response.retrieved_documents
    ]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/conversations", response_model=ConversationCreateResponse)
def create_new_conversation(
    request: ConversationCreateRequest | None = Body(default=None),
    session: Session = Depends(get_session),
    chat_engine: ChatEngine = Depends(get_chat_engine),
):
    external_user_id = request.user_id if request else None
    username = request.username if request else None

    user_profile = get_or_create_user_profile(
        session=session,
        external_user_id=external_user_id,
        username=username,
    )

    conversation = create_conversation(
        session=session,
        user_profile=user_profile,
    )

    welcome = chat_engine.config.welcome

    welcome_message = add_welcome_message(
        session=session,
        conversation_id=conversation.id,
        content=welcome.message,
        route_id=welcome.id,
        route_name=welcome.name,
    )

    return ConversationCreateResponse(
        conversation_id=conversation.id,
        status=conversation.status,
        user=to_user_dto(user_profile),
        welcome_message=to_message_dto(welcome_message),
    )


@app.get("/api/conversations", response_model=list[ConversationDto])
def get_conversations(
    session: Session = Depends(get_session),
):
    conversations = list_conversations(session)

    result: list[ConversationDto] = []

    for conversation in conversations:
        messages = get_conversation_messages(
            session=session,
            conversation_id=conversation.id,
        )

        user = (
            session.get(UserProfile, conversation.user_profile_id)
            if conversation.user_profile_id
            else None
        )

        result.append(
            to_conversation_dto(
                conversation=conversation,
                messages=messages,
                user=user,
            )
        )

    return result


@app.get("/api/exports/conversations.xlsx")
def export_conversations(
    session: Session = Depends(get_session),
):
    conversations = get_conversations(session)
    workbook = build_conversations_workbook(conversations)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    filename = f"chatbot-conversations-{timestamp}.xlsx"

    return StreamingResponse(
        BytesIO(workbook),
        media_type=(
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@app.get("/api/conversations/{conversation_id}", response_model=ConversationDto)
def get_conversation(
    conversation_id: str,
    session: Session = Depends(get_session),
):
    conversation = get_conversation_or_none(session, conversation_id)

    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    messages = get_conversation_messages(session, conversation_id)

    user = (
        session.get(UserProfile, conversation.user_profile_id)
        if conversation.user_profile_id
        else None
    )

    return to_conversation_dto(
        conversation=conversation,
        messages=messages,
        user=user,
    )


@app.post(
    "/api/conversations/{conversation_id}/messages",
    response_model=SendMessageResponse,
)
def send_message(
    conversation_id: str,
    request: SendMessageRequest,
    session: Session = Depends(get_session),
    chat_engine: ChatEngine = Depends(get_chat_engine),
):
    conversation = get_conversation_or_none(session, conversation_id)

    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    if not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    user_message = add_user_message(
        session=session,
        conversation_id=conversation_id,
        content=request.message,
    )

    user_profile = (
        session.get(UserProfile, conversation.user_profile_id)
        if conversation.user_profile_id
        else None
    )

    runtime_context = ChatRuntimeContext(
        conversation_id=conversation.id,
        user=ActionUserContext(
            user_id=user_profile.external_user_id if user_profile else None,
            username=user_profile.username if user_profile else None,
            is_anonymous=user_profile is None,
        ),
    )

    core_response = chat_engine.chat(
        request.message,
        runtime_context=runtime_context,
    )

    assistant_message = add_assistant_message(
        session=session,
        conversation_id=conversation_id,
        content=core_response.answer,
        detected_route_id=core_response.route_id,
        detected_route_name=core_response.route_name,
        retrieved_documents=retrieved_documents_to_dicts(core_response),
        handoff_requested=core_response.handoff_requested,
        action_result=action_result_to_dict(core_response),
    )

    return SendMessageResponse(
        conversation_id=conversation_id,
        user_message=to_message_dto(user_message),
        assistant_message=to_message_dto(assistant_message),
        handoff_requested=core_response.handoff_requested,
    )


@app.patch("/api/messages/{message_id}/rating", response_model=MessageDto)
def rate_assistant_message(
    message_id: str,
    request: RateMessageRequest,
    session: Session = Depends(get_session),
):
    if request.rating not in {0, 1}:
        raise HTTPException(status_code=400, detail="Rating must be 0 or 1")

    message = rate_message(
        session=session,
        message_id=message_id,
        rating=request.rating,
    )

    if message is None:
        raise HTTPException(
            status_code=404,
            detail="Assistant message not found",
        )

    return to_message_dto(message)


@app.websocket("/ws/conversations/{conversation_id}")
async def websocket_chat(
    websocket: WebSocket,
    conversation_id: str,
):
    await websocket.accept()

    chat_engine: ChatEngine = app.state.chat_engine

    try:
        while True:
            payload = await websocket.receive_json()
            user_text = str(payload.get("message", "")).strip()

            if not user_text:
                await websocket.send_json(
                    {
                        "type": "error",
                        "message": "Message cannot be empty",
                    }
                )
                continue

            # For now, WebSocket returns chatbot output but does not persist.
            # We can add DB persistence here later if we want WS to be primary.
            core_response = chat_engine.chat(user_text)

            await websocket.send_json(
                {
                    "type": "assistant_message",
                    "conversation_id": conversation_id,
                    "answer": core_response.answer,
                    "detected_route_id": core_response.route_id,
                    "detected_route_name": core_response.route_name,
                    "retrieved_documents": retrieved_documents_to_dicts(core_response),
                    "handoff_requested": core_response.handoff_requested,
                }
            )

    except WebSocketDisconnect:
        return
