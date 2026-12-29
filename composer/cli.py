"""Command line interface: `apply` and `update`."""

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import click
import questionary
import yaml

from .registry import DEFAULT_REGISTRY, Template, load_registry, normalize_url

CONFLICT_MARKER = b"<<<<<<< before updating"

# Questions that mean the same in every template. The first template that has one
# asks it; the others get the recorded answer.
SHARED_QUESTIONS = ("project_name", "github_repo", "description")

# Passed to every template. template-agents records it, and its update-template
# skill then runs this command instead of `copier update`. Copier ignores it in
# templates without this question.
UPDATE_COMMAND = "nix run github:lrittel/templates -- update"


class ComposerError(click.ClickException):
    """Stops the run with a message and an exit code."""

    def __init__(self, message: str, exit_code: int = 1):
        super().__init__(message)
        # Click declares a class variable, but reads it from the instance.
        self.exit_code = exit_code  # ty: ignore[invalid-attribute-access]


# --- Git ----------------------------------------------------------------------


def _git(project: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", project, *args], check=False, capture_output=True, text=True
    )
    if result.returncode != 0:
        raise ComposerError(f"git {args[0]} failed:\n{result.stderr.strip()}")
    return result.stdout


def _is_repository(project: Path) -> bool:
    # Not `git rev-parse`: that also succeeds inside a parent repository.
    return (project / ".git").exists()


def _require_clean(project: Path) -> None:
    if _git(project, "status", "--porcelain"):
        raise ComposerError(
            f"{project} has uncommitted changes. Commit or discard them first."
        )


def _require_identity(project: Path) -> None:
    """Check that Git can commit before copier changes anything."""
    try:
        _git(project, "var", "GIT_AUTHOR_IDENT")
        _git(project, "var", "GIT_COMMITTER_IDENT")
    except ComposerError as error:
        raise ComposerError(
            f"Git has no author identity for {project}. Set user.name and "
            "user.email there or globally, then run this command again."
        ) from error


def _commit(project: Path, message: str) -> bool:
    """Commit everything, if there is anything to commit."""
    _git(project, "add", "--all")
    if not _git(project, "status", "--porcelain"):
        return False
    # The project's hooks could reject or reformat this mechanical commit.
    _git(project, "commit", "--quiet", "--no-verify", "--message", message)
    return True


def _conflicts(project: Path) -> list[str]:
    """Return the files in which `copier update` left conflicts."""

    def paths(*args: str) -> set[str]:
        return set(filter(None, _git(project, *args, "-z").split("\0")))

    conflicts = paths("diff", "--name-only", "--diff-filter=U")
    # A template's task may have staged the files, which hides the unmerged state.
    changed = paths("diff", "--name-only", "HEAD")
    changed |= paths("ls-files", "--others", "--exclude-standard")
    for name in changed:
        path = project / name
        if path.is_file() and any(
            line.startswith(CONFLICT_MARKER) for line in path.read_bytes().splitlines()
        ):
            conflicts.add(name)
    return sorted(conflicts)


# --- Templates ----------------------------------------------------------------


def _read_answers(path: Path) -> dict[str, object]:
    try:
        answers = yaml.safe_load(path.read_text())
    except yaml.YAMLError as error:
        raise ComposerError(f"Can't read {path}: {error}") from error
    return answers if isinstance(answers, dict) else {}


def find_applied(
    project: Path, templates: list[Template]
) -> tuple[list[tuple[Template, str]], list[str]]:
    """Find the project's templates through its answers files.

    Returns the listed templates with their answers files, in list order, and the
    answers files that belong to no listed template. Matches by the recorded URL,
    because projects made without this script use the templates' default names.
    """
    by_url = {normalize_url(template.url): template for template in templates}
    applied: list[tuple[Template, str]] = []
    unknown: list[str] = []
    for path in sorted(project.glob(".copier-answers*.yml")):
        source = _read_answers(path).get("_src_path")
        template = by_url.get(normalize_url(str(source)))
        if template:
            applied.append((template, path.name))
        else:
            unknown.append(path.name)
    applied.sort(key=lambda entry: templates.index(entry[0]))
    return applied, unknown


