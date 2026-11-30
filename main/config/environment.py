"""Load process environment and the optional project .env file."""
from __future__ import annotations

import os
import re
import shlex
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
ENV_FILE = "CORTEX_ENV_FILE"
STATE_DIR = "CORTEX_STATE_DIR"
LAUNCH_ID = "CORTEX_LAUNCH_ID"
LAUNCHER = "CORTEX_LAUNCHER"
BOOTSTRAP_PYTHON = "CORTEX_BOOTSTRAP_PYTHON"
PREFLIGHT = "CORTEX_PREFLIGHT"
DYLD_LIBRARY_PATH = "DYLD_LIBRARY_PATH"
WINDOWS_DIR = "WINDIR"
LOCAL_APP_DATA = "LOCALAPPDATA"
NO_COLOR = "NO_COLOR"

_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def load_project_environment(path: Path | None = None) -> tuple[str, ...]:
    """Load .env values without replacing values already supplied by the shell."""
    explicit_path = os.environ.get(ENV_FILE)
    env_path = path or (Path(explicit_path).expanduser() if explicit_path else PROJECT_ROOT / ".env")
    if not env_path.is_absolute():
        env_path = PROJECT_ROOT / env_path
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        if explicit_path and path is None:
            raise FileNotFoundError(f"Environment file was not found: {env_path}")
        return ()

    loaded: list[str] = []
    for line_number, source in enumerate(lines, 1):
        stripped = source.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("export "):
            stripped = stripped[7:].lstrip()
        if "=" not in stripped:
            raise ValueError(f"Expected KEY=VALUE at {env_path}:{line_number}")
        name, raw_value = stripped.split("=", 1)
        name = name.strip()
        raw_value = raw_value.strip()
        if raw_value.startswith(("\"", "'")):
            try:
                parts = shlex.split(raw_value, comments=True, posix=True)
            except ValueError as error:
                raise ValueError(f"Invalid .env syntax at {env_path}:{line_number}: {error}") from error
            if len(parts) != 1:
                raise ValueError(f"Invalid .env value at {env_path}:{line_number}")
            value = parts[0]
        else:
            value = raw_value.split(" #", 1)[0].rstrip()
        if not _NAME.fullmatch(name):
            raise ValueError(f"Invalid environment variable name at {env_path}:{line_number}")
        if name not in os.environ:
            os.environ[name] = value
            loaded.append(name)
    return tuple(loaded)
