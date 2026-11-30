"""Install immutable official release bundles without changing the source checkout."""
from __future__ import annotations
from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import threading
import time
import zipfile
import httpx
from main.config import CONFIG_ENV_MAP, LOCAL_STATE_DIR, PROJECT_ROOT, atomic_json, get_setting
from main.config.environment import BOOTSTRAP_PYTHON, LAUNCHER, PREFLIGHT, STATE_DIR
from main.core.branding import PROJECT_VERSION
from main.core.cache import TTLCache

OFFICIAL_REPOSITORY = 'ransen1337-star/Cortex'
RELEASES_ROOT = LOCAL_STATE_DIR / 'releases'
RESTORE_ROOT = LOCAL_STATE_DIR / 'restore-points'
UPDATE_STATE_PATH = LOCAL_STATE_DIR / 'update-state.json'
ACTIVE_PATH = LOCAL_STATE_DIR / 'active-release.json'
_UPDATE_LOCK = threading.Lock()
_RELEASE_CACHE = TTLCache(ttl=get_setting("update_cache_ttl"), capacity=1)
MAX_BUNDLE = 120 * 1024 * 1024
MAX_DEPENDENCIES = 512 * 1024 * 1024

def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {} if default is None else default

def get_update_state():
    return read_json(UPDATE_STATE_PATH) or {'stage':'idle','message':'Ready'}

def write_update_state(stage, message, **extra):
    atomic_json(UPDATE_STATE_PATH, {'stage':stage,'message':message,'updated_at':datetime.now(UTC).isoformat(), **extra})

def latest_release(*, refresh=False):
    if refresh:
        with _RELEASE_CACHE.lock:
            _RELEASE_CACHE.values.pop('latest', None)
    def fetch():
        from main.services.utils import create_http_client
        headers = {'Accept':'application/vnd.github+json'}
        token = get_setting('github_token')
        if token: headers['Authorization'] = f'Bearer {token}'
        with create_http_client(10) as client:
            response = client.get(f'https://api.github.com/repos/{OFFICIAL_REPOSITORY}/releases/latest', headers=headers)
            if response.status_code == 404:
                return {'available':False,'version':None,'notes':'','reason':'No installable official release'}
            response.raise_for_status()
            data = response.json()
        assets = {item['name']:item for item in data.get('assets',[])}
        bundle = assets.get('cortex-release.zip')
        checksum = assets.get('cortex-release.zip.sha256')
        return {'available':bool(bundle and checksum and not data.get('prerelease') and not data.get('draft')),
                'version':data['tag_name'],'name':data.get('name') or data['tag_name'], 'notes':data.get('body') or '',
                'published_at':data.get('published_at'), 'url':data['html_url'],
                'bundle':bundle.get('browser_download_url') if bundle else None,
                'checksum':checksum.get('browser_download_url') if checksum else None}
    return _RELEASE_CACHE.get('latest', fetch)

def list_restore_points():
    if not RESTORE_ROOT.exists():
        return []
    return [item for path in sorted(RESTORE_ROOT.glob('*/metadata.json'), reverse=True) if (item:=read_json(path))]

def create_restore_point():
    point_id = datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ') + '-' + secrets.token_hex(3)
    destination = RESTORE_ROOT / point_id
    destination.mkdir(parents=True, mode=0o700)
    current = read_json(ACTIVE_PATH)
    metadata = {'id':point_id,'created_at':datetime.now(UTC).isoformat(),'version':PROJECT_VERSION,'active':current}
    if not current:
        metadata['source_python'] = os.environ.get(BOOTSTRAP_PYTHON, sys.executable)
        with zipfile.ZipFile(destination/'source.zip','w',zipfile.ZIP_DEFLATED) as archive:
            roots = ['main', '.env.example', 'start.py', 'deploy', 'docs', 'README.md', 'LICENSE', 'NOTICE', 'TRADEMARKS.md']
            from main.core.extensions import installed_extensions
            for extension in installed_extensions():
                roots.extend(extension.release_files())
            hashes = {}
            for relative in roots:
                root = PROJECT_ROOT / relative
                paths = root.rglob('*') if root.is_dir() else [root]
                for path in paths:
                    if path.is_file() and '__pycache__' not in path.parts:
                        relative_path = path.relative_to(PROJECT_ROOT).as_posix()
                        content = path.read_bytes()
                        archive.writestr(relative_path, content)
                        hashes[relative_path] = hashlib.sha256(content).hexdigest()
            archive.writestr('release.json', json.dumps({'format':1, 'version':PROJECT_VERSION, 'required_files': list(hashes), 'sha256': hashes}))
    atomic_json(destination/'metadata.json', metadata)
    return metadata

def _launch_worker(target, *args):
    if not _UPDATE_LOCK.acquire(blocking=False):
        return get_update_state()
    write_update_state('queued','Preparing operation')
    threading.Thread(target=target,args=args,daemon=True).start()
    return get_update_state()

def request_update():
    if not get_setting('updates_enabled') or get_setting('deployment_mode') == 'container':
        raise ValueError('Updates are managed by the deployment environment')
    return _launch_worker(_perform_update)

def request_restore(point_id):
    if not get_setting('updates_enabled') or get_setting('deployment_mode') == 'container':
        raise ValueError('Restore is managed by the deployment environment')
    if not point_id or any(char not in '0123456789TabcdefZ-' for char in point_id) or not (RESTORE_ROOT/point_id/'metadata.json').is_file():
        raise ValueError('Restore point was not found')
    return _launch_worker(_perform_restore,point_id)

def request_restart():
    return _launch_worker(_perform_restart)

def request_stop():
    def stop():
        write_update_state('stopped', 'Service stopped', operation='stop')
        time.sleep(.5)
        os._exit(0)
    return _launch_worker(stop)

def _restart():
    launcher = Path(os.environ.get(LAUNCHER, str(PROJECT_ROOT / "start.py")))
    bootstrap = os.environ.get(BOOTSTRAP_PYTHON, sys.executable)
    environment = dict(os.environ, **{STATE_DIR: str(LOCAL_STATE_DIR)})
    write_update_state('restart','Restarting Cortex',operation=get_update_state().get('operation','restart'))
    time.sleep(.5)
    if os.getenv(LAUNCHER):
        os._exit(75)
    os.execve(bootstrap,[bootstrap,str(launcher)],environment)

def _download(url: str, destination: Path, limit: int, *, progress: bool = False):
    expected = f'https://github.com/{OFFICIAL_REPOSITORY}/releases/download/'
    if not url.startswith(expected):
        raise ValueError('Release asset is not from the official repository')
    from main.services.utils import create_http_client
    with create_http_client(60) as client:
        with client.stream('GET',url) as response:
            response.raise_for_status()
            count = 0
            total = int(response.headers.get('content-length', 0))
            reported = 0.0
            with destination.open('wb') as stream:
                for chunk in response.iter_bytes():
                    count += len(chunk)
                    if count > limit:
                        raise ValueError('Release asset is too large')
                    stream.write(chunk)
                    if progress and time.monotonic() - reported >= .2:
                        reported = time.monotonic()
                        write_update_state('download', 'Downloading official release', operation='update',
                                           bytes_downloaded=count, bytes_total=total)

def extract_bundle(bundle: Path, destination: Path):
    with zipfile.ZipFile(bundle) as archive:
        total = 0
        for entry in archive.infolist():
            path = Path(entry.filename)
            total += entry.file_size
            if path.is_absolute() or '..' in path.parts or '\\' in entry.filename or total > MAX_BUNDLE * 4 or (entry.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Unsafe release archive')
        archive.extractall(destination)
    manifest = read_json(destination/'release.json')
    if manifest.get('format') != 1 or not (destination/'main/api/app.py').is_file():
        raise ValueError('Unsupported or incomplete release bundle')
    for relative in manifest.get('required_files', []):
        path = Path(relative)
        if path.is_absolute() or '..' in path.parts or not (destination/path).is_file():
            raise ValueError('Incomplete release bundle')
    from main.core.integrity import verify_release
    verify_release(destination, require_hashes=False)
    from importlib.util import spec_from_file_location, module_from_spec
    for path in (destination/'main').glob('*_bridge.py'):
        spec = spec_from_file_location(path.stem, path)
        extension = module_from_spec(spec)
        spec.loader.exec_module(extension)
        extension.validate_release(destination)
    return manifest

def release_python(root: Path):
    return root/'venv'/('Scripts/python.exe' if os.name == 'nt' else 'bin/python')

def _perform_update():
    destination = None
    previous = read_json(ACTIVE_PATH)
    activated = False
    try:
        release = latest_release()
        if not release['available']:
            raise ValueError('No installable official release is available')
        write_update_state('backup','Creating a restore point',operation='update')
        restore = create_restore_point()
        destination = RELEASES_ROOT / secrets.token_hex(12)
        destination.mkdir(parents=True,mode=0o700)
        write_update_state('download','Downloading official release',operation='update',restore_point=restore['id'])
        bundle, checksum = destination/'bundle.zip', destination/'checksum.txt'
        _download(release['bundle'], bundle, MAX_BUNDLE, progress=True)
        _download(release['checksum'], checksum, 1024)
        expected = checksum.read_text().split()[0]
        if not secrets.compare_digest(hashlib.sha256(bundle.read_bytes()).hexdigest(), expected):
            raise ValueError('Release checksum mismatch')
        manifest = extract_bundle(bundle,destination)
        from main.core.integrity import verify_release
        verify_release(destination)
        if manifest['version'].removeprefix('v') != release['version'].removeprefix('v'):
            raise ValueError('Release version mismatch')
        from main.core.dependencies import dependency_changes, dependency_target, extract_wheelhouse, prepare_environment, lock_digest
        requirements = destination/'main/requirements.lock'
        changed, inherited = dependency_changes(requirements)
        write_update_state('dependencies', 'Checking dependency changes', operation='update',
                           dependency_count=len(changed), dependencies_reused=not changed)
        pip_environment = dict(os.environ)
        for field in ('http_proxy', 'https_proxy', 'no_proxy'):
            value = get_setting(field)
            if value:
                pip_environment[CONFIG_ENV_MAP[field]] = str(value)
        wheelhouse = None
        if changed and get_setting('dependency_source') == 'github':
            lock_hash = lock_digest(requirements)
            name = f"cortex-dependencies-{dependency_target()}-py{sys.version_info.major}{sys.version_info.minor}.zip"
            from main.services.utils import create_http_client
            with create_http_client(20) as client:
                headers = {'Accept': 'application/vnd.github+json'}
                if token := get_setting('github_token'):
                    headers['Authorization'] = f'Bearer {token}'
                response = client.get(f'https://api.github.com/repos/{OFFICIAL_REPOSITORY}/releases/tags/deps-{lock_hash}', headers=headers)
                if response.status_code == 404:
                    raise ValueError('Dependency package is not published yet; select pip or run the dependency action')
                response.raise_for_status()
                assets = {item['name']: item['browser_download_url'] for item in response.json().get('assets', [])}
            if name not in assets or name+'.sha256' not in assets:
                raise ValueError('No dependency package is available for this platform; select pip')
            wheels, digest = destination/'dependencies.zip', destination/'dependencies.sha256'
            _download(assets[name], wheels, MAX_DEPENDENCIES)
            _download(assets[name+'.sha256'], digest, 1024)
            if not secrets.compare_digest(hashlib.sha256(wheels.read_bytes()).hexdigest(), digest.read_text().split()[0]):
                raise ValueError('Dependency package integrity check failed')
            wheelhouse = extract_wheelhouse(wheels, destination/'wheelhouse', requirements)
        python = prepare_environment(destination, requirements, pip_environment, changed, inherited,
                                     wheelhouse=wheelhouse, index_url=get_setting('pip_index_url'))
        environment = dict(os.environ, **{STATE_DIR: str(LOCAL_STATE_DIR), PREFLIGHT: "1"})
        write_update_state('verify','Validating the release',operation='update')
        subprocess.run([python,'-c','from main.api.app import app; assert app.openapi()["paths"]; from main.services.share_card.rasterizer import render_share_card_image; assert render_share_card_image(\'<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630"/>\')[0]'],cwd=destination,env=environment,check=True,timeout=60,capture_output=True)
        atomic_json(ACTIVE_PATH,{'root':str(destination),'python':python,'version':manifest['version'],'previous':read_json(ACTIVE_PATH)})
        activated = True
        _restart()
    except Exception as error:
        if activated:
            atomic_json(ACTIVE_PATH, previous)
        write_update_state('failed',str(error),operation='update')
        _UPDATE_LOCK.release()

def _perform_restore(point_id):
    previous = read_json(ACTIVE_PATH)
    activated = False
    try:
        source = read_json(RESTORE_ROOT/point_id/'metadata.json')
        selected = source['active']
        if selected and not Path(selected.get('python') or release_python(Path(selected['root']))).is_file():
            raise ValueError('The selected release environment is missing')
        create_restore_point()
        if not selected:
            snapshot = RESTORE_ROOT / point_id / 'source'
            if not snapshot.exists():
                extract_bundle(RESTORE_ROOT / point_id / 'source.zip', snapshot)
            selected = {'root':str(snapshot), 'python':source['source_python'], 'version':source['version'], 'previous':read_json(ACTIVE_PATH)}
        write_update_state('restore','Restoring code, UI and Python environment',operation='restore')
        selected = {**selected, 'previous':previous}
        atomic_json(ACTIVE_PATH,selected)
        activated = True
        _restart()
    except Exception as error:
        if activated:
            atomic_json(ACTIVE_PATH,previous)
        write_update_state('failed',str(error),operation='restore')
        _UPDATE_LOCK.release()

def _perform_restart():
    try:
        _restart()
    except Exception as error:
        write_update_state('failed',str(error))
        _UPDATE_LOCK.release()