def _shared_answers(
    project: Path,
    templates: list[Template],
    copier_args: list[str],
    answers_file: str | None = None,
) -> list[str]:
    """Return copier arguments that answer the shared questions.

    Leaves out what the user passed with --data, and what the template being
    updated has already recorded in `answers_file`.
    """
    own = _read_answers(project / answers_file) if answers_file else {}
    shared: dict[str, str] = {}
    for _, name in find_applied(project, templates)[0]:
        answers = _read_answers(project / name)
        for question in SHARED_QUESTIONS:
            answer = answers.get(question)
            if isinstance(answer, str):
                shared.setdefault(question, answer)
    args = []
    for question, answer in shared.items():
        given = any(arg.startswith(f"{question}=") for arg in copier_args)
        if question not in own and not given:
            args += ["--data", f"{question}={answer}"]
    return args


def _base_data(
    project: Path, templates: list[Template], template: Template
) -> list[str]:
    """Return the answers that keep `template` off the base template's files.

    Only `apply` needs them: copier records them for later updates.
    """
    applied = find_applied(project, templates)[0]
    if not any(other.question == "base" for other, _ in applied):
        return []
    data = template.data_with_base.items()
    return [arg for key, value in data for arg in ("--data", f"{key}={value}")]


def _prompt(
    kind: Callable[..., questionary.Question], *args: Any, **kwargs: Any
) -> Any:
    error = ComposerError("Can't ask without a terminal. Use --template instead.")
    if not sys.stdin.isatty():
        raise error
    try:
        # Unlike ask(), this doesn't turn Ctrl+C into the answer None.
        return kind(*args, **kwargs).unsafe_ask()
    except EOFError:
        raise error from None


def _title(template: Template) -> str:
    return f"{template.name} ({template.description})"


def select_templates(templates: list[Template], applied: set[str]) -> list[Template]:
    """Ask the user which templates to apply, in the order of the list.

    Leaves out questions that have nothing to offer. A project has one base and
    one docs template, so each question is left out as soon as one is applied.
    """

    def offered(question: str) -> list[Template]:
        return [
            template
            for template in templates
            if template.question == question and template.name not in applied
        ]

    def select_one(question: str, message: str) -> list[Template]:
        answered = any(t.question == question and t.name in applied for t in templates)
        if answered or not offered(question):
            return []
        choices = [
            questionary.Choice(_title(template), value=[template])
            for template in offered(question)
        ]
        choices.append(questionary.Choice("None", value=[]))
        return _prompt(questionary.select, message, choices)

    selected = select_one("base", "Select a base template:")
    for template in offered("agents"):
        if _prompt(questionary.confirm, "Enable agent workflows?", default=False):
            selected.append(template)
    selected += select_one("docs", "How should documentation be built?")
    if offered("additional"):
        choices = [
            questionary.Choice(_title(template), value=template)
            for template in offered("additional")
        ]
        selected += _prompt(
            questionary.checkbox, "Select additional templates:", choices
        )
    return selected


def _copier(project: Path, *args: str) -> None:
    # --trust: the listed templates define tasks, which copier refuses otherwise.
    result = subprocess.run(["copier", *args, "--trust", "."], check=False, cwd=project)
    if result.returncode != 0:
        raise ComposerError(
            f"copier {args[0]} failed, stopping. Commit or discard what it left "
            f"in {project}, then run this command again.",
            result.returncode,
        )


# --- Commands -----------------------------------------------------------------


def apply(
    project: Path, templates: list[Template], names: list[str], copier_args: list[str]
) -> None:
    if project.exists() and not project.is_dir():
        raise ComposerError(f"{project} is not a directory.")
    if _is_repository(project):
        _require_clean(project)
    elif project.exists() and any(project.iterdir()):
        raise ComposerError(
            f"{project} is neither empty nor the root of a Git repository."
        )

    applied = {template.name for template, _ in find_applied(project, templates)[0]}
    for template in templates:
        if template.name in applied:
            print(f"{template.name} is already applied; `update` updates it.")

    if names:
        valid = {template.name for template in templates}
        invalid = [name for name in names if name not in valid]
        if invalid:
            raise ComposerError(f"Not available: {', '.join(invalid)}")
        selected = [t for t in templates if t.name in names and t.name not in applied]
        bases = [
            template.name
            for template in templates
            if template.question == "base"
            and (template in selected or template.name in applied)
        ]
        if len(bases) > 1 and any(t.question == "base" for t in selected):
            raise ComposerError(
                f"A project can have only one base template, not {', '.join(bases)}."
            )
    else:
        selected = select_templates(templates, applied)
    if not selected:
        print("Nothing to apply.")
        return

    project.mkdir(parents=True, exist_ok=True)
    if not _is_repository(project):
        _git(project, "init", "--quiet", "--initial-branch=main")
    _require_identity(project)
    for template in selected:
        print(f"=== Applying {template.name}", flush=True)
        # A file with this name can only belong to a template that isn't listed.
        if (project / template.answers_file).exists():
            raise ComposerError(
                f"{template.answers_file} already belongs to another template."
            )
        _copier(
            project,
            "copy",
            "--answers-file",
            template.answers_file,
            *_shared_answers(project, templates, copier_args),
            *_base_data(project, templates, template),
            *copier_args,
            template.url,
        )
        _commit(project, f"chore: apply {template.name}")


