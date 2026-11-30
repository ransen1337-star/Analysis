"""Share-card public API with lazy model, asset and renderer imports."""
from importlib import import_module

_EXPORTS = {
    "DEFAULT_CARD_FONT_STACK": ("models", "DEFAULT_CARD_FONT_STACK"),
    "ShareCardAuthor": ("models", "ShareCardAuthor"),
    "ShareCardBranding": ("models", "ShareCardBranding"),
    "ShareCardData": ("models", "ShareCardData"),
    "ShareCardMetric": ("models", "ShareCardMetric"),
    "ShareCardSidebar": ("models", "ShareCardSidebar"),
    "ShareCardSidebarContributor": ("models", "ShareCardSidebarContributor"),
    "ShareCardSidebarLanguage": ("models", "ShareCardSidebarLanguage"),
    "build_share_card_asset_proxy_url": ("assets", "build_share_card_asset_proxy_url"),
    "fetch_remote_image_data_uri": ("assets", "fetch_remote_image_data_uri"),
    "fetch_remote_image_data_uris": ("assets", "fetch_remote_image_data_uris"),
    "build_image_node": ("renderer", "build_image_node"),
    "render_share_card_svg": ("renderer", "render_share_card_svg"),
    "resolve_cover_layout": ("renderer", "resolve_cover_layout"),
    "set_share_card_font_stack": ("renderer", "set_share_card_font_stack"),
}

__all__ = list(_EXPORTS)


def __getattr__(name: str):
    target = _EXPORTS.get(name)
    if target is None:
        raise AttributeError(f"module 'main.services.share_card' has no attribute {name!r}")
    module_name, attribute = target
    return getattr(import_module(f"main.services.share_card.{module_name}"), attribute)
