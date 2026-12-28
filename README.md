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
  1. Generate a Nix flake? With a base template, the answer goes to its own `use_nix_flake` question; without one, `template-nix-devshell` is applied. `template-template` always generates a flake.
  2. Which base template: Python, Zephyr, a new copier template, or none?
  3. Enable agent workflows?
  4. Which additional templates? Left out while there are none.
- Run `apply` again later to add more templates. It leaves out what the project already has, and once there is a base template, the first two questions.
- `project_name`, `github_repo` and `description` are asked only once: later templates get the answer that an earlier one recorded.
- `update` finds the project's templates through their `.copier-answers*.yml` files and asks only questions that are new.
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

`template-nix-devshell`, `template-python`, `template-zephyr` and `template-template` all generate `README.md`, `.envrc` and `flake.nix`. One run of `apply` with its questions selects only one of them. If you combine them, with `--template` or by adding a base template to `template-nix-devshell` later, copier asks for each of these files whether to overwrite it, and later updates are likely to conflict.

## The template list

[`templates.toml`](templates.toml) lists the available templates. Its order is the order in which they are applied and updated, and follows the questions of `apply`.

| Template | Description |
|---|---|
| [template-nix-devshell](https://github.com/lrittel/template-nix-devshell) | Nix development shell |
| [template-python](https://github.com/lrittel/template-python) | Python project |
| [template-zephyr](https://github.com/lrittel/template-zephyr) | Embedded project based on the Zephyr RTOS |
| [template-template](https://github.com/lrittel/template-template) | Repository for a new copier template |
| [template-agents](https://github.com/lrittel/template-agents) | Agent-based workflow for Claude Code |

`just clone` clones all listed templates into `clones/` (ignored by Git), or updates existing clones to the latest `main`. Clones with local changes are left untouched. If this checkout has its own Git identity (`user.name`, `user.email`, `user.signingKey`), the clones get it too; a clone with a different one keeps it, with a warning.

## Development

`direnv allow` or `nix develop` provides the tools.

| Command | Purpose |
|---|---|
| `just run apply ../my-project` | Run the script from the working tree |
| `just test` | Run all tests; `just test -m "not network"` skips the real templates |
| `just lint`, `just format` | Check or fix the style |
| `just typecheck` | Check the types with ty |
