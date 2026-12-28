"""Clones all listed templates, or updates the clones to the latest main."""

import shutil
import subprocess
import sys
from pathlib import Path

from .registry import DEFAULT_REGISTRY, Template, github_repo, load_registry

CLONES = DEFAULT_REGISTRY.parent / "clones"
BRANCH = "main"


def _run(*command: str | Path) -> bool:
    return subprocess.run(command, check=False).returncode == 0


def _clone(template: Template, target: Path) -> bool:
    repo = github_repo(template.url)
    if repo and shutil.which("gh"):
        if _run("gh", "repo", "clone", repo, target, "--", "--branch", BRANCH):
            return True
        print("gh failed, trying plain git", file=sys.stderr)
    url = f"https://github.com/{repo}.git" if repo else template.url
    return _run("git", "clone", "--branch", BRANCH, url, target)


def _update(target: Path) -> bool:
    git = ("git", "-C", target)
    status = subprocess.run(
        [*git, "status", "--porcelain"], check=False, capture_output=True, text=True
    )
    if status.returncode != 0 or status.stdout:
        print("has uncommitted changes, left untouched", file=sys.stderr)
        return False
    return (
        _run(*git, "fetch", "origin")
        and _run(*git, "switch", BRANCH)
        and _run(*git, "merge", "--ff-only", f"origin/{BRANCH}")
    )


def clone_all(templates: list[Template], directory: Path) -> list[str]:
    """Clone or update every template and return the names of those that failed."""
    directory.mkdir(parents=True, exist_ok=True)
    failed = []
    for template in templates:
        print(f"=== {template.name}", flush=True)
        target = directory / template.name
        if not (_update(target) if target.exists() else _clone(template, target)):
            failed.append(template.name)
    return failed


def main() -> int:
    failed = clone_all(load_registry(), CLONES)
    if failed:
        print(f"Not up to date: {', '.join(failed)}", file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
