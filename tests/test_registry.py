import pytest

from composer.registry import load_registry, normalize_url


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
    assert templates[-1].name == "template-agents"
    assert [t.name for t in templates if not t.ready] == ["template-zephyr"]


def test_duplicate_answers_file_is_rejected(tmp_path):
    entry = '[[template]]\nname = "{}"\ndescription = ""\nurl = ""\nanswers_file = "a"'
    registry = tmp_path / "templates.toml"
    registry.write_text(entry.format("x") + "\n" + entry.format("y"))
    with pytest.raises(ValueError, match="answers_file"):
        load_registry(registry)
