"""Layers the real templates from GitHub, including their tasks."""

import pytest
from conftest import commits, git

from composer.cli import main

pytestmark = pytest.mark.network


def test_python_with_agents(tmp_path):
    project = tmp_path / "project"
    args = ["apply", str(project), "--defaults"]
    args += ["--template", "template-python", "--template", "template-agents"]
    args += ["--data", "project_name=layered", "--data", "github_repo=example/layered"]
    assert main(args) == 0
    expected = ["chore: apply template-python", "chore: apply template-agents"]
    assert commits(project) == expected
    assert (project / "pyproject.toml").exists()
    assert (project / ".claude/rules/agent-workflow.md").exists()

    assert main(["update", str(project), "--defaults"]) == 0
    assert git(project, "status", "--porcelain") == ""
