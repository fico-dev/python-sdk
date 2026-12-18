default:
    @just --list

# The bridge's cargo features for `develop`, and so for `test` and
# `typecheck`, on top of `testing`: `just features=abi3t test` builds for the
# free-threaded CPython. Empty, the build uses `abi3`, as pyproject.toml's.
features := ""

setup:
    bash scripts/setup.sh

# Builds the bridge into .venv and installs fico_sdk there, editable, with
# the `testing` feature's helpers (`fico_sdk._core._testing`), which the
# wheels leave out
develop:
    uv run --locked maturin develop --uv --locked --quiet --features testing,{{ if features == "" { "abi3" } else { features } }}

# The optimized wheel, as users get it, into target/wheels/
build:
    uv run --locked maturin build --locked --release

# Builds into .venv, then runs the tests and doctests; extra arguments go to pytest, such as `-q`
test *args: develop
    uv run --locked pytest {{args}}

fmt:
    cargo fmt
    uv run --locked ruff format

fmt-check:
    cargo fmt --check
    uv run --locked ruff format --check

lint:
    cargo clippy --all-targets --features abi3,testing -- -D warnings
    uv run --locked ruff check
    uv run --locked numpydoc lint $(find python -name '*.py' | sort)

# mypy --strict, and stubtest, which checks _core.pyi against the built module
typecheck: develop
    uv run --locked mypy
    uv run --locked python -m mypy.stubtest fico_sdk._core

deny:
    cargo deny --locked check

# Checks the workflows and the Dependabot config for security issues. With a
# GitHub token, from `GH_TOKEN` or `gh`, it also runs the audits that ask
# GitHub, such as for impostor commits; without one, only the offline audits.
zizmor:
    #!/usr/bin/env bash
    set -euo pipefail
    if [ -z "${GH_TOKEN:-}" ] && token=$(gh auth token 2>/dev/null); then
        export GH_TOKEN="$token"
    fi
    uv run --locked zizmor --no-progress .

clean:
    cargo clean

clean-stale:
    bash scripts/clean.sh

hooks:
    uv run --locked pre-commit run --all-files --hook-stage pre-push

verify: fmt-check lint typecheck build test deny zizmor
