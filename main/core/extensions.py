"""Optional application extensions, discovered without importing missing packages."""
from importlib import import_module
from pathlib import Path


def installed_extensions():
    return [import_module(f'main.{path.stem}') for path in sorted(Path(__file__).resolve().parents[1].glob('*_bridge.py'))]


def install_extensions(app, services):
    for extension in installed_extensions():
        extension.install(app, services)
