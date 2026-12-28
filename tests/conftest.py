import io
import json
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml
from prompt_toolkit.application import create_app_session
from prompt_toolkit.data_structures import Size
from prompt_toolkit.input import PipeInput, create_pipe_input
from prompt_toolkit.output.vt100 import Vt100_Output

from composer.cli import main


def git(repository: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", repository, *args], check=True, capture_output=True, text=True
    ).stdout


def commit_files(repository: Path, files: dict[str, str], message: str) -> None:
    for name, content in files.items():
        path = repository / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    git(repository, "add", "--all")
    git(repository, "commit", "--quiet", "--message", message)


def commits(repository: Path) -> list[str]:
    """Commit subjects, oldest first."""
    return git(repository, "log", "--reverse", "--format=%s").splitlines()


class Terminal:
    """Presses keys in the script's prompts, and records what they show."""

    DOWN = "\x1b[B"
    ENTER = "\r"
    CTRL_C = "\x03"

    def __init__(self, pipe: PipeInput, output: io.StringIO):
        self._pipe = pipe
        self._output = output

    def press(self, *keys: str) -> None:
        """Queue keys. A prompt that gets too few of them waits forever."""
        self._pipe.send_text("".join(keys))

    @property
    def text(self) -> str:
        return self._output.getvalue()


@pytest.fixture
def terminal(monkeypatch) -> Iterator[Terminal]:
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    text = io.StringIO()
    output = Vt100_Output(text, lambda: Size(rows=40, columns=120))
    with (
        create_pipe_input() as pipe,
        create_app_session(input=pipe, output=output),
    ):
        yield Terminal(pipe, text)


@pytest.fixture(autouse=True)
def git_config(tmp_path, monkeypatch) -> Path:
    """Keep the user's Git configuration (signing, hooks) out of the tests."""
    config = tmp_path / "gitconfig"
    config.write_text(
        "[user]\n\tname = Test\n\temail = test@example.com\n"
        "[init]\n\tdefaultBranch = main\n"
    )
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    return config


class Workspace:
    """Templates `one` and `two`, and a project directory."""

    def __init__(self, root: Path):
        self.root = root
        self.project = root / "project"
        self.registry = root / "templates.toml"
        entries = []
        for name in ("one", "two"):
            repository = self.template(name)
            repository.mkdir(parents=True)
            git(repository, "init", "--quiet")
            answers = "template/{{ _copier_conf.answers_file }}.jinja"
            commit_files(
                repository,
                {
                    "copier.yml": "_subdirectory: template\n"
                    f"_tasks:\n  - echo {name} >> tasks.log\n"
                    "project_name:\n  type: str\n  default: unnamed\n",
                    answers: "{{ _copier_answers|to_nice_yaml -}}\n",
                    f"template/{name}.txt.jinja": "{{ project_name }}\n"
                    "a\nb\nc\nd\ne\nf\nlast\n",
                    "template/.gitignore": "tasks.log\n",
                },
                "Initial",
            )
            entries.append(
                f"[[template]]\nname = {json.dumps(name)}\n"
                f'description = "Template {name}"\n'
                f"url = {json.dumps(str(repository))}\n"
                f'answers_file = ".copier-answers.{name}.yml"\n'
            )
        self.registry.write_text("\n".join(entries))

    def template(self, name: str) -> Path:
        return self.root / "sources" / name

    def change_template(self, name: str, old: str, new: str) -> None:
        file = f"template/{name}.txt.jinja"
        content = (self.template(name) / file).read_text()
        assert old in content
        commit_files(
            self.template(name), {file: content.replace(old, new)}, "Upstream change"
        )

    def set_questions(self, name: str, **defaults: str) -> None:
        """Replace the template's questions."""
        questions = "".join(
            f"{question}:\n  type: str\n  default: {json.dumps(default)}\n"
            for question, default in defaults.items()
        )
        commit_files(
            self.template(name),
            {"copier.yml": f"_subdirectory: template\n{questions}"},
            "Change questions",
        )

    def answers(self, name: str) -> dict[str, str]:
        path = self.project / f".copier-answers.{name}.yml"
        return yaml.safe_load(path.read_text())

    def run(self, command: str, *args: str) -> int:
        return main(
            [command, str(self.project), "--registry", str(self.registry), *args]
        )

    def apply(self, *names: str) -> None:
        args = [arg for name in names for arg in ("--template", name)]
        assert self.run("apply", "--defaults", *args) == 0


@pytest.fixture
def workspace(tmp_path) -> Workspace:
    return Workspace(tmp_path)
