"""The ordered list of available templates (templates.toml)."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEFAULT_REGISTRY = Path(__file__).resolve().parent.parent / "templates.toml"

_GITHUB = re.compile(
    r"^(?:gh:|(?:git\+)?https?://github\.com/|(?:ssh://)?git@github\.com[:/])"
    r"/?(?P<repo>[^/]+/[^/]+)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Template:
    name: str
    description: str
    url: str
    answers_file: str
    ready: bool = True


def github_repo(url: str) -> str | None:
    """Return owner/name if the URL points to GitHub, in any notation."""
    match = _GITHUB.match(url.rstrip("/").removesuffix(".git"))
    return match["repo"] if match else None


def normalize_url(url: str) -> str:
    """Return a form in which different notations of the same repository are equal."""
    repo = github_repo(url)
    if repo:
        return f"github.com/{repo.lower()}"
    return url.rstrip("/").removesuffix(".git")


def load_registry(path: Path = DEFAULT_REGISTRY) -> list[Template]:
    """Load the templates in the order in which they are applied."""
    with path.open("rb") as file:
        templates = [Template(**entry) for entry in tomllib.load(file)["template"]]
    for field in ("name", "answers_file"):
        values = [getattr(template, field) for template in templates]
        if len(set(values)) != len(values):
            raise ValueError(f"{path}: every template needs its own {field}")
    return templates
