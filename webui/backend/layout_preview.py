from main.services.card_document import CardDocument, CardStyle
from main.services.share_card import (ShareCardData, ShareCardAuthor, ShareCardMetric, ShareCardBranding,
    ShareCardSidebar, ShareCardSidebarContributor, ShareCardSidebarLanguage, resolve_cover_layout)


def sample_document(platform: str, style: CardStyle) -> CardDocument:
    label = {'bilibili':'哔哩哔哩','douyin':'抖音','github':'GitHub'}[platform]
    icons = {'bilibili':['like','share','favorite','coin'], 'douyin':['like','comment','favorite','share'], 'github':['star','fork','issue']}[platform]
    labels = {'like':'点赞','share':'分享','favorite':'收藏','coin':'投币','comment':'评论','star':'Stars','fork':'Forks','issue':'Issues'}
    data = ShareCardData(title='分享精彩，记录每一个值得珍藏的瞬间', canonical_url=f'https://{platform}.com/example',
        author=ShareCardAuthor(name=f'{label}创作者', badge_text='创作者', badge_level=6, certification_theme='blue', certification_text='已认证创作者'),
        tags=['精选内容','创作日常'], cover_layout=style.layout,
        primary_metrics=[ShareCardMetric(value=f'{i+1}.2万', label=labels[icon], icon=icon) for i,icon in enumerate(icons)],
        secondary_metrics=[ShareCardMetric(value=value,label=label) for label,value in [('播放','12.6万'),('弹幕','2,048'),('时长','03:28')]],
        branding=ShareCardBranding(logo_view_box='0 0 24 24' if platform == 'github' else '0 0 256 256',logo_width=50,logo_height=50))
    if platform == 'github':
        data.title = 'Cortex · 让分享更简单'
        data.sidebar = ShareCardSidebar(contributors=[ShareCardSidebarContributor(name='Contributor')],contributor_count=12,
            languages=[ShareCardSidebarLanguage(name='Python',share=65),ShareCardSidebarLanguage(name='TypeScript',share=35)])
    return CardDocument(platform=platform, data=data, style=style)


def element_boxes(platform: str, style: CardStyle) -> list[dict]:
    layout = resolve_cover_layout(style.layout)
    cover = [style.cover_x if style.cover_x is not None else layout['x'],style.cover_y if style.cover_y is not None else layout['y'],style.cover_width or layout['width'],style.cover_height or layout['height']]
    boxes = [('cover','封面',*cover),('avatar','头像',54,44,88,88),('author','作者',168,80,440,44),
        ('badge','作者标识',420,90,90,32),('verification','认证图标',116,106,26,26),('certification','认证说明',168,112,320,24),
        ('divider','分隔线',54,154,1092,8),('title','标题',54,166,590,110),('tags','标签',54,294,420,34),
        ('url','链接',54,562,650,24),('footer','版本标识',54,598,250,20),('branding','平台标志',1080,548,56,56)]
    for i in range(3 if platform == 'github' else 4):
        boxes.append((f'primary_{i}',f'主要数据 {i+1}',54+i*178,494,162,60))
    if platform == 'github':
        boxes.append(('sidebar','贡献者与语言',676,188,450,280))
    else:
        for i in range(3):
            boxes.append((f'secondary_{i}',f'侧栏数据 {i+1}',968,230+i*82,180,66))
    return [{'id':key,'label':label,'x':x,'y':y,'width':w,'height':h} for key,label,x,y,w,h in boxes]


def measured_preview(platform, style):
    import xml.etree.ElementTree as ET
    from main.services.card_document import document_svg
    from main.core.card_fonts import outline_card_text
    from main.services.svg_geometry import layout_boxes
    base = style.model_copy(update={'positions':{}})
    root = ET.fromstring(outline_card_text(document_svg(sample_document(platform, base))))
    labels = {box['id']:box['label'] for box in element_boxes(platform, base)}
    measured = layout_boxes(root, labels)
    if not any(box['id']=='cover' for box in measured):
        measured.insert(0,element_boxes(platform,base)[0])
    return measured


def validate_positions(platform, style):
    invalid = []
    for box in measured_preview(platform, style):
        offset = style.positions.get(box['id'])
        if offset and (box['x']+offset.x < -.5 or box['y']+offset.y < -.5 or
                       box['x']+offset.x+box['width'] > 1200.5 or box['y']+offset.y+box['height'] > 630.5):
            invalid.append(box['label'])
    if invalid:
        raise ValueError('Elements outside canvas: ' + ', '.join(invalid) + '. Move them inside or disable the boundary constraint.')
