from conftest import commit_files, commits, git

from composer.cli import UPDATE_COMMAND


def edit(workspace, name, old, new):
    path = workspace.project / f"{name}.txt"
    content = path.read_text()
    assert old in content
    commit_files(
        workspace.project, {path.name: content.replace(old, new)}, "Local edit"
    )


def test_updates_in_list_order_and_keeps_local_edits(workspace):
    workspace.apply("one", "two")
    edit(workspace, "one", "last", "local")
    workspace.change_template("one", "a\n", "upstream\n")
    workspace.change_template("two", "a\n", "upstream\n")
    assert workspace.run("update", "--defaults") == 0
    assert commits(workspace.project)[-2:] == ["chore: update one", "chore: update two"]
    content = (workspace.project / "one.txt").read_text()
    assert "upstream\n" in content and "local\n" in content


def test_unchanged_templates_get_no_commit(workspace):
    workspace.apply("one", "two")
    before = commits(workspace.project)
    assert workspace.run("update", "--defaults") == 0
    assert commits(workspace.project) == before


def test_keeps_recorded_answers(workspace):
    args = ["--template", "one", "--data", "project_name=mine", "--defaults"]
    assert workspace.run("apply", *args) == 0
    workspace.change_template("one", "a\n", "upstream\n")
    # Without --defaults: answered questions must not be asked again.
    assert workspace.run("update") == 0
    assert (workspace.project / "one.txt").read_text().startswith("mine\nupstream\n")


def test_shares_answers_to_new_questions_only(workspace):
    workspace.set_questions("one", project_name="one", github_repo="me/one")
    workspace.apply("one")
    args = ["--defaults", "--template", "two", "--data", "project_name=two"]
    assert workspace.run("apply", *args) == 0
    workspace.set_questions("two", project_name="", github_repo="")
    assert workspace.run("update") == 0
    answers = workspace.answers("two")
    assert answers["project_name"] == "two"
    assert answers["github_repo"] == "me/one"


def test_records_the_update_command_where_a_template_has_the_question(workspace):
    workspace.apply("one", "two")
    assert "update_command" not in workspace.answers("one")
    # Like in template-agents: only asked, and so recorded, once it has a value.
    questions = (
        "update_command:\n  type: str\n  default: ''\n"
        "  when: \"{{ update_command is defined and update_command != '' }}\"\n"
    )
    commit_files(
        workspace.template("one"),
        {"copier.yml": f"_subdirectory: template\n{questions}"},
        "Add the hidden question",
    )
    # Projects from before the question get the command with their next update.
    assert workspace.run("update") == 0
    assert workspace.answers("one")["update_command"] == UPDATE_COMMAND
    assert "update_command" not in workspace.answers("two")


def test_stops_at_conflicts_and_resumes(workspace, capsys):
    workspace.apply("one", "two")
    edit(workspace, "one", "a\n", "local\n")
    workspace.change_template("one", "a\n", "upstream\n")
    workspace.change_template("two", "a\n", "upstream\n")
    before = commits(workspace.project)

    assert workspace.run("update", "--defaults") == 1
    assert "conflicts in:\n  one.txt" in capsys.readouterr().err
    assert commits(workspace.project) == before
    assert "upstream" not in (workspace.project / "two.txt").read_text()

    resolved = "unnamed\nmerged\nb\nc\nd\ne\nf\nlast\n"
    commit_files(workspace.project, {"one.txt": resolved}, "Resolve")
    assert workspace.run("update", "--defaults") == 0
    assert (workspace.project / "one.txt").read_text() == resolved
    assert commits(workspace.project)[len(before) :] == ["Resolve", "chore: update two"]


def test_finds_conflicts_that_a_task_staged(workspace, monkeypatch):
    from composer import cli

    workspace.apply("one")
    edit(workspace, "one", "a\n", "local\n")
    workspace.change_template("one", "a\n", "upstream\n")
    run_copier = cli._copier

    def copier_and_stage(project, *args):
        run_copier(project, *args)
        git(project, "add", "--all")

    monkeypatch.setattr(cli, "_copier", copier_and_stage)
    assert workspace.run("update", "--defaults") == 1


def test_recognizes_default_answers_file(workspace):
    workspace.apply("one")
    git(workspace.project, "mv", ".copier-answers.one.yml", ".copier-answers.yml")
    git(workspace.project, "commit", "--quiet", "--message", "Rename")
    workspace.change_template("one", "a\n", "upstream\n")
    assert workspace.run("update", "--defaults") == 0
    assert "upstream" in (workspace.project / "one.txt").read_text()
    assert not (workspace.project / ".copier-answers.one.yml").exists()


def test_skips_unlisted_template(workspace, capsys):
    workspace.apply("one")
    commit_files(
        workspace.project,
        {".copier-answers.other.yml": "_src_path: gh:someone/else\n"},
        "Other",
    )
    assert workspace.run("update", "--defaults") == 0
    assert "Skipping .copier-answers.other.yml" in capsys.readouterr().err


def test_refuses_dirty_project(workspace, capsys):
    workspace.apply("one")
    (workspace.project / "one.txt").write_text("")
    assert workspace.run("update") == 1
    assert "uncommitted changes" in capsys.readouterr().err


def test_refuses_project_without_templates(workspace, capsys):
    workspace.project.mkdir()
    git(workspace.project, "init", "--quiet")
    assert workspace.run("update") == 1
    assert "none of the listed templates" in capsys.readouterr().err
