"""Server-owned card layout schemes; built-in layouts are never written."""
from __future__ import annotations
import json
from threading import RLock
from main.config import LOCAL_STATE_DIR, atomic_json

LAYOUT_PATH = LOCAL_STATE_DIR / 'card-layouts.json'
LOCK = RLock()
PLATFORMS = ('bilibili', 'douyin', 'github')


def read_layouts() -> dict:
    with LOCK:
        try:
            state = json.loads(LAYOUT_PATH.read_text(encoding='utf-8'))
            if isinstance(state, dict) and isinstance(state.get('platforms'), dict):
                return state
        except (OSError, ValueError):
            pass
        return {'version':1, 'platforms':{}}


def platform_for(data) -> str:
    from urllib.parse import urlsplit
    host = urlsplit(data.canonical_url).hostname or ''
    if host == 'github.com':
        return 'github'
    if host.endswith(('douyin.com', 'iesdouyin.com')):
        return 'douyin'
    if host.endswith(('bilibili.com', 'b23.tv')):
        return 'bilibili'
    return {'portrait':'douyin','github':'github'}.get(data.cover_layout, 'bilibili')


def active_style(platform: str) -> dict | None:
    entry = read_layouts()['platforms'].get(platform, {})
    active = entry.get('active', 'default')
    if active == 'default':
        return None
    scheme = entry.get('schemes', {}).get(active)
    return scheme.get('style') if scheme else None


def catalog(platform: str) -> dict:
    from main.services.card_document import CardStyle
    entry = read_layouts()['platforms'].get(platform, {})
    style = CardStyle(layout={'bilibili':'landscape','douyin':'portrait','github':'github'}[platform])
    return {'active':entry.get('active', 'default'), 'schemes':[
        {'id':'default', 'name':'默认方案', 'readonly':True, 'style':style.model_dump()},
        *[{'id':key, 'readonly':False, **value} for key,value in entry.get('schemes', {}).items()],
    ]}


def save_scheme(platform: str, scheme_id: str, name: str, style: dict) -> None:
    if scheme_id == 'default':
        raise ValueError('The default layout is read-only; create a copy')
    with LOCK:
        state = read_layouts()
        entry = state['platforms'].setdefault(platform, {'active':'default', 'schemes':{}})
        if scheme_id not in entry['schemes'] and len(entry['schemes']) >= 50:
            raise ValueError('Up to 50 layouts are allowed per platform')
        entry['schemes'][scheme_id] = {'name':name, 'style':style}
        atomic_json(LAYOUT_PATH, state)


def activate(platform: str, scheme_id: str) -> None:
    with LOCK:
        state = read_layouts()
        entry = state['platforms'].setdefault(platform, {'active':'default','schemes':{}})
        if scheme_id != 'default' and scheme_id not in entry['schemes']:
            raise ValueError('Layout not found')
        entry['active'] = scheme_id
        atomic_json(LAYOUT_PATH, state)


def delete_scheme(platform: str, scheme_id: str) -> None:
    if scheme_id == 'default':
        raise ValueError('The default layout cannot be deleted')
    with LOCK:
        state = read_layouts()
        entry = state['platforms'].get(platform, {})
        if entry.get('active') == scheme_id:
            raise ValueError('Apply another layout before deleting this one')
        entry.get('schemes', {}).pop(scheme_id, None)
        atomic_json(LAYOUT_PATH, state)
