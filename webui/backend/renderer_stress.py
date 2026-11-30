"""Run renderer benchmarks out of process so the live service stays responsive."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import os
from threading import Lock, Thread
import time

from main.config import LOCAL_STATE_DIR

ROOT = Path(__file__).resolve().parents[2]
REPORT_DIR = LOCAL_STATE_DIR / "reports"
LOCK = Lock()
STATE: dict = {"status": "idle", "started_at": None, "finished_at": None,
               "error": "", "report": None, "output": "", "progress": 0,
               "total": 0, "current": "", "logs": []}


def get_state() -> dict:
    with LOCK:
        snapshot = dict(STATE)
        if snapshot.get("status") in {"queued", "running"} and snapshot.get("started_at"):
            snapshot["elapsed"] = round(time.time() - snapshot["started_at"], 1)
        return snapshot


def _run(options: dict) -> None:
    started = time.time()
    with LOCK:
        STATE.update(status="running", started_at=started, finished_at=None,
                     error="", report=None, output="", progress=0, total=options["requests"], requests=0,
                     cpu_percent=0, memory_mb=0, gpu_percent=None,
                     current="启动负载测试", options=options,
                     logs=[{"time": time.time(), "message": f"开始测试：{options['renderer']} / {options['workers']} workers / {options['requests']} 次请求 / {options['preset']} / {options['device']}"}])
    command = [sys.executable, str(ROOT / "scripts" / "stress_renderers.py"),
               "--requests", str(options['requests']), "--workers", str(options['workers']),
               "--renderer", options['renderer'], "--device", options['device'],
               "--preset", options['preset'], "--output-dir", str(REPORT_DIR)]
    try:
        progress_path = REPORT_DIR / "renderer-stress-progress.json"
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        progress_path.unlink(missing_ok=True)
        env = dict(__import__("os").environ, CORTEX_RENDERER_STRESS_PROGRESS=str(progress_path))
        process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, bufsize=1, env=env)
        output_lines = []
        assert process.stdout is not None
        def drain_output():
            for line in process.stdout:
                message = line.strip()
                if not message:
                    continue
                output_lines.append(message)
                with LOCK:
                    STATE["logs"].append({"time": time.time(), "message": message})
                    STATE["logs"] = STATE["logs"][-300:]
        reader = Thread(target=drain_output, daemon=True)
        reader.start()
        try:
            import psutil
            monitored = psutil.Process(process.pid)
            monitored.cpu_percent()
        except (ImportError, OSError):
            psutil = None
            monitored = None
        last_gpu_sample = 0.0
        deadline = time.monotonic() + 1800
        while process.poll() is None:
            try:
                progress = json.loads(progress_path.read_text(encoding="utf-8"))
                with LOCK:
                    STATE.update(progress=progress.get("progress", STATE["progress"]),
                                 total=progress.get("total", STATE["total"]),
                                 current=progress.get("current", STATE["current"]),
                                 requests=progress.get("requests", STATE.get("requests", 0)),
                                 elapsed=progress.get("elapsed", STATE.get("elapsed", 0)),
                                 live_errors=progress.get("errors", STATE.get("live_errors", 0)))
            except (OSError, ValueError):
                pass
            if monitored:
                try:
                    children = monitored.children(recursive=True)
                    cpu = monitored.cpu_percent() + sum(child.cpu_percent() for child in children)
                    memory = monitored.memory_info().rss + sum(child.memory_info().rss for child in children)
                    with LOCK:
                        STATE.update(cpu_percent=round(min(100, cpu / max(1, os.cpu_count() or 1)), 1),
                                     memory_mb=round(memory / 1048576, 1))
                except (psutil.Error, OSError):
                    pass
            if time.monotonic() >= deadline:
                process.terminate()
                with LOCK:
                    STATE.update(status="failed", error="压力测试超过 30 分钟，已停止", finished_at=time.time())
                break
            if time.monotonic() - last_gpu_sample >= 2 and options.get("device") == "gpu":
                last_gpu_sample = time.monotonic()
                try:
                    result = subprocess.run(["nvidia-smi", "--query-gpu=utilization.gpu", "--format=csv,noheader,nounits"],
                                            capture_output=True, text=True, timeout=1, check=True)
                    gpu = int(result.stdout.splitlines()[0].strip())
                    with LOCK:
                        STATE["gpu_percent"] = gpu
                except (OSError, ValueError, subprocess.SubprocessError, IndexError):
                    with LOCK:
                        STATE["gpu_percent"] = None
            time.sleep(.25)
        reader.join(timeout=2)
        progress_path.unlink(missing_ok=True)
        return_code = process.wait()
        output = "\n".join(output_lines)[-12000:]
        report = None
        if return_code == 0:
            candidates = sorted(REPORT_DIR.glob("renderer-stress-*.json"), key=lambda path: path.stat().st_mtime, reverse=True)
            if candidates:
                report = json.loads(candidates[0].read_text(encoding="utf-8"))
        with LOCK:
            if STATE["status"] != "failed":
                STATE.update(status="complete" if return_code == 0 and report else "failed",
                             finished_at=time.time(), error="" if return_code == 0 else output,
                             report=report, output=output)
    except Exception as error:
        with LOCK:
            STATE.update(status="failed", finished_at=time.time(), error=str(error))


def start(options: dict) -> dict:
    with LOCK:
        if STATE["status"] in {"running", "queued"}:
            return dict(STATE)
        STATE.update(status="queued", started_at=time.time(), finished_at=None,
                     error="", report=None, output="", progress=0, total=0,
                     requests=0, current="等待启动", options=options,
                     logs=[{"time": time.time(), "message": "压力测试已排队"}])
    Thread(target=_run, args=(options,), daemon=True,
           name="renderer-stress-test").start()
    return get_state()


def latest_markdown() -> str:
    reports = sorted(REPORT_DIR.glob("renderer-stress-*.md"), key=lambda path: path.stat().st_mtime, reverse=True)
    return reports[0].read_text(encoding="utf-8") if reports else ""
