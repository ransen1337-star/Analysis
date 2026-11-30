from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

import httpx

from main.config import get_setting


DEFAULT_REMOTE_IMAGE_ACCEPT = "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8"
DEFAULT_REMOTE_IMAGE_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
    ),
    "Accept": DEFAULT_REMOTE_IMAGE_ACCEPT,
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}
DOUYIN_ASSET_REFERER = "https://www.douyin.com/"
BILIBILI_ASSET_REFERER = "https://www.bilibili.com/"
DOUYIN_ASSET_HOST_SUFFIXES = (
    "douyinpic.com",
    "douyinvod.com",
    "byteimg.com",
)
BILIBILI_ASSET_HOST_SUFFIXES = (
    "hdslb.com",
    "bilibili.com",
)


HTTP_CLIENTS: list[httpx.Client] = []


def create_http_client(timeout: int | None = None) -> httpx.Client:
    proxy = get_setting("https_proxy") or get_setting("http_proxy")
    client_options: dict[str, Any] = {"follow_redirects": True, "timeout": timeout if timeout is not None else get_setting("request_timeout")}
    if proxy:
        proxy_transport = httpx.HTTPTransport(proxy=str(proxy), http2=True)
        no_proxy_transport = httpx.HTTPTransport(http2=True)
        mounts: dict[str, httpx.BaseTransport] = {"http://": proxy_transport, "https://": proxy_transport}
        for raw_host in str(get_setting("no_proxy", "")).split(","):
            host = raw_host.strip().lstrip(".")
            if host:
                mounts[f"all://{host}"] = no_proxy_transport
        client_options.update({"mounts": mounts, "trust_env": False})
    try:
        client = httpx.Client(http2=True, **client_options)
        HTTP_CLIENTS.append(client)
        return client
    except ImportError:
        client = httpx.Client(**client_options)
    except httpx.InvalidURL:
        client_options['trust_env'] = False
        client = httpx.Client(http2=True, **client_options)
    HTTP_CLIENTS.append(client)
    return client


def coerce_string(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def coerce_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def coerce_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def build_published_at(timestamp: Any) -> datetime | None:
    if not isinstance(timestamp, int | float):
        return None
    return datetime.fromtimestamp(timestamp, tz=UTC)


def normalize_remote_asset_url(url: str | None) -> str | None:
    if not url:
        return None
    normalized_url = url.strip()
    if normalized_url.startswith("//"):
        return f"https:{normalized_url}"
    if normalized_url.startswith("http://"):
        return "https://" + normalized_url[len("http://"):]
    if normalized_url.startswith("https://"):
        return normalized_url
    return None


def host_matches_suffixes(host: str, suffixes: tuple[str, ...]) -> bool:
    return any(host == suffix or host.endswith(f".{suffix}") for suffix in suffixes)


def build_remote_asset_request_headers(url: str) -> dict[str, str]:
    headers = dict(DEFAULT_REMOTE_IMAGE_HEADERS)
    host = (urlsplit(url).netloc or "").lower()
    if host_matches_suffixes(host, DOUYIN_ASSET_HOST_SUFFIXES):
        headers["Referer"] = DOUYIN_ASSET_REFERER
    elif host_matches_suffixes(host, BILIBILI_ASSET_HOST_SUFFIXES):
        headers["Referer"] = BILIBILI_ASSET_REFERER
    return headers


def collect_platform_declaration_candidates(source: Any, keywords: list[str]) -> list[str]:
    candidates: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for nested_value in value.values():
                walk(nested_value)
            return
        if isinstance(value, list):
            for nested_value in value:
                walk(nested_value)
            return
        if not isinstance(value, str):
            return
        text = value.strip()
        if text and any(keyword in text for keyword in keywords):
            candidates.append(text)

    walk(source)
    unique_candidates: list[str] = []
    for candidate in candidates:
        if candidate not in unique_candidates:
            unique_candidates.append(candidate)
    return unique_candidates


def format_count_short(value: int | None) -> str:
    if value is None:
        return "--"
    if value >= 100000000:
        return f"{value / 100000000:.1f}亿"
    if value >= 10000:
        return f"{value / 10000:.1f}万"
    return str(value)


def format_duration_clock(duration_seconds: int | None) -> str | None:
    if duration_seconds is None:
        return None
    hours, remainder = divmod(duration_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{minutes:02d}:{seconds:02d}"


ASSET_DOMAINS = ('hdslb.com', 'bilibili.com', 'douyinpic.com', 'douyinvod.com', 'byteimg.com',
                 'githubusercontent.com', 'githubassets.com')
MAX_ASSET_BYTES = 8 * 1024 * 1024


def fetch_safe_image(url: str, *, client=None) -> tuple[bytes, str]:
    import ipaddress
    import socket
    from urllib.parse import urljoin
    owned = client is None
    client = client or create_http_client(15)
    try:
        for _ in range(5):
            parts = urlsplit(url)
            host = parts.hostname or ''
            if parts.scheme != 'https' or parts.username or parts.password or parts.port not in (None, 443) or not host_matches_suffixes(host.lower(), ASSET_DOMAINS):
                raise ValueError('Image host is not allowed')
            addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
            # Approved HTTPS CDN names can use the local VPN's synthetic DNS range.
            synthetic = ipaddress.ip_network('198.18.0.0/16')
            if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global and ipaddress.ip_address(item[4][0]) not in synthetic for item in addresses):
                raise ValueError('Image destination is not public')
            with client.stream('GET', url, headers=build_remote_asset_request_headers(url), follow_redirects=False) as response:
                if response.status_code in {301,302,303,307,308}:
                    url = urljoin(url, response.headers.get('location',''))
                    continue
                response.raise_for_status()
                media_type = response.headers.get('content-type','').split(';')[0].lower()
                if media_type not in {'image/png','image/jpeg','image/webp','image/gif','image/avif','image/x-icon','image/vnd.microsoft.icon'}:
                    raise ValueError('Only raster images are accepted')
                content = bytearray()
                for chunk in response.iter_bytes():
                    content.extend(chunk)
                    if len(content) > MAX_ASSET_BYTES:
                        raise ValueError('Image exceeds 8 MiB')
                from io import BytesIO
                from PIL import Image
                with Image.open(BytesIO(content)) as image:
                    if image.width * image.height > 24_000_000:
                        raise ValueError('Image dimensions are too large')
                    image.verify()
                if media_type in {'image/x-icon','image/vnd.microsoft.icon'}:
                    output = BytesIO()
                    with Image.open(BytesIO(content)) as image:
                        image.convert('RGBA').save(output,format='PNG')
                    return output.getvalue(), 'image/png'
                return bytes(content), media_type
        raise ValueError('Too many image redirects')
    finally:
        if owned:
            client.close()
