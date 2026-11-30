from __future__ import annotations
import asyncio
import logging
import hashlib
import hmac
import ipaddress
import json
import secrets
import time
from collections import defaultdict, deque
from urllib.parse import urlsplit
from threading import RLock

from fastapi import HTTPException, Request
from starlette.responses import JSONResponse
from main.config import LOCAL_STATE_DIR, LOCAL_CONFIG_PATH, atomic_json, get_setting as stored_setting, load_local_config, _LOCK as CONFIG_LOCK

_RUNTIME_FIELDS = ("access_mode","trusted_proxies","public_url","guest_test","guest_editor","guest_docs","anonymous_api")
_RUNTIME = {field:stored_setting(field) for field in _RUNTIME_FIELDS}

def get_setting(field, default=None):
    return _RUNTIME.get(field) if field in _RUNTIME else stored_setting(field,default)

LOCK = RLock()
AUTH_PATH = LOCAL_STATE_DIR / 'auth.json'
ATTEMPTS: dict[str, deque] = defaultdict(deque)
LOOPBACK = {'127.0.0.1', '::1', 'localhost', 'testclient'}

def password_hash(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1).hex()
    return f'{salt}:{digest}'

def verify_password(password: str, stored: str) -> bool:
    try:
        return hmac.compare_digest(password_hash(password, stored.split(':')[0]), stored)
    except (ValueError, TypeError):
        return False

def set_admin_password(password: str) -> None:
    if len(password) < 12:
        raise ValueError('Password must contain at least 12 characters')
    with LOCK, CONFIG_LOCK:
        config = load_local_config()
        config['admin_password_hash'] = password_hash(password)
        atomic_json(LOCAL_CONFIG_PATH, config)
        state = auth_state()
        state['sessions'] = {}
        atomic_json(AUTH_PATH, state)

def auth_state() -> dict:
    try:
        return json.loads(AUTH_PATH.read_text())
    except (ValueError, OSError):
        return {'sessions':{}, 'keys':{}}

def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()

def local_request(request: Request) -> bool:
    host = request.client.host if request.client else ''
    return host in LOOPBACK and not request.headers.get('forwarded') and not request.headers.get('x-forwarded-for')

def request_identity(request: Request) -> tuple[str, dict | None]:
    state = auth_state()
    if get_setting('access_mode') == 'local' and local_request(request):
        return 'admin', None
    token = request.cookies.get('cortex_session', '')
    session = state.get('sessions', {}).get(digest(token)) if token else None
    if session and session['expires'] > time.time():
        return 'admin', session
    bearer = request.headers.get('authorization', '')
    if bearer.startswith('Bearer ') and digest(bearer[7:]) in state.get('keys', {}):
        return 'api', None
    return 'guest', None

def trusted_peer(request: Request) -> bool:
    peer = request.client.host if request.client else ''
    try:
        address = ipaddress.ip_address(peer)
        return any(address in ipaddress.ip_network(item.strip(), strict=False) for item in str(get_setting('trusted_proxies','')).split(',') if item.strip())
    except ValueError:
        return False

def rate_limit(request: Request, bucket: str, count: int) -> None:
    peer = request.client.host if request.client else ''
    key = f'{bucket}:{peer}'
    now = time.monotonic()
    with LOCK:
        if len(ATTEMPTS) > 4096:
            for old in list(ATTEMPTS):
                if not ATTEMPTS[old] or ATTEMPTS[old][-1] < now - 60:
                    del ATTEMPTS[old]
        entries = ATTEMPTS[key]
        while entries and entries[0] < now - 60:
            entries.popleft()
        if len(entries) >= count:
            raise HTTPException(429, 'Too many requests; retry in one minute', headers={'Retry-After':'60'})
        entries.append(now)

def check_origin(request: Request, session: dict | None) -> None:
    expected = str(get_setting('public_url','')).rstrip('/') or f'{request.url.scheme}://{request.headers.get("host", "")}'
    origin = request.headers.get('origin')
    if origin and origin != expected:
        raise HTTPException(403, 'Request origin is not allowed')
    if request.headers.get('sec-fetch-site') == 'cross-site':
        raise HTTPException(403, 'Cross-site request is not allowed')
    if session and not hmac.compare_digest(request.headers.get('x-csrf-token',''), session['csrf']):
        raise HTTPException(403, 'Session verification failed; sign in again')

API_ACTIVE: dict[str, int] = defaultdict(int)
API_RECENT: dict[str, deque] = defaultdict(deque)


def api_platform(request: Request) -> str:
    segments = request.url.path.split('/')
    if len(segments) > 3 and segments[3] in {'douyin','bilibili','github'}:
        return segments[3]
    if request.url.path == '/api/v1/video-analysis':
        try:
            from main.api.routes import resolve_request_url_input
            host = (urlsplit(resolve_request_url_input(request,request.query_params.get('url',''))).hostname or '').lower()
            for platform, hosts in [('bilibili',('bilibili.com','b23.tv')),('douyin',('douyin.com','iesdouyin.com'))]:
                if any(host == item or host.endswith('.'+item) for item in hosts):
                    return platform
        except ValueError:
            pass
    return 'other'


def client_ip(request: Request) -> str:
    peer = request.client.host if request.client else ''
    if trusted_peer(request):
        # Walk the proxy chain from the connected, trusted peer towards the client.
        chain = request.headers.get('x-forwarded-for','').split(',')
        networks = [ipaddress.ip_network(item.strip(),strict=False) for item in str(get_setting('trusted_proxies','')).split(',') if item.strip()]
        for item in reversed(chain):
            try:
                address = ipaddress.ip_address(item.strip())
            except ValueError:
                break
            peer = str(address)
            if not any(address in network for network in networks):
                break
    return peer


def reserve_api(request: Request, platform: str) -> str | None:
    token = request.headers.get('authorization','')
    key_id = digest(token[7:]) if token.startswith('Bearer ') else ''
    key = auth_state().get('keys',{}).get(key_id) if key_id else None
    if key:
        request.state.api_key_id, request.state.api_key_name = key_id, key['name']
    if not bool(stored_setting('api_enabled',False)):
        if not local_request(request):
            raise HTTPException(403,'External API is disabled; only direct local requests are allowed')
        request.state.api_key_id, request.state.api_key_name = 'local', 'Local'
        return None
    if not key:
        raise HTTPException(401,'An API key is required')
    if not key.get('enabled',True):
        raise HTTPException(403,'This API key is disabled')
    if key.get('scope','all') not in {'all',platform}:
        raise HTTPException(403,'This API key cannot access this platform')
    with LOCK:
        now = time.monotonic()
        recent = API_RECENT[key_id]
        while recent and recent[0] <= now-60:
            recent.popleft()
        rpm = key.get('requests_per_minute',60)
        if rpm and len(recent) >= rpm:
            raise HTTPException(429,'API key request limit reached',headers={'Retry-After':'60'})
        global_limit = int(stored_setting('api_max_concurrency',16))
        limit = key.get('max_concurrency',2)
        if (global_limit and API_ACTIVE['global'] >= global_limit) or (limit and API_ACTIVE[key_id] >= limit):
            raise HTTPException(429,'API concurrency limit reached',headers={'Retry-After':'1'})
        if rpm:
            recent.append(now)
        API_ACTIVE['global'] += 1
        API_ACTIVE[key_id] += 1
    return key_id


async def access_middleware(request: Request, call_next):
    path = request.url.path
    tracked = path.startswith('/api/') and not path.startswith('/api/v1/console/')
    started = time.perf_counter()
    reservation = None
    status = 500
    platform = api_platform(request)
    request.state.api_key_id = 'anonymous'
    request.state.api_key_name = 'Anonymous'
    try:
        mode = get_setting('access_mode')
        peer = request.client.host if request.client else ''
        if mode == 'local' and peer not in LOOPBACK:
            raise HTTPException(403, 'This instance accepts local connections only')
        if mode == 'lan' and peer not in LOOPBACK and not trusted_peer(request):
            try:
                if not ipaddress.ip_address(peer).is_private:
                    raise HTTPException(403, 'This instance accepts private network connections only')
            except ValueError:
                raise HTTPException(403, 'Invalid client address')
        if mode != 'local' and peer in LOOPBACK and (request.headers.get('forwarded') or request.headers.get('x-forwarded-for')) and not trusted_peer(request):
            raise HTTPException(403, 'Configure the trusted reverse proxy address')
        if mode == 'public' and not trusted_peer(request) and request.url.scheme != 'https' and peer not in LOOPBACK:
            raise HTTPException(403, 'Public access requires HTTPS through a trusted proxy')
        if mode == 'local' and request.url.hostname not in LOOPBACK:
            raise HTTPException(403, 'Host is not allowed in local mode')
        if request.method not in {'GET','HEAD','OPTIONS'} and path.startswith('/api/v1/console/'):
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 256_000:
                    raise HTTPException(413, 'Request exceeds 256 KB')
            request._body = bytes(body)
        identity, session = request_identity(request)
        request.state.identity = identity
        request.state.session = session
        if path.startswith('/api/v1/console/') and not path.startswith('/api/v1/console/auth/'):
            guest_group = 'guest_editor' if path.startswith(('/api/v1/console/cards', '/api/v1/console/fonts')) else 'guest_test' if path.endswith(('/inspect','/official-preview')) else None
            allowed = identity == 'admin' or (guest_group is not None and bool(get_setting(guest_group)))
            if not allowed:
                raise HTTPException(401, 'Administrator sign-in required')
            if identity == 'guest':
                rate_limit(request, 'editor', 30)
        elif path == '/openapi.json' or path == '/docs':
            if identity != 'admin' and not bool(get_setting('guest_docs')):
                raise HTTPException(401, 'Sign-in required to view API documentation')
        elif tracked:
            reservation = reserve_api(request,platform)
        if request.method not in {'GET','HEAD','OPTIONS'} and not tracked:
            check_origin(request, session)
        response = await call_next(request)
        status = response.status_code
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['X-Frame-Options'] = 'DENY'
        if path.startswith('/api/v1/console/'):
            response.headers['Cache-Control'] = 'no-store'
        return response
    except HTTPException as error:
        status = error.status_code
        return JSONResponse({'detail': error.detail}, status_code=status, headers=error.headers)
    finally:
        if reservation:
            with LOCK:
                API_ACTIVE['global'] -= 1
                API_ACTIVE[reservation] -= 1
                if API_ACTIVE[reservation] == 0:
                    del API_ACTIVE[reservation]
        if tracked:
            from webui.backend.usage import record
            try:
                await asyncio.to_thread(record, {'at':time.time(),'key_id':request.state.api_key_id,
                    'key_name':request.state.api_key_name,'platform':platform,'method':request.method,
                    'path':path[:256],'ip':client_ip(request),'status':status,
                    'duration_ms':round((time.perf_counter()-started)*1000,2)})
            except Exception:
                logging.getLogger(__name__).exception('Unable to persist API request history')


def require_admin(request: Request) -> None:
    if request_identity(request)[0] != 'admin':
        raise HTTPException(403, 'Administrator access required')
