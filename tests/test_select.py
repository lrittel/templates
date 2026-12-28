"""The questions that select the templates."""

import pytest
from conftest import Terminal

from composer.cli import select_templates
from composer.registry import Template

QUESTIONS = {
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
    return [template.name for template in select_templates(templates, set(applied))]


DOWN, ENTER = Terminal.DOWN, Terminal.ENTER


@pytest.mark.parametrize(
    ("keys", "expected"),
    [
        ([DOWN, ENTER, "y", " ", DOWN, " ", ENTER], ["zephyr", "agents", "docs", "ci"]),
        ([ENTER, "n", DOWN, " ", ENTER], ["python", "ci"]),
        ([DOWN, DOWN, ENTER, ENTER, " ", ENTER], ["docs"]),
        ([DOWN, DOWN, ENTER, "n", ENTER], []),
    ],
)
def test_selects_what_was_answered(terminal, keys, expected):
    terminal.press(*keys)
    assert select() == expected


def test_asks_in_order(terminal):
    terminal.press(ENTER, "n", ENTER)
    select()
    # Shows only the answered prompts: the keys are there before the first drawing.
    questions = (
        "base template:",
        "python (The python",
        "agent workflows?",
        "additional",
    )
    positions = [terminal.text.index(question) for question in questions]
    assert positions == sorted(positions)


def test_leaves_out_what_is_applied(terminal):
    # With a base template, no other one is offered. The first choice left is `ci`.
    terminal.press(" ", ENTER)
    assert select(applied=["python", "agents", "docs"]) == ["ci"]
    assert "base template" not in terminal.text
    assert "agent workflows" not in terminal.text


def test_leaves_out_questions_without_templates(terminal):
    terminal.press(ENTER)
    assert select(templates=TEMPLATES[:2]) == ["python"]
    assert "agent workflows" not in terminal.text
    assert "additional" not in terminal.text
