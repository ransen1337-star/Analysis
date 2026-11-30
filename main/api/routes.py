"""Public HTTP endpoint registration, grouped behind the application factory."""
import os
from pathlib import Path
from typing import Any
from collections.abc import Callable
from urllib.parse import quote_plus, unquote_plus

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, RedirectResponse, Response

from main.api.examples import (
    BILIBILI_VIDEO_ANALYSIS_EXAMPLES,
    DOUYIN_VIDEO_ANALYSIS_EXAMPLES,
    build_image_example_response,
    build_json_example_response,
)
from main.config.environment import LAUNCH_ID
from main.core.branding import PROJECT_VERSION
from main.services import (
    BilibiliExtractionError,
    BilibiliParserService,
    DouyinExtractionError,
    DouyinParserService,
    GithubExtractionError,
    GithubParserService,
    GithubRateLimitResponse,
    GithubRepositoryResponse,
    InvalidBilibiliUrlError,
    InvalidDouyinUrlError,
    InvalidGithubUrlError,
    VideoAnalysisResponse,
)
from main.services.share_card.rasterizer import (
    ShareCardRenderError,
    get_share_card_render_metrics,
)
from main.services.utils import (
    build_remote_asset_request_headers,
    create_http_client,
    normalize_remote_asset_url,
)

SHARE_CARD_ASSET_PROXY_PATH = "/api/v1/share-card/assets"
ASSET_PROXY_CLIENT = create_http_client()
VideoService = BilibiliParserService | DouyinParserService
AssetProxyFetcher = Callable[[str], tuple[bytes, str]]
ShareCardRenderer = Callable[..., tuple[bytes, str]]


def build_asset_proxy_request_headers(url: str) -> dict[str, str]:
    return build_remote_asset_request_headers(url)


def create_default_asset_proxy_fetcher(*, asset_client: Any | None = None) -> AssetProxyFetcher:
    asset_client = asset_client or ASSET_PROXY_CLIENT

    def fetch_asset(url: str) -> tuple[bytes, str]:
        from main.services.utils import fetch_safe_image
        try:
            return fetch_safe_image(url, client=asset_client)
        except Exception as error:
            raise ShareCardRenderError("Unable to load share-card asset") from error

    return fetch_asset


