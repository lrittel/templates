"""The command line itself: arguments, help and exit codes."""

import pytest

from composer.cli import main


@pytest.mark.parametrize("args", [["--help"], ["apply", "-h"], ["update", "--help"]])
def test_help(args, capsys):
    assert main(args) == 0
    assert capsys.readouterr().out.startswith("Usage: templates")


@pytest.mark.parametrize(
    "args", [[], ["other"], ["update", "--template", "one"], ["apply", "a", "b"]]
)
def test_wrong_usage(args, capsys):
    assert main(args) == 2
    assert "Usage: templates" in capsys.readouterr().err


def test_missing_registry(tmp_path, capsys):
    missing = tmp_path / "missing.toml"
    assert main(["update", str(tmp_path), "--registry", str(missing)]) == 2
    assert "does not exist" in capsys.readouterr().err


def test_uses_the_current_directory(workspace, monkeypatch):
    workspace.project.mkdir()
    monkeypatch.chdir(workspace.project)
    args = ["--registry", str(workspace.registry), "--defaults", "--template", "one"]
    assert main(["apply", *args]) == 0
    assert (workspace.project / "one.txt").exists()
