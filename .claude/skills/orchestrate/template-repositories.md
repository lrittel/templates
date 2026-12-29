# Orchestrate the template repositories

One run covers this repository and every template repository that has the workflow. This file belongs to this repository, not to template-agents.

## Which repositories

1. Unless the argument is `plan`, run `just clone` outside the sandbox. It clones missing templates and updates the others. With `plan`, use the clones as they are, and say in the report that they may be outdated.
2. Take the templates in `templates.toml`, in order. A template takes part if `clones/<name>/.claude/skills/orchestrate/SKILL.md` exists. Skip the others, and list them as skipped in the report, with the reason: no skill, or no clone. The skill sources under `template/` in `clones/template-agents` don't count.

## Working in a clone

- **Directory:** `cd` into `clones/<name>` before the first command there, and back to the root of this repository afterwards. The tracker scripts and `gh` act on the repository of the current directory, so check it with `git rev-parse --show-toplevel` before the first tracker write in each repository.
- **Instructions:** read the clone's `CLAUDE.md`, `.claude/rules/agent-workflow.md` and `.claude/skills/orchestrate/SKILL.md`, and follow those. Its answers can differ from this repository's: another check command, another trunk, or planning docs. When a step names another skill, read that skill's file in the clone and follow it, because the Skill tool may load this repository's version.
- **Agents:** the agent types come from this repository. Start each brief with the clone's absolute path, and tell the agent to:
  - run `git rev-parse --show-toplevel` first, and stop with a **blocked** report if it prints another path,
  - read the clone's `.claude/agents/<agent>.md` and `CLAUDE.md`, which replace this repository's versions, including the check command.
- **Issue numbers** repeat across repositories: always write `<name>#<nn>` to the user.

## Order of the run

The user is asked once for all repositories, before any work starts:

1. **Survey and propose** in each repository, this one first, up to the point where its skill asks for approval or starts executing. Hold back its question.
2. **Ask once,** with the proposals grouped by repository. Then record the approvals, each in its own repository.
3. **Compute, print and execute** the stacks, one repository at a time: the templates in list order, then this repository, whose tests use the templates. A stop ends its stack only, and a repository that can't go on doesn't hold up the next one.
4. **Wrap up once:** one summary table with a *Repository* column, the skipped repositories below it, and one question about which stacks to submit. Submit each stack from its own repository.

With `plan`, do step 1 and print the stacks of every repository. Change nothing.

If an issue here depends on a change in a template, it waits until the template's PR is merged, because `tests/test_real_templates.py` uses the templates' `main` on GitHub. GitHub's blocked-by links set by `ticket.sh` stay within one repository, so list the issue under *Waiting* and name the template's issue.

"Wrapping up early" applies to the whole run: start no further repository.
