import json
import os
import sys
from collections.abc import Callable
from typing import Any

import redis
from pydantic import BaseModel, Field


class ActionUser(BaseModel):
    user_id: str | None = None
    username: str | None = None
    is_anonymous: bool = True


class ActionConversation(BaseModel):
    conversation_id: str | None = None


class ActionMessage(BaseModel):
    text: str


class ActionRoute(BaseModel):
    id: str
    name: str
    description: str | None = None


class ActionInput(BaseModel):
    event: str
    user: ActionUser
    conversation: ActionConversation
    message: ActionMessage
    route: ActionRoute
    config: dict[str, Any] = Field(default_factory=dict)


class ActionResult(BaseModel):
    ok: bool = True
    variables: dict[str, Any] = Field(default_factory=dict)
    llm_context: str | None = None
    assistant_message_override: str | None = None
    handoff_requested: bool = False
    error: str | None = None


def get_redis_client() -> redis.Redis:
    redis_url = os.getenv("REDIS_URL", "redis://localhost:6379/0")

    return redis.Redis.from_url(
        redis_url,
        decode_responses=True,
    )


def run_action(handler: Callable[[ActionInput], ActionResult]) -> None:
    try:
        raw_input = sys.stdin.read()
        action_input = ActionInput.model_validate_json(raw_input)

        result = handler(action_input)

        if not isinstance(result, ActionResult):
            raise TypeError("Action handler must return ActionResult.")

        print(result.model_dump_json())

    except Exception as exc:
        error_result = ActionResult(
            ok=False,
            variables={},
            llm_context=(
                "The route action failed. The assistant should explain that "
                "the requested operation could not be completed in the demo environment."
            ),
            error=str(exc),
        )

        print(error_result.model_dump_json())
        sys.exit(0)