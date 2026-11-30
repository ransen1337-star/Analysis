from __future__ import annotations
from typing import Literal
import xml.etree.ElementTree as ET
ET.register_namespace('', 'http://www.w3.org/2000/svg')
from pydantic import BaseModel, ConfigDict, Field, model_validator
from main.core.fonts import resolve_font
from main.config import get_setting
from main.services.share_card import ShareCardData, render_share_card_svg, DEFAULT_CARD_FONT_STACK
from main.services.share_card.rasterizer import render_share_card_image

class ElementOffset(BaseModel):
    model_config = ConfigDict(extra='forbid')
    x: int = Field(0, ge=-1200, le=1200)
    y: int = Field(0, ge=-630, le=630)

class CardStyle(BaseModel):
    model_config = ConfigDict(extra='forbid')
    layout: Literal['landscape','portrait','github'] = 'landscape'
    positions: dict[Literal['cover','avatar','author','badge','verification','certification','divider','title','tags','url','footer','branding','sidebar','primary_0','primary_1','primary_2','primary_3','secondary_0','secondary_1','secondary_2'], ElementOffset] = Field(default_factory=dict)
    font_id: str | None = None
    title_size: int = Field(40, ge=20, le=48)
    author_size: int = Field(34, ge=18, le=40)
    font_weight: int = Field(700, ge=400, le=900)
    text_color: str = Field('#111827', pattern=r'^#[0-9a-fA-F]{6}$')
    background: str = Field('#FFFFFF', pattern=r'^#[0-9a-fA-F]{6}$')
    accent: str = Field('#00A1D6', pattern=r'^#[0-9a-fA-F]{6}$')
    transparent: bool = False
    radius: int = Field(32, ge=0, le=64)
    inset: int = Field(0, ge=0, le=28)
    image_blur: float = Field(0, ge=0, le=24)
    image_opacity: float = Field(1, ge=0, le=1)
    fade_start: float = Field(.42, ge=0, le=.95)
    fade_strength: float = Field(1, ge=0, le=1)
    fade_direction: Literal['left','right','top','bottom'] = 'right'
    cover_radius: int = Field(28, ge=0, le=100)
    sheen_opacity: float = Field(.12, ge=0, le=1)
    cover_x: int | None = Field(None, ge=0, le=1200)
    cover_y: int | None = Field(None, ge=0, le=630)
    cover_width: int | None = Field(None, ge=40, le=900)
    cover_height: int | None = Field(None, ge=40, le=550)
    cover_position: Literal['template','center','top','left'] = 'template'
    cover_fit: Literal['cover','contain'] = 'cover'

class CardDocument(BaseModel):
    model_config = ConfigDict(extra='forbid')
    version: Literal[1] = 1
    platform: Literal["bilibili","douyin","github","custom"] = "custom"
    data: ShareCardData
    style: CardStyle = Field(default_factory=CardStyle)

    @model_validator(mode='after')
    def safe_content(self):
        author = self.data.author
        if any((author.badge_markup, author.certification_icon_markup)):
            raise ValueError('Raw markup is not accepted')
        if self.data.branding and self.data.branding.logo_svg:
            raise ValueError('Raw SVG is not accepted')
        if any(item.icon_svg for item in self.data.primary_metrics + self.data.secondary_metrics):
            raise ValueError('Raw metric SVG is not accepted')
        from main.services.utils import ASSET_DOMAINS, host_matches_suffixes
        from urllib.parse import urlsplit
        image_urls = [self.data.cover_url, author.avatar_url, author.badge_icon_url]
        if self.data.branding:image_urls.append(self.data.branding.logo_url)
        if self.data.sidebar:image_urls.extend(person.avatar_url for person in self.data.sidebar.contributors)
        for image_url in image_urls:
            if image_url:
                parts = urlsplit(image_url)
                if parts.scheme not in {'http','https'} or parts.username or not host_matches_suffixes(parts.hostname or '', ASSET_DOMAINS):
                    raise ValueError('Image URLs must use the supported platform image domains')
        if len(self.model_dump_json()) > 100_000:
            raise ValueError('Card document exceeds 100 KB')
        if len(self.data.tags) > 20 or any(len(tag) > 200 for tag in self.data.tags):
            raise ValueError('Too many or overly long tags')
        if len(self.data.title) > 2000 or len(author.name) > 300:
            raise ValueError('Card text is too long')
        return self

def make_document(data: ShareCardData) -> CardDocument:
    safe = data.model_copy(deep=True)
    original_badge = safe.author.badge_markup
    original_cert = safe.author.certification_icon_markup or ""
    safe.author.badge_markup = None
    safe.author.certification_icon_markup = None
    if safe.branding:
        safe.branding.logo_svg = None
    from urllib.parse import urlsplit
    host = urlsplit(safe.canonical_url).hostname or ''
    platform = 'github' if host == 'github.com' else 'douyin' if host.endswith('douyin.com') else 'bilibili' if host.endswith('bilibili.com') else 'custom'
    if platform == 'bilibili':
        from main.services.bilibili import parser as bili
        safe.author.badge_level = next((level for level in range(7) if original_badge and original_badge == bili.build_bilibili_level_badge_markup(level)), None)
        safe.author.certification_theme = ('blue' if '#00AEEC' in original_cert else 'gold') if original_cert else None
    elif platform == 'douyin':
        from main.services.douyin import parser as douyin
        safe.author.certification_theme = next((theme for theme in ['red','blue','gold','gray'] if original_cert and original_cert == douyin.build_douyin_verification_icon_markup(theme)), None)
    names = {'github':['stars','forks','issues'], 'bilibili':['likes','shares','favorites','coins'], 'douyin':['likes','comments','favorites','shares']}.get(platform,[])
    for index, metric in enumerate(safe.primary_metrics):
        if metric.icon_svg and not metric.label:
            metric.label = (names[index] if index < len(names) else f'metric {index+1}')
        icon_names = {'stars':'star','forks':'fork','issues':'issue','likes':'like','shares':'share','favorites':'favorite','coins':'coin','comments':'comment'}
        metric.icon = icon_names.get(metric.label or '')
        metric.icon_svg = None
    for metric in safe.secondary_metrics:
        metric.icon_svg = None
    return CardDocument(platform=platform, data=safe, style=CardStyle(layout=safe.cover_layout))

def document_svg(document: CardDocument) -> str:
    data = document.data.model_copy(deep=True)
    data.cover_layout = document.style.layout
    from main.services.bilibili import parser as bili
    from main.services.douyin import parser as douyin
    from main.services.github import parser as github
    icons = {'star':github.GITHUB_STAR_ICON,'fork':github.GITHUB_FORK_ICON,'issue':github.GITHUB_ISSUE_ICON,
             'like':bili.BILIBILI_ICON_LIKE,'share':bili.BILIBILI_ICON_SHARE,'favorite':bili.BILIBILI_ICON_FAVORITE,'coin':bili.BILIBILI_ICON_COIN,'comment':douyin.DOUYIN_ICON_COMMENT}
    defaults = {'github':['star','fork','issue'],'bilibili':['like','share','favorite','coin'],'douyin':['like','comment','favorite','share']}.get(document.platform,[])
    for index, metric in enumerate(data.primary_metrics):
        metric.icon_svg = icons.get(metric.icon or {'stars':'star','forks':'fork','issues':'issue','likes':'like','shares':'share','favorites':'favorite','coins':'coin','comments':'comment'}.get(metric.label or '', defaults[index] if index < len(defaults) else ''))
    if document.platform == 'bilibili':
        data.author.badge_markup = bili.build_bilibili_level_badge_markup(data.author.badge_level)
        if data.author.certification_theme:
            data.author.certification_icon_markup = bili.build_bilibili_official_badge_icon_markup(bili.OfficialVerifyBadge(type=1 if data.author.certification_theme == 'blue' else 0))
    elif document.platform == 'douyin' and data.author.certification_theme:
        data.author.certification_icon_markup = douyin.build_douyin_verification_icon_markup(data.author.certification_theme)
    if data.branding:
        data.branding.logo_svg = {'github':github.GITHUB_MARK_PATH,'bilibili':getattr(bili,'BILIBILI_LOGO_SVG',None),'douyin':douyin.DOUYIN_LOGO_SVG}.get(document.platform)

    return style_svg(render_share_card_svg(data, apply_layout=False), document.style)

def style_svg(svg: str, style: CardStyle) -> str:
    font = resolve_font(style.font_id) or str(get_setting('font_family') or DEFAULT_CARD_FONT_STACK)
    root = ET.fromstring(svg)
    root.set('data-layout-blur', str(style.image_blur))
    for element in root.iter():
        if 'font-family' in element.attrib:
            element.set('font-family', font)
        if element.tag.endswith('text'):
            if element.get('font-size') == '40':
                element.set('font-size', str(style.title_size))
            elif element.get('font-size') == '34':
                element.set('font-size', str(style.author_size))
            element.set('fill', style.text_color)
            element.set('font-weight', str(style.font_weight))
        if element.get('fill') == '#00A1D6':
            element.set('fill', style.accent)
        if element.tag.endswith('image') and element.get('clip-path') == 'url(#coverClip)':
            element.set('preserveAspectRatio', 'xMidYMid slice' if style.cover_fit == 'cover' else 'xMidYMid meet')
    for element in list(root):
        if element.tag.endswith('rect') and element.get('width') in {'1200','1198'}:
            element.set('rx', str(style.radius))
            if element.get('width') == '1200':
                element.set('fill', 'none' if style.transparent else style.background)
            if style.transparent and element.get('width') == '1198':
                element.set('stroke', 'none')
    ns = '{http://www.w3.org/2000/svg}'
    defs = root.find(ns+'defs')
    layout = __import__('main.services.share_card', fromlist=['resolve_cover_layout']).resolve_cover_layout(style.layout)
    x,y = style.cover_x if style.cover_x is not None else int(layout['x']), style.cover_y if style.cover_y is not None else int(layout['y'])
    width,height = style.cover_width or int(layout['width']), style.cover_height or int(layout['height'])
    if defs is not None:
        blur = ET.SubElement(defs, ns+'filter', {'id':'editorImageBlur','x':'-30%','y':'-30%','width':'160%','height':'160%'})
        ET.SubElement(blur,ns+'feGaussianBlur',{'stdDeviation':str(style.image_blur)})
    for element in root.iter():
        if element.get('id') == 'coverFadeMaskGradient':
            vectors = {'right':(x,y,x+width,y),'left':(x+width,y,x,y),'bottom':(x,y,x,y+height),'top':(x,y+height,x,y)}
            vector = vectors[style.fade_direction]
            for key,value in zip(['x1','y1','x2','y2'],vector):element.set(key,str(value))
            for child in list(element):element.remove(child)
            for offset,opacity in [(0,1),(style.fade_start,1),(style.fade_start+(1-style.fade_start)*.448275862,1-.42*style.fade_strength),(1,1-style.fade_strength)]:
                ET.SubElement(element,ns+'stop',{'offset':str(offset),'stop-color':'white','stop-opacity':str(opacity)})
        if element.tag.endswith('image') and element.get('x') == str(layout['x']) and element.get('width') == str(layout['width']):
            element.set('preserveAspectRatio', (str(layout['preserve_aspect_ratio']) if style.cover_position == 'template' else {'center':'xMidYMid','top':'xMidYMin','left':'xMinYMid'}[style.cover_position]+' slice') if style.cover_fit == 'cover' else 'xMidYMid meet')
            element.set('filter','url(#editorImageBlur)')
            element.set('opacity',str(style.image_opacity))
        if element.tag.endswith(('image','rect')) and element.get('x') == str(layout['x']) and element.get('width') == str(layout['width']):
            for key,value in [('x',x),('y',y),('width',width),('height',height),('rx',style.cover_radius)]:
                element.set(key,str(value))
        if element.get('fill') == 'url(#coverSheen)':element.set('fill-opacity',str(style.sheen_opacity))
    for element in root.iter():
        offset = style.positions.get(element.get('data-layout-element', ''))
        if offset:
            element.set('transform', f'translate({offset.x} {offset.y})')
    if style.inset:
        group = ET.Element('{http://www.w3.org/2000/svg}g', {'transform':f'translate({style.inset} {style.inset}) scale({(1200-2*style.inset)/1200} {(630-2*style.inset)/630})'})
        for child in list(root):
            if not child.tag.endswith('defs') and not (child.tag.endswith('rect') and child.get('width') in {'1200','1198'}):
                root.remove(child)
                group.append(child)
        root.append(group)
    return ET.tostring(root, encoding='unicode')

def render_document(document: CardDocument, mode='svg', preset='balanced', *, apply_layout=True):
    if apply_layout:
        from main.core.card_layouts import active_style
        selected = active_style(document.platform)
        if selected is not None:
            document = document.model_copy(update={'style':CardStyle.model_validate(selected)})
    svg = document_svg(document)
    return render_share_card_image(svg, mode=mode, png_preset=preset)
