"""Shared application services for HTTP APIs and optional extensions."""
from dataclasses import dataclass
from main.services import BilibiliParserService, DouyinParserService, GithubParserService


@dataclass(frozen=True)
class ApplicationServices:
    bilibili: BilibiliParserService
    douyin: DouyinParserService
    github: GithubParserService
