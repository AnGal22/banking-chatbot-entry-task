from pathlib import Path
from typing import Literal, Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


RouteType = Literal["rag", "static", "llm", "handoff"]

class RouteActionConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    script: str
    timeout_seconds: int = Field(default=5, ge=1, le=30)
    config: dict[str, Any] = Field(default_factory=dict)


class ActionUserContext(BaseModel):
    user_id: str | None = None
    username: str | None = None
    is_anonymous: bool = True


class ChatRuntimeContext(BaseModel):
    conversation_id: str | None = None
    user: ActionUserContext = Field(default_factory=ActionUserContext)


class RouteActionResult(BaseModel):
    ok: bool = True
    variables: dict[str, Any] = Field(default_factory=dict)
    llm_context: str | None = None
    assistant_message_override: str | None = None
    handoff_requested: bool = False
    error: str | None = None


class RouteConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    description: str
    type: RouteType

    examples: list[str] = Field(min_length=1)

    corpus: list[str] = Field(default_factory=list)
    response_style: str | None = None
    static_response: str | None = None
    handoff_message: str | None = None

    on_enter: RouteActionConfig | None = None

    @model_validator(mode="after")
    def validate_route_type_requirements(self) -> "RouteConfig":
        if self.type == "rag" and not self.corpus:
            raise ValueError(f"Route '{self.id}' has type 'rag' but no corpus files.")

        if self.type == "static" and not self.static_response:
            raise ValueError(
                f"Route '{self.id}' has type 'static' but no static_response."
            )

        if self.type == "handoff" and not self.handoff_message:
            raise ValueError(
                f"Route '{self.id}' has type 'handoff' but no handoff_message."
            )

        return self

class WelcomeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = "welcome"
    name: str = "Welcome"
    message: str

class FallbackConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = "fallback"
    response: str


class RoutesFileConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    welcome: WelcomeConfig
    routes: list[RouteConfig] = Field(min_length=1)
    fallback: FallbackConfig


class LlmSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Literal["ollama"]
    model: str
    temperature: float = 0.2


class EmbeddingSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: Literal["ollama"]
    model: str


class RouterSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    threshold: float = Field(default=0.55, ge=-1.0, le=1.0)
    top_k_examples: int = Field(default=3, ge=1)


class RagSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    chunk_size: int = Field(default=700, ge=100)
    chunk_overlap: int = Field(default=100, ge=0)
    top_k: int = Field(default=3, ge=1)


class SettingsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    llm: LlmSettings
    embeddings: EmbeddingSettings
    router: RouterSettings
    rag: RagSettings


class BotConfig(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    bot_dir: Path
    welcome: WelcomeConfig
    routes: list[RouteConfig]
    fallback: FallbackConfig
    settings: SettingsConfig

    def get_route(self, route_id: str) -> RouteConfig:
        for route in self.routes:
            if route.id == route_id:
                return route

        raise KeyError(f"Unknown route id: {route_id}")


class RouteMatch(BaseModel):
    route_id: str
    route_name: str
    example: str
    score: float


class RouterResult(BaseModel):
    route_id: str
    route_name: str
    confidence: float
    matched_example: str | None
    is_fallback: bool
    top_matches: list[RouteMatch]

class RetrievedDocumentInfo(BaseModel):
    source: str
    chunk_index: int | str | None = None
    preview: str | None = None


class ChatResponse(BaseModel):
    answer: str
    route_id: str
    route_name: str

    used_rag: bool
    retrieved_documents: list[RetrievedDocumentInfo]

    handoff_requested: bool

    action_result: RouteActionResult | None = None

    # Debug-only fields. Useful in terminal, but should not be stored in web history.
    confidence: float
    matched_example: str | None
    is_fallback: bool
    top_matches: list[RouteMatch]