---
name: add-template
description: Add a copier template to templates.toml, or make a listed one available to projects. Use when asked to add, list, register or enable a template in this repository.
---

# Add a template

1. **Check the template's default branch.** It needs:
   - a branch named `main`, which `just clone` checks out;
   - a `copier.yml`;
   - a file named `{{ _copier_conf.answers_file }}.jinja` in its template directory, containing `{{ _copier_answers|to_nice_yaml -}}`. Without it, projects can't be updated.

   If one of the last two is missing, list the template with `ready = false` and say why in a comment. Don't change the template's repository unless asked.

2. **Choose the position** in `templates.toml`, which is the apply and update order. Generic templates come before specific ones. Templates that merge into files of others, such as `template-agents`, come last.

3. **Choose the `answers_file`.** Use the template's own `_answers_file` from `copier.yml` if it sets one, otherwise `.copier-answers.<short name>.yml`. It must be unique in the list.

4. **Compare its questions** with `SHARED_QUESTIONS` in `composer/cli.py`. A question with the same meaning should have the same name, and one with the same name must have the same meaning. Report differences.

5. **Look for clashes:** compare the generated file names with those of the other templates. Report files that more than one template generates, and update "Known limitation" in `README.md`.

6. **Verify:**
   - `just clone` fetches the template.
   - `just run apply <temporary directory> --template <name>` works, and so does `just run update <temporary directory>` after it (skip both for `ready = false`).
   - `just test` passes. `test_shipped_list_is_valid` names the templates that aren't ready, so adjust it when that changes.
