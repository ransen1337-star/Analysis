"""Compose the core FastAPI application and its shared service instances."""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from main.config import get_setting
from main.core.branding import PROJECT_DESCRIPTION, PROJECT_NAME, PROJECT_VERSION
from main.services import (
    BilibiliParserService,
    DouyinParserService,
    GithubParserService,
)
from main.services.share_card import DEFAULT_CARD_FONT_STACK, set_share_card_font_stack
from main.services.share_card.rasterizer import render_share_card_image
from main.api.routes import (
    AssetProxyFetcher,
    SHARE_CARD_ASSET_PROXY_PATH,
    ShareCardRenderer,
    build_asset_proxy_request_headers,
    create_default_asset_proxy_fetcher,
    register_routes,
)

APP_TITLE = PROJECT_NAME
APP_VERSION = PROJECT_VERSION


def create_app(
    *,
    bilibili_service: BilibiliParserService | None = None,
    douyin_service: DouyinParserService | None = None,
    github_service: GithubParserService | None = None,
    asset_proxy_fetcher: AssetProxyFetcher | None = None,
    share_card_renderer: ShareCardRenderer | None = None,
) -> FastAPI:
    configure_share_card_fonts()
    bilibili_service = bilibili_service or BilibiliParserService()
    douyin_service = douyin_service or DouyinParserService()
    github_service = github_service or GithubParserService()
    asset_proxy_fetcher = asset_proxy_fetcher or create_default_asset_proxy_fetcher()
    share_card_renderer = share_card_renderer or render_share_card_image

    app = FastAPI(
        title=APP_TITLE,
        version=APP_VERSION,
        description=PROJECT_DESCRIPTION,
        openapi_url="/openapi.json",
        docs_url="/docs",
        redoc_url=None,
        openapi_tags=[
            {"name": "Cortex", "description": "Shared Cortex service operations."},
            {
                "name": "Bilibili Analysis",
                "description": "Analyze Bilibili links and return metrics, direct video source files, and direct cover source files.",
            },
            {
                "name": "Douyin Analysis",
                "description": "Analyze Douyin links and return metrics, direct video source files, and direct cover source files.",
            },
            {"name": "Share Card", "description": "Render platform share cards."},
            {
                "name": "GitHub",
                "description": "Parse public GitHub repository metadata and render repository share cards.",
            },
        ],
    )
    register_routes(
        app,
        bilibili_service=bilibili_service,
        douyin_service=douyin_service,
        github_service=github_service,
        asset_proxy_fetcher=asset_proxy_fetcher,
        share_card_renderer=share_card_renderer,
    )
    from main.core.extensions import install_extensions
    from main.services.application import ApplicationServices

    install_extensions(
        app, ApplicationServices(bilibili_service, douyin_service, github_service)
    )

    @asynccontextmanager
    async def lifespan(application):
        yield
        from main.services.utils import HTTP_CLIENTS

        for client in HTTP_CLIENTS:
            client.close()

    app.router.lifespan_context = lifespan
    return app


def configure_share_card_fonts() -> None:
    set_share_card_font_stack(
        get_setting("font_family") or DEFAULT_CARD_FONT_STACK
    )


app = create_app()
