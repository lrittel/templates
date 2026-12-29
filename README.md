# templates

A helper to apply one or more of my [copier](https://copier.readthedocs.io) templates to a project, and to keep them up to date.

## Usage

The script runs without a checkout of this repository:

```shell
# Choose templates and apply them to a new or existing project.
nix run github:lrittel/templates -- apply ./my-project

# Update all templates of a project.
nix run github:lrittel/templates -- update ./my-project
```

The directory defaults to the current one. An existing project must be a Git repository without uncommitted changes.

- `apply` first asks which templates to use, then the questions of each chosen template:
  1. Which base template: a general-purpose Nix flake, Python, Rust, a web app, Zephyr, a new copier template, or none?
  2. Enable agent workflows?
  3. How should documentation be built: with Hugo, or not at all?
  4. Which additional templates? Left out while there are none.
- Run `apply` again later to add more templates. It leaves out what the project already has, and the questions about the base template and the documentation once they have a template.
- `project_name`, `github_repo` and `description` are asked only once: later templates get the answer that an earlier one recorded.
- `update` finds the project's templates through their `.copier-answers*.yml` files and asks only questions that are new.
- In projects with agent workflows, the `update-template` skill updates all templates with this script, not only `template-agents`. Projects made without the script get this with their first `update`.
- Every template gets its own commit. These commits skip the project's Git hooks.
- Git needs an author identity. Without a global one, `apply` creates the repository and stops; set `user.name` and `user.email` in it and run `apply` again.

The templates' tasks run without a confirmation (copier's `--trust`).

To run without prompts, name the templates and answer their questions:

```shell
nix run github:lrittel/templates -- apply ./my-project --defaults \
    --template template-python --template template-agents \
    --data project_name=my-project --data github_repo=me/my-project
```

`--data` is passed to every template, so layers can share an answer.

### Conflicts

If an update causes conflicts, `update` stops before committing and lists the files. Resolve and commit them, then run `update` again: it continues with the remaining templates.

### Known limitation

`template-nix-flake`, `template-python`, `template-rust`, `template-webapp`, `template-zephyr` and `template-template` all generate `.envrc`, `.gitignore` and `flake.nix`, and all but the first a `README.md`. They are the base templates, so `apply` accepts only one of them per project, also with `--template`.

`template-hugo-docs` generates the same root files, and a `Justfile`, if its question `dev_environment` is answered with yes, the default. In a project with a base template, `apply` answers no instead of asking (`data_with_base` in the template list); connect the site as the template's message after `apply` describes. This only works in that order: if the project already has `template-hugo-docs` with its own environment, adding a base template still clashes.

In a project with `template-webapp`, `just check` fails if `template-agents` or `template-hugo-docs` is added: Prettier checks all of `docs/` and the Markdown files in the root, which these templates don't format with it.

## The template list

[`templates.toml`](templates.toml) lists the available templates. Its order is the order in which they are applied and updated, and follows the questions of `apply`.

| Template | Description |
|---|---|
| [template-nix-flake](https://github.com/lrittel/template-nix-flake) | General-purpose Nix flake |
| [template-python](https://github.com/lrittel/template-python) | Python project |
| [template-rust](https://github.com/lrittel/template-rust) | Rust program or library |
| [template-webapp](https://github.com/lrittel/template-webapp) | Web app with a FastAPI backend and a React frontend |
| [template-zephyr](https://github.com/lrittel/template-zephyr) | Embedded project based on the Zephyr RTOS |
| [template-template](https://github.com/lrittel/template-template) | Repository for a new copier template |
| [template-agents](https://github.com/lrittel/template-agents) | Agent-based workflow for Claude Code |
| [template-hugo-docs](https://github.com/lrittel/template-hugo-docs) | Documentation site built with Hugo |

`just clone` clones all listed templates into `clones/` (ignored by Git), or updates existing clones to the latest `main`. Clones with local changes are left untouched. If this checkout has its own Git identity (`user.name`, `user.email`, `user.signingKey`), the clones get it too; a clone with a different one keeps it, with a warning.

## Development

`direnv allow` or `nix develop` provides the tools.

| Command | Purpose |
|---|---|
| `just run apply ../my-project` | Run the script from the working tree |
| `just check` | Run all checks: `lint`, `typecheck` and `test` |
| `just test` | Run all tests; `just test -m "not network"` skips the real templates |
| `just lint`, `just format` | Check or fix the style |
| `just typecheck` | Check the types with ty |
