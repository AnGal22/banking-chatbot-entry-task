from core.actions import RouteActionError, RouteActionRunner, create_action_runner
from core.config_loader import load_bot_config
from core.embeddings import LocalEmbeddingClient
from core.llm import LocalChatClient
from core.models import (
    BotConfig,
    ChatResponse,
    ChatRuntimeContext,
    RouteActionResult,
    RouteConfig,
)
from core.rag import (
    RagManager,
    format_documents_for_prompt,
    get_retrieved_document_info,
)
from core.semantic_router import SemanticRouter


class ChatEngine:
    def __init__(
        self,
        config: BotConfig,
        router: SemanticRouter,
        chat_client: LocalChatClient,
        rag_manager: RagManager,
        action_runner: RouteActionRunner,
    ):
        self.config = config
        self.router = router
        self.chat_client = chat_client
        self.rag_manager = rag_manager
        self.action_runner = action_runner

    @classmethod
    def from_bot_dir(cls, bot_dir: str = "bot") -> "ChatEngine":
        config = load_bot_config(bot_dir)

        embedding_client = LocalEmbeddingClient(
            model=config.settings.embeddings.model,
        )

        router = SemanticRouter.from_config(
            config=config,
            embedding_client=embedding_client,
        )

        rag_manager = RagManager.from_config(
            config=config,
            embedding_client=embedding_client,
        )

        chat_client = LocalChatClient(
            model=config.settings.llm.model,
            temperature=config.settings.llm.temperature,
        )

        action_runner = create_action_runner(config)

        return cls(
            config=config,
            router=router,
            chat_client=chat_client,
            rag_manager=rag_manager,
            action_runner=action_runner,
        )

    def chat(
        self,
        user_message: str,
        runtime_context: ChatRuntimeContext | None = None,
    ) -> ChatResponse:
        if runtime_context is None:
            runtime_context = ChatRuntimeContext()

        router_result = self.router.route(user_message)

        if router_result.is_fallback:
            return self._fallback_response(router_result)

        route = self.config.get_route(router_result.route_id)

        action_result = self._run_route_action(
            route=route,
            user_message=user_message,
            runtime_context=runtime_context,
        )

        if route.type == "static":
            return self._static_response(route, router_result, action_result)

        if route.type == "llm":
            return self._llm_response(
                route=route,
                router_result=router_result,
                user_message=user_message,
                action_result=action_result,
            )

        if route.type == "handoff":
            return self._handoff_response(route, router_result, action_result)

        if route.type == "rag":
            return self._rag_response(
                route=route,
                router_result=router_result,
                user_message=user_message,
                action_result=action_result,
            )

        raise ValueError(f"Unsupported route type: {route.type}")

    def _run_route_action(
        self,
        route: RouteConfig,
        user_message: str,
        runtime_context: ChatRuntimeContext,
    ) -> RouteActionResult | None:
        try:
            return self.action_runner.run_on_enter(
                route=route,
                user_message=user_message,
                runtime_context=runtime_context,
            )
        except RouteActionError as exc:
            return RouteActionResult(
                ok=False,
                variables={},
                llm_context=(
                    "The route action failed. Explain that the requested operation "
                    "could not be completed in the demo environment."
                ),
                error=str(exc),
            )

    def _fallback_response(self, router_result) -> ChatResponse:
        return ChatResponse(
            answer=self.config.fallback.response,
            route_id=self.config.fallback.id,
            route_name="Fallback",
            used_rag=False,
            retrieved_documents=[],
            handoff_requested=False,
            action_result=None,
            confidence=router_result.confidence,
            matched_example=router_result.matched_example,
            is_fallback=True,
            top_matches=router_result.top_matches,
        )

    def _static_response(
        self,
        route: RouteConfig,
        router_result,
        action_result: RouteActionResult | None,
    ) -> ChatResponse:
        answer = route.static_response or ""

        if action_result and action_result.assistant_message_override:
            answer = action_result.assistant_message_override

        return ChatResponse(
            answer=answer,
            route_id=route.id,
            route_name=route.name,
            used_rag=False,
            retrieved_documents=[],
            handoff_requested=bool(action_result and action_result.handoff_requested),
            action_result=action_result,
            confidence=router_result.confidence,
            matched_example=router_result.matched_example,
            is_fallback=False,
            top_matches=router_result.top_matches,
        )

    def _llm_response(
        self,
        route: RouteConfig,
        router_result,
        user_message: str,
        action_result: RouteActionResult | None,
    ) -> ChatResponse:
        if action_result and action_result.assistant_message_override:
            answer = action_result.assistant_message_override
        else:
            answer = self.chat_client.answer_small_talk(
                user_message=user_message,
                response_style=route.response_style,
                action_context=action_result.llm_context if action_result else None,
            )

        return ChatResponse(
            answer=answer,
            route_id=route.id,
            route_name=route.name,
            used_rag=False,
            retrieved_documents=[],
            handoff_requested=bool(action_result and action_result.handoff_requested),
            action_result=action_result,
            confidence=router_result.confidence,
            matched_example=router_result.matched_example,
            is_fallback=False,
            top_matches=router_result.top_matches,
        )

    def _handoff_response(
        self,
        route: RouteConfig,
        router_result,
        action_result: RouteActionResult | None,
    ) -> ChatResponse:
        answer = route.handoff_message or ""

        if action_result and action_result.assistant_message_override:
            answer = action_result.assistant_message_override

        return ChatResponse(
            answer=answer,
            route_id=route.id,
            route_name=route.name,
            used_rag=False,
            retrieved_documents=[],
            handoff_requested=True,
            action_result=action_result,
            confidence=router_result.confidence,
            matched_example=router_result.matched_example,
            is_fallback=False,
            top_matches=router_result.top_matches,
        )

    def _rag_response(
        self,
        route: RouteConfig,
        router_result,
        user_message: str,
        action_result: RouteActionResult | None,
    ) -> ChatResponse:
        documents = self.rag_manager.retrieve(
            route_id=route.id,
            query=user_message,
        )

        context = format_documents_for_prompt(documents)

        if action_result and action_result.assistant_message_override:
            answer = action_result.assistant_message_override
        else:
            answer = self.chat_client.answer_with_context(
                user_message=user_message,
                route_name=route.name,
                route_description=route.description,
                response_style=route.response_style,
                context=context,
                action_context=action_result.llm_context if action_result else None,
            )

        return ChatResponse(
            answer=answer,
            route_id=route.id,
            route_name=route.name,
            used_rag=True,
            retrieved_documents=get_retrieved_document_info(documents),
            handoff_requested=bool(action_result and action_result.handoff_requested),
            action_result=action_result,
            confidence=router_result.confidence,
            matched_example=router_result.matched_example,
            is_fallback=False,
            top_matches=router_result.top_matches,
        )