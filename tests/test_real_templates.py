"""Layers the real templates from GitHub, including their tasks."""

import pytest
import yaml
from conftest import commits, git

from composer.cli import main

pytestmark = pytest.mark.network


def apply(project, *args):
    return main(["apply", str(project), "--defaults", *args])


@pytest.mark.parametrize(
    ("base", "expected_file"),
    [
        ("template-nix-flake", "flake.lock"),
        ("template-python", "pyproject.toml"),
        ("template-rust", "Cargo.toml"),
        ("template-webapp", "backend/pyproject.toml"),
        ("template-zephyr", "manifest/west.yml"),
        ("template-template", "copier.yml"),
    ],
)
def test_base_with_agents(tmp_path, base, expected_file):
    project = tmp_path / "project"
    args = ["--template", base, "--template", "template-agents"]
    args += ["--data", "project_name=layered", "--data", "github_repo=example/layered"]
    args += ["--data", "title=Layered", "--data", "zephyr_board=nucleo_l476rg"]
    assert apply(project, *args) == 0
    expected = [f"chore: apply {base}", "chore: apply template-agents"]
    assert commits(project) == expected
    assert (project / expected_file).exists()
    assert (project / ".claude/rules/agent-workflow.md").exists()

    assert main(["update", str(project), "--defaults"]) == 0
    assert git(project, "status", "--porcelain") == ""


def test_agents_alone(tmp_path):
    project = tmp_path / "project"
    args = ["--template", "template-agents", "--data", "project_name=alone"]
    args += ["--data", "github_repo=example/alone"]
    assert apply(project, *args) == 0
    assert commits(project) == ["chore: apply template-agents"]

    assert main(["update", str(project), "--defaults"]) == 0
    assert git(project, "status", "--porcelain") == ""


def test_docs_alone(tmp_path):
    project = tmp_path / "project"
    args = ["--template", "template-hugo-docs", "--data", "project_name=alone"]
    assert apply(project, *args) == 0
    assert commits(project) == ["chore: apply template-hugo-docs"]
    assert (project / "docs/hugo.yaml").exists()
    assert (project / "flake.nix").exists()

    assert main(["update", str(project), "--defaults"]) == 0
    assert git(project, "status", "--porcelain") == ""


def test_docs_with_base_and_agents(tmp_path):
    project = tmp_path / "project"
    names = ["template-python", "template-agents", "template-hugo-docs"]
    args = [arg for name in names for arg in ("--template", name)]
    args += ["--data", "project_name=layered", "--data", "github_repo=example/layered"]
    # Its files would clash with those of template-python.
    args += ["--data", "dev_environment=false"]
    assert apply(project, *args) == 0
    assert commits(project) == [f"chore: apply {name}" for name in names]
    assert (project / "docs/hugo.yaml").exists()
    answers = yaml.safe_load((project / ".copier-answers.docs.yml").read_text())
    assert answers["project_name"] == "layered"
    assert answers["github_repo"] == "example/layered"

    assert main(["update", str(project), "--defaults"]) == 0
    assert git(project, "status", "--porcelain") == ""


def test_github_repo_is_shared(tmp_path):
    project = tmp_path / "project"
    args = ["--template", "template-template", "--data", "title=Shared"]
    assert apply(project, *args, "--data", "github_repo=example/shared") == 0
    # Without a github_repo of its own, template-agents gets template-template's.
    args = ["--template", "template-agents", "--data", "project_name=shared-name"]
    assert apply(project, *args) == 0
    answers = yaml.safe_load((project / ".copier-answers.agents.yml").read_text())
    assert answers["github_repo"] == "example/shared"


def test_project_name_is_shared(tmp_path):
    project = tmp_path / "project"
    args = ["--template", "template-python", "--data", "project_name=shared-name"]
    assert apply(project, *args) == 0
    # Without a project_name of its own, template-agents gets template-python's.
    args = ["--template", "template-agents", "--data", "github_repo=example/shared"]
    assert apply(project, *args) == 0
    answers = yaml.safe_load((project / ".copier-answers.agents.yml").read_text())
    assert answers["project_name"] == "shared-name"
