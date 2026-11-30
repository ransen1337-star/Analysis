"""Build either an application bundle or a standalone core bundle."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from main.core.branding import PROJECT_VERSION
from main.core.extensions import installed_extensions

parser = argparse.ArgumentParser()
parser.add_argument('--core', action='store_true', help='Exclude optional extensions')
args = parser.parse_args()
roots = ['main','.env.example','start.py','deploy','docs','README.md','LICENSE','NOTICE','TRADEMARKS.md']
if not args.core:
    for extension in installed_extensions():
        extension.validate_release(ROOT)
        roots.extend(extension.release_files())
output = ROOT/'dist'
output.mkdir(exist_ok=True)
name = 'cortex-core.zip' if args.core else 'cortex-release.zip'
bundle = output/name
required = []
hashes = {}
with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED) as archive:
    for relative in roots:
        root = ROOT/relative
        for path in (root.rglob('*') if root.is_dir() else [root]):
            if not path.is_file() or '__pycache__' in path.parts or path.suffix in {'.pyc','.pyo'}:
                continue
            if args.core and path.name.endswith('_bridge.py'):
                continue
            relative_path = path.relative_to(ROOT).as_posix()
            content = path.read_bytes()
            archive.writestr(relative_path, content)
            required.append(relative_path)
            hashes[relative_path] = hashlib.sha256(content).hexdigest()
    archive.writestr('release.json',json.dumps({'format':1,'version':PROJECT_VERSION,'python':'>=3.12','required_files':required,'sha256':hashes}))
checksum = hashlib.sha256(bundle.read_bytes()).hexdigest()
(output/(name+'.sha256')).write_text(f'{checksum}  {name}\n')
print(f'Built Cortex {PROJECT_VERSION}: {name} ({bundle.stat().st_size:,} bytes)')
