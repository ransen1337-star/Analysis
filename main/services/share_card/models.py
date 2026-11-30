"""Validated data structures used by the share-card renderer."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


DEFAULT_CARD_FONT_STACK = "Noto Sans SC, PingFang SC, Microsoft YaHei, Segoe UI, sans-serif"


class ShareCardAuthor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    avatar_url: str | None = None
    badge_level: int | None = Field(default=None, ge=0, le=6)
    certification_theme: Literal["red", "blue", "gold", "gray"] | None = None
    badge_text: str | None = None
    badge_icon_url: str | None = None
    badge_markup: str | None = None
    certification_icon_markup: str | None = None
    certification_text: str | None = None


class ShareCardMetric(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str
    label: str | None = None
    icon: Literal["like","share","favorite","coin","comment","star","fork","issue","none"] | None = None
    icon_svg: str | None = None


class ShareCardBranding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    logo_svg: str | None = None
    logo_url: str | None = None
    logo_fill: str = "#00A1D6"
    logo_x: int = 1080
    logo_y: int = 548
    logo_width: int = 56
    logo_height: int = 56
    logo_view_box: str = "0 0 2338 1000"


class ShareCardSidebarContributor(BaseModel):
    name: str
    avatar_url: str | None = None


class ShareCardSidebarLanguage(BaseModel):
    name: str
    share: int = Field(default=0, ge=0)


class ShareCardSidebar(BaseModel):
    title: str = "Community"
    contributors: list[ShareCardSidebarContributor] = Field(default_factory=list)
    contributor_count: int | None = None
    languages: list[ShareCardSidebarLanguage] = Field(default_factory=list)


class ShareCardData(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    canonical_url: str
    cover_url: str | None = None
    cover_layout: Literal["landscape", "portrait", "github"] = "landscape"
    author: ShareCardAuthor
    tags: list[str] = Field(default_factory=list)
    primary_metrics: list[ShareCardMetric] = Field(default_factory=list)
    secondary_metrics: list[ShareCardMetric] = Field(default_factory=list)
    branding: ShareCardBranding | None = None
    sidebar: ShareCardSidebar | None = None
