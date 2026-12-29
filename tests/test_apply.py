from conftest import commit_files, commits, git


def test_applies_in_list_order_with_one_commit_each(workspace):
    workspace.apply("two", "one")
    assert commits(workspace.project) == ["chore: apply one", "chore: apply two"]
    assert (workspace.project / "tasks.log").read_text() == "one\ntwo\n"
    assert (workspace.project / ".copier-answers.one.yml").exists()
    assert (workspace.project / ".copier-answers.two.yml").exists()
    assert git(workspace.project, "status", "--porcelain") == ""


def test_applies_the_selected_templates(workspace, terminal):
    terminal.press(terminal.DOWN, " ", terminal.ENTER)
    assert workspace.run("apply", "--defaults") == 0
    assert commits(workspace.project) == ["chore: apply two"]


def test_choosing_nothing_creates_nothing(workspace, terminal):
    terminal.press(terminal.ENTER)
    assert workspace.run("apply") == 0
    assert not workspace.project.exists()


def test_data_reaches_every_template(workspace):
    args = ["--defaults", "--template", "one", "--template", "two"]
    assert workspace.run("apply", *args, "--data", "project_name=shared") == 0
    for name in ("one", "two"):
        content = (workspace.project / f"{name}.txt").read_text()
        assert content.startswith("shared\n")


def test_shares_answers_between_templates(workspace):
    shared = {"project_name": "mine", "github_repo": "me/mine", "description": "a = b"}
    workspace.set_questions("one", **shared, other="first")
    workspace.set_questions("two", **dict.fromkeys(shared, "default"), other="second")
    workspace.apply("one", "two")
    answers = workspace.answers("two")
    assert {question: answers[question] for question in shared} == shared
    assert answers["other"] == "second"


def test_asks_no_shared_question_again(workspace):
    workspace.set_questions("one", project_name="mine")
    workspace.apply("one")
    # Without --defaults and a terminal, copier fails if it has to ask.
    assert workspace.run("apply", "--template", "two") == 0
    assert workspace.answers("two")["project_name"] == "mine"


def test_shares_only_what_a_template_asks(workspace):
    workspace.set_questions("one", description="text")
    workspace.apply("one", "two")
    assert "description" not in workspace.answers("two")


def test_data_wins_over_shared_answers(workspace):
    workspace.apply("one")
    args = ["--template", "two", "--data", "project_name=other"]
    assert workspace.run("apply", *args) == 0
    assert workspace.answers("two")["project_name"] == "other"


def test_adds_a_template_to_an_existing_project(workspace, terminal):
    workspace.apply("one")
    # `one` is no longer offered, so `two` is the first.
    terminal.press(" ", terminal.ENTER)
    assert workspace.run("apply", "--defaults") == 0
    assert commits(workspace.project) == ["chore: apply one", "chore: apply two"]


def test_rejects_unknown_template(workspace, capsys):
    assert workspace.run("apply", "--template", "missing") == 1
    assert "Not available: missing" in capsys.readouterr().err
    assert not workspace.project.exists()


def test_refuses_two_base_templates(workspace, capsys):
    registry = workspace.registry.read_text()
    workspace.registry.write_text(
        registry.replace("answers_file", 'question = "base"\nanswers_file')
    )
    args = ["--defaults", "--template", "one", "--template", "two"]
    assert workspace.run("apply", *args) == 1
    assert "only one base template, not one, two" in capsys.readouterr().err
    assert not workspace.project.exists()

    # Also if the project already has one.
    workspace.apply("one")
    assert workspace.run("apply", "--defaults", "--template", "two") == 1
    assert "only one base template, not one, two" in capsys.readouterr().err
    assert commits(workspace.project) == ["chore: apply one"]


def test_passes_data_with_base_only_on_top_of_a_base_template(workspace):
    workspace.set_questions("two", dev_environment="true")
    registry = workspace.registry.read_text()
    one, two = registry.split("\n\n")
    two += 'data_with_base = { dev_environment = "false" }\n'

    workspace.registry.write_text(f"{one}\n\n{two}")
    workspace.apply("one", "two")
    assert workspace.answers("two")["dev_environment"] == "true"

    workspace.registry.write_text(f'{one}\nquestion = "base"\n\n{two}')
    workspace.project = workspace.root / "with-base"
    workspace.apply("one", "two")
    assert workspace.answers("two")["dev_environment"] == "false"
    # Recorded, so an update keeps it.
    assert workspace.run("update", "--defaults") == 0
    assert workspace.answers("two")["dev_environment"] == "false"

    # The user's own answer wins.
    workspace.project = workspace.root / "own-answer"
    args = ["--template", "one", "--template", "two", "--data", "dev_environment=own"]
    assert workspace.run("apply", "--defaults", *args) == 0
    assert workspace.answers("two")["dev_environment"] == "own"


def test_refuses_dirty_project(workspace, capsys):
    workspace.apply("one")
    (workspace.project / "new.txt").write_text("")
    assert workspace.run("apply", "--template", "two") == 1
    assert "uncommitted changes" in capsys.readouterr().err


def test_refuses_directory_without_repository(workspace, capsys):
    workspace.project.mkdir()
    (workspace.project / "file.txt").write_text("")
    assert workspace.run("apply", "--template", "one") == 1
    assert "root of a Git repository" in capsys.readouterr().err
    assert not (workspace.project / ".git").exists()


def test_missing_identity_stops_before_copier(workspace, git_config, capsys):
    config = git_config.read_text()
    git_config.write_text("[user]\n\tuseConfigOnly = true\n")
    assert workspace.run("apply", "--defaults", "--template", "one") == 1
    assert "no author identity" in capsys.readouterr().err
    assert [path.name for path in workspace.project.iterdir()] == [".git"]

    git_config.write_text(config)
    workspace.apply("one")
    assert commits(workspace.project) == ["chore: apply one"]


def test_stops_when_copier_fails(workspace):
    commit_files(
        workspace.template("one"),
        {"copier.yml": "_subdirectory: template\n_tasks:\n  - exit 3\n"},
        "Break",
    )
    args = ["--defaults", "--template", "one", "--template", "two"]
    assert workspace.run("apply", *args) != 0
    assert not (workspace.project / "two.txt").exists()


def test_interrupted_question_creates_nothing(workspace, terminal, capsys):
    terminal.press(terminal.CTRL_C)
    assert workspace.run("apply") == 130
    assert "Interrupted" in capsys.readouterr().err
    assert not workspace.project.exists()


def test_questions_need_a_terminal(workspace, capsys):
    assert workspace.run("apply") == 1
    assert "Can't ask without a terminal" in capsys.readouterr().err
    assert not workspace.project.exists()