def register_routes(
    app: FastAPI,
    *,
    bilibili_service: BilibiliParserService,
    douyin_service: DouyinParserService,
    github_service: GithubParserService,
    asset_proxy_fetcher: AssetProxyFetcher,
    share_card_renderer: ShareCardRenderer,
) -> None:
    @app.get("/", include_in_schema=False)
    def index() -> RedirectResponse:
        return RedirectResponse(url="/docs")

    @app.get("/health", tags=["Cortex"], summary="Health Check")
    def health() -> dict[str, str]:
        return {"status": "ok", "launch_id": os.environ.get(LAUNCH_ID, ""), "version": PROJECT_VERSION}

    @app.get("/LICENSE", include_in_schema=False)
    def license_file() -> FileResponse:
        return FileResponse(Path(__file__).resolve().parents[2] / "LICENSE", media_type="text/plain")

    @app.get("/LICENSE.zh-CN.md", include_in_schema=False)
    def license_zh_file() -> FileResponse:
        return FileResponse(Path(__file__).resolve().parents[2] / "docs" / "LICENSE.zh-CN.md", media_type="text/plain")

    @app.get(
        "/api/v1/share-card/render-metrics",
        tags=["Share Card"],
        summary="Share Card Render Metrics",
        description="Return process-local PNG render concurrency and latency statistics.",
    )
    def share_card_render_metrics() -> dict[str, object]:
        return get_share_card_render_metrics()

    @app.get(
        SHARE_CARD_ASSET_PROXY_PATH,
        include_in_schema=False,
    )
    def share_card_asset(url: str = Query(..., description="Remote asset URL")) -> Response:
        normalized_url = normalize_remote_asset_url(url)
        if normalized_url is None:
            raise HTTPException(status_code=400, detail="Invalid remote asset URL")
        try:
            content, media_type = asset_proxy_fetcher(normalized_url)
        except Exception as error:
            raise HTTPException(status_code=502, detail="Unable to load share-card asset") from error
        return Response(
            content=content,
            media_type=media_type,
            headers={"Cache-Control": "public, max-age=3600"},
        )

    @app.get(
        "/api/v1/video-analysis",
        response_model=VideoAnalysisResponse,
        include_in_schema=False,
        tags=["Cortex"],
        summary="Analyze Video",
        description="Legacy unified Cortex entry kept for compatibility.",
    )
    def analyze_video(
        request: Request,
        url: str = Query(
            ...,
            description="Bilibili or Douyin video link",
            examples=[
                "https://www.bilibili.com/video/BV15kVJzYE5N/",
                "https://b23.tv/xxxxxx",
                "https://www.douyin.com/video/7634486870264597775",
                "https://www.iesdouyin.com/share/video/7634486870264597775/",
            ],
        ),
    ) -> VideoAnalysisResponse:
        normalized_input = resolve_request_url_input(request, url)
        service = resolve_video_service(normalized_input, bilibili_service, douyin_service)
        return run_platform_analysis(
            service,
            normalized_input,
            (InvalidBilibiliUrlError, InvalidDouyinUrlError),
            (BilibiliExtractionError, DouyinExtractionError),
        )

    @app.get(
        "/api/v1/bilibili/video-analysis",
        response_model=VideoAnalysisResponse,
        tags=["Bilibili Analysis"],
        summary="Analyze Bilibili Video",
        description="Return core metrics, a direct video source file, and a direct cover source file from a Bilibili video link.",
        responses={200: build_json_example_response(BILIBILI_VIDEO_ANALYSIS_EXAMPLES)},
    )
    def analyze_bilibili_video(
        request: Request,
        url: str = Query(
            ...,
            description="Bilibili video link",
            examples=[
                "https://www.bilibili.com/video/BV15kVJzYE5N/",
                "https://b23.tv/xxxxxx",
            ],
        ),
    ) -> VideoAnalysisResponse:
        normalized_input = resolve_request_url_input(request, url)
        return run_platform_analysis(
            bilibili_service,
            normalized_input,
            InvalidBilibiliUrlError,
            BilibiliExtractionError,
        )

    @app.get("/api/v1/bilibili/parse", include_in_schema=False)
    def analyze_bilibili_legacy(
        request: Request,
        url: str = Query(..., description="Bilibili video link"),
    ) -> VideoAnalysisResponse:
        return analyze_bilibili_video(request, url)

    @app.get(
        "/api/v1/douyin/video-analysis",
        response_model=VideoAnalysisResponse,
        tags=["Douyin Analysis"],
        summary="Analyze Douyin Video",
        description="Return core metrics, a direct video source file, and a direct cover source file from a Douyin video link.",
        responses={200: build_json_example_response(DOUYIN_VIDEO_ANALYSIS_EXAMPLES)},
    )
    def analyze_douyin_video(
        request: Request,
        url: str = Query(
            ...,
            description="Douyin video link",
            examples=[
                "https://www.douyin.com/video/7634486870264597775",
                "https://www.iesdouyin.com/share/video/7634486870264597775/",
            ],
        ),
    ) -> VideoAnalysisResponse:
        normalized_input = resolve_request_url_input(request, url)
        return run_platform_analysis(
            douyin_service,
            normalized_input,
            InvalidDouyinUrlError,
            DouyinExtractionError,
        )

    @app.get("/api/v1/douyin/parse", include_in_schema=False)
    def analyze_douyin_legacy(
        request: Request,
        url: str = Query(..., description="Douyin video link"),
    ) -> VideoAnalysisResponse:
        return analyze_douyin_video(request, url)

    @app.get(
        "/api/v1/bilibili/share-card",
        tags=["Share Card"],
        summary="Render Bilibili Share Card",
        description="Render a horizontal Bilibili share card as SVG or PNG. PNG mode supports performance, balanced, and quality presets.",
        responses={200: build_image_example_response()},
    )
    def bilibili_share_card(
        request: Request,
        url: str = Query(
            ...,
            description="Bilibili video link",
            examples=[
                "https://www.bilibili.com/video/BV15kVJzYE5N/",
                "https://b23.tv/xxxxxx",
            ],
        ),
        mode: str | None = Query(
            None,
            description="Share-card output mode. Defaults to png when omitted",
            pattern="^(svg|png)$",
        ),
        preset: str = Query(
            "balanced",
            description="PNG render preset. Only used when mode=png",
            pattern="^(performance|balanced|quality)$",
        ),
        format: str | None = Query(
            None,
            description="Deprecated legacy share-card format alias",
            pattern="^(svg|png|jpg|jpeg)$",
            deprecated=True,
        ),
    ) -> Response:
        normalized_input = resolve_request_url_input(
            request,
            url,
            ignored_suffix_params=("mode", "preset", "format"),
        )
        try:
            svg = bilibili_service.build_share_card_svg(
                normalized_input,
            )
            image_bytes, media_type = share_card_renderer(
                svg,
                mode=mode,
                png_preset=preset,
                legacy_format=format,
            )
            return Response(content=image_bytes, media_type=media_type)
        except InvalidBilibiliUrlError as error:
            raise HTTPException(status_code=400, detail=error.message) from error
        except BilibiliExtractionError as error:
            raise HTTPException(status_code=502, detail=error.message) from error
        except ShareCardRenderError as error:
            raise HTTPException(status_code=502, detail=error.message) from error

    @app.get(
        "/api/v1/douyin/share-card",
        tags=["Share Card"],
        summary="Render Douyin Share Card",
        description="Render a horizontal Douyin share card as SVG or PNG. PNG mode supports performance, balanced, and quality presets.",
        responses={200: build_image_example_response()},
    )
    def douyin_share_card(
        request: Request,
        url: str = Query(
            ...,
            description="Douyin video link",
            examples=[
                "https://www.douyin.com/video/7634486870264597775",
                "https://www.iesdouyin.com/share/video/7634486870264597775/",
            ],
        ),
        mode: str | None = Query(
            None,
            description="Share-card output mode. Defaults to png when omitted",
            pattern="^(svg|png)$",
        ),
        preset: str = Query(
            "balanced",
            description="PNG render preset. Only used when mode=png",
            pattern="^(performance|balanced|quality)$",
        ),
        format: str | None = Query(
            None,
            description="Deprecated legacy share-card format alias",
            pattern="^(svg|png|jpg|jpeg)$",
            deprecated=True,
        ),
    ) -> Response:
        normalized_input = resolve_request_url_input(
            request,
            url,
            ignored_suffix_params=("mode", "preset", "format"),
        )
        try:
            svg = douyin_service.build_share_card_svg(
                normalized_input,
            )
            image_bytes, media_type = share_card_renderer(
                svg,
                mode=mode,
                png_preset=preset,
                legacy_format=format,
            )
            return Response(content=image_bytes, media_type=media_type)
        except InvalidDouyinUrlError as error:
            raise HTTPException(status_code=400, detail=error.message) from error
        except DouyinExtractionError as error:
            raise HTTPException(status_code=502, detail=error.message) from error
        except ShareCardRenderError as error:
            raise HTTPException(status_code=502, detail=error.message) from error

    @app.get(
        "/api/v1/github/repository",
        response_model=GithubRepositoryResponse,
        tags=["GitHub"],
        summary="Analyze GitHub Repository",
        description="Return public metadata for a GitHub repository URL.",
    )
    def analyze_github_repository(
        request: Request,
        url: str = Query(..., description="GitHub repository link", examples=["https://github.com/ransen1337-star/Cortex"]),
    ) -> GithubRepositoryResponse:
        normalized_input = resolve_request_url_input(request, url)
        try:
            return github_service.parse(normalized_input)
        except InvalidGithubUrlError as error:
            raise HTTPException(status_code=400, detail=error.message) from error
        except GithubExtractionError as error:
            raise HTTPException(status_code=502, detail=error.message) from error

    @app.get(
        "/api/v1/github/rate-limit",
        response_model=GithubRateLimitResponse,
        tags=["GitHub"],
        summary="GitHub API Rate Limit",
        description="Return the configured GitHub REST API budget without exposing credentials.",
    )
    def github_rate_limit() -> GithubRateLimitResponse:
        try:
            return github_service.get_rate_limit()
        except GithubExtractionError as error:
            raise HTTPException(status_code=502, detail=error.message) from error

    @app.get(
        "/api/v1/github/share-card",
        tags=["Share Card", "GitHub"],
        summary="Render GitHub Share Card",
        description="Render a transparent Cortex-style repository card, or proxy GitHub's official OpenGraph preview image.",
        responses={200: build_image_example_response()},
    )
    def github_share_card(
        request: Request,
        url: str = Query(..., description="GitHub repository link", examples=["https://github.com/ransen1337-star/Cortex"]),
        style: str = Query("cortex", description="Card visual style. Defaults to the transparent Cortex card; official returns GitHub's OpenGraph preview image.", pattern="^(cortex|official)$"),
        mode: str | None = Query(None, description="Share-card output mode. Defaults to png when omitted", pattern="^(svg|png)$"),
        preset: str | None = Query(None, description="PNG render preset", pattern="^(performance|balanced|quality)$"),
        format: str | None = Query(None, description="Deprecated legacy share-card format alias", pattern="^(svg|png|jpg|jpeg)$", deprecated=True),
    ) -> Response:
        normalized_input = resolve_request_url_input(request, url, ignored_suffix_params=("style", "mode", "preset", "format"))
        try:
            from main.core.card_layouts import active_style
            if style == "official" and active_style("github") is None:
                preview_url = github_service.build_official_preview_url(normalized_input)
                content, media_type = asset_proxy_fetcher(preview_url)
                return Response(content=content, media_type=media_type, headers={"Cache-Control": "public, max-age=21600"})
            svg = github_service.build_share_card_svg(
                normalized_input,
                style="cortex",
                asset_proxy_path=SHARE_CARD_ASSET_PROXY_PATH,
            )
            image_bytes, media_type = share_card_renderer(svg, mode=mode, png_preset=preset, legacy_format=format)
            return Response(content=image_bytes, media_type=media_type)
        except InvalidGithubUrlError as error:
            raise HTTPException(status_code=400, detail=error.message) from error
        except GithubExtractionError as error:
            raise HTTPException(status_code=502, detail=error.message) from error
        except ShareCardRenderError as error:
            raise HTTPException(status_code=502, detail=error.message) from error


