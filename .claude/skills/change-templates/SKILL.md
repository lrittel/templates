---
name: change-templates
description: Change one or more template repositories in clones/ and commit there. Use when asked to fix or edit a template, or to apply proposals from review-templates.
---

# Change templates

Each directory in `clones/` is its own repository. Address it with `git -C clones/<name>` and stay in the root of this repository. A template's own `CLAUDE.md` takes precedence over the rules here: read it first.

## 1. Prepare each affected clone

1. Run `just clone`, which updates `main` and checks it out. If it leaves a clone untouched because of local changes, ask the user what to do with them.
2. Check the identity: `git -C clones/<name> var GIT_AUTHOR_IDENT`. `just clone` copies it from this checkout. If the check fails, or `just clone` warned about a different identity, ask the user.
3. Create a branch from `main`, named after the change, such as `validate-project-name`. Use the same name in every template that gets the same change. For unreleased work, such as the `template-zephyr` rework, branch from its rework branch instead.

`main` in a clone only ever follows `origin/main`: with a commit of its own, `just clone` can't fast-forward it any more. `just clone` also switches a clean clone back to `main`, so switch to your branch again after running it.

## 2. Change and test

1. Make the change. When a rule is shared by several templates, such as a validator, use the same text in all of them.
2. Run the template's own tests, usually `just run-tests` in its directory. Name the tests you couldn't run, and why.
3. Test through the composer, with a list that points to the clones:

   ```shell
   sed -e "s|gh:lrittel/|$PWD/clones/|" -e '/^ready = false$/d' templates.toml > "$TMPDIR/templates.toml"
   ```

   Pass it with `--registry "$TMPDIR/templates.toml"`. Copier uses whatever the clone has checked out, including uncommitted changes. So with the clone on `main`, `just run apply` to a temporary project; then switch the clone to your branch and `just run update` that project. This tests what existing projects will go through. Also apply the branch to a new project.

## 3. Commit

- One commit per finding and repository. The reason goes in the body.
- Follow the subject style of the repository's `git log`: some use `feat:` and `fix:`, `template-agents` doesn't.
- If existing projects have to do something after an update, add a paragraph starting with `Migration:` before the trailers, saying what. Stricter validators need one: a recorded answer that breaks the new rule makes `copier update --defaults` fail until a valid value is passed with `--data`.
- Stage files by name.

## 4. Finish

1. Report per repository: branch, commits, test results, and migrations.
2. `tests/test_real_templates.py` uses the templates' `main` on GitHub. If this repository depends on a change, such as a new question name, say that its commit has to wait until the template's branch is merged.
3. **Ask whether to open pull requests,** naming each repository and branch, so that the user can pick some of them. Nothing is pushed before the answer.
4. For each one the user picks, push the branch (`git -C clones/<name> push --set-upstream origin <branch>`) and open the pull request against the branch it started from (`gh pr create --repo lrittel/<name> --head <branch> --base <base>`, with `--title` and `--body`). Both need to run outside the sandbox. The body gives the reason, the test results and any migration, and links the pull requests in other templates that belong to the same change.
5. Give the user the links. Merging is up to them.
