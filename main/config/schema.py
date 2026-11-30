"""Typed runtime settings, defaults and environment-variable mappings."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


def setting(default, group, *, env=None, restart=True, secret=False, **constraints):
    return Field(
        default,
        json_schema_extra={
            "group": group,
            "env": env,
            "restart": restart,
            "secret": secret,
        },
        **constraints,
    )


class Configuration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Service and network
    host: str = setting("", "service", env="CORTEX_HOST", max_length=255)
    port: int = setting(8000, "service", env="CORTEX_PORT", ge=1, le=65535)
    webui_enabled: bool = setting(True, "service", env="CORTEX_WEBUI_ENABLED")
    public_url: str = setting("", "network", env="CORTEX_PUBLIC_URL", max_length=2048)
    access_mode: Literal["local", "lan", "public"] = setting(
        "local", "network", env="CORTEX_ACCESS_MODE"
    )
    trusted_proxies: str = setting(
        "", "network", env="CORTEX_TRUSTED_PROXIES", max_length=2048
    )

    # Upstream connections and cache limits
    http_proxy: str = setting(
        "", "connection", env="HTTP_PROXY", secret=True, max_length=2048
    )
    https_proxy: str = setting(
        "", "connection", env="HTTPS_PROXY", secret=True, max_length=2048
    )
    no_proxy: str = setting("", "connection", env="NO_PROXY", max_length=2048)
    request_timeout: int = setting(
        20, "connection", env="CORTEX_REQUEST_TIMEOUT", ge=1, le=300
    )
    github_token: str = setting(
        "", "connection", env="GITHUB_TOKEN", secret=True, max_length=1024
    )
    parser_cache_ttl: int = setting(
        20, "cache", env="CORTEX_PARSER_CACHE_TTL", ge=0, le=86400
    )
    parser_cache_capacity: int = setting(
        128, "cache", env="CORTEX_PARSER_CACHE_CAPACITY", ge=1, le=10000
    )
    inspect_cache_ttl: int = setting(
        20, "cache", env="CORTEX_INSPECT_CACHE_TTL", ge=0, le=3600
    )
    inspect_cache_capacity: int = setting(
        64, "cache", env="CORTEX_INSPECT_CACHE_CAPACITY", ge=1, le=1000
    )
    image_cache_ttl: int = setting(
        300, "cache", env="CORTEX_IMAGE_CACHE_TTL", ge=0, le=86400
    )
    image_cache_capacity: int = setting(
        32, "cache", env="CORTEX_IMAGE_CACHE_CAPACITY", ge=1, le=1000
    )

    # Rendering and output
    renderer: Literal["auto", "resvg", "cairosvg", "chromium"] = setting(
        "auto", "render", env="CORTEX_SHARE_CARD_RENDERER"
    )
    browser_sandbox: bool = setting(
        True, "render", env="CORTEX_CHROMIUM_SANDBOX"
    )
    browser_path: str = setting(
        "", "render", env="CORTEX_SHARE_CARD_BROWSER", max_length=1024
    )
    resvg_path: str = setting(
        "", "render", env="CORTEX_RESVG_PATH", max_length=1024
    )
    font_family: str = setting(
        "", "output", env="CORTEX_SHARE_CARD_FONT_FAMILY", max_length=300
    )
    default_mode: Literal["svg", "png"] = setting(
        "png", "output", env="CORTEX_DEFAULT_MODE", restart=False
    )
    default_preset: Literal["performance", "balanced", "quality"] = setting(
        "balanced", "output", env="CORTEX_DEFAULT_PRESET", restart=False
    )

    # Resource limits and execution device
    gpu: bool = setting(False, "performance", env="CORTEX_SHARE_CARD_GPU")
    device: Literal["auto", "cpu", "gpu"] = setting(
        "auto", "performance", env="CORTEX_RENDER_DEVICE"
    )
    performance_profile: Literal["eco", "balanced", "throughput", "custom"] = setting(
        "balanced", "performance", env="CORTEX_PERFORMANCE_PROFILE"
    )
    max_concurrency: int = setting(
        4, "performance", env="CORTEX_SHARE_CARD_MAX_CONCURRENCY", ge=1, le=32
    )
    render_timeout: int = setting(
        30, "performance", env="CORTEX_RENDER_TIMEOUT", ge=1, le=300
    )
    render_queue_timeout: int = setting(
        10, "performance", env="CORTEX_RENDER_QUEUE_TIMEOUT", ge=0, le=120
    )

    # Access and public API policy
    guest_test: bool = setting(False, "access", env="CORTEX_GUEST_TEST")
    guest_editor: bool = setting(False, "access", env="CORTEX_GUEST_EDITOR")
    guest_docs: bool = setting(False, "access", env="CORTEX_GUEST_DOCS")
    anonymous_api: bool = setting(False, "access", env="CORTEX_ANONYMOUS_API")
    api_enabled: bool = setting(
        False, "api", env="CORTEX_API_ENABLED", restart=False
    )
    api_max_concurrency: int = setting(
        16, "api", env="CORTEX_API_MAX_CONCURRENCY", restart=False, ge=0, le=256
    )

    # WebUI defaults and editor preferences
    theme: Literal["system", "light", "dark"] = setting(
        "system", "appearance", env="CORTEX_THEME", restart=False
    )
    language: Literal["zh", "en"] = setting(
        "zh", "appearance", env="CORTEX_LANGUAGE", restart=False
    )
    motion: bool = setting(True, "appearance", env="CORTEX_MOTION", restart=False)
    editor_snap: bool = setting(
        True, "editor", env="CORTEX_EDITOR_SNAP", restart=False
    )
    editor_bounds: bool = setting(
        True, "editor", env="CORTEX_EDITOR_BOUNDS", restart=False
    )
    editor_snap_threshold: int = setting(
        6, "editor", env="CORTEX_EDITOR_SNAP_THRESHOLD", restart=False, ge=1, le=24
    )

    # Updates and deployment mode
    deployment_mode: Literal["native", "container"] = setting(
        "native", "updates", env="CORTEX_DEPLOYMENT_MODE"
    )
    dependency_source: Literal["github", "pip"] = setting(
        "pip", "updates", env="CORTEX_DEPENDENCY_SOURCE", restart=False
    )
    pip_index_url: str = setting(
        "https://pypi.org/simple", "updates", env="CORTEX_PIP_INDEX_URL", restart=False, max_length=2048
    )
    update_cache_ttl: int = setting(
        300, "updates", env="CORTEX_UPDATE_CACHE_TTL", ge=0, le=86400
    )
    updates_enabled: bool = setting(
        True, "updates", env="CORTEX_UPDATES_ENABLED", restart=False
    )
    version_source_url: str = setting(
        "https://raw.githubusercontent.com/ransen1337-star/Cortex/main/main/core/branding.py",
        "updates",
        env="CORTEX_VERSION_SOURCE_URL",
        max_length=2048,
    )


DEFAULTS = Configuration().model_dump()
METADATA = Configuration.model_json_schema()["properties"]
CONFIG_ENV_MAP = {
    key: value["env"] for key, value in METADATA.items() if value.get("env")
}
SENSITIVE_FIELDS = {
    key for key, value in METADATA.items() if value.get("secret")
} | {"admin_password_hash", "session_secret"}
EDITABLE_FIELDS = set(DEFAULTS)
LEGACY_ENV = {
    "host": "VIDEO_ANALYSIS_HOST",
    "port": "VIDEO_ANALYSIS_PORT",
    "font_family": "VIDEO_ANALYSIS_SHARE_CARD_FONT_FAMILY",
}
