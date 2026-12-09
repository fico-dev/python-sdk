default:
    @just --list

setup:
    bash scripts/setup.sh

# Builds the bridge into .venv and installs fico_sdk there, editable
develop:
    uv run --locked maturin develop --uv --locked --quiet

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
    cargo clippy --all-targets --features abi3 -- -D warnings
    uv run --locked ruff check
    uv run --locked numpydoc lint $(find python -name '*.py' | sort)

# mypy --strict, and stubtest, which checks _core.pyi against the built module
typecheck: develop
    uv run --locked mypy
    uv run --locked python -m mypy.stubtest fico_sdk._core
