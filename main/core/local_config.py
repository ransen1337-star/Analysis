"""Local-only Cortex settings persisted outside version control."""

from __future__ import annotations

import json
import os
from pathlib import Path
import stat
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parents[2]
LOCAL_STATE_DIR = PROJECT_ROOT / ".cortex"
LOCAL_CONFIG_PATH = LOCAL_STATE_DIR / "config.json"
SENSITIVE_FIELDS = {"github_token", "http_proxy", "https_proxy"}
CONFIG_ENV_MAP = {
    "github_token": "GITHUB_TOKEN",
    "http_proxy": "HTTP_PROXY",
    "https_proxy": "HTTPS_PROXY",
    "no_proxy": "NO_PROXY",
    "renderer": "CORTEX_SHARE_CARD_RENDERER",
    "gpu": "CORTEX_SHARE_CARD_GPU",
    "max_concurrency": "CORTEX_SHARE_CARD_MAX_CONCURRENCY",
    "font_family": "CORTEX_SHARE_CARD_FONT_FAMILY",
    "browser_path": "CORTEX_SHARE_CARD_BROWSER",
}
EDITABLE_FIELDS = set(CONFIG_ENV_MAP)


def load_local_config() -> dict[str, Any]:
    try:
        data = json.loads(LOCAL_CONFIG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def apply_local_config_environment() -> None:
    for field, value in load_local_config().items():
        environment_name = CONFIG_ENV_MAP.get(field)
        if environment_name and value not in (None, "") and not os.getenv(environment_name):
            os.environ[environment_name] = str(value)


def get_setting(field: str, default: Any = None) -> Any:
    environment_name = CONFIG_ENV_MAP.get(field)
    if environment_name and os.getenv(environment_name):
        return os.getenv(environment_name)
    return load_local_config().get(field, default)


def save_local_config(values: dict[str, Any]) -> dict[str, Any]:
    current = load_local_config()
    for field, value in values.items():
        if field in EDITABLE_FIELDS:
            current[field] = value
    LOCAL_STATE_DIR.mkdir(mode=0o700, exist_ok=True)
    LOCAL_CONFIG_PATH.write_text(json.dumps(current, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    LOCAL_CONFIG_PATH.chmod(stat.S_IRUSR | stat.S_IWUSR)
    return safe_config_view(current)


def safe_config_view(config: dict[str, Any] | None = None) -> dict[str, Any]:
    config = config or load_local_config()
    result = {field: config.get(field, "") for field in EDITABLE_FIELDS - SENSITIVE_FIELDS}
    result.update({f"{field}_configured": bool(config.get(field)) for field in SENSITIVE_FIELDS})
    result["environment_overrides"] = sorted(
        field for field, env_name in CONFIG_ENV_MAP.items() if os.getenv(env_name)
    )
    return result
