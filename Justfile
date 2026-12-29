_list:
    @just --list

# Clones every listed template into clones/, or updates the clones to the latest main, and copies this checkout's Git identity to them.
[group("templates")]
clone:
    python -m composer.clone

# Runs the script from the working tree, e.g. `just run apply ../my-project`.
[group("templates")]
[positional-arguments]
run *ARGS:
    @python templates.py "$@"

# Runs every check: style, types and tests. Needs the network.
[group("checks")]
check: lint typecheck test

# Runs the tests. Offline: `just test -m "not network"`.
[group("checks")]
[positional-arguments]
test *ARGS:
    python -m pytest "$@"

# Checks style and formatting.
[group("checks")]
lint:
    ruff check .
    ruff format --check .

# Checks the types.
[group("checks")]
typecheck:
    ty check

# Formats the Python files.
[group("checks")]
format:
    ruff format .
