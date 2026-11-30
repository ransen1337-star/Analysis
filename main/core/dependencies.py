"""Install locked runtime dependencies with the bootstrap Python's trusted CA."""
from __future__ import annotations

from pathlib import Path
import re
import subprocess


def install_locked_dependencies(python: str, requirements: Path, environment: dict[str, str]) -> None:
    command = [python, '-m', 'pip', 'install']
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
    result = subprocess.run(command, env=environment, capture_output=True, text=True, timeout=600)
    if result.returncode:
        detail = (result.stderr or result.stdout or '').strip()
        detail = re.sub(r'(https?://)[^/@\s]+:[^/@\s]+@', r'\1[credentials]@', detail)
        detail = detail[-1600:]
        raise RuntimeError('Unable to install release dependencies. Check the package index, TLS certificates and network.' + (f' {detail}' if detail else ''))
