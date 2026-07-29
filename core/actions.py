import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from core.models import (
    BotConfig,
    ChatRuntimeContext,
    RouteActionConfig,
    RouteActionResult,
    RouteConfig,
)


class RouteActionError(Exception):
    pass


class RouteActionRunner:
    def __init__(self, bot_dir: Path):
        self.bot_dir = bot_dir
        self.project_root = bot_dir.resolve().parent

    def run_on_enter(
        self,
        route: RouteConfig,
        user_message: str,
        runtime_context: ChatRuntimeContext,
    ) -> RouteActionResult | None:
        if route.on_enter is None:
            return None

        return self._run_action(
            route=route,
            action=route.on_enter,
            user_message=user_message,
            runtime_context=runtime_context,
        )

    def _run_action(
        self,
        route: RouteConfig,
        action: RouteActionConfig,
        user_message: str,
        runtime_context: ChatRuntimeContext,
    ) -> RouteActionResult:
        script_path = (self.bot_dir / action.script).resolve()

        payload = self._build_payload(
            route=route,
            action_config=action.config,
            user_message=user_message,
            runtime_context=runtime_context,
        )

        env = os.environ.copy()
        env.setdefault("REDIS_URL", "redis://localhost:6379/0")

        existing_pythonpath = env.get("PYTHONPATH", "")

        if existing_pythonpath:
            env["PYTHONPATH"] = f"{self.project_root}{os.pathsep}{existing_pythonpath}"
        else:
            env["PYTHONPATH"] = str(self.project_root)

        try:
            completed = subprocess.run(
                [sys.executable, str(script_path)],
                input=json.dumps(payload),
                capture_output=True,
                text=True,
                timeout=action.timeout_seconds,
                env=env,
                cwd=str(self.project_root),
            )
        except subprocess.TimeoutExpired as exc:
            raise RouteActionError(
                f"Action for route '{route.id}' timed out after "
                f"{action.timeout_seconds} seconds."
            ) from exc

        if completed.returncode != 0:
            raise RouteActionError(
                f"Action for route '{route.id}' failed.\n"
                f"stderr:\n{completed.stderr.strip()}"
            )

        stdout = completed.stdout.strip()

        if not stdout:
            raise RouteActionError(
                f"Action for route '{route.id}' did not return JSON on stdout."
            )

        try:
            raw_result = json.loads(stdout)
        except json.JSONDecodeError as exc:
            raise RouteActionError(
                f"Action for route '{route.id}' returned invalid JSON:\n{stdout}"
            ) from exc

        return RouteActionResult.model_validate(raw_result)

    def _build_payload(
        self,
        route: RouteConfig,
        action_config: dict[str, Any],
        user_message: str,
        runtime_context: ChatRuntimeContext,
    ) -> dict[str, Any]:
        return {
            "event": "route_entry",
            "user": runtime_context.user.model_dump(),
            "conversation": {
                "conversation_id": runtime_context.conversation_id,
            },
            "message": {
                "text": user_message,
            },
            "route": {
                "id": route.id,
                "name": route.name,
                "description": route.description,
            },
            "config": action_config,
        }


def create_action_runner(config: BotConfig) -> RouteActionRunner:
    return RouteActionRunner(bot_dir=config.bot_dir)