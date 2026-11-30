"""Stable launcher for development and isolated installed releases."""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import time
import urllib.request

from main.config import LOCAL_STATE_DIR, atomic_json
from main.config.environment import BOOTSTRAP_PYTHON, LAUNCHER, LAUNCH_ID, STATE_DIR

ROOT = Path(__file__).resolve().parent
STATE = LOCAL_STATE_DIR

def read_json(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}

def launch():
    parser = argparse.ArgumentParser(description='Cortex')
    from main.core.extensions import installed_extensions
    extensions = installed_extensions()
    for extension in extensions:
        extension.configure_cli(parser)
    args = parser.parse_args()
    os.environ[STATE_DIR] = str(STATE)
    for extension in extensions:
        if extension.prepare_launch(args):
            return
    from main.core.runtime import resolve_host, resolve_port
    active = read_json(STATE/'active-release.json')
    target = Path(active['root']) if active else ROOT
    executable = str(active.get('python') or target/'venv'/('Scripts/python.exe' if os.name == 'nt' else 'bin/python')) if active else os.environ.get(BOOTSTRAP_PYTHON, sys.executable)
    nonce = secrets.token_hex(16)
    environment = dict(os.environ, **{LAUNCHER: str(ROOT / 'start.py'), BOOTSTRAP_PYTHON: os.environ.get(BOOTSTRAP_PYTHON, sys.executable), LAUNCH_ID: nonce})
    try:
        child = subprocess.Popen([executable,'-m','uvicorn','main.api.app:app','--host',resolve_host(),'--port',str(resolve_port()),'--no-proxy-headers'],cwd=target,env=environment)
    except OSError:
        if active:
            atomic_json(STATE/'active-release.json',active.get('previous') or {})
            atomic_json(STATE/'update-state.json',{'stage':'failed','message':'Release environment could not launch; restored previous release'})
            os.execve(environment[BOOTSTRAP_PYTHON],[environment[BOOTSTRAP_PYTHON],str(ROOT/'start.py')],environment)
        raise
    host = resolve_host()
    health_host = '127.0.0.1' if host == '0.0.0.0' else '[::1]' if host == '::' else host
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    healthy = False
    def interrupted(*_):
        raise KeyboardInterrupt()
    signal.signal(signal.SIGTERM, interrupted)
    try:
        for _ in range(100):
            if child.poll() is not None:
                break
            try:
                with opener.open(f'http://{health_host}:{resolve_port()}/health',timeout=.5) as response:
                    healthy = json.load(response).get('launch_id') == nonce
                if healthy:
                    break
            except Exception:
                pass
            time.sleep(.2)
        state = read_json(STATE/'update-state.json')
        if not healthy:
            child.terminate()
            child.wait(timeout=10)
            if active:
                atomic_json(STATE/'active-release.json',active.get('previous') or {})
                atomic_json(STATE/'update-state.json',{'stage':'failed','message':'New release did not start; restored previous release'})
                os.execve(environment[BOOTSTRAP_PYTHON],[environment[BOOTSTRAP_PYTHON],str(ROOT/'start.py')],environment)
            raise SystemExit('Cortex did not become ready; inspect the startup output')
        if state.get('stage') in {'restart','restore','verify','dependencies','download','backup','queued'}:
            atomic_json(STATE/'update-state.json',{'stage':'success','message':'Cortex is ready','version':active.get('version') or 'source'})
        print(f'Cortex: http://{health_host}:{resolve_port()}/', flush=True)
        code = child.wait()
        if code == 75:
            os.execve(environment[BOOTSTRAP_PYTHON],[environment[BOOTSTRAP_PYTHON],str(ROOT/'start.py')],dict(os.environ))
        raise SystemExit(code)
    except KeyboardInterrupt:
        child.terminate()
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()

if __name__ == '__main__':
    launch()
