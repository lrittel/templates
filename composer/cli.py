"""Command line interface: `apply` and `update`."""

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

from .registry import DEFAULT_REGISTRY, Template, load_registry, normalize_url

CONFLICT_MARKER = b"<<<<<<< before updating"

# Questions that mean the same in every template. The first template that has one
# asks it; the others get the recorded answer.
SHARED_QUESTIONS = ("project_name", "github_repo", "description")

# The question of the base templates that gets the answer to "Generate a Nix flake?".
FLAKE_QUESTION = "use_nix_flake"


class ComposerError(Exception):
    """Stops the run with a message and an exit code."""

    def __init__(self, message: str, exit_code: int = 1):
        super().__init__(message)
        self.exit_code = exit_code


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


def _input(prompt: str) -> str:
    try:
        return input(prompt).strip().lower()
    except EOFError as error:
        raise ComposerError(
            "No answer. Use --template to skip the questions."
        ) from error


def _ask(question: str) -> bool:
    while True:
        answer = _input(f"{question} [y/N] ")
        if answer in ("y", "yes"):
            return True
        if answer in ("", "n", "no"):
            return False


def _show_choices(question: str, templates: list[Template]) -> dict[str, Template]:
    """Print a numbered list, and return the templates by number."""
    print(question)
    choices = {str(number): t for number, t in enumerate(templates, 1)}
    for number, template in choices.items():
        print(f"  {number}) {template.name} ({template.description})")
    return choices


def _ask_one(question: str, templates: list[Template]) -> list[Template]:
    """Let the user pick one template or none."""
    choices = _show_choices(question, templates)
    none = str(len(choices) + 1)
    print(f"  {none}) None")
    while True:
        answer = _input(f"Number [{none}]: ")
        if answer in ("", "none", none):
            return []
        if answer in choices:
            return [choices[answer]]


def _ask_any(question: str, templates: list[Template]) -> list[Template]:
    """Let the user pick any number of templates."""
    choices = _show_choices(question, templates)
    while True:
        answer = _input("Numbers, separated by spaces [none]: ")
        numbers = [] if answer == "none" else answer.replace(",", " ").split()
        if all(number in choices for number in numbers):
            return [t for number, t in choices.items() if number in numbers]


def select_templates(
    templates: list[Template], applied: set[str]
) -> tuple[list[Template], list[str]]:
    """Ask the user which templates to apply.

    Returns them in the order of the list, and copier arguments that follow from
    the answers. Leaves out questions that have nothing to offer. A project has one
    base template: once it is applied, neither it nor the flake is asked for.
    """

    def offered(question: str) -> list[Template]:
        return [
            template
            for template in templates
            if template.question == question and template.name not in applied
        ]

    flake: list[Template] = []
    base: list[Template] = []
    copier_args: list[str] = []
    if not any(t.question == "base" and t.name in applied for t in templates):
        asked = offered("nix-flake")
        if asked and _ask("Generate a Nix flake?"):
            flake = asked
        if offered("base"):
            base = _ask_one("Select a base template:", offered("base"))
        if asked and base:
            # Base templates bring their own flake, which would clash.
            copier_args = ["--data", f"{FLAKE_QUESTION}={str(bool(flake)).lower()}"]
            flake = []
    selected = flake + base
    for template in offered("agents"):
        if _ask("Enable agent workflows?"):
            selected.append(template)
    if offered("additional"):
        selected += _ask_any("Select additional templates:", offered("additional"))
    return selected, copier_args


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
    else:
        selected, answers = select_templates(templates, applied)
        # First, so that the user's own --data wins.
        copier_args = answers + copier_args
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


def _parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "project",
        nargs="?",
        type=Path,
        default=Path("."),
        metavar="DIR",
        help="the project directory (default: the current one)",
    )
    common.add_argument(
        "--defaults",
        action="store_true",
        help="use default answers instead of asking the templates' questions",
    )
    common.add_argument(
        "--data",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="answer a question in every template that asks it (repeatable)",
    )
    common.add_argument(
        "--registry",
        type=Path,
        default=DEFAULT_REGISTRY,
        metavar="FILE",
        help="use another template list",
    )

    parser = argparse.ArgumentParser(
        prog="templates",
        description="Apply and update several copier templates in one project. "
        "Every template gets its own commit.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    apply_parser = commands.add_parser(
        "apply",
        parents=[common],
        help="choose templates and apply them to a new or existing project",
    )
    apply_parser.add_argument(
        "--template",
        action="append",
        default=[],
        metavar="NAME",
        help="apply this template instead of asking for each one (repeatable)",
    )
    commands.add_parser(
        "update", parents=[common], help="update all templates of a project"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    project = args.project.resolve()
    copier_args = ["--defaults"] if args.defaults else []
    for item in args.data:
        copier_args += ["--data", item]
    try:
        templates = load_registry(args.registry)
        if args.command == "apply":
            apply(project, templates, args.template, copier_args)
        else:
            update(project, templates, copier_args)
    except ComposerError as error:
        print(f"error: {error}", file=sys.stderr)
        return error.exit_code
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130
    return 0
