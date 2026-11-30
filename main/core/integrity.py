"""Verify shipped files against the release's SHA-256 manifest."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import secrets


def verify_release(root: Path, *, require_hashes: bool = True) -> dict:
    root = root.resolve()
    manifest = json.loads((root / 'release.json').read_text(encoding='utf-8'))
    hashes = manifest.get('sha256')
    if hashes is None and not require_hashes:
        return manifest
    if not isinstance(hashes, dict) or not hashes or set(hashes) != set(manifest.get('required_files', [])):
        raise ValueError('Release file checksum manifest is missing')
    for relative, expected in hashes.items():
        path = Path(relative)
        target = root / path
        if (path.is_absolute() or '..' in path.parts or '\\' in relative
                or not target.resolve().is_relative_to(root) or not target.is_file()
                or target.is_symlink() or not isinstance(expected, str)
                or not secrets.compare_digest(hashlib.sha256(target.read_bytes()).hexdigest(), expected)):
            raise ValueError('Release file integrity check failed')
    return manifest


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', default=str(Path(__file__).resolve().parents[2]))
    args = parser.parse_args()
    result = verify_release(Path(args.root))
    print(f"Cortex {result['version']}: verified {len(result['sha256'])} files")
