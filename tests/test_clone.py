import pytest
from conftest import commit_files, git

from composer import clone
from composer.registry import Template


@pytest.fixture
def source(tmp_path, git_config):
    """A repository that Git finds at https://github.com/owner/repo.git."""
    repository = tmp_path / "github" / "owner" / "repo.git"
    repository.mkdir(parents=True)
    git(repository, "init", "--quiet")
    commit_files(repository, {"file.txt": "1"}, "Initial")
    with git_config.open("a") as file:
        file.write(f'[url "{tmp_path}/github/"]\n\tinsteadOf = https://github.com/\n')
    return repository


@pytest.fixture
def gh(tmp_path, monkeypatch):
    """Put a fake `gh` with the given script first on the PATH."""

    def install(script):
        directory = tmp_path / "bin"
        directory.mkdir()
        (directory / "gh").write_text(f"#!/bin/sh\n{script}\n")
        (directory / "gh").chmod(0o755)
        monkeypatch.setenv("PATH", str(directory), prepend=":")

    return install


@pytest.fixture
def no_gh(monkeypatch):
    monkeypatch.setattr(clone.shutil, "which", lambda _: None)


TEMPLATE = Template("repo", "", "gh:owner/repo", "answers")


def test_uses_gh(source, gh, tmp_path):
    gh(f'echo "$@" > {tmp_path}/gh.log; git clone -q {source} "$4"')
    assert clone.clone_all([TEMPLATE], tmp_path / "clones", {}) == []
    assert (tmp_path / "gh.log").read_text().startswith("repo clone owner/repo ")
    assert (tmp_path / "clones/repo/file.txt").exists()


def test_falls_back_when_gh_fails(source, gh, tmp_path):
    gh("exit 4")
    assert clone.clone_all([TEMPLATE], tmp_path / "clones", {}) == []
    assert (tmp_path / "clones/repo/file.txt").exists()


def test_updates_existing_clone_to_main(source, no_gh, tmp_path):
    clones = tmp_path / "clones"
    assert clone.clone_all([TEMPLATE], clones, {}) == []
    git(clones / "repo", "switch", "--quiet", "--create", "other")
    commit_files(source, {"file.txt": "2"}, "Change")
    assert clone.clone_all([TEMPLATE], clones, {}) == []
    assert (clones / "repo/file.txt").read_text() == "2"
    assert git(clones / "repo", "branch", "--show-current") == "main\n"


def test_leaves_dirty_clone_and_continues(source, no_gh, tmp_path):
    clones = tmp_path / "clones"
    clone.clone_all([TEMPLATE], clones, {})
    (clones / "repo/file.txt").write_text("local")
    second = Template("second", "", str(source), "answers2")
    assert clone.clone_all([TEMPLATE, second], clones, {}) == ["repo"]
    assert (clones / "repo/file.txt").read_text() == "local"
    assert (clones / "second/file.txt").exists()


def test_reports_diverged_clone(source, no_gh, tmp_path):
    clones = tmp_path / "clones"
    clone.clone_all([TEMPLATE], clones, {})
    commit_files(clones / "repo", {"file.txt": "local"}, "Local")
    commit_files(source, {"file.txt": "2"}, "Change")
    assert clone.clone_all([TEMPLATE], clones, {}) == ["repo"]
    assert (clones / "repo/file.txt").read_text() == "local"


IDENTITY = {"user.name": "Me", "user.email": "me@example.com", "user.signingKey": "A1"}


def test_copies_identity_to_new_and_existing_clones(source, no_gh, tmp_path):
    clones = tmp_path / "clones"
    clone.clone_all([TEMPLATE], clones, {})
    assert clone.read_identity(clones / "repo") == {}
    second = Template("second", "", str(source), "answers2")
    assert clone.clone_all([TEMPLATE, second], clones, IDENTITY) == []
    assert clone.read_identity(clones / "repo") == IDENTITY
    assert clone.read_identity(clones / "second") == IDENTITY


def test_completes_a_matching_identity(source, no_gh, tmp_path, capsys):
    clones = tmp_path / "clones"
    clone.clone_all([TEMPLATE], clones, {"user.name": "Me"})
    clone.clone_all([TEMPLATE], clones, IDENTITY)
    assert clone.read_identity(clones / "repo") == IDENTITY
    assert "warning" not in capsys.readouterr().err


def test_keeps_a_different_identity(source, no_gh, tmp_path, capsys):
    clones = tmp_path / "clones"
    other = {"user.email": "other@example.com"}
    clone.clone_all([TEMPLATE], clones, other)
    commit_files(source, {"file.txt": "2"}, "Change")
    assert clone.clone_all([TEMPLATE], clones, IDENTITY) == []
    assert clone.read_identity(clones / "repo") == other
    assert "warning: repo has a different Git identity (user.email)" in (
        capsys.readouterr().err
    )
    # The clone itself is still updated.
    assert (clones / "repo/file.txt").read_text() == "2"
