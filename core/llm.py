from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama

from core.ollama_config import get_ollama_base_url


class LocalChatClient:
    def __init__(
        self,
        model: str,
        temperature: float,
        base_url: str | None = None,
    ):
        self._llm = ChatOllama(
            model=model,
            temperature=temperature,
            base_url=base_url or get_ollama_base_url(),
        )

    def answer_small_talk(
        self,
        user_message: str,
        response_style: str | None,
        action_context: str | None = None,
    ) -> str:
        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
You are a demo banking assistant.

The user is making small talk or asking a general conversational question.

Response style:
{response_style}

Route action context:
{action_context}

Rules:
- Be brief.
- Be friendly.
- Do not pretend you can access real bank accounts.
- If the user asks about a banking task, gently tell them they can ask about cards, loans, or account information.
""".strip(),
                ),
                ("human", "{user_message}"),
            ]
        )

        chain = prompt | self._llm

        response = chain.invoke(
            {
                "user_message": user_message,
                "response_style": response_style or "Be friendly and concise.",
                "action_context": action_context or "No route action context.",
            }
        )

        return str(response.content)

    def answer_with_context(
        self,
        user_message: str,
        route_name: str,
        route_description: str,
        response_style: str | None,
        context: str,
        action_context: str | None = None,
    ) -> str:
        prompt = ChatPromptTemplate.from_messages(
            [
                (
                    "system",
                    """
You are a demo banking assistant.

The router selected this route:

Route name:
{route_name}

Route description:
{route_description}

You have two sources of information:

1. Route action context
This contains runtime facts produced by backend business logic.
It may include whether an operation succeeded, failed, was rejected, or needs handoff.

2. Retrieved knowledge-base context
This contains general policy or explanatory information.

Retrieved knowledge-base context:
{context}

Response style:
{response_style}

Route action context:
{action_context}

Rules:
- The route action context is authoritative for runtime results.
- If the route action context contains a calculated value, fetched API data, stored state, or operation result, use it directly.
- Use retrieved context only for general explanation and policy.
- Do not contradict the route action context.
- Do not invent values that are not present in the route action context or retrieved context.
- Be clear and concise.
""".strip(),
                ),
                ("human", "{user_message}"),
            ]
        )

        chain = prompt | self._llm

        response = chain.invoke(
            {
                "user_message": user_message,
                "route_name": route_name,
                "route_description": route_description,
                "response_style": response_style or "Be clear and concise.",
                "context": context,
                "action_context": action_context or "No route action context.",
            }
        )

        return str(response.content)