"""Reuse installed packages and install only locked dependency changes."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import zipfile


def lock_digest(requirements: Path) -> str:
    return hashlib.sha256(requirements.read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def dependency_target() -> str:
    machine = platform.machine().lower()
    arm = machine in {'arm64', 'aarch64'}
    if sys.platform == 'darwin':
        return 'macos-apple-silicon' if arm else 'macos-intel'
    if sys.platform == 'win32':
        return 'windows-arm64' if arm else 'windows-x64'
    if sys.platform.startswith('linux') and machine in {'x86_64', 'amd64', 'arm64', 'aarch64'}:
        return 'linux-arm64' if arm else 'linux-x64'
    raise ValueError('No dependency package is available for this platform; select pip')


def requirement_versions(requirements: Path) -> dict[str, str]:
    versions = {}
    for line in requirements.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        match = re.fullmatch(r'([A-Za-z0-9_.-]+)==([^\s;]+)', line)
        if not match:
            raise ValueError('Release requirements must use exact package versions')
        versions[re.sub(r'[-_.]+', '-', match[1]).lower()] = match[2]
    return versions


def dependency_changes(requirements: Path) -> tuple[list[str], list[str]]:
    from importlib.metadata import distributions
    installed = {}
    for item in distributions():
        if name := item.metadata['Name']:
            installed.setdefault(re.sub(r'[-_.]+', '-', name).lower(), item.version)
    changed = [f'{name}=={version}' for name, version in requirement_versions(requirements).items()
               if installed.get(name) != version]
    inherited = list(dict.fromkeys(str(Path(item).resolve()) for item in sys.path
                                  if item and Path(item).is_dir() and Path(item).name in {'site-packages', 'dist-packages'}))
    return changed, inherited


def install_locked_dependencies(python: str, requirements: Path, environment: dict[str, str],
                                *, wheelhouse: Path | None = None, index_url: str = '') -> None:
    command = [python, '-m', 'pip', 'install', '--disable-pip-version-check', '--no-deps']
    if wheelhouse:
        command.extend(['--no-index', '--find-links', str(wheelhouse)])
    else:
        command.extend(['--index-url', index_url or 'https://pypi.org/simple'])
    configured_ca = any(environment.get(name) for name in ('PIP_CERT', 'REQUESTS_CA_BUNDLE', 'CURL_CA_BUNDLE'))
    if not configured_ca:
        try:
            import certifi
            ca_bundle = Path(certifi.where())
        except ImportError:
            ca_bundle = Path('')
        if ca_bundle.is_file():
            command.extend(['--cert', str(ca_bundle)])
    command.extend(['-r', str(requirements)])
    pip_environment = dict(environment)
    for name in ('PIP_INDEX_URL', 'PIP_EXTRA_INDEX_URL', 'PIP_TRUSTED_HOST', 'PIP_FIND_LINKS', 'PIP_NO_INDEX'):
        pip_environment.pop(name, None)
    pip_environment['PIP_CONFIG_FILE'] = os.devnull
    result = subprocess.run(command, env=pip_environment, capture_output=True, text=True, timeout=600)
    if result.returncode:
        details = '\n'.join((result.stderr or '').splitlines()).lower()
        if 'certificate verify failed' in details or 'sslerror' in details:
            raise RuntimeError('依赖源的 TLS 证书校验失败，请检查证书设置或更换 HTTPS pip 源；当前版本未受影响。')
        if 'no matching distribution found' in details or 'could not find a version' in details:
            raise RuntimeError('所选 pip 源没有锁定依赖的可用版本，请更换 HTTPS pip 源；当前版本未受影响。')
        raise RuntimeError('依赖安装失败，请检查所选 HTTPS pip 源和网络；当前版本未受影响。')


def prepare_environment(destination: Path, requirements: Path, environment: dict[str, str],
                        changed: list[str], inherited: list[str], *, wheelhouse: Path | None = None,
                        index_url: str = '') -> str:
    if not changed:
        return sys.executable
    subprocess.run([sys.executable, '-m', 'venv', str(destination/'venv')], check=True,
                   timeout=120, capture_output=True)
    python = destination/'venv'/('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
    site_root = subprocess.check_output([str(python), '-c', 'import sysconfig; print(sysconfig.get_path("purelib"))'], text=True).strip()
    # Inherit the previous environment read-only; changed wheels take precedence in the new environment.
    (Path(site_root)/'cortex-inherited.pth').write_text('\n'.join(inherited)+'\n', encoding='utf-8')
    delta = destination/'dependency-changes.txt'
    delta.write_text('\n'.join(changed)+'\n', encoding='utf-8')
    install_locked_dependencies(str(python), delta, environment, wheelhouse=wheelhouse, index_url=index_url)
    check = ('import importlib.metadata as m,json; versions=json.loads(__import__("sys").argv[1]); '
             'assert all(m.version(name)==version for name,version in versions.items()), "Dependency version mismatch"')
    subprocess.run([str(python), '-c', check, json.dumps(requirement_versions(requirements))],
                   check=True, timeout=30, capture_output=True)
    return str(python)


def extract_wheelhouse(bundle: Path, destination: Path, requirements: Path) -> Path:
    with zipfile.ZipFile(bundle) as archive:
        entries = archive.infolist()
        if sum(item.file_size for item in entries) > 1024*1024*1024:
            raise ValueError('Dependency package integrity check failed')
        for item in entries:
            if '/' in item.filename or '\\' in item.filename or ':' in item.filename or item.filename in {'.', '..'} or (item.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Dependency package integrity check failed')
        archive.extractall(destination)
    manifest = json.loads((destination/'wheelhouse-manifest.json').read_text(encoding='utf-8'))
    if (manifest.get('lock_sha256') != lock_digest(requirements)
            or manifest.get('target') != dependency_target()
            or manifest.get('python') != f'{sys.version_info.major}.{sys.version_info.minor}'):
        raise ValueError('Dependency package does not match this release or Python; select pip')
    hashes = manifest.get('sha256', {})
    if not hashes or set(hashes) != {item.name for item in destination.iterdir() if item.name != 'wheelhouse-manifest.json'}:
        raise ValueError('Dependency package integrity check failed')
    for name, expected in hashes.items():
        if Path(name).name != name or not name.endswith('.whl') or hashlib.sha256((destination/name).read_bytes()).hexdigest() != expected:
            raise ValueError('Dependency package integrity check failed')
    return destination
