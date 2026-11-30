"""SVG construction for platform share cards."""
from html import escape
from typing import Literal

from main.core.branding import PROJECT_VERSION
from main.services.share_card.assets import fetch_remote_image_data_uris
from main.services.share_card.models import (
    DEFAULT_CARD_FONT_STACK,
    ShareCardAuthor,
    ShareCardBranding,
    ShareCardData,
    ShareCardMetric,
    ShareCardSidebar,
)

CARD_FONT_STACK = DEFAULT_CARD_FONT_STACK
AVATAR_BLOCK_OFFSET_Y = -12
CONTENT_BLOCK_OFFSET_Y = -12
AUTHOR_NAME_BASELINE_Y = 118
AUTHOR_BADGE_BASELINE_Y = 118
AUTHOR_CERTIFICATION_TEXT_Y = 128
AUTHOR_NAME_BASELINE_Y_WITH_CERT = 104
AUTHOR_BADGE_BASELINE_Y_WITH_CERT = 104
SECONDARY_LABEL_FILL = "#475569"
SECONDARY_VALUE_FILL = "#111827"


def set_share_card_font_stack(font_stack: str | None) -> None:
    global CARD_FONT_STACK
    normalized_font_stack = (font_stack or "").strip()
    CARD_FONT_STACK = escape(normalized_font_stack or DEFAULT_CARD_FONT_STACK, quote=True)


