---
name: add-template
description: Add a copier template to templates.toml. Use when asked to add, list or register a template in this repository.
---

# Add a template

1. **Check the template's default branch.** It needs:
   - a branch named `main`, which `just clone` checks out;
   - a `copier.yml`;
   - a file named `{{ _copier_conf.answers_file }}.jinja` in its template directory, containing `{{ _copier_answers|to_nice_yaml -}}`. Without it, projects can't be updated.

   If one of the last two is missing, don't add the template: tell the user what is missing. Don't change the template's repository unless asked.

2. **Choose the `question`** that offers the template: `base` for the main content of a project, of which it has only one, otherwise `additional`. A base template with an optional `flake.nix` has to call that question `use_nix_flake`. The header of `templates.toml` lists all values. The position in `templates.toml` is the apply and update order; the templates have to be sorted by question.

3. **Choose the `answers_file`.** Use the template's own `_answers_file` from `copier.yml` if it sets one, otherwise `.copier-answers.<short name>.yml`. It must be unique in the list.

   Then add the template to the table in `README.md`, in the same order. `test_readme_lists_the_templates` compares the two.

4. **Compare its questions** with `SHARED_QUESTIONS` in `composer/cli.py`. A question with the same meaning should have the same name, and one with the same name must have the same meaning. Report differences.

5. **Look for clashes:** compare the generated file names with those of the other templates. Report files that more than one template generates, and update "Known limitation" in `README.md`.

6. **Verify:**
   - `just clone` fetches the template.
   - `just run apply <temporary directory> --template <name>` works, and so does `just run update <temporary directory>` after it.
   - `just test` passes.
