"""Local source update and restore operations for the Cortex console."""

from __future__ import annotations

from datetime import UTC
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from threading import Lock
from threading import Thread
from time import sleep
from typing import Any

from main.core.local_config import LOCAL_STATE_DIR
from main.core.local_config import PROJECT_ROOT


OFFICIAL_REMOTE = "https://github.com/ransen1337-star/Cortex.git"
RESTORE_ROOT = LOCAL_STATE_DIR / "restore-points"
UPDATE_STATE_PATH = LOCAL_STATE_DIR / "update-state.json"
_UPDATE_LOCK = Lock()


def get_update_state() -> dict[str, Any]:
    try:
        state = json.loads(UPDATE_STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    return state if isinstance(state, dict) else {"stage": "idle", "message": "Ready"}


def write_update_state(stage: str, message: str, **extra: Any) -> None:
    LOCAL_STATE_DIR.mkdir(mode=0o700, exist_ok=True)
    state = {"stage": stage, "message": message, "updated_at": datetime.now(UTC).isoformat(), **extra}
    UPDATE_STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    UPDATE_STATE_PATH.chmod(0o600)


def list_restore_points() -> list[dict[str, Any]]:
    if not RESTORE_ROOT.exists():
        return []
    points: list[dict[str, Any]] = []
    for path in sorted(RESTORE_ROOT.iterdir(), reverse=True):
        metadata = path / "metadata.json"
        try:
            points.append(json.loads(metadata.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return points


def create_restore_point() -> dict[str, Any]:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    destination = RESTORE_ROOT / timestamp
    destination.mkdir(parents=True, mode=0o700, exist_ok=False)
    head = run_git("rev-parse", "HEAD").strip()
    branch = run_git("branch", "--show-current").strip()
    (destination / "changes.patch").write_bytes(run_git_bytes("diff", "--binary", "HEAD"))
    untracked = [line for line in run_git("ls-files", "--others", "--exclude-standard").splitlines() if line]
    if untracked:
        with tarfile.open(destination / "untracked.tar.gz", "w:gz") as archive:
            for relative_path in untracked:
                candidate = PROJECT_ROOT / relative_path
                if candidate.exists() and ".cortex" not in candidate.parts:
                    archive.add(candidate, arcname=relative_path)
    metadata = {"id": timestamp, "created_at": datetime.now(UTC).isoformat(), "head": head, "branch": branch}
    (destination / "metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    return metadata


def request_update() -> dict[str, Any]:
    if not _UPDATE_LOCK.acquire(blocking=False):
        return get_update_state()
    Thread(target=_perform_update, daemon=True).start()
    return {"stage": "queued", "message": "Preparing update"}


def request_restore(point_id: str) -> dict[str, Any]:
    if not _UPDATE_LOCK.acquire(blocking=False):
        return get_update_state()
    Thread(target=_perform_restore, args=(point_id,), daemon=True).start()
    return {"stage": "queued", "message": "Preparing restore"}


def request_restart() -> dict[str, Any]:
    if not _UPDATE_LOCK.acquire(blocking=False):
        return get_update_state()
    Thread(target=_perform_restart, daemon=True).start()
    return {"stage": "queued", "message": "Restarting Cortex"}


def _perform_update() -> None:
    try:
        write_update_state("backup", "Creating a local restore point")
        restore_point = create_restore_point()
        _validate_official_repository()
        write_update_state("download", "Downloading the latest official release", restore_point=restore_point["id"])
        run_git("fetch", "origin", "main")
        run_git("reset", "--hard", "origin/main")
        run_git("clean", "-fd", "-e", ".cortex")
        write_update_state("dependencies", "Installing required dependencies", restore_point=restore_point["id"])
        subprocess.run([sys.executable, "-m", "pip", "install", "-r", "main/requirements.txt"], cwd=PROJECT_ROOT, check=True)
        write_update_state("restart", "Restarting Cortex", restore_point=restore_point["id"])
        sleep(0.7)
        os.execv(sys.executable, [sys.executable, str(PROJECT_ROOT / "start.py")])
    except Exception as error:
        write_update_state("failed", "The update did not complete. Your restore point is available.", error=str(error))
        _UPDATE_LOCK.release()


def _perform_restore(point_id: str) -> None:
    try:
        source = RESTORE_ROOT / point_id
        metadata = json.loads((source / "metadata.json").read_text(encoding="utf-8"))
        write_update_state("restore", "Restoring the selected local restore point", restore_point=point_id)
        create_restore_point()
        run_git("reset", "--hard", str(metadata["head"]))
        patch = source / "changes.patch"
        if patch.exists() and patch.stat().st_size:
            subprocess.run(["git", "apply", "--binary", str(patch)], cwd=PROJECT_ROOT, check=True)
        archive = source / "untracked.tar.gz"
        if archive.exists():
            with tarfile.open(archive, "r:gz") as contents:
                contents.extractall(PROJECT_ROOT, filter="data")
        write_update_state("restart", "Restarting Cortex after restore", restore_point=point_id)
        sleep(0.7)
        os.execv(sys.executable, [sys.executable, str(PROJECT_ROOT / "start.py")])
    except Exception as error:
        write_update_state("failed", "The restore did not complete.", error=str(error))
        _UPDATE_LOCK.release()


def _perform_restart() -> None:
    try:
        write_update_state("restart", "Restarting Cortex with local settings")
        sleep(0.7)
        os.execv(sys.executable, [sys.executable, str(PROJECT_ROOT / "start.py")])
    except Exception as error:
        write_update_state("failed", "Cortex could not restart.", error=str(error))
        _UPDATE_LOCK.release()


def _validate_official_repository() -> None:
    remote = run_git("remote", "get-url", "origin").strip().removesuffix("/")
    if remote != OFFICIAL_REMOTE:
        raise RuntimeError("Updates are available only from the official Cortex repository")


def run_git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=PROJECT_ROOT, check=True, capture_output=True, text=True).stdout


def run_git_bytes(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=PROJECT_ROOT, check=True, capture_output=True).stdout