def render_share_card_svg(card_data: ShareCardData, asset_proxy_path: str | None = None, *, apply_layout: bool = True, platform: str | None = None) -> str:
    if apply_layout:
        from main.core.card_layouts import active_style, platform_for
        from main.services.card_document import CardStyle, style_svg
        selected = active_style(platform or platform_for(card_data))
        if selected is not None:
            return style_svg(render_share_card_svg(card_data, asset_proxy_path, apply_layout=False), CardStyle.model_validate(selected))
    cover_layout = resolve_cover_layout(card_data.cover_layout)
    avatar_x = 54
    avatar_y = 56 + AVATAR_BLOCK_OFFSET_Y
    avatar_size = 88
    avatar_radius = 44
    avatar_center_x = avatar_x + avatar_radius
    avatar_center_y = avatar_y + avatar_radius
    divider_y = 170 + CONTENT_BLOCK_OFFSET_Y
    title_start_y = 214 + CONTENT_BLOCK_OFFSET_Y
    title_lines = split_title_lines(card_data.title, max_units=22, max_lines=2)
    title_bottom_y = title_start_y + (len(title_lines) - 1) * 60
    tag_y = title_bottom_y + 44
    logo_url = card_data.branding.logo_url if card_data.branding is not None else None
    sidebar_avatar_urls = [
        contributor.avatar_url
        for contributor in (card_data.sidebar.contributors if card_data.sidebar else [])
    ]
    asset_uris = fetch_remote_image_data_uris(
        [
            card_data.author.avatar_url,
            card_data.author.badge_icon_url,
            card_data.cover_url,
            logo_url,
            *sidebar_avatar_urls,
        ],
        asset_proxy_path=asset_proxy_path,
    )
    avatar_data_uri = asset_uris.get(card_data.author.avatar_url)
    badge_icon_data_uri = asset_uris.get(card_data.author.badge_icon_url)
    cover_data_uri = asset_uris.get(card_data.cover_url)
    brand_logo_data_uri = asset_uris.get(logo_url)
    primary_metric_nodes = "".join(
        f'<g data-layout-element="primary_{index}">{build_primary_metric(54 + index * 178, 506 + CONTENT_BLOCK_OFFSET_Y, metric)}</g>'
        for index, metric in enumerate(card_data.primary_metrics[:4])
    )
    portrait = card_data.cover_layout == "portrait"
    secondary_x = 1016 if portrait else 968
    secondary_step = 76 if portrait else 82
    secondary_metric_nodes = "".join(
        f'<g data-layout-element="secondary_{index}">{build_secondary_metric(secondary_x, 250 + index * secondary_step, metric, SECONDARY_LABEL_FILL, SECONDARY_VALUE_FILL, max_label_units=10 if portrait else 12, value_size=30 if portrait else 38, value_baseline=34 if portrait else 38)}</g>'
        for index, metric in enumerate(card_data.secondary_metrics[:3])
    )
    sidebar_nodes = build_sidebar_nodes(card_data.sidebar, asset_uris) if card_data.sidebar else secondary_metric_nodes
    tag_nodes = build_tag_flow(card_data.tags[:4], 54, tag_y, 18, cover_layout["tag_max_x"])
    avatar_image = ""
    if avatar_data_uri:
        avatar_image = build_image_node(
            avatar_data_uri,
            x=avatar_x,
            y=avatar_y,
            width=avatar_size,
            height=avatar_size,
            preserve_aspect_ratio="xMidYMid slice",
            extra_attributes='clip-path="url(#avatarClip)"',
        )
    has_certification = bool(card_data.author.certification_icon_markup)
    author_name_baseline_y = AUTHOR_NAME_BASELINE_Y_WITH_CERT if has_certification else AUTHOR_NAME_BASELINE_Y
    author_badge_baseline_y = AUTHOR_BADGE_BASELINE_Y_WITH_CERT if has_certification else AUTHOR_BADGE_BASELINE_Y
    badge_x = min(168 + int(estimate_text_width_px(card_data.author.name, 34)) + 16, 690)
    badge_markup = card_data.author.badge_markup or ""
    badge_markup = badge_markup.replace("__BADGE_X__", str(badge_x)).replace("__BADGE_Y__", str(author_badge_baseline_y))
    certification_icon_markup = card_data.author.certification_icon_markup or ""
    certification_icon_markup = certification_icon_markup.replace("__CERT_ICON_X__", str(avatar_x + avatar_size - 26)).replace(
        "__CERT_ICON_Y__",
        str(avatar_y + avatar_size - 26),
    )
    certification_text = ""
    if card_data.author.certification_text:
        certification_text = (
            f'<text x="168" y="{AUTHOR_CERTIFICATION_TEXT_Y}" fill="#61666D" font-size="18" font-weight="600" '
            f'font-family="{CARD_FONT_STACK}">{escape(card_data.author.certification_text)}</text>'
        )
    if not badge_markup:
        if badge_icon_data_uri:
            badge_markup = build_image_node(
                badge_icon_data_uri,
                x=badge_x,
                y=author_badge_baseline_y - 30,
                width=36,
                height=36,
                preserve_aspect_ratio="xMidYMid meet",
            )
        else:
            badge_markup = build_author_badge(escape(card_data.author.badge_text or ""))
    title_text = "".join(
        f'<text x="54" y="{title_start_y + index * 60}" fill="#111827" font-size="40" font-weight="800" '
        f'font-family="{CARD_FONT_STACK}">{escape(line)}</text>'
        for index, line in enumerate(title_lines)
    )
    return f"""<svg width="1200" height="630" viewBox="0 0 1200 630" fill="none" xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">
<defs>
  <clipPath id="avatarClip">
    <circle cx="{avatar_center_x}" cy="{avatar_center_y}" r="{avatar_radius}" />
  </clipPath>
  <clipPath id="coverClip">
    <rect x="{cover_layout["x"]}" y="{cover_layout["y"]}" width="{cover_layout["width"]}" height="{cover_layout["height"]}" rx="{cover_layout["radius"]}" />
  </clipPath>
  {build_sidebar_avatar_clips(card_data.sidebar)}
  {build_cover_mask_gradient(cover_layout)}
  <linearGradient id="coverSheen" x1="{cover_layout["x"]}" y1="{cover_layout["y"]}" x2="{cover_layout["x"] + cover_layout["width"]}" y2="{cover_layout["y"] + cover_layout["height"]}" gradientUnits="userSpaceOnUse">
    <stop offset="0" stop-color="#FFFFFF" />
    <stop offset="1" stop-color="#FFFFFF" stop-opacity="0" />
  </linearGradient>
  <mask id="coverFadeMask" maskUnits="userSpaceOnUse" x="{cover_layout["x"]}" y="{cover_layout["y"]}" width="{cover_layout["width"]}" height="{cover_layout["height"]}">
    <rect x="{cover_layout["x"]}" y="{cover_layout["y"]}" width="{cover_layout["width"]}" height="{cover_layout["height"]}" fill="url(#coverFadeMaskGradient)" />
  </mask>
</defs>
<rect width="1200" height="630" rx="32" fill="#FFFFFF" />
<rect x="1" y="1" width="1198" height="628" rx="31" stroke="#E5E7EB" stroke-width="2" />
<g data-layout-element="cover">{build_cover_backdrop(cover_data_uri, cover_layout)}</g>
<g data-layout-element="avatar"><rect x="{avatar_x}" y="{avatar_y}" width="{avatar_size}" height="{avatar_size}" rx="{avatar_radius}" fill="#EAF5FE" />
{avatar_image}</g>
<g data-layout-element="author"><text x="168" y="{author_name_baseline_y}" fill="#0F172A" font-size="34" font-weight="800" font-family="{CARD_FONT_STACK}">{escape(card_data.author.name)}</text></g>
<g data-layout-element="badge">{badge_markup}</g>
<g data-layout-element="verification">{certification_icon_markup}</g>
<g data-layout-element="certification">{certification_text}</g>
<g data-layout-element="divider"><line x1="54" y1="{divider_y}" x2="1146" y2="{divider_y}" stroke="#F1F5F9" stroke-width="2" /></g>
<g data-layout-element="title">{title_text}</g>
<g data-layout-element="tags">{tag_nodes}</g>
<g data-layout-element="url"><text x="54" y="{592 + CONTENT_BLOCK_OFFSET_Y}" fill="#94A3B8" font-size="16" font-weight="600" font-family="{CARD_FONT_STACK}">{escape(card_data.canonical_url)}</text></g>
<g data-layout-element="footer"><text x="54" y="612" fill="#CBD5E1" font-size="13" font-weight="600" font-family="{CARD_FONT_STACK}">Cortex v{escape(PROJECT_VERSION)}</text></g>
{primary_metric_nodes}
<g data-layout-element="sidebar">{sidebar_nodes}</g>
<g data-layout-element="branding">{build_brand_logo(card_data.branding, brand_logo_data_uri)}</g>
</svg>"""


