"""Single configuration source; environment overrides saved values and defaults."""
from __future__ import annotations
from functools import lru_cache
import ipaddress
import json
import os
from pathlib import Path
from threading import RLock
from typing import Any
from urllib.parse import urlsplit
from main.config.environment import PROJECT_ROOT, STATE_DIR, load_project_environment
from main.config.schema import Configuration, DEFAULTS, METADATA, CONFIG_ENV_MAP, SENSITIVE_FIELDS, EDITABLE_FIELDS, LEGACY_ENV

load_project_environment()
LOCAL_STATE_DIR = Path(os.getenv(STATE_DIR, str(PROJECT_ROOT / '.cortex'))).resolve()
LOCAL_CONFIG_PATH = LOCAL_STATE_DIR / 'config.json'
_LOCK = RLock()
_CACHE = None


def load_local_config() -> dict[str, Any]:
    global _CACHE
    with _LOCK:
        try:
            stat = LOCAL_CONFIG_PATH.stat()
            signature = (str(LOCAL_CONFIG_PATH), stat.st_mtime_ns, stat.st_size)
            if _CACHE is None or _CACHE[0] != signature:
                data = json.loads(LOCAL_CONFIG_PATH.read_text(encoding='utf-8'))
                _CACHE = (signature, data if isinstance(data, dict) else {})
            return dict(_CACHE[1])
        except FileNotFoundError:
            return {}


def atomic_json(path: Path, data: Any) -> None:
    global _CACHE
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with _LOCK:
        temporary = path.with_suffix('.tmp')
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, 'w', encoding='utf-8') as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
        os.replace(temporary, path)
        path.chmod(0o600)
        _CACHE = None


def environment_values():
    values = {}
    for field, name in CONFIG_ENV_MAP.items():
        legacy = LEGACY_ENV.get(field)
        if name in os.environ:
            values[field] = os.environ[name]
        elif legacy and legacy in os.environ:
            values[field] = os.environ[legacy]
    return values


@lru_cache(maxsize=8)
def _validated(serialized):
    return Configuration.model_validate_json(serialized).model_dump()


def effective_config(values=None):
    stored = load_local_config() if values is None else values
    merged = {key:(DEFAULTS[key] if value == '' and not isinstance(DEFAULTS[key], str) else value) for key,value in stored.items() if key in EDITABLE_FIELDS}
    merged.update(environment_values())
    if 'performance_profile' not in merged and 'max_concurrency' in merged:
        merged['performance_profile'] = 'custom'
    if 'device' not in merged and 'gpu' in merged:
        merged['device'] = 'gpu' if str(merged['gpu']).lower() in {'1','true','yes','on'} else 'cpu' 
    return dict(_validated(json.dumps(merged, sort_keys=True)))


def get_setting(field: str, default: Any = None) -> Any:
    return effective_config().get(field, default)


def validate_configuration(values):
    current = effective_config(values)
    host = current['host']
    if host:
        address = ipaddress.ip_address(host)
        if current['access_mode'] == 'local' and not address.is_loopback:
            raise ValueError('Local mode requires a loopback listen address')
        if current['access_mode'] in {'lan', 'public'} and address.is_loopback:
            raise ValueError('LAN and public modes require a non-loopback listen address')
    for proxy in current['trusted_proxies'].split(','):
        if proxy.strip():
            ipaddress.ip_network(proxy.strip(), strict=False)
    origin = current['public_url']
    if origin:
        parsed = urlsplit(origin)
        if parsed.scheme not in {'http','https'} or not parsed.hostname or parsed.username or parsed.query or parsed.fragment or parsed.path not in {'','/'}:
            raise ValueError('Public URL must contain only an HTTP(S) origin')
    if current['access_mode'] == 'public' and (not origin.startswith('https://') or not current['trusted_proxies']):
        raise ValueError('Public mode requires an HTTPS public URL and trusted proxy')
    if current['access_mode'] == 'public' and not (values or {}).get('admin_password_hash', load_local_config().get('admin_password_hash')):
        raise ValueError('Public mode requires an administrator password')
    for field in ('http_proxy','https_proxy'):
        if current[field] and (urlsplit(current[field]).scheme not in {'http','https','socks5'} or not urlsplit(current[field]).hostname):
            raise ValueError('Proxy URL must use http, https or socks5 and include a host')
    index = urlsplit(current['pip_index_url'])
    if index.scheme != 'https' or not index.hostname or index.username or index.password or index.query or index.fragment:
        raise ValueError('pip source must be an HTTPS URL without credentials')
    if current['device'] == 'gpu' and current['renderer'] in {'resvg','cairosvg'}:
        raise ValueError('GPU execution requires the Chromium renderer')
    return current


def save_local_config(values: dict[str, Any]) -> dict[str, Any]:
    unknown = set(values) - EDITABLE_FIELDS
    if unknown:
        raise ValueError('Unknown configuration fields: ' + ', '.join(sorted(unknown)))
    with _LOCK:
        current = load_local_config()
        candidate = {**current, **values}
        for key, value in current.items():
            if key not in values and key in DEFAULTS and value == '' and not isinstance(DEFAULTS[key], str):
                candidate[key] = DEFAULTS[key]
        # Validate saved values even when an environment override currently hides them.
        Configuration.model_validate({key:value for key,value in candidate.items() if key in EDITABLE_FIELDS})
        validate_configuration(candidate)
        atomic_json(LOCAL_CONFIG_PATH, candidate)
    return safe_config_view(candidate)


def safe_config_view(config=None):
    stored = load_local_config() if config is None else config
    effective = effective_config(stored)
    result = {field:value for field,value in effective.items() if field not in SENSITIVE_FIELDS}
    result.update({f'{field}_configured':bool(effective.get(field)) for field in SENSITIVE_FIELDS if field in EDITABLE_FIELDS})
    result['environment_overrides'] = sorted(environment_values())
    result['admin_configured'] = bool(stored.get('admin_password_hash'))
    return result


def configuration_schema():
    return METADATA
