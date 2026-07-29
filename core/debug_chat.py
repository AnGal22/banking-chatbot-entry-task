from core.config_loader import ConfigLoadError
from core.chat_engine import ChatEngine


def main() -> None:
    try:
        engine = ChatEngine.from_bot_dir("bot")
    except ConfigLoadError as exc:
        print("Failed to load bot config:")
        print(exc)
        return

    print("Chat engine is ready.")
    print("Type a message. Type 'exit' to quit.")
    print()

    while True:
        user_message = input("User: ").strip()

        if user_message.lower() in {"exit", "quit"}:
            break

        response = engine.chat(user_message)

        print()
        print("Assistant:")
        print(response.answer)
        print()
        print("Debug:")
        print(f"  Route: {response.route_id}")
        print(f"  Route name: {response.route_name}")
        print(f"  Confidence: {response.confidence:.3f}")
        print(f"  Matched example: {response.matched_example}")
        print(f"  Fallback: {response.is_fallback}")
        print(f"  Used RAG: {response.used_rag}")
        print(f"  Handoff requested: {response.handoff_requested}")

        print("  Retrieved documents:")
        for document in response.retrieved_documents:
            print(
                f"    - {document.source}, chunk {document.chunk_index}: "
                f"{document.preview}"
            )

        print("  Top matches:")
        for match in response.top_matches:
            print(f"    - {match.route_id}: {match.score:.3f} | {match.example}")

        print()


if __name__ == "__main__":
    main()