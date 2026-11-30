"""Resource budgets and Chromium's reported hardware rasterization capability."""
from functools import lru_cache
import json
import math
import os
from pathlib import Path
import platform
import subprocess
from tempfile import TemporaryDirectory
import time
import httpx
import psutil
from main.config import get_setting


def resources():
    cores = os.cpu_count() or 1
    try:
        cores = min(cores, len(psutil.Process().cpu_affinity()))
    except (AttributeError, psutil.Error):
        pass
    try:
        memory = psutil.virtual_memory().available
    except (OSError, psutil.Error):
        memory = 0
    try:
        quota, period = Path('/sys/fs/cgroup/cpu.max').read_text().split()
        if quota != 'max':
            cores = min(cores, max(1, math.floor(int(quota) / int(period))))
    except (OSError, ValueError):
        try:
            quota = int(Path('/sys/fs/cgroup/cpu/cpu.cfs_quota_us').read_text())
            period = int(Path('/sys/fs/cgroup/cpu/cpu.cfs_period_us').read_text())
            if quota > 0:
                cores = min(cores, max(1, quota // period))
        except (OSError, ValueError):
            pass
    for limit_path, used_path in [('/sys/fs/cgroup/memory.max','/sys/fs/cgroup/memory.current'),
                                  ('/sys/fs/cgroup/memory/memory.limit_in_bytes','/sys/fs/cgroup/memory/memory.usage_in_bytes')]:
        try:
            memory = min(memory, max(0, int(Path(limit_path).read_text()) - int(Path(used_path).read_text())))
        except (OSError, ValueError):
            pass
    return {'cpu_cores':cores, 'available_memory_mb':memory // (1024*1024),
            'platform':platform.system(), 'architecture':platform.machine(),
            'deployment':get_setting('deployment_mode')}


def recommended_concurrency(profile=None):
    profile = profile or get_setting('performance_profile')
    if profile == 'custom':
        return get_setting('max_concurrency')
    limits = resources()
    cap = {'eco':1, 'balanced':4, 'throughput':8}[profile]
    return max(1, min(cap, limits['cpu_cores'], limits['available_memory_mb'] // 512))


@lru_cache(maxsize=4)
def probe_gpu(browser, stamp, period):
    import websocket
    try:
        with TemporaryDirectory(prefix='cortex-gpu-') as directory:
            command = [browser, '--headless', '--no-first-run', '--disable-background-networking',
                       '--enable-gpu-rasterization', '--remote-debugging-port=0',
                       f'--user-data-dir={directory}', 'about:blank']
            if not get_setting('browser_sandbox'):
                command.insert(1, '--no-sandbox')
            process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                endpoint = Path(directory)/'DevToolsActivePort'
                deadline = time.monotonic()+8
                while not endpoint.exists() and process.poll() is None and time.monotonic()<deadline:
                    time.sleep(.1)
                if not endpoint.exists():
                    raise RuntimeError('Chromium hardware probe did not start')
                port = int(endpoint.read_text().splitlines()[0])
                with httpx.Client(trust_env=False, timeout=3) as client:
                    target = client.get(f'http://127.0.0.1:{port}/json/version').json()['webSocketDebuggerUrl']
                connection = websocket.create_connection(target, timeout=3, suppress_origin=True, http_proxy_host=None)
                try:
                    connection.send(json.dumps({'id':1, 'method':'SystemInfo.getInfo'}))
                    while True:
                        answer = json.loads(connection.recv())
                        if answer.get('id') == 1:
                            break
                finally:
                    connection.close()
                gpu = answer.get('result', {}).get('gpu', {})
                features = gpu.get('featureStatus', {})
                hardware = features.get('rasterization') in {'enabled','enabled_force','enabled_on'} and not any(word in json.dumps(gpu.get('auxAttributes',{})).lower() for word in ('swiftshader','llvmpipe','software rasterizer'))
                devices = [{key:device.get(key) for key in ('vendorId','deviceId','vendorString','deviceString')} for device in gpu.get('devices', [])]
                return {'available':hardware, 'devices':devices, 'features':features,
                        'reason':'' if hardware else 'Chromium did not report hardware rasterization',
                        'device_selection':False}
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
    except Exception as error:
        return {'available':False, 'devices':[], 'features':{}, 'reason':str(error), 'device_selection':False}


def gpu_status():
    from main.services.share_card.rasterizer import resolve_share_card_browser_path, ShareCardRenderError
    try:
        browser = resolve_share_card_browser_path()
        return probe_gpu(browser, Path(browser).stat().st_mtime_ns, int(time.monotonic() // 300))
    except (OSError, ShareCardRenderError) as error:
        return {'available':False, 'devices':[], 'features':{}, 'reason':str(error), 'device_selection':False}


def capabilities():
    from main.services.share_card.rasterizer import cairosvg, resolve_resvg_path, resolve_share_card_browser_path, ShareCardRenderError
    try:
        browser = resolve_share_card_browser_path()
    except ShareCardRenderError:
        browser = None
    return {**resources(), 'recommended_concurrency':recommended_concurrency(),
            'renderers':{'cairosvg':cairosvg is not None, 'resvg':bool(resolve_resvg_path()), 'chromium':bool(browser)},
            'gpu':gpu_status()}
