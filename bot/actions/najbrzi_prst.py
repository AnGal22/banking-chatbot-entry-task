from redis.exceptions import RedisError

from core.actions_sdk import ActionInput, ActionResult, get_redis_client, run_action

PRIZES = (
    "car",
    "laptop",
    "mobile phone",
    "keychain",
    "keychain",
    "keychain",
)

def handle(action_input: ActionInput) -> ActionResult:
    redis_client = get_redis_client()

    game_prefix = str(action_input.config.get("game_prefix", "najbrzi_prst"))
    
    game_id = str(action_input.config.get("game_id", "igra_1"))

    user_key = action_input.user.user_id or action_input.user.username

    if action_input.user.is_anonymous:
        status = "identity_required"
        return ActionResult(
            ok=False,
            variables={"status": status},
            assistant_message_override=(
                "Only known users can enter the prize game. "
                "Please start a conversation as a known user to participate."
            ),
        )

    redis_key = f"{game_prefix}:{game_id}"

    try:
        with redis_client.lock(f"{redis_key}:lock", timeout=30, blocking_timeout=2):
            postojeci_broj = redis_client.hget(redis_key, user_key)
            if postojeci_broj is not None:
                redni_broj = int(postojeci_broj)
                if not 1 <= redni_broj <= len(PRIZES):
                    raise ValueError("Invalid stored entry number.")
                prize = PRIZES[redni_broj - 1]
                status = "already_entered"
                return ActionResult(
                    ok=True,
                    variables={
                        "game_id": game_id,
                        "redis_key": redis_key,
                        "user_key": user_key,
                        "status": status,
                        "redni_broj": redni_broj,
                        "prize": prize,
                    },
                    assistant_message_override=(
                        f"You have already entered this game. Your entry number "
                        f"is {redni_broj} and your prize is a {prize}. "
                        "You cannot enter again or win another prize."
                    ),
                )

            broj_dobitnika = redis_client.hlen(redis_key)
            if broj_dobitnika >= len(PRIZES):
                status = "exhausted"
                return ActionResult(
                    ok=True,
                    variables={
                        "game_id": game_id,
                        "redis_key": redis_key,
                        "user_key": user_key,
                        "status": status,
                        "redni_broj": None,
                        "prize": None,
                    },
                    assistant_message_override=(
                        "All six prizes have already been awarded. "
                        "There are no prizes left in this game."
                    ),
                )

            redni_broj = broj_dobitnika + 1
            prize = PRIZES[redni_broj - 1]
            redis_client.hset(redis_key, mapping={user_key: redni_broj})
    except (RedisError, ValueError) as exc:
        status = "technical_error"
        return ActionResult(
            ok=False,
            variables={
                "game_id": game_id,
                "redis_key": redis_key,
                "user_key": user_key,
                "status": status,
            },
            error=f"Prize game registration failed ({type(exc).__name__}).",
            assistant_message_override=(
                "Your entry could not be confirmed due to a technical problem. "
                "Please try again later."
            ),
        )

    status = "awarded"
    return ActionResult(
        ok=True,
        variables={
            "game_id": game_id,
            "redis_key": redis_key,
            "user_key": user_key,
            "status": status,
            "redni_broj": redni_broj,
            "prize": prize,
        },
        assistant_message_override=(
            f"Your entry has been recorded. Your entry number is {redni_broj}. "
            f"You won a {prize}!"
        ),
    )


if __name__ == "__main__":
    run_action(handle)