def update(project: Path, templates: list[Template], copier_args: list[str]) -> None:
    if not _is_repository(project):
        raise ComposerError(f"{project} is not the root of a Git repository.")
    _require_clean(project)
    _require_identity(project)
    applied, unknown = find_applied(project, templates)
    for name in unknown:
        print(f"Skipping {name}: its template is not in the list.", file=sys.stderr)
    if not applied:
        raise ComposerError(f"{project} uses none of the listed templates.")

    for template, answers_file in applied:
        print(f"=== Updating {template.name}", flush=True)
        _copier(
            project,
            "update",
            "--skip-answered",
            "--answers-file",
            answers_file,
            *_shared_answers(project, templates, copier_args, answers_file),
            *copier_args,
        )
        # Copier exits with 0 even if it leaves conflicts.
        conflicts = _conflicts(project)
        if conflicts:
            files = "\n".join(f"  {name}" for name in conflicts)
            raise ComposerError(
                f"Updating {template.name} caused conflicts in:\n{files}\n"
                "Resolve and commit them, then run `update` again to continue."
            )
        if not _commit(project, f"chore: update {template.name}"):
            print("No changes.")


def _common_options(command: Callable) -> Callable:
    """Add what `apply` and `update` have in common."""
    decorators = [
        click.argument(
            "project",
            metavar="[DIR]",
            default=".",
            type=click.Path(path_type=Path, resolve_path=True),
        ),
        click.option(
            "--defaults",
            is_flag=True,
            help="Use default answers instead of asking the templates' questions.",
        ),
        click.option(
            "--data",
            multiple=True,
            metavar="KEY=VALUE",
            help="Answer a question in every template that asks it (repeatable).",
        ),
        click.option(
            "--registry",
            type=click.Path(path_type=Path, exists=True, dir_okay=False),
            default=DEFAULT_REGISTRY,
            metavar="FILE",
            help="Use another template list.",
        ),
    ]
    for decorator in reversed(decorators):
        command = decorator(command)
    return command


def _copier_args(defaults: bool, data: tuple[str, ...]) -> list[str]:
    args = ["--defaults"] if defaults else []
    # First, so that the user's own --data wins.
    args += ["--data", f"update_command={UPDATE_COMMAND}"]
    for item in data:
        args += ["--data", item]
    return args


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
def cli() -> None:
    """Apply and update several copier templates in one project.

    Every template gets its own commit.
    """


@cli.command("apply")
@_common_options
@click.option(
    "--template",
    "names",
    multiple=True,
    metavar="NAME",
    help="Apply this template instead of asking which ones to use (repeatable).",
)
def apply_command(
    project: Path,
    defaults: bool,
    data: tuple[str, ...],
    registry: Path,
    names: tuple[str, ...],
) -> None:
    """Choose templates and apply them to a new or existing project.

    DIR is the project directory, by default the current one.
    """
    apply(project, load_registry(registry), list(names), _copier_args(defaults, data))


@cli.command("update")
@_common_options
def update_command(
    project: Path, defaults: bool, data: tuple[str, ...], registry: Path
) -> None:
    """Update all templates of a project.

    DIR is the project directory, by default the current one.
    """
    update(project, load_registry(registry), _copier_args(defaults, data))


def main(args: list[str] | None = None) -> int:
    """Run the command line and return the exit code."""
    try:
        # Not standalone: that would exit with 1 after Ctrl+C instead of 130.
        return cli.main(args, prog_name="templates", standalone_mode=False) or 0
    except click.ClickException as error:
        error.show()
        return error.exit_code
    except click.Abort:
        click.echo("Interrupted.", err=True)
        return 130
