"""The ordered list of available templates (templates.toml)."""

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_REGISTRY = Path(__file__).resolve().parent.parent / "templates.toml"

_GITHUB = re.compile(
    r"^(?:gh:|(?:git\+)?https?://github\.com/|(?:ssh://)?git@github\.com[:/])"
    r"/?(?P<repo>[^/]+/[^/]+)$",
    re.IGNORECASE,
)


# The questions that offer templates, in the order in which they are asked.
QUESTIONS = ("base", "agents", "docs", "additional")


@dataclass(frozen=True)
class Template:
    name: str
    description: str
    url: str
    answers_file: str
    question: str = "additional"
    data_with_base: dict[str, str] = field(default_factory=dict)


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
    for unique in ("name", "answers_file"):
        values = [getattr(template, unique) for template in templates]
        if len(set(values)) != len(values):
            raise ValueError(f"{path}: every template needs its own {unique}")
    questions = [template.question for template in templates]
    unknown = set(questions) - set(QUESTIONS)
    if unknown:
        raise ValueError(f"{path}: unknown question: {', '.join(sorted(unknown))}")
    if questions != sorted(questions, key=QUESTIONS.index):
        raise ValueError(
            f"{path}: sort the templates by question: {', '.join(QUESTIONS)}"
        )
    if questions.count("agents") > 1:
        raise ValueError(f"{path}: only one template can have agents")
    return templates
