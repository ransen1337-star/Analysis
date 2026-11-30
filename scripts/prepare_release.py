"""Validate an explicit release request and extract its versioned release notes."""
from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CHANGELOG = "docs/CHANGELOG.md"


def version_from_source(source: str) -> str:
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "PROJECT_VERSION"
            for target in node.targets
        ):
            version = ast.literal_eval(node.value)
            if isinstance(version, str) and re.fullmatch(r"\d+\.\d+\.\d+", version):
                return version
    raise ValueError("PROJECT_VERSION must be a stable major.minor.patch version")


def release_notes(changelog: str, version: str) -> str:
    sections = list(re.finditer(r"^##\s+(.+?)\s*$", changelog, re.MULTILINE))
    versions = [section for section in sections if re.fullmatch(r"v?\d+\.\d+\.\d+", section[1])]
    if not versions or versions[0][1].removeprefix("v") != version:
        raise ValueError(f"The latest version heading in {CHANGELOG} must be ## {version}")
    section = versions[0]
    end = next((item.start() for item in sections if item.start() > section.start()), len(changelog))
    notes = changelog[section.end():end].strip()
    if not any(line.strip() and not line.startswith("#") for line in notes.splitlines()):
        raise ValueError("Release notes must contain more than headings")
    return notes + "\n"


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main() -> None:
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    version = version_from_source((ROOT / "main/core/branding.py").read_text(encoding="utf-8"))
    tag = f"v{version}"
    if os.environ["GITHUB_EVENT_NAME"] == "push":
        if "[release]" not in (event.get("head_commit") or {}).get("message", ""):
            raise ValueError("A push release requires [release] in the final commit message")
        before = event["before"]
        if set(before) == {"0"}:
            raise ValueError("Initial branch creation cannot request an automatic release")
        changed = git("diff", "--name-only", before, event["after"]).splitlines()
        if CHANGELOG not in changed:
            raise ValueError(f"The release push must update {CHANGELOG}")
        previous = version_from_source(git("show", f"{before}:main/core/branding.py"))
        if tuple(map(int, version.split("."))) <= tuple(map(int, previous.split("."))):
            raise ValueError("A release push must increase PROJECT_VERSION; ordinary fixes need no [release] marker")
    else:
        if event["release"]["tag_name"].removeprefix("v") != version:
            raise ValueError("The release tag must match PROJECT_VERSION")
        tag = event["release"]["tag_name"]
    notes = release_notes((ROOT / CHANGELOG).read_text(encoding="utf-8"), version)
    (ROOT / "dist").mkdir(exist_ok=True)
    (ROOT / "dist/release-notes.md").write_text(notes, encoding="utf-8")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
        output.write(f"tag={tag}\n")
    print(f"Validated {tag} and its changelog")


if __name__ == "__main__":
    main()
