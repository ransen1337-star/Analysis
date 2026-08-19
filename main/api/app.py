import os
from pathlib import Path
from typing import Any
from collections.abc import Callable
from urllib.parse import quote_plus
from urllib.parse import unquote_plus

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, RedirectResponse, Response

from main.core.local_config import apply_local_config_environment

apply_local_config_environment()

from main.api.examples import BILIBILI_VIDEO_ANALYSIS_EXAMPLES
from main.api.examples import DOUYIN_VIDEO_ANALYSIS_EXAMPLES
from main.api.examples import build_image_example_response
from main.api.examples import build_json_example_response
from main.core.branding import PROJECT_DESCRIPTION
from main.core.branding import PROJECT_NAME
from main.core.branding import PROJECT_VERSION
from main.core.changelog import CHANGELOG_PATH
from main.core.local_config import safe_config_view
from main.core.local_config import save_local_config
from main.core.runtime import build_runtime_urls
from main.core.runtime import resolve_host
from main.core.runtime import resolve_port
from main.core.update_service import get_update_state
from main.core.update_service import list_restore_points
from main.core.update_service import request_restore
from main.core.update_service import request_restart
from main.core.update_service import request_update
from main.core.version import check_for_update
from main.services import BilibiliExtractionError
from main.services import BilibiliParserService
from main.services import DouyinExtractionError
from main.services import DouyinParserService
from main.services import GithubExtractionError
from main.services import GithubParserService
from main.services import InvalidGithubUrlError
from main.services import GithubRepositoryResponse
from main.services import GithubRateLimitResponse
from main.services import InvalidBilibiliUrlError
from main.services import InvalidDouyinUrlError
from main.services import VideoAnalysisResponse
from main.services.share_card import DEFAULT_CARD_FONT_STACK
from main.services.share_card import set_share_card_font_stack
from main.services.share_card.rasterizer import ShareCardRenderError
from main.services.share_card.rasterizer import get_share_card_render_metrics
from main.services.share_card.rasterizer import render_share_card_image
from main.services.utils import BILIBILI_ASSET_REFERER
from main.services.utils import DOUYIN_ASSET_REFERER
from main.services.utils import build_remote_asset_request_headers
from main.services.utils import create_http_client
from main.services.utils import normalize_remote_asset_url
from main.services.github.parser import extract_github_repository
from main.services.github.parser import normalize_github_url


APP_TITLE = PROJECT_NAME
APP_VERSION = PROJECT_VERSION
SHARE_CARD_ASSET_PROXY_PATH = "/api/v1/share-card/assets"
CONSOLE_ROOT = Path(__file__).resolve().parents[1] / "console"
ASSET_PROXY_CLIENT = create_http_client(20)

VideoService = BilibiliParserService | DouyinParserService
AssetProxyFetcher = Callable[[str], tuple[bytes, str]]
ShareCardRenderer = Callable[..., tuple[bytes, str]]


def build_asset_proxy_request_headers(url: str) -> dict[str, str]:
    return build_remote_asset_request_headers(url)


def create_default_asset_proxy_fetcher(*, asset_client: Any | None = None) -> AssetProxyFetcher:
    asset_client = asset_client or ASSET_PROXY_CLIENT

    def fetch_asset(url: str) -> tuple[bytes, str]:
        upstream = asset_client.get(url, headers=build_asset_proxy_request_headers(url))
        upstream.raise_for_status()
        media_type = upstream.headers.get("content-type") or "application/octet-stream"
        return upstream.content, media_type

    return fetch_asset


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
            {"name": "GitHub", "description": "Parse public GitHub repository metadata and render repository share cards."},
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
    return app


