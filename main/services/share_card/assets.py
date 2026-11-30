"""Remote image fetching and caching used by card generation."""
import base64
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import httpx

from main.config import get_setting
from main.core.cache import TTLCache
from main.services.utils import create_http_client, normalize_remote_asset_url

HTTP_CLIENT = create_http_client()
IMAGE_CACHE = TTLCache(
    ttl=get_setting("image_cache_ttl"),
    capacity=get_setting("image_cache_capacity"),
)


def fetch_remote_image_data_uri(url: str | None, asset_proxy_path: str | None = None) -> str | None:
    return IMAGE_CACHE.get((url, asset_proxy_path), lambda: _fetch_remote_image_data_uri(url))

def _fetch_remote_image_data_uri(url: str | None, asset_proxy_path: str | None = None) -> str | None:
    normalized_url = normalize_remote_asset_url(url)
    if normalized_url is None:
        return None
    from main.services.utils import fetch_safe_image
    try:
        content, media_type = fetch_safe_image(normalized_url, client=HTTP_CLIENT)
    except (httpx.HTTPError, ValueError, OSError):
        return None
    encoded_content = base64.b64encode(content).decode("ascii")
    return f"data:{media_type};base64,{encoded_content}"


def fetch_remote_image_data_uris(urls: list[str | None], asset_proxy_path: str | None = None) -> dict[str | None, str | None]:
    unique_urls: list[str | None] = []
    for url in urls:
        if url not in unique_urls:
            unique_urls.append(url)
    results: dict[str | None, str | None] = {}
    target_urls = [url for url in unique_urls if url]
    if target_urls:
        with ThreadPoolExecutor(max_workers=min(4, len(target_urls))) as executor:
            future_map = {
                executor.submit(fetch_remote_image_data_uri, url, asset_proxy_path): url
                for url in target_urls
            }
            for future, url in future_map.items():
                results[url] = future.result()
    for url in unique_urls:
        results.setdefault(url, None)
    return results


def build_share_card_asset_proxy_url(asset_proxy_path: str, remote_url: str) -> str:
    normalized_path = asset_proxy_path.strip() or "/api/v1/share-card/assets"
    encoded_remote_url = quote(remote_url, safe="")
    return f"{normalized_path}?url={encoded_remote_url}"
