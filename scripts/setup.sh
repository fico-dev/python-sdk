#!/usr/bin/env bash
set -e

###### README ######
# This script is meant to be executed once after a fresh clone of the repo.
# It is safe to run any number of times.

# Ensure we are operating from the root of the repository.
REPO_ROOT="$(git rev-parse --show-toplevel)"
cd "$REPO_ROOT"

# Verify that the required tools are installed on the developer's system.
# `cc` is the C compiler that the Rust SDK's TLS stack (aws-lc-sys) needs; on
# Windows, the MSVC build tools take its place.
TOOLS="rustup cargo just cargo-deny uv git"
case "$(uname -s)" in
    Linux|Darwin) TOOLS="$TOOLS cc" ;;
esac
for tool in $TOOLS; do
    echo "⚙️ Checking if '$tool' is installed..."
    if ! command -v "$tool" &> /dev/null; then
        echo "❌ Error: '$tool' is not installed or not in your PATH. See the prerequisites in CONTRIBUTING.md." >&2
        exit 1
    fi
    echo "✨ '$tool' found: $("$tool" --version 2>/dev/null | head -n 1)"
done

# Install the toolchain pinned in rust-toolchain.toml, with its components.
echo "💾 Installing the pinned Rust toolchain."
rustup toolchain install

# Fetch the Rust dependencies.
echo "💾 Fetching the Rust dependencies."
cargo fetch --locked

# Create .venv with the Python of .python-version, and sync the runtime
# dependencies and the dev tools pinned in pyproject.toml and uv.lock.
echo "💾 Syncing the Python environment."
uv sync --locked

# The pre-push hook is in the git dir that all worktrees share, and
# pre-commit hard-codes the Python that installs it. Install it from a venv in
# that dir, so it outlives the worktree that runs this script, and let a
# branch without .pre-commit-config.yaml skip it.
HOOKS_VENV="$(git rev-parse --path-format=absolute --git-common-dir)/pre-commit-venv"

# Sync pre-commit, pinned in pyproject.toml and uv.lock, into that venv.
echo "💾 Syncing pre-commit for the pre-push hooks."
UV_PROJECT_ENVIRONMENT="$HOOKS_VENV" uv sync --locked

# Set up pre-push hooks (using the pre-commit tool framework).
echo "⚙️ Setting up pre-push hooks."
UV_PROJECT_ENVIRONMENT="$HOOKS_VENV" uv run --locked pre-commit install --hook-type pre-push --allow-missing-config
echo "✨ Successfully set up pre-push hooks."

# Run the validation checks as a simulation, from .venv: the hooks' recipes
# build fico_sdk into the venv of `uv run`, which must be the worktree's.
echo "⚙️ Doing a dry-run of pre-push hooks to make sure they work."
uv run --locked pre-commit run --all-files --hook-stage pre-push
echo "✨ Successfully did a dry-run of pre-push hooks."

echo "✅ Successfully set up the project."
