from __future__ import annotations
from functools import lru_cache
import hashlib
from pathlib import Path

from main.config.environment import LOCAL_APP_DATA, WINDOWS_DIR
import platform
import subprocess
from fontTools.ttLib import TTFont, TTCollection

@lru_cache(maxsize=1)
def system_font_faces() -> dict[str, tuple[str,int]]:
    system = platform.system()
    paths = set()
    if system == 'Linux':
        try:
            output = subprocess.run(['fc-list','--format=%{file}\n'], capture_output=True, text=True, timeout=10, check=True)
            paths.update(Path(line) for line in output.stdout.splitlines())
        except (OSError, subprocess.SubprocessError):
            pass
    if system == 'Windows':
        import os
        import winreg
        for hive, location in ((winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts'), (winreg.HKEY_CURRENT_USER, r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts')):
            try:
                with winreg.OpenKey(hive, location) as key:
                    for index in range(winreg.QueryInfoKey(key)[1]):
                        _, value, _ = winreg.EnumValue(key, index)
                        path = Path(str(value))
                        paths.add(path if path.is_absolute() else Path(os.environ.get(WINDOWS_DIR, r'C:\Windows')) / 'Fonts' / path)
            except OSError:
                pass
    roots = ([Path('/System/Library/Fonts'),Path('/Library/Fonts'),Path.home()/'Library/Fonts'] if system == 'Darwin' else
             [Path('/usr/share/fonts'),Path('/usr/local/share/fonts'),Path.home()/'.local/share/fonts'] if system == 'Linux' else [])
    if system == 'Darwin':
        roots.extend(Path('/System/Library/AssetsV2').glob('com_apple_MobileAsset_Font*'))
    if system == 'Windows':
        roots.extend([Path(os.environ.get(WINDOWS_DIR,r'C:\Windows'))/'Fonts', Path(os.environ.get(LOCAL_APP_DATA, str(Path.home()))) / 'Microsoft/Windows/Fonts'])
    for root in roots:
        if root.exists():
            paths.update(path for path in root.rglob('*') if path.suffix.lower() in {'.ttf','.otf','.ttc'})
    families = {}
    for path in sorted(paths):
        try:
            collection = TTCollection(path, lazy=True) if path.suffix.lower() == '.ttc' else None
            fonts = collection.fonts if collection else [TTFont(path, lazy=True)]
            for index, font in enumerate(fonts):
                name = font['name'].getDebugName(16) or font['name'].getDebugName(1)
                if name:
                    families.setdefault(name, (str(path), index))
                font.close()
            if collection:
                collection.close()
        except Exception:
            continue
    return families

@lru_cache(maxsize=1)
def system_fonts() -> list[dict]:
    return [{'id':hashlib.sha256(name.encode()).hexdigest()[:16], 'name':name} for name in sorted(system_font_faces(),key=str.casefold)]

def resolve_font(font_id: str | None) -> str | None:
    if not font_id:
        return None
    for font in system_fonts():
        if font['id'] == font_id:
            return font['name']
    raise ValueError('The selected system font is unavailable')