def build_cover_backdrop(cover_data_uri: str | None, cover_layout: dict[str, int | str]) -> str:
    if not cover_data_uri:
        return ""
    cover_image = build_image_node(
        cover_data_uri,
        x=int(cover_layout["x"]),
        y=int(cover_layout["y"]),
        width=int(cover_layout["width"]),
        height=int(cover_layout["height"]),
        preserve_aspect_ratio=str(cover_layout["preserve_aspect_ratio"]),
    )
    return f"""<g clip-path="url(#coverClip)" mask="url(#coverFadeMask)">
{cover_image}
</g>
<rect x="{cover_layout["x"]}" y="{cover_layout["y"]}" width="{cover_layout["width"]}" height="{cover_layout["height"]}" rx="{cover_layout["radius"]}" fill="url(#coverSheen)" fill-opacity="0.12" />
<g clip-path="url(#coverClip)" mask="url(#coverFadeMask)">
<rect x="{cover_layout["x"]}" y="{cover_layout["y"]}" width="{cover_layout["width"]}" height="{cover_layout["height"]}" rx="{cover_layout["radius"]}" fill="none" stroke="#6B7280" stroke-opacity="0.10" stroke-width="4" />
<rect x="{cover_layout["x"]}" y="{cover_layout["y"]}" width="{cover_layout["width"]}" height="{cover_layout["height"]}" rx="{cover_layout["radius"]}" fill="none" stroke="#6B7280" stroke-opacity="0.18" stroke-width="1.5" />
</g>"""


def resolve_cover_layout(layout: Literal["landscape", "portrait", "github"]) -> dict[str, int | str]:
    if layout == "github":
        return {
            "x": 676,
            "y": 218,
            "width": 204,
            "height": 268,
            "radius": 28,
            "preserve_aspect_ratio": "xMidYMid slice",
            "tag_max_x": 650,
        }
    if layout == "portrait":
        return {
            "x": 786,
            "y": 218,
            "width": 214,
            "height": 268,
            "radius": 28,
            "preserve_aspect_ratio": "xMidYMin slice",
            "tag_max_x": 860,
        }
    return {
        "x": 620,
        "y": 194,
        "width": 418,
        "height": 286,
        "radius": 28,
        "preserve_aspect_ratio": "xMinYMid slice",
        "tag_max_x": 700,
    }


def build_cover_mask_gradient(cover_layout: dict[str, int | str]) -> str:
    return (
        f'<linearGradient id="coverFadeMaskGradient" x1="{cover_layout["x"]}" y1="0" '
        f'x2="{int(cover_layout["x"]) + int(cover_layout["width"])}" y2="0" gradientUnits="userSpaceOnUse">'
        '<stop offset="0" stop-color="white" />'
        '<stop offset="0.42" stop-color="white" />'
        '<stop offset="0.68" stop-color="white" stop-opacity="0.58" />'
        '<stop offset="1" stop-color="white" stop-opacity="0" />'
        "</linearGradient>"
    )


