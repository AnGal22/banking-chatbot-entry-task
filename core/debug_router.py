from core.config_loader import ConfigLoadError, load_bot_config
from core.semantic_router import SemanticRouter


def main() -> None:
    try:
        config = load_bot_config("bot")
    except ConfigLoadError as exc:
        print("Failed to load bot config:")
        print(exc)
        return

    router = SemanticRouter.from_config(config)

    print("Semantic router is ready.")
    print("Type a message. Type 'exit' to quit.")
    print()

    while True:
        user_message = input("User: ").strip()

        if user_message.lower() in {"exit", "quit"}:
            break

        result = router.route(user_message)

        print()
        print(f"Selected route: {result.route_id}")
        print(f"Route name: {result.route_name}")
        print(f"Confidence: {result.confidence:.3f}")
        print(f"Matched example: {result.matched_example}")
        print(f"Fallback: {result.is_fallback}")

        print("Top matches:")
        for match in result.top_matches:
            print(f"  - {match.route_id}: {match.score:.3f} | {match.example}")

        print()


if __name__ == "__main__":
    main()