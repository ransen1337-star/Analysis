from __future__ import annotations
import json
import secrets
import time
from typing import Any, Literal
from pathlib import Path
from urllib.parse import urlsplit
from fastapi import APIRouter, HTTPException, Request, Response, Query, Body
from pydantic import BaseModel, ConfigDict, Field
from webui.backend import access
from main.config import get_setting, safe_config_view, save_local_config, LOCAL_CONFIG_PATH, load_local_config, atomic_json, effective_config, configuration_schema, METADATA
from main.core.fonts import system_fonts
from main.core.cache import TTLCache
from main.core.branding import PROJECT_NAME, PROJECT_VERSION
from main.core.runtime import resolve_host, resolve_port
from main.core import update_service as updates
from main.services.card_document import CardDocument, CardStyle, make_document, render_document
from main.services.share_card.rasterizer import get_share_card_render_metrics, ShareCardRenderError, resolve_share_card_browser_path
from webui.backend import renderer_stress

BOOT_CONFIGURATION = effective_config()

INSPECT_CACHE = TTLCache(ttl=get_setting("inspect_cache_ttl"), capacity=get_setting("inspect_cache_capacity"))

class Login(BaseModel):
    password: str = Field(min_length=1,max_length=1024)

class Inspect(BaseModel):
    url: str = Field(min_length=1,max_length=4096)
    style: Literal['cortex','official'] = 'cortex'

class Render(BaseModel):
    document: CardDocument
    mode: Literal['svg','png'] = 'svg'
    preset: Literal['performance','balanced','quality'] = 'balanced'

class LayoutScheme(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=60, pattern=r'.*\S.*')
    style: CardStyle
    constrain: bool = False

class LayoutSelection(BaseModel):
    id: str = Field(min_length=1, max_length=80, pattern=r'^[a-zA-Z0-9_-]+$')

class LayoutPreview(BaseModel):
    platform: Literal['bilibili','douyin','github']
    style: CardStyle

class KeyName(BaseModel):
    name: str = Field(min_length=1,max_length=80)
    scope: Literal['all','douyin','bilibili','github'] = 'all'
    requests_per_minute: int = Field(60,ge=0,le=100000)
    max_concurrency: int = Field(2,ge=0,le=256)
    enabled: bool = True

class ApiPolicy(BaseModel):
    enabled: bool = False
    max_concurrency: int = Field(16,ge=0,le=256)

class Password(BaseModel):
    password: str = Field(min_length=12,max_length=1024)

class RendererStress(BaseModel):
    requests: int = Field(default=100, ge=1, le=10000)
    workers: int = Field(default=4, ge=1, le=64)
    renderer: Literal['resvg','cairosvg','chromium'] = 'cairosvg'
    device: Literal['cpu','gpu'] = 'cpu'
    preset: Literal['performance','balanced','quality'] = 'balanced'

def register_console_routes(app, *, services):
    bilibili_service, douyin_service, github_service = services.bilibili, services.douyin, services.github
    router = APIRouter(prefix='/api/v1/console',include_in_schema=False)

    @router.get('/renderer-stress/report')
    def renderer_stress_report():
        return {'markdown': renderer_stress.latest_markdown()}

    @router.get('/auth/session')
    def session(request: Request):
        identity, current = access.request_identity(request)
        return {'authenticated':identity=='admin','csrf':current['csrf'] if current else '',
                'local':access.get_setting('access_mode')=='local' and access.local_request(request),
                'defaults':{'mode':get_setting('default_mode'),'preset':get_setting('default_preset'), **{key:get_setting(key) for key in ('theme','language','motion','editor_snap','editor_bounds','editor_snap_threshold')}},
                'permissions':{'test':identity=='admin' or bool(access.get_setting('guest_test')),
                               'editor':identity=='admin' or bool(access.get_setting('guest_editor')),
                               'docs':identity=='admin' or bool(access.get_setting('guest_docs'))}}

    @router.post('/auth/login')
    def login(payload: Login, request: Request, response: Response):
        access.rate_limit(request,'login',5)
        if not access.verify_password(payload.password, load_local_config().get('admin_password_hash','')):
            raise HTTPException(401,'Incorrect administrator password')
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
        with access.LOCK:
            state = access.auth_state()
            state['sessions'] = {key:value for key,value in state.get('sessions',{}).items() if value['expires']>time.time()}
            state['sessions'][access.digest(token)] = {'csrf':csrf,'expires':time.time()+43200}
            atomic_json(access.AUTH_PATH,state)
        response.set_cookie('cortex_session',token,httponly=True,samesite='strict',secure=access.get_setting('access_mode')=='public',max_age=43200,path='/')
        return {'csrf':csrf,'authenticated':True}

    @router.post('/auth/logout')
    def logout(request: Request,response: Response):
        with access.LOCK:
            state = access.auth_state()
            state.get('sessions',{}).pop(access.digest(request.cookies.get('cortex_session','')),None)
            atomic_json(access.AUTH_PATH,state)
        response.delete_cookie('cortex_session',path='/')
        return {'ok':True}

    @router.get('/state')
    def state():
        return {'project':{'name':PROJECT_NAME,'version':PROJECT_VERSION},'renderer':get_share_card_render_metrics(),
                'settings':safe_config_view(),'restart_fields':[key for key, value in effective_config().items() if METADATA[key]['restart'] and value != BOOT_CONFIGURATION[key]],'schema':configuration_schema(),'capabilities':__import__('main.services.share_card.hardware', fromlist=['capabilities']).capabilities(),'runtime':{'host':resolve_host(),'port':resolve_port()},
                'update':updates.get_update_state(),'restore_points':updates.list_restore_points()}

    @router.get('/renderer-stress')
    def renderer_stress_state():
        return renderer_stress.get_state()

    @router.post('/renderer-stress')
    def renderer_stress_start(payload: RendererStress):
        if payload.device == 'gpu' and payload.renderer != 'chromium':
            raise HTTPException(422, 'GPU testing requires Chromium')
        return renderer_stress.start(payload.model_dump())

    @router.get('/github-budget')
    def budget():
        try:
            return github_service.get_rate_limit()
        except Exception as error:
            raise HTTPException(502,'Unable to load GitHub budget') from error

    @router.get('/fonts')
    def fonts():
        try:
            resolve_share_card_browser_path()
            native = True
        except ShareCardRenderError:
            native = False
        return {'fonts':[{**font,'available':native} for font in system_fonts()], 'native_png_available':native}

    @router.post('/inspect')
    def inspect(payload: Inspect):
        from main.services.bilibili import parser as bili
        from main.services.douyin import parser as douyin
        from main.services.github.parser import build_cortex_card_data
        def execute():
            url = payload.url.strip()
            if bilibili_service.supports_url(url):
                normalized = bili.normalize_bilibili_url(url)
                detail_url = bili.resolve_bilibili_detail_url(normalized)
                detail = bili.fetch_share_card_detail_payload(detail_url)
                canonical, page = detail if detail else (None,None)
                if page is None:
                    page, canonical = bilibili_service._page_extractor.extract(detail_url)
                result = bili.build_response(normalized,canonical,page,{})
                document = make_document(bili.build_share_card_data(canonical,page))
                platform = 'bilibili'
            elif douyin_service.supports_url(url):
                normalized = douyin.normalize_douyin_url(url)
                page = douyin.fetch_douyin_page_data(normalized)
                result = douyin.build_response(normalized,page)
                document = make_document(douyin.build_share_card_data(page.item,user_profile=page.user_profile,page_html=page.html))
                platform = 'douyin'
            elif github_service.supports_url(url):
                from main.core.card_layouts import active_style
                if payload.style == 'official' and active_style('github') is None:
                    return {'platform':'github','result':{'canonical_url':url,'style':'official'},'document':None,
                            'card_url':'/api/v1/console/official-preview?url='+__import__('urllib.parse',fromlist=['quote']).quote(url,safe='')}
                repository = github_service.fetch(url)
                result = github_service.parse(url)
                document = make_document(build_cortex_card_data(repository))
                platform = 'github'
            else:
                raise HTTPException(400,'Only Bilibili, Douyin and GitHub links are supported')
            return {'platform':platform,'result':result.model_dump(mode='json'),'document':document.model_dump(mode='json')}
        try:
            return INSPECT_CACHE.get((payload.url,payload.style,access.digest(str(get_setting('github_token','')))),execute)
        except HTTPException:
            raise
        except Exception as error:
            raise HTTPException(502,getattr(error,'message','Unable to parse this link')) from error

    @router.get('/official-preview')
    def official_preview(url: str):
        from main.services.utils import fetch_safe_image
        try:
            from main.core.card_layouts import active_style
            if active_style('github') is not None:
                from main.services.github.parser import build_cortex_card_data
                content, media = render_document(make_document(build_cortex_card_data(github_service.fetch(url))))
                return Response(content, media_type=media)
            content, media = fetch_safe_image(github_service.build_official_preview_url(url))
            return Response(content, media_type=media)
        except Exception as error:
            raise HTTPException(502, 'Unable to load the official GitHub preview') from error

    @router.get('/cards/layouts/{platform}')
    def layouts(platform: Literal['bilibili','douyin','github']):
        from main.core.card_layouts import catalog
        return catalog(platform)

    @router.put('/cards/layouts/{platform}/active')
    def select_layout(platform: Literal['bilibili','douyin','github'], payload: LayoutSelection, request: Request):
        access.require_admin(request)
        from main.core.card_layouts import activate, catalog
        try:
            activate(platform, payload.id)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return catalog(platform)

    @router.put('/cards/layouts/{platform}/{scheme_id}')
    def save_layout(platform: Literal['bilibili','douyin','github'], scheme_id: str, payload: LayoutScheme, request: Request):
        access.require_admin(request)
        from main.core.card_layouts import save_scheme, catalog
        if not __import__('re').fullmatch(r'[a-zA-Z0-9_-]{1,80}', scheme_id):
            raise HTTPException(422, 'Invalid layout ID')
        try:
            if payload.style.font_id:
                from main.core.fonts import resolve_font
                resolve_font(payload.style.font_id)
            if payload.constrain:
                from webui.backend.layout_preview import validate_positions
                validate_positions(platform, payload.style)
            save_scheme(platform, scheme_id, payload.name.strip(), payload.style.model_dump())
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return catalog(platform)

    @router.delete('/cards/layouts/{platform}/{scheme_id}')
    def delete_layout(platform: Literal['bilibili','douyin','github'], scheme_id: str, request: Request):
        access.require_admin(request)
        from main.core.card_layouts import delete_scheme, catalog
        try:
            delete_scheme(platform, scheme_id)
        except ValueError as error:
            raise HTTPException(400, str(error)) from error
        return catalog(platform)

    @router.post('/cards/layout-preview')
    def layout_preview(payload: LayoutPreview):
        from webui.backend.layout_preview import sample_document, element_boxes
        from main.services.card_document import document_svg
        from main.core.card_fonts import outline_card_text
        import xml.etree.ElementTree as ET
        document = sample_document(payload.platform, payload.style)
        try:
            root = ET.fromstring(document_svg(document))
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        cover = next(node for node in root.iter() if node.get('data-layout-element') == 'cover')
        box = element_boxes(payload.platform, payload.style)[0]
        ns = '{http://www.w3.org/2000/svg}'
        art = ET.SubElement(cover, ns+'g', {'clip-path':'url(#coverClip)', 'mask':'url(#coverFadeMask)',
            'opacity':str(payload.style.image_opacity), 'filter':'url(#editorImageBlur)'})
        ET.SubElement(art, ns+'rect', {'x':str(box['x']), 'y':str(box['y']), 'width':str(box['width']),
            'height':str(box['height']), 'fill':'#b7d9f4'})
        ET.SubElement(art, ns+'circle', {'cx':str(box['x']+box['width']*.7), 'cy':str(box['y']+box['height']*.35),
            'r':str(min(box['width'],box['height'])*.25), 'fill':'#eff8ff'})
        ET.SubElement(art, ns+'path', {'d':f"M {box['x']} {box['y']+box['height']} L {box['x']+box['width']*.4} {box['y']+box['height']*.35} L {box['x']+box['width']} {box['y']+box['height']} Z", 'fill':'#68a4d4'})
        outlined = outline_card_text(ET.tostring(root, encoding='unicode'))
        from main.services.svg_geometry import layout_boxes
        labels = {box['id']:box['label'] for box in element_boxes(payload.platform, payload.style)}
        return {'svg':outlined, 'elements':layout_boxes(ET.fromstring(outlined), labels)}

    @router.get('/cards/templates')
    def templates():
        from main.services.share_card import ShareCardData, ShareCardAuthor, ShareCardMetric, ShareCardBranding
        from main.services.card_document import CardStyle
        presets = []
        for platform, layout, names in [('bilibili','landscape',['like','share','favorite','coin']),('douyin','portrait',['like','comment','favorite','share']),('github','github',['star','fork','issue'])]:
            label = {'bilibili':'Bilibili','douyin':'Douyin','github':'GitHub'}[platform]
            data = ShareCardData(title=label,canonical_url='',author=ShareCardAuthor(name=label),cover_layout=layout,
                  primary_metrics=[ShareCardMetric(value='—',icon=name,label=name) for name in names],
                  branding=ShareCardBranding(logo_view_box='0 0 24 24' if platform=='github' else '0 0 256 256',logo_width=50,logo_height=50,
                    logo_url='https://i0.hdslb.com/bfs/static/jinkela/long/images/favicon.ico' if platform=='bilibili' else None))
            presets.append(CardDocument(platform=platform,data=data,style=CardStyle(layout=layout)))
        return presets

    @router.post('/cards/validate')
    def validate_card(payload: CardDocument):
        return payload

    @router.post('/cards/render')
    def render(payload: Render):
        try:
            content,media = render_document(payload.document,payload.mode,payload.preset)
            return Response(content,media_type=media,headers={'Cache-Control':'no-store'})
        except (ValueError,ShareCardRenderError) as error:
            raise HTTPException(422,str(error)) from error

    @router.put('/settings')
    def settings(request: Request, payload: dict = Body(...)):
        access.require_admin(request)
        from pydantic import ValidationError
        before = effective_config()
        values = dict(payload)
        for field in ('github_token','http_proxy','https_proxy'):
            if values.pop('clear_'+field, False):
                values[field] = ''
            elif not values.get(field):
                values.pop(field, None)
        try:
            if 'gpu' in values and 'device' not in values:
                from pydantic import TypeAdapter
                values['device'] = 'gpu' if TypeAdapter(bool).validate_python(values['gpu']) else 'cpu'
            candidate = effective_config({**load_local_config(), **values})
            if candidate['access_mode'] != 'local' and not load_local_config().get('admin_password_hash'):
                raise ValueError('Create an administrator password before enabling remote access')
            saved = save_local_config(values)
        except (ValueError, ValidationError) as error:
            raise HTTPException(422 if isinstance(error, ValidationError) else 400, error.errors(include_input=False, include_url=False, include_context=False) if isinstance(error, ValidationError) else str(error)) from error
        after = effective_config()
        changed = [key for key in values if before.get(key) != after.get(key)]
        restart_fields = [key for key, value in after.items() if METADATA[key]['restart'] and value != BOOT_CONFIGURATION[key]]
        return {'settings':saved, 'changed':changed, 'restart_fields':restart_fields,
                'restart_required':bool(restart_fields),
                'next_url':after['public_url'] or f"http://{after['host'] or '127.0.0.1'}:{after['port']}/console/"}

    @router.put('/password')
    def password(payload: Password,request: Request):
        access.require_admin(request)
        access.set_admin_password(payload.password)
        return {'ok':True}

    @router.get('/keys')
    def keys():
        return [{'id':key, **{'scope':'all','enabled':True,'requests_per_minute':60,'max_concurrency':2}, **value} for key,value in access.auth_state().get('keys',{}).items()]

    @router.post('/keys')
    def create_key(payload: KeyName):
        token = 'ctx_'+secrets.token_urlsafe(32)
        with access.LOCK:
            state = access.auth_state()
            state.setdefault('keys',{})[access.digest(token)] = {**payload.model_dump(),'created_at':time.time()}
            atomic_json(access.AUTH_PATH,state)
        return {'key':token}

    @router.put('/keys/{key_id}')
    def edit_key(key_id: str, payload: KeyName):
        with access.LOCK:
            state = access.auth_state()
            if key_id not in state.get('keys',{}):
                raise HTTPException(404, 'API key not found')
            state['keys'][key_id].update(payload.model_dump())
            atomic_json(access.AUTH_PATH,state)
        return {'ok':True}

    @router.get('/api-policy')
    def api_policy():
        return {'enabled':bool(get_setting('api_enabled')), 'max_concurrency':int(get_setting('api_max_concurrency',16))}

    @router.put('/api-policy')
    def update_api_policy(payload: ApiPolicy):
        save_local_config({'api_enabled':payload.enabled, 'api_max_concurrency':payload.max_concurrency})
        return api_policy()

    @router.get('/usage')
    def usage(start: float = Query(0,ge=0), end: float | None = Query(None,ge=0),
              platform: Literal['','bilibili','douyin','github','other'] = '',
              key_id: str = Query('',max_length=128), status: Literal['','success','error','limited'] = '',
              ip: str = Query('',max_length=128), path: str = Query('',max_length=256),
              page: int = Query(1,ge=1,le=5000), page_size: int = Query(20,ge=1,le=100)):
        from webui.backend.usage import query
        end = end if end is not None else time.time()
        start = max(start, end-30*86400)
        if start > end or end-start > 31*86400:
            raise HTTPException(422,'Choose a valid date range within thirty days')
        return query(start=start,end=end,platform=platform,key_id=key_id,status=status,ip=ip,path=path,page=page,page_size=page_size)

    @router.delete('/keys/{key_id}')
    def revoke_key(key_id: str):
        with access.LOCK:
            state = access.auth_state()
            state.get('keys',{}).pop(key_id,None)
            atomic_json(access.AUTH_PATH,state)
        return {'ok':True}

    @router.get('/updates/status')
    def update_status():
        return updates.get_update_state()

    @router.get('/updates/release')
    def release(refresh: bool = False):
        try:
            return updates.latest_release(refresh=refresh)
        except Exception as error:
            raise HTTPException(502,'Unable to check official releases') from error

    @router.get('/updates/changelog')
    def changelog():
        from main.core.changelog import CHANGELOG_PATH
        return {'content':CHANGELOG_PATH.read_text(encoding='utf-8')}

    @router.post('/update')
    def update():
        try:
            return updates.request_update()
        except ValueError as error:
            raise HTTPException(400, str(error)) from error

    @router.post('/stop')
    def stop(request: Request):
        access.require_admin(request)
        return updates.request_stop()

    @router.post('/restart')
    def restart():
        return updates.request_restart()

    @router.post('/restore/{point_id}')
    def restore(point_id: str,confirm: bool=False):
        if not confirm:
            raise HTTPException(400,'Restore requires explicit confirmation')
        try:
            return updates.request_restore(point_id)
        except ValueError as error:
            raise HTTPException(404,str(error)) from error

    app.include_router(router)


def register_assets(app):
    from fastapi.responses import FileResponse, RedirectResponse
    CONSOLE_ROOT = Path(__file__).resolve().parents[1] / "dist"
    @app.get("/console", include_in_schema=False)
    def console_redirect():
        return RedirectResponse('/console/')

    @app.get("/console/{asset_path:path}", include_in_schema=False)
    def console_asset(asset_path: str):
        candidate = (CONSOLE_ROOT / asset_path).resolve()
        if candidate != CONSOLE_ROOT.resolve() and CONSOLE_ROOT.resolve() not in candidate.parents:
            raise HTTPException(404, 'Not found')
        if candidate.is_file():
            return FileResponse(candidate)
        if '.' in Path(asset_path).name:
            raise HTTPException(404, 'Asset not found')
        index = CONSOLE_ROOT / 'index.html'
        if not index.is_file():
            raise HTTPException(503, 'Build the WebUI: npm ci --prefix webui && npm run build --prefix webui')
        return FileResponse(index, headers={'Cache-Control':'no-cache'})

