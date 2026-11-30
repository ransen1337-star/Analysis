"""Domain service exports, loaded only when a caller requests them."""
from importlib import import_module

_EXPORTS = {
    "BilibiliExtractionError": "main.services.bilibili",
    "BilibiliParserService": "main.services.bilibili",
    "InvalidBilibiliUrlError": "main.services.bilibili",
    "DouyinExtractionError": "main.services.douyin",
    "DouyinParserService": "main.services.douyin",
    "InvalidDouyinUrlError": "main.services.douyin",
    "GithubExtractionError": "main.services.github",
    "GithubParserService": "main.services.github",
    "InvalidGithubUrlError": "main.services.github",
    "SourceFile": "main.services.models",
    "VideoAuthor": "main.services.models",
    "VideoAuthorVerification": "main.services.models",
    "VideoAnalysisResponse": "main.services.models",
    "VideoMetrics": "main.services.models",
    "VideoSourceFile": "main.services.models",
    "GithubRepositoryResponse": "main.services.models",
    "GithubRateLimitResponse": "main.services.models",
}

__all__ = list(_EXPORTS)


def __getattr__(name: str):
    module_name = _EXPORTS.get(name)
    if module_name is None:
        raise AttributeError(f"module 'main.services' has no attribute {name!r}")
    return getattr(import_module(module_name), name)