def resolve_request_url_input(
    request: Request,
    url: str | None,
    ignored_suffix_params: tuple[str, ...] = (),
) -> str:
    raw_query = request.scope.get("query_string", b"").decode("utf-8", errors="ignore")
    if "url=" in raw_query:
        raw_value = raw_query.split("url=", 1)[1]
        stripped_suffix = True
        while stripped_suffix:
            stripped_suffix = False
            for param_name in ignored_suffix_params:
                param_value = request.query_params.get(param_name)
                if param_value is None:
                    continue
                suffix_candidates = (
                    f"&{param_name}={quote_plus(param_value)}",
                    f"&{param_name}={param_value}",
                )
                for suffix in suffix_candidates:
                    if raw_value.endswith(suffix):
                        raw_value = raw_value[: -len(suffix)]
                        stripped_suffix = True
                        break
                if stripped_suffix:
                    break
        return unquote_plus(raw_value).strip()
    return (url or "").strip()


def resolve_video_service(
    url: str,
    bilibili_service: BilibiliParserService,
    douyin_service: DouyinParserService,
) -> VideoService:
    if bilibili_service.supports_url(url):
        return bilibili_service
    if douyin_service.supports_url(url):
        return douyin_service
    raise HTTPException(status_code=400, detail="Only Bilibili and Douyin video links are supported")


def run_platform_analysis(
    service: VideoService,
    normalized_input: str,
    invalid_errors: type[Exception] | tuple[type[Exception], ...],
    extraction_errors: type[Exception] | tuple[type[Exception], ...],
) -> VideoAnalysisResponse:
    try:
        return service.parse(normalized_input)
    except invalid_errors as error:
        raise HTTPException(status_code=400, detail=error.message) from error
    except extraction_errors as error:
        raise HTTPException(status_code=502, detail=error.message) from error
