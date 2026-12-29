# templates

Applies several copier templates to one project, in a fixed order, and updates them. `README.md` covers usage; this file covers working on the script.

## Layout

- `templates.toml`: the ordered template list. Its header documents the fields.
- `composer/registry.py`: loads the list and compares template URLs.
- `composer/cli.py`: `apply` and `update`. `select_templates()` is the only place that decides how the user chooses; a template's `question` in the list decides where it is offered.
- `composer/clone.py`: `just clone`. Not part of the flake app.
- `templates.py`: entry point of the flake app. A new runtime file must be added to the `fileset` in `flake.nix`.
- `tests/`: `conftest.py` builds small templates in temporary repositories. `test_real_templates.py` uses the real ones from GitHub.
- `clones/`: ignored checkouts of the templates, each with its own repository and rules. Change them through the `change-templates` skill.

## Commands

- `just test` runs everything in parallel; `just test -m "not network"` works offline.
- `just lint` and `just format` use ruff; `just typecheck` uses ty.
- `just check` runs all three checks. Run it before you consider a change done.

## Rules

- **Templates don't know about this repository** and stay usable on their own. Fix a template in its own repository, in `clones/`.
- **The answers files are the only record** of which templates a project uses. Don't add another one.
- **Match a project's templates by `_src_path`, never by file name:** projects made without this script use `.copier-answers.yml`.
- **Questions in `SHARED_QUESTIONS` are asked once,** by the first template in the list that has them. Their names must mean the same in every template, and their validators must be the same, because an answer that a later template rejects stops the run.
- **`UPDATE_COMMAND` goes to every template as `update_command`,** a hidden question of `template-agents`. Its skill relies on `update` committing each template, stopping at conflicts, and accepting `--defaults` and `--data`.
- **Avoid overlapping files through recorded answers,** such as `data_with_base` in the list. Copier doesn't record `--skip`, `--exclude` and `--overwrite`, so every update would need them again.
- **Don't rename an `answers_file` in the list** without checking that the template doesn't rely on it.
- **Copier exits with 0 when an update leaves conflicts.** `_conflicts()` has to run before every update commit.
- **The `orchestrate` skill has a local extension:** the section "Template repositories" and the file it links. Keep both when an update of `template-agents` changes the skill.
- **Never discard a user's changes:** require a clean tree, stop on errors, and leave the cleanup to the user.

## Sandbox

- `nix` can't reach the daemon socket inside the Claude Code sandbox. Run `nix` commands outside it.
- Flakes only see files that Git tracks: `git add` new files by name before running `nix`.