def build_author_badge(badge_text: str) -> str:
    if not badge_text:
        return ""
    return f"""<rect x="214" y="112" width="76" height="34" rx="17" fill="#F3F4F6" />
<text x="234" y="135" fill="#61666D" font-size="19" font-weight="700" font-family="{CARD_FONT_STACK}">{badge_text}</text>"""


def build_primary_metric(x: int, y: int, metric: ShareCardMetric) -> str:
    icon_node = ""
    if metric.icon_svg:
        icon_node = f'<g transform="translate({x} {y})">{metric.icon_svg}</g>'
    if not metric.icon_svg and metric.label:
        icon_node = f'<text x="{x + 42}" y="{y + 45}" fill="#475569" font-size="14" font-family="{CARD_FONT_STACK}">{escape(truncate_text_units(metric.label, 14))}</text>'
    return f"""<g>
{icon_node}
<text x="{x + 42}" y="{y + 24}" fill="#0F172A" font-size="22" font-weight="800" font-family="{CARD_FONT_STACK}">{escape(metric.value)}</text>
</g>"""


def build_secondary_metric(x: int, y: int, metric: ShareCardMetric, label_fill: str, value_fill: str, *, max_label_units: int = 12, max_value_units: int = 8, value_size: int = 38, value_baseline: int = 38) -> str:
    label_node = ""
    if metric.label:
        label_node = f'<text x="{x}" y="{y}" fill="{label_fill}" font-size="18" font-weight="700" font-family="{CARD_FONT_STACK}">{escape(truncate_text_units(metric.label, max_label_units))}</text>'
    safe_value = truncate_text_units(metric.value, max_value_units)
    return f"""<g>
{label_node}
<text x="{x}" y="{y + value_baseline}" fill="{value_fill}" font-size="{value_size}" font-weight="800" font-family="{CARD_FONT_STACK}">{escape(safe_value)}</text>
</g>"""


def build_sidebar_nodes(sidebar: ShareCardSidebar, asset_uris: dict[str | None, str | None]) -> str:
    contributors = sidebar.contributors[:3]
    languages = sidebar.languages[:4]
    contributor_nodes: list[str] = []
    for index, contributor in enumerate(contributors):
        x = 700 + index * 54
        avatar_uri = asset_uris.get(contributor.avatar_url)
        if avatar_uri:
            contributor_nodes.append(
                build_image_node(
                    avatar_uri,
                    x=x,
                    y=256,
                    width=38,
                    height=38,
                    preserve_aspect_ratio="xMidYMid slice",
                    extra_attributes=f'clip-path="url(#sidebarAvatarClip{index})"',
                )
            )
        else:
            contributor_nodes.append(f'<circle cx="{x + 19}" cy="275" r="19" fill="#E5E7EB" />')
    contributor_names = ", ".join(contributor.name for contributor in contributors)
    if sidebar.contributor_count and sidebar.contributor_count > len(contributors):
        contributor_names = f"{contributor_names} +{sidebar.contributor_count - len(contributors)}"
    language_nodes: list[str] = []
    max_share = max(1, max((language.share for language in languages), default=1))
    for index, language in enumerate(languages):
        y = 370 + index * 42
        language_nodes.append(
            f'<text x="700" y="{y}" fill="#475569" font-size="15" font-weight="700" font-family="{CARD_FONT_STACK}">{escape(truncate_text_units(language.name, 12))}</text>'
            f'<rect x="700" y="{y + 10}" width="188" height="6" rx="3" fill="#E2E8F0" />'
            f'<rect x="700" y="{y + 10}" width="{max(18, int(188 * language.share / max_share))}" height="6" rx="3" fill="#0F172A" />'
        )
    return f'''<line x1="674" y1="208" x2="674" y2="526" stroke="#E2E7F0" stroke-width="2" />
<text x="700" y="222" fill="#0F172A" font-size="18" font-weight="800" font-family="{CARD_FONT_STACK}">{escape(sidebar.title)}</text>
{"".join(contributor_nodes)}
<text x="700" y="315" fill="#64748B" font-size="14" font-weight="600" font-family="{CARD_FONT_STACK}">{escape(truncate_text_units(contributor_names or "No contributors", 30))}</text>
<text x="700" y="350" fill="#0F172A" font-size="16" font-weight="800" font-family="{CARD_FONT_STACK}">Languages</text>
{"".join(language_nodes)}'''


