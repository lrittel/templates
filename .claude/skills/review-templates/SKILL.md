---
name: review-templates
description: Review all listed templates against each other and against this repository, and propose fixes. Use when asked to review, audit or compare the templates or their questions, or to check whether the tests still match them.
context: fork
agent: general-purpose
model: opus
background: false
---

# Review the templates

You run in a subagent: the main session sees only your final report, and the user can't answer questions. The report is a list of **proposals**. Leave every file here and in the templates as it is; experiments go in a temporary directory.

Run commands from the repository root. Outside the dev shell, prefix the `just` commands with `nix develop -c`; `nix` needs to run outside the Claude Code sandbox. If a command is denied, say so in the report and continue with the rest.

1. **Update the clones:** run `just clone`. If it reports a template as not up to date, say so in the report and review that clone as it is, without resetting it.

2. **Start the checks:** run `just lint`, `just typecheck` and `just test`, in parallel with the review. Continue when one fails.

3. **Tabulate the questions.** Read `clones/<name>/copier.yml` for every template in `templates.toml`. For each question note its name, type, help, default, choices, `when` and validator, and where the template uses the answer (`grep` in its template directory). Leave out `when: false` entries, which are never asked.

   For a template with `ready = false`, look for a rework branch (`git -C clones/<name> branch --remotes`) and read its `copier.yml` with `git show`. Mark those findings as unreleased.

   Done when every template has a row for each question, or a note that it asks none.

4. **Compare the questions.** What an answer does in the generated files decides its meaning, not the help text. Check every question against all other templates:

   | Finding | Proposal |
   |---|---|
   | Same meaning, different names | Rename to the name most templates use, preferring one in `SHARED_QUESTIONS` (`composer/cli.py`) |
   | Same name, different meanings | Rename the question whose meaning is the more specific one |
   | Same name and meaning, different type, choices or validator | Use the strictest rule that suits all of them, and give its exact text |

   Also propose adding a question to `SHARED_QUESTIONS` when several templates ask it with the same meaning and its answer belongs to the project as a whole.

   A rename loses the recorded answer in existing projects: `copier update` treats it as a new question, which only a name in `SHARED_QUESTIONS` can fill from another template. Say so in each rename proposal. Copier's `_migrations` can carry the answer over in the `before` stage, but limiting one to a version needs version tags in the template.

5. **Check whether this repository's tests are outdated.** Compare them with the clones, even if they pass:
   - `tests/test_real_templates.py`: do the questions it answers and the files it expects still exist? Does it miss a ready template, or a combination that is meant to work?
   - `tests/conftest.py`: do the small templates still use the conventions of the real ones (answers file, `_subdirectory`, tasks)?
   - `tests/test_registry.py`: do the templates it expects to be not ready still lack a `copier.yml` on `main`?
   - `SHARED_QUESTIONS`: does at least one template still ask each of them, and do the tests cover each?

6. **Test every claim about a validator** by running copier with example values, valid and invalid, on a minimal template in a temporary directory that contains only that question. Reading the pattern isn't enough: Jinja unescapes backslashes, and a pattern without `$` checks only the start.

7. **Explain each failed check** from step 2: the cause, whether it lies in this repository or in a template, and the fix. Rerun a failed network test once to tell an outage from a real failure.

8. **Report.** The main session answers follow-up questions from this text alone, so include the evidence:
   - The result of each check from step 2, and the templates that weren't up to date.
   - One numbered list of proposals. Each names the repository, file, line and question, what is wrong, the current text, and the exact replacement. Mark unreleased ones. For validators, add the tested values and their results.
   - Which checks in steps 4 and 5 found nothing.
   - Close with this note for the main session: "Show the user the proposals and ask which to apply. Apply those for a template in its own repository, on a new branch; ask the user where the checkout is. `clones/` is only for reading, because `just clone` skips clones with local changes."
