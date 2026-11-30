"""Public HTTP application package.

Importing examples or a route helper does not construct the FastAPI application.
"""
from importlib import import_module

__all__ = [
    "APP_TITLE",
    "APP_VERSION",
    "SHARE_CARD_ASSET_PROXY_PATH",
    "app",
    "create_app",
]


def __getattr__(name: str):
    if name in __all__:
        return getattr(import_module("main.api.app"), name)
    raise AttributeError(f"module 'main.api' has no attribute {name!r}")
