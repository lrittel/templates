"""The questions that select the templates."""

import pytest
from conftest import answer

from composer.cli import ComposerError, select_templates
from composer.registry import Template

QUESTIONS = {
    "flake": "nix-flake",
    "python": "base",
    "zephyr": "base",
    "agents": "agents",
    "docs": "additional",
    "ci": "additional",
}
TEMPLATES = [
    Template(name, f"The {name} template", f"gh:me/{name}", f"{name}.yml", question)
    for name, question in QUESTIONS.items()
]


def select(applied=(), templates=TEMPLATES):
    selected, copier_args = select_templates(templates, set(applied))
    return [template.name for template in selected], copier_args


FLAKE = ["--data", "use_nix_flake=true"]
NO_FLAKE = ["--data", "use_nix_flake=false"]


@pytest.mark.parametrize(
    ("answers", "expected", "copier_args"),
    [
        (["y", "2", "y", "2 1"], ["zephyr", "agents", "docs", "ci"], FLAKE),
        (["n", "1", "n", "2"], ["python", "ci"], NO_FLAKE),
        (["y", "3", "y", ""], ["flake", "agents"], []),
        (["n", "3", "n", "1,2"], ["docs", "ci"], []),
        (["", "", "", ""], [], []),
        (["n", "none", "n", "none"], [], []),
    ],
)
def test_selects_what_was_answered(monkeypatch, answers, expected, copier_args):
    prompts = answer(monkeypatch, *answers)
    assert select() == (expected, copier_args)
    assert len(prompts) == 4


def test_shows_the_choices(monkeypatch, capsys):
    prompts = answer(monkeypatch, "", "", "", "")
    select()
    assert prompts[0].startswith("Generate a Nix flake?")
    assert prompts[2].startswith("Enable agent workflows?")
    assert capsys.readouterr().out.splitlines() == [
        "Select a base template:",
        "  1) python (The python template)",
        "  2) zephyr (The zephyr template)",
        "  3) None",
        "Select additional templates:",
        "  1) docs (The docs template)",
        "  2) ci (The ci template)",
    ]


def test_asks_again_after_an_invalid_answer(monkeypatch):
    answers = ["maybe", "y", "0", "4", "x", "1", "n", "1 3", "a", "1"]
    prompts = answer(monkeypatch, *answers)
    assert select() == (["python", "docs"], FLAKE)
    assert len(prompts) == len(answers)


def test_leaves_out_what_is_applied(monkeypatch):
    # With a base template, neither another one nor the flake is offered.
    prompts = answer(monkeypatch, "1")
    assert select(applied=["python", "agents", "docs"]) == (["ci"], [])
    assert len(prompts) == 1


def test_leaves_out_questions_without_templates(monkeypatch):
    prompts = answer(monkeypatch, "y")
    assert select(templates=TEMPLATES[:1]) == (["flake"], [])
    assert len(prompts) == 1


def test_needs_an_answer(monkeypatch):
    def no_input(prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", no_input)
    with pytest.raises(ComposerError, match="--template"):
        select()
