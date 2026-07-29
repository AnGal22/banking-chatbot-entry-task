from sqlmodel import Session, select

from api.db_models import (
    ChatMessage,
    Conversation,
    ConversationStatus,
    MessageRole,
    UserProfile,
    utc_now,
)


def create_conversation(
    session: Session,
    user_profile: UserProfile | None = None,
) -> Conversation:
    conversation = Conversation(
        user_profile_id=user_profile.id if user_profile else None,
    )

    session.add(conversation)
    session.commit()
    session.refresh(conversation)

    return conversation


def get_conversation_or_none(
    session: Session,
    conversation_id: str,
) -> Conversation | None:
    return session.get(Conversation, conversation_id)


def list_conversations(session: Session) -> list[Conversation]:
    statement = select(Conversation).order_by(Conversation.created_at.desc())
    return list(session.exec(statement).all())


def get_conversation_messages(
    session: Session,
    conversation_id: str,
) -> list[ChatMessage]:
    statement = (
        select(ChatMessage)
        .where(ChatMessage.conversation_id == conversation_id)
        .order_by(ChatMessage.created_at)
    )

    return list(session.exec(statement).all())

def add_welcome_message(
    session: Session,
    conversation_id: str,
    content: str,
    route_id: str,
    route_name: str,
) -> ChatMessage:
    message = ChatMessage(
        conversation_id=conversation_id,
        role=MessageRole.assistant,
        content=content,
        detected_route_id=route_id,
        detected_route_name=route_name,
        retrieved_documents=[],
        handoff_requested=False,
        handed_to_agent=False,
    )

    session.add(message)

    conversation = session.get(Conversation, conversation_id)

    if conversation:
        conversation.updated_at = utc_now()
        session.add(conversation)

    session.commit()
    session.refresh(message)

    return message


def add_user_message(
    session: Session,
    conversation_id: str,
    content: str,
) -> ChatMessage:
    message = ChatMessage(
        conversation_id=conversation_id,
        role=MessageRole.user,
        content=content,
    )

    session.add(message)

    conversation = session.get(Conversation, conversation_id)
    if conversation:
        conversation.updated_at = utc_now()
        session.add(conversation)

    session.commit()
    session.refresh(message)

    return message


def add_assistant_message(
    session: Session,
    conversation_id: str,
    content: str,
    detected_route_id: str,
    detected_route_name: str,
    retrieved_documents: list[dict],
    handoff_requested: bool,
    action_result: dict | None = None,
) -> ChatMessage:
    message = ChatMessage(
        conversation_id=conversation_id,
        role=MessageRole.assistant,
        content=content,
        detected_route_id=detected_route_id,
        detected_route_name=detected_route_name,
        retrieved_documents=retrieved_documents,
        action_result=action_result,
        handoff_requested=handoff_requested,
        handed_to_agent=handoff_requested,
    )

    session.add(message)

    conversation = session.get(Conversation, conversation_id)

    if conversation:
        conversation.updated_at = utc_now()

        if handoff_requested:
            conversation.status = ConversationStatus.handoff_requested

        session.add(conversation)

    session.commit()
    session.refresh(message)

    return message


def rate_message(
    session: Session,
    message_id: str,
    rating: int,
) -> ChatMessage | None:
    message = session.get(ChatMessage, message_id)

    if message is None:
        return None

    if message.role != MessageRole.assistant:
        return None

    message.user_rating = rating

    session.add(message)
    session.commit()
    session.refresh(message)

    return message

def get_or_create_user_profile(
    session: Session,
    external_user_id: str | None,
    username: str | None,
) -> UserProfile | None:
    if not external_user_id and not username:
        return None

    user: UserProfile | None = None

    if external_user_id:
        statement = select(UserProfile).where(
            UserProfile.external_user_id == external_user_id
        )
        user = session.exec(statement).first()

    if user is None and username:
        statement = select(UserProfile).where(UserProfile.username == username)
        user = session.exec(statement).first()

    if user is not None:
        changed = False

        if external_user_id and user.external_user_id != external_user_id:
            user.external_user_id = external_user_id
            changed = True

        if username and user.username != username:
            user.username = username
            changed = True

        if changed:
            user.updated_at = utc_now()
            session.add(user)
            session.commit()
            session.refresh(user)

        return user

    user = UserProfile(
        external_user_id=external_user_id,
        username=username,
    )

    session.add(user)
    session.commit()
    session.refresh(user)

    return user