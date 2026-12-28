import pytest

from composer.registry import (
    DEFAULT_REGISTRY,
    github_repo,
    load_registry,
    normalize_url,
)


@pytest.mark.parametrize(
    "url",
    [
        "gh:Owner/repo",
        "gh:owner/repo.git",
        "https://github.com/owner/repo",
        "https://github.com/owner/repo.git",
        "https://github.com/owner/repo/",
        "git+https://github.com/owner/repo",
        "git@github.com:owner/repo.git",
        "ssh://git@github.com/owner/repo.git",
    ],
)
def test_github_notations_are_equal(url):
    assert normalize_url(url) == "github.com/owner/repo"


def test_other_repositories_differ():
    assert normalize_url("gh:owner/repo") != normalize_url("gh:owner/other")
    assert normalize_url("/tmp/repo") == "/tmp/repo"


def test_shipped_list_is_valid():
    templates = load_registry()
    questions = [template.question for template in templates]
    assert questions == ["base", "base", "base", "base", "base", "agents", "docs"]


def test_readme_lists_the_templates():
    rows = [
        f"| [{t.name}](https://github.com/{github_repo(t.url)}) | {t.description} |"
        for t in load_registry()
    ]
    readme = (DEFAULT_REGISTRY.parent / "README.md").read_text()
    listed = [line for line in readme.splitlines() if line.startswith("| [template-")]
    assert listed == rows


def test_duplicate_answers_file_is_rejected(tmp_path):
    entry = '[[template]]\nname = "{}"\ndescription = ""\nurl = ""\nanswers_file = "a"'
    registry = tmp_path / "templates.toml"
    registry.write_text(entry.format("x") + "\n" + entry.format("y"))
    with pytest.raises(ValueError, match="answers_file"):
        load_registry(registry)


@pytest.mark.parametrize(
    ("questions", "message"),
    [
        (["base", "other"], "unknown question: other"),
        (["agents", "base"], "sort the templates"),
        (["agents", "agents"], "only one"),
    ],
)
def test_wrong_questions_are_rejected(tmp_path, questions, message):
    registry = tmp_path / "templates.toml"
    registry.write_text(
        "".join(
            f'[[template]]\nname = "{i}"\ndescription = ""\nurl = ""\n'
            f'answers_file = "{i}"\nquestion = "{question}"\n'
            for i, question in enumerate(questions)
        )
    )
    with pytest.raises(ValueError, match=message):
        load_registry(registry)
