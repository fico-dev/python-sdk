# Contributing

The SDK is one [maturin](https://www.maturin.rs) project with two parts:

- `src/`: the Rust bridge, the crate `fico-sdk-python`, which maturin builds
  into the extension module `fico_sdk._core`. It binds the FICO® Rust SDK,
  `fico-sdk`, with [PyO3](https://pyo3.rs).
- `python/fico_sdk/`: the Python package, which wraps `_core`.

The design, and the rules every change follows, are in
[`plans/01-python-sdk-design.md`](plans/01-python-sdk-design.md).

## Prerequisites

Install these tools before setting up the project. `just setup` needs `just`
to run; it then checks for the other tools and stops if any is missing.

- [Rust](https://www.rust-lang.org/tools/install), via `rustup`. `just setup`
  installs the exact toolchain pinned in `rust-toolchain.toml`.
- [`just`](https://github.com/casey/just): `cargo install --locked just@1.58.0`.
- [`uv`](https://docs.astral.sh/uv/). It installs the Python of
  `.python-version` (3.11, the oldest one the SDK supports) and the dev tools
  pinned in `pyproject.toml` and `uv.lock`: `maturin`, `pytest`, `ruff`,
  `mypy`, `numpydoc` and `pre-commit`. On a FICO® Corporate machine, also let
  `uv` use the company's TLS certificates (consider adding this to your shell
  profile):

  ```bash
  export UV_SYSTEM_CERTS=true
  ```

- `git`.
- A C compiler: the Rust SDK's TLS stack builds `aws-lc-sys`. On macOS, Xcode's
  command line tools (`xcode-select --install`); on Debian or Ubuntu,
  `build-essential`; on Windows, the MSVC build tools.

## Setup

Set up the project. Safe to run any number of times:

```bash
just setup
```

It installs the pinned Rust toolchain, fetches the Rust dependencies, and
creates `.venv` with the Python dependencies and the dev tools. Then build
the SDK into `.venv`:

```bash
just develop
```

`uv` manages `.venv` but never builds the SDK: `just develop` does, with
`maturin develop`, and `just test` and `just typecheck` run it first. After
changing Rust code, run `just develop` again (or any recipe that runs it);
changes to Python files need no rebuild, since the install is editable.

## Common tasks

```bash
just develop      # maturin develop: builds the bridge into .venv, editable
just build        # maturin build --release: the optimized wheel, into target/wheels/
just test         # just develop, then pytest, doctests included; extra arguments go to pytest
just fmt          # cargo fmt and ruff format (rewrite files)
just fmt-check    # cargo fmt --check and ruff format --check
just lint         # cargo clippy, ruff check and numpydoc lint
just typecheck    # just develop, then mypy --strict and stubtest
```

Run a single test, or any tool, in the venv with `uv run`:

```bash
just test tests/test_version.py -q
uv run python -c "import fico_sdk; print(fico_sdk.RUST_SDK_VERSION)"
```

## Style

Python (plan §5.10):

- Every public module, class, function, method and constant has a numpy-style
  docstring, enforced by `ruff check` (the `D` rules, `convention = "numpy"`)
  and `numpydoc lint`. A function or method documents every parameter, its
  return and every exception it can raise, and has a short example, with
  keyword arguments, unless that would be complicated. Examples are doctests,
  which `just test` runs.
- Every function and method, private ones and tests included, has a type for
  each parameter and its return, `-> None` included, enforced by ruff's `ANN`
  rules and `mypy --strict`.
- `python/fico_sdk/_core.pyi` types every binding of the bridge; `stubtest`
  checks it against the built module.
- `ruff format`, with lines of at most 120 characters.

Rust:

- Follow standard Rust idioms and `rustfmt` defaults.
- Public items must have doc comments (`///` or `//!`), enforced by the
  `missing_docs` lint in `Cargo.toml`.
- A public function that returns a `Result` has an `# Errors` section, and one
  that can panic a `# Panics` section, enforced by clippy's
  `missing_errors_doc` and `missing_panics_doc` lints in `Cargo.toml`.
- No `unsafe` code, enforced for all targets by `unsafe_code = "forbid"` in
  `Cargo.toml`.

Both:

- The SDK holds no product logic: every API call, validation, default and
  transformation is the Rust SDK's (plan §3, R1). It never writes to stdout or
  stderr (R7).
- `Cargo.lock` and `uv.lock` are committed.
