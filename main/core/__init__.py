from main.core import branding as _branding

PROJECT_AUTHOR = _branding.PROJECT_AUTHOR
PROJECT_DESCRIPTION = _branding.PROJECT_DESCRIPTION
PROJECT_NAME = _branding.PROJECT_NAME
PROJECT_SIGNATURE = _branding.PROJECT_SIGNATURE
PROJECT_TAGLINE = _branding.PROJECT_TAGLINE

__all__ = [
    "app",
    "create_app",
    "PROJECT_AUTHOR",
    "PROJECT_DESCRIPTION",
    "PROJECT_NAME",
    "PROJECT_SIGNATURE",
    "PROJECT_TAGLINE",
    "RuntimeUrls",
    "build_runtime_urls",
    "resolve_display_host",
    "resolve_host",
    "resolve_port",
]


def __getattr__(name: str):
    if name == "app":
        from main.api.app import app

        return app
    if name == "create_app":
        from main.api.app import create_app

        return create_app
    if name in {"RuntimeUrls", "build_runtime_urls", "resolve_display_host", "resolve_host", "resolve_port"}:
        from main.core import runtime

        value = getattr(runtime, name)
        globals()[name] = value
        return value
    raise AttributeError(f"module 'main.core' has no attribute {name!r}")