def build_sidebar_avatar_clips(sidebar: ShareCardSidebar | None) -> str:
    if sidebar is None:
        return ""
    return "".join(
        f'<clipPath id="sidebarAvatarClip{index}"><circle cx="{719 + index * 54}" cy="275" r="19" /></clipPath>'
        for index, _ in enumerate(sidebar.contributors[:3])
    )


def build_brand_logo(branding: ShareCardBranding | None, logo_data_uri: str | None = None) -> str:
    if branding is None:
        return ""
    if branding.logo_url is not None:
        if logo_data_uri is None:
            return ""
        return build_image_node(
            logo_data_uri,
            x=branding.logo_x,
            y=branding.logo_y,
            width=branding.logo_width,
            height=branding.logo_height,
            preserve_aspect_ratio="xMidYMid meet",
        )
    if branding.logo_svg is None:
        return ""
    return (
        f'<svg x="{branding.logo_x}" y="{branding.logo_y}" width="{branding.logo_width}" '
        f'height="{branding.logo_height}" viewBox="{branding.logo_view_box}" fill="{branding.logo_fill}" '
        f'xmlns="http://www.w3.org/2000/svg">{branding.logo_svg}</svg>'
    )


def build_tag_chip(x: int, y: int, tag: str) -> str:
    safe_tag = truncate_text_units(tag, 18)
    width = estimate_tag_chip_width(safe_tag)
    return f"""<g>
<rect x="{x}" y="{y}" width="{width}" height="34" rx="17" fill="#F8FAFC" stroke="#E5E7EB" />
<text x="{x + 16}" y="{y + 23}" fill="#61666D" font-size="16" font-weight="700" font-family="{CARD_FONT_STACK}">#{escape(safe_tag)}</text>
</g>"""


def build_tag_flow(tags: list[str], start_x: int, y: int, gap: int, max_x: int) -> str:
    nodes: list[str] = []
    current_x = start_x
    for tag in tags:
        safe_tag = truncate_text_units(tag, 18)
        width = estimate_tag_chip_width(safe_tag)
        if current_x + width > max_x:
            break
        nodes.append(build_tag_chip(current_x, y, tag))
        current_x += width + gap
    return "".join(nodes)


def split_title_lines(title: str, max_units: int, max_lines: int) -> list[str]:
    lines: list[str] = []
    current = ""
    units = 0
    for char in title:
        char_units = 2 if ord(char) > 127 else 1
        if units + char_units > max_units:
            lines.append(current)
            current = char
            units = char_units
            if len(lines) == max_lines - 1:
                break
            continue
        current += char
        units += char_units
    remaining = title[len("".join(lines) + current):]
    if current:
        if len(lines) == max_lines - 1 and remaining:
            current = truncate_text_units(current + remaining, max_units)
        lines.append(current)
    return lines[:max_lines] or [title]


def estimate_text_units(text: str) -> int:
    return sum(2 if ord(char) > 127 else 1 for char in text)


def estimate_text_width_px(text: str, font_size: int) -> float:
    width = 0.0
    for char in text:
        width += font_size if ord(char) > 127 else font_size * 0.56
    return width


def estimate_tag_chip_width(text: str) -> int:
    return int(34 + estimate_text_width_px(f"#{text}", 16) + 10)


def truncate_text_units(text: str, max_units: int) -> str:
    result = ""
    units = 0
    for char in text:
        char_units = 2 if ord(char) > 127 else 1
        if units + char_units > max_units - 2:
            return result + "..."
        result += char
        units += char_units
    return result


def build_image_node(
    href: str,
    *,
    x: int,
    y: int,
    width: int,
    height: int,
    preserve_aspect_ratio: str,
    extra_attributes: str = "",
) -> str:
    suffix = f" {extra_attributes}" if extra_attributes else ""
    safe_href = escape(href, quote=True)
    return (
        f'<image href="{safe_href}" xlink:href="{safe_href}" x="{x}" y="{y}" width="{width}" '
        f'height="{height}" preserveAspectRatio="{preserve_aspect_ratio}"{suffix} />'
    )