def configure_share_card_fonts() -> None:
    font_stack = (
        os.getenv("CORTEX_SHARE_CARD_FONT_FAMILY")
        or os.getenv("VIDEO_ANALYSIS_SHARE_CARD_FONT_FAMILY")
        or DEFAULT_CARD_FONT_STACK
    )
    set_share_card_font_stack(font_stack)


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
        return {"status": "ok"}

    @app.get("/console", include_in_schema=False)
    def console(request: Request) -> FileResponse:
        require_local_console(request)
        return FileResponse(CONSOLE_ROOT / "index.html", media_type="text/html")

    @app.get("/console/{asset_path:path}", include_in_schema=False)
    def console_asset(request: Request, asset_path: str) -> FileResponse:
        require_local_console(request)
        candidate = (CONSOLE_ROOT / asset_path).resolve()
        if CONSOLE_ROOT not in candidate.parents or not candidate.is_file():
            raise HTTPException(status_code=404, detail="Console asset was not found")
        return FileResponse(candidate)

    @app.get("/LICENSE", include_in_schema=False)
    def license_file() -> FileResponse:
        return FileResponse(Path(__file__).resolve().parents[2] / "LICENSE", media_type="text/plain")

    @app.get("/LICENSE.zh-CN.md", include_in_schema=False)
    def license_zh_file() -> FileResponse:
        return FileResponse(Path(__file__).resolve().parents[2] / "LICENSE.zh-CN.md", media_type="text/plain")

    @app.get("/api/v1/console/state", include_in_schema=False)
    def console_state(request: Request) -> dict[str, Any]:
        require_local_console(request)
        try:
            rate_limit: dict[str, Any] = github_service.get_rate_limit().model_dump(mode="json")
        except GithubExtractionError as error:
            rate_limit = {"error": error.message}
        return {
            "project": {"name": PROJECT_NAME, "version": PROJECT_VERSION, "description": PROJECT_DESCRIPTION},
            "runtime": build_runtime_urls(resolve_host(), resolve_port()).__dict__,
            "version_check": check_for_update().__dict__,
            "changelog": read_changelog(),
            "license": {"name": "PolyForm Noncommercial 1.0.0", "url": "/LICENSE", "zh_url": "/LICENSE.zh-CN.md"},
            "renderer": get_share_card_render_metrics(),
            "github_rate_limit": rate_limit,
            "settings": safe_config_view(),
            "update": get_update_state(),
            "restore_points": list_restore_points(),
        }

    @app.put("/api/v1/console/settings", include_in_schema=False)
    def console_settings(request: Request, payload: dict[str, Any]) -> dict[str, Any]:
        require_local_console(request)
        validated = validate_console_settings(payload)
        return {"settings": save_local_config(validated), "restart_required": True}

    @app.post("/api/v1/console/inspect", include_in_schema=False)
    def console_inspect(request: Request, payload: dict[str, Any]) -> dict[str, Any]:
        require_local_console(request)
        url = str(payload.get("url") or "").strip()
        if not url:
            raise HTTPException(status_code=400, detail="A public link is required")
        return inspect_console_url(url, bilibili_service, douyin_service, github_service, payload)

    @app.post("/api/v1/console/update", include_in_schema=False)
    def console_update(request: Request) -> dict[str, Any]:
        require_local_console(request)
        return request_update()

    @app.post("/api/v1/console/restart", include_in_schema=False)
    def console_restart(request: Request) -> dict[str, Any]:
        require_local_console(request)
        return request_restart()

    @app.post("/api/v1/console/restore/{point_id}", include_in_schema=False)
    def console_restore(request: Request, point_id: str, confirm: bool = Query(False)) -> dict[str, Any]:
        require_local_console(request)
        if not confirm:
            raise HTTPException(status_code=400, detail="Restore requires explicit confirmation")
        return request_restore(point_id)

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
                "https://www.bilibili.com/video/BV1xx411c7mu",
                "https://b23.tv/xxxxxx",
                "https://www.douyin.com/video/7606942757253803610",
                "https://www.iesdouyin.com/share/video/7606942757253803610/",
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
                "https://www.bilibili.com/video/BV1xx411c7mu",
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
                "https://www.douyin.com/video/7606942757253803610",
                "https://www.iesdouyin.com/share/video/7606942757253803610/",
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
                "https://www.bilibili.com/video/BV1xx411c7mu",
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
                "https://www.douyin.com/video/7606942757253803610",
                "https://www.iesdouyin.com/share/video/7606942757253803610/",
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
        preset: str = Query("balanced", description="PNG render preset", pattern="^(performance|balanced|quality)$"),
        format: str | None = Query(None, description="Deprecated legacy share-card format alias", pattern="^(svg|png|jpg|jpeg)$", deprecated=True),
    ) -> Response:
        normalized_input = resolve_request_url_input(request, url, ignored_suffix_params=("style", "mode", "preset", "format"))
        try:
            if style == "official":
                preview_url = github_service.build_official_preview_url(normalized_input)
                content, media_type = asset_proxy_fetcher(preview_url)
                return Response(content=content, media_type=media_type, headers={"Cache-Control": "public, max-age=21600"})
            svg = github_service.build_share_card_svg(
                normalized_input,
                style=style,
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


def require_local_console(request: Request) -> None:
    host = request.client.host if request.client else ""
    if host not in {"127.0.0.1", "::1", "localhost", "testclient"}:
        raise HTTPException(status_code=403, detail="The Cortex console is available only from this computer")


def read_changelog() -> str:
    try:
        return CHANGELOG_PATH.read_text(encoding="utf-8")
    except OSError:
        return ""


def validate_console_settings(payload: dict[str, Any]) -> dict[str, Any]:
    renderer = str(payload.get("renderer") or "auto").strip().lower()
    if renderer not in {"auto", "cairosvg", "chromium"}:
        raise HTTPException(status_code=400, detail="Renderer must be auto, cairosvg, or chromium")
    try:
        max_concurrency = int(payload.get("max_concurrency") or 0)
    except (TypeError, ValueError) as error:
        raise HTTPException(status_code=400, detail="Maximum concurrency must be a number") from error
    if max_concurrency and not 1 <= max_concurrency <= 32:
        raise HTTPException(status_code=400, detail="Maximum concurrency must be between 1 and 32")
    values: dict[str, Any] = {
        "renderer": renderer,
        "gpu": "1" if bool(payload.get("gpu")) else "0",
        "max_concurrency": str(max_concurrency) if max_concurrency else "",
    }
    for field in ("no_proxy", "font_family", "browser_path"):
        value = payload.get(field)
        if value is not None:
            values[field] = str(value).strip()
    for field in ("github_token", "http_proxy", "https_proxy"):
        if payload.get(f"clear_{field}"):
            values[field] = ""
        elif payload.get(field):
            values[field] = str(payload[field]).strip()
    return values


def inspect_console_url(
    url: str,
    bilibili_service: BilibiliParserService,
    douyin_service: DouyinParserService,
    github_service: GithubParserService,
    options: dict[str, Any],
) -> dict[str, Any]:
    mode = str(options.get("mode") or "png").strip().lower()
    preset = str(options.get("preset") or "balanced").strip().lower()
    style = str(options.get("style") or "cortex").strip().lower()
    encoded_url = quote_plus(url)
    try:
        if bilibili_service.supports_url(url):
            result = bilibili_service.parse(url).model_dump(mode="json")
            card_url = f"/api/v1/bilibili/share-card?url={encoded_url}&mode={mode}&preset={preset}"
            return {"platform": "bilibili", "result": result, "card_url": card_url}
        if douyin_service.supports_url(url):
            result = douyin_service.parse(url).model_dump(mode="json")
            card_url = f"/api/v1/douyin/share-card?url={encoded_url}&mode={mode}&preset={preset}"
            return {"platform": "douyin", "result": result, "card_url": card_url}
        if github_service.supports_url(url):
            if style == "official":
                owner, name = extract_github_repository(url) or ("", "")
                card_url = f"/api/v1/github/share-card?url={encoded_url}&style=official&mode={mode}"
                return {
                    "platform": "github",
                    "result": {
                        "product": PROJECT_NAME,
                        "platform": "github",
                        "repository_id": f"{owner}/{name}",
                        "canonical_url": normalize_github_url(url),
                        "card_style": "official",
                        "metadata": "Official preview does not require GitHub REST API metadata.",
                    },
                    "card_url": card_url,
                }
            result = github_service.parse(url).model_dump(mode="json")
            card_url = f"/api/v1/github/share-card?url={encoded_url}&style={style}&mode={mode}&preset={preset}"
            return {"platform": "github", "result": result, "card_url": card_url}
    except (BilibiliExtractionError, DouyinExtractionError, GithubExtractionError) as error:
        raise HTTPException(status_code=502, detail=error.message) from error
    except (InvalidBilibiliUrlError, InvalidDouyinUrlError, InvalidGithubUrlError) as error:
        raise HTTPException(status_code=400, detail=error.message) from error
    raise HTTPException(status_code=400, detail="Only public Bilibili, Douyin, and GitHub links are supported")


app = create_app()
