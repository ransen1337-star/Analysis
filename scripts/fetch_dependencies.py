"""Download the locked Python dependencies for offline installation."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--requirements', type=Path, default=ROOT / 'main/requirements.lock')
    parser.add_argument('--output', type=Path, default=ROOT / 'dist/dependency-wheelhouse')
    args = parser.parse_args()
    requirements = args.requirements.resolve()
    output = args.output.resolve()
    if not requirements.is_file():
        parser.error(f'requirements file not found: {requirements}')
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    command = [sys.executable, '-m', 'pip', 'download', '--only-binary=:all:',
               '--requirement', str(requirements), '--dest', str(output)]
    if not any(os.environ.get(key) for key in ('PIP_CERT', 'REQUESTS_CA_BUNDLE', 'CURL_CA_BUNDLE')):
        try:
            import certifi
            command[3:3] = ['--cert', certifi.where()]
        except ImportError:
            pass
    subprocess.run(command, check=True)
    files = sorted(path for path in output.iterdir() if path.is_file())
    if not files:
        raise SystemExit('pip download did not produce any dependency wheels')
    manifest = {
        'python': f'{sys.version_info.major}.{sys.version_info.minor}',
        'platform': sys.platform,
        'requirements': str(requirements.relative_to(ROOT)) if requirements.is_relative_to(ROOT) else requirements.name,
        'sha256': {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in files},
    }
    (output / 'wheelhouse-manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print(f"Downloaded {len(files)} dependency wheels for Python {manifest['python']} ({manifest['platform']})")


if __name__ == '__main__':
    main()
