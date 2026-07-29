from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from core.models import BotConfig, RoutesFileConfig, SettingsConfig


class ConfigLoadError(Exception):
    pass


def load_yaml_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise ConfigLoadError(f"Missing YAML file: {path}")

    try:
        with path.open("r", encoding="utf-8") as file:
            data = yaml.safe_load(file)
    except yaml.YAMLError as exc:
        raise ConfigLoadError(f"Invalid YAML syntax in {path}: {exc}") from exc

    if data is None:
        raise ConfigLoadError(f"YAML file is empty: {path}")

    if not isinstance(data, dict):
        raise ConfigLoadError(f"YAML file must contain a mapping/object: {path}")

    return data


def validate_unique_route_ids(routes_file: RoutesFileConfig) -> None:
    seen: set[str] = set()

    for route in routes_file.routes:
        if route.id in seen:
            raise ConfigLoadError(f"Duplicate route id found: {route.id}")

        seen.add(route.id)


def validate_corpus_files(bot_dir: Path, routes_file: RoutesFileConfig) -> None:
    for route in routes_file.routes:
        for corpus_file in route.corpus:
            full_path = bot_dir / corpus_file

            if not full_path.exists():
                raise ConfigLoadError(
                    f"Route '{route.id}' references missing corpus file: {full_path}"
                )

            if not full_path.is_file():
                raise ConfigLoadError(
                    f"Route '{route.id}' corpus path is not a file: {full_path}"
                )


def validate_action_scripts(bot_dir: Path, routes_file: RoutesFileConfig) -> None:
    bot_root = bot_dir.resolve()

    for route in routes_file.routes:
        if route.on_enter is None:
            continue

        script_path = (bot_dir / route.on_enter.script).resolve()

        try:
            script_path.relative_to(bot_root)
        except ValueError as exc:
            raise ConfigLoadError(
                f"Route '{route.id}' action script must stay inside bot directory."
            ) from exc

        if not script_path.exists():
            raise ConfigLoadError(
                f"Route '{route.id}' references missing action script: {script_path}"
            )

        if not script_path.is_file():
            raise ConfigLoadError(
                f"Route '{route.id}' action script is not a file: {script_path}"
            )


def load_bot_config(bot_dir: str | Path = "bot") -> BotConfig:
    bot_dir = Path(bot_dir)

    routes_path = bot_dir / "routes.yaml"
    settings_path = bot_dir / "settings.yaml"

    routes_raw = load_yaml_file(routes_path)
    settings_raw = load_yaml_file(settings_path)

    try:
        routes_file = RoutesFileConfig.model_validate(routes_raw)
        settings = SettingsConfig.model_validate(settings_raw)
    except ValidationError as exc:
        raise ConfigLoadError(str(exc)) from exc

    validate_unique_route_ids(routes_file)
    validate_corpus_files(bot_dir, routes_file)
    validate_action_scripts(bot_dir, routes_file)

    return BotConfig(
        bot_dir=bot_dir,
        welcome=routes_file.welcome,
        routes=routes_file.routes,
        fallback=routes_file.fallback,
        settings=settings,
    )