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
- [`just`](https://github.com/casey/just): `cargo install --locked just@1.58.0`,
  the version CI installs.
- [`cargo-deny`](https://github.com/EmbarkStudios/cargo-deny):
  `cargo install --locked cargo-deny@0.20.2`, the version CI installs. Other
  versions can give `just deny` a different result.
- [`uv`](https://docs.astral.sh/uv/). It installs the Python of
  `.python-version` (3.11, the oldest one the SDK supports) and the dev tools
  pinned in `pyproject.toml` and `uv.lock`: `maturin`, `pytest`, `ruff`,
  `mypy`, `numpydoc`, `pre-commit` and `zizmor`. On a FICO® Corporate machine,
  also let `uv` use the company's TLS certificates (consider adding this to
  your shell profile):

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

It installs the pinned Rust toolchain, fetches the Rust dependencies,
creates `.venv` with the Python dependencies and the dev tools, and installs
the [pre-push hooks](#pre-push-hooks), which it runs once. Then build the SDK
into `.venv`:

```bash
just develop
```

`uv` manages `.venv` but never builds the SDK: `just develop` does, with
`maturin develop`, and `just test` and `just typecheck` run it first. After
changing Rust code, run `just develop` again (or any recipe that runs it);
changes to Python files need no rebuild, since the install is editable.

`just develop` builds the bridge with its `testing` feature, which adds
`fico_sdk._core._testing`: the helpers that the bridge's tests call, such as a
panic and a callback emitter, and the Rust types' JSON Schemas and round trips
that the drift tests in `tests/drift/` compare with the models. `just build`
and the wheels leave it out.

## Common tasks

```bash
just develop      # maturin develop: builds the bridge into .venv, editable, with `testing`
just build        # maturin build --release: the optimized wheel, into target/wheels/
just test         # just develop, then pytest, doctests included; extra arguments go to pytest
just fmt          # cargo fmt and ruff format (rewrite files)
just fmt-check    # cargo fmt --check and ruff format --check
just lint         # cargo clippy (with `testing`), ruff check and numpydoc lint
just typecheck    # just develop, then mypy --strict and stubtest
just deny         # cargo deny check (licenses, advisories, bans, sources)
just zizmor       # zizmor (security issues in the GitHub workflows)
just verify       # fmt-check + lint + typecheck + build + test + deny + zizmor
just clean        # cargo clean (deletes target/)
just clean-stale  # cargo clean, only when target/ is old or large
just hooks        # run all pre-push hooks manually
```

Run a single test, or any tool, in the venv with `uv run`:

```bash
just test tests/test_version.py -q
uv run python -c "import fico_sdk; print(fico_sdk.RUST_SDK_VERSION)"
```

To test on another Python, set `UV_PYTHON`: uv then rebuilds `.venv` with
it. The free-threaded CPython needs the bridge's `abi3t` feature, which the
`features` variable passes to `just develop`:

```bash
UV_PYTHON=3.14 just test
UV_PYTHON=3.15t just features=abi3t test
```

The next plain `just test` rebuilds `.venv` with `.python-version`'s Python.

## Pre-push hooks

`just setup` installs [`pre-commit`](https://pre-commit.com) hooks that run on
every push: stale-artifact cleanup, formatting, lint, types, the wheel's
build, tests, `cargo deny` and `zizmor`. They are configured in
`.pre-commit-config.yaml`. Run them manually with `just hooks`, or run the
same seven checks without pre-commit with `just verify`. Never push with
`--no-verify`.

The hook is in the git dir that all worktrees of a clone share, so `just setup`
installs `pre-commit` for it in `.git/pre-commit-venv`, not in the worktree's
`.venv`. The hook keeps working after you remove the worktree that ran
`just setup`, and a branch without `.pre-commit-config.yaml` skips it. If a
push fails with `` `pre-commit` not found ``, run `just setup` again.

A hook prints its output only when it fails, except the cleanup, which always
says whether it cleaned. The tests run with `just test -q`, which prints a dot
per passing test and a failing test's output in full.

CI (`.github/workflows/ci.yml`) runs the same `just` recipes on every pull
request, one job per hook, except the cleanup and zizmor, on Ubuntu. The `build`
job also runs on macOS and Windows, and the `test` job runs on all three, each
on CPython 3.11, 3.14 and the free-threaded 3.15t (with `abi3t`). zizmor runs on
every pull request from the organization's shared workflow, [`zizmor.yml` in
`fico-dev/.github`](https://github.com/fico-dev/.github/blob/main/.github/workflows/zizmor.yml),
which an organization ruleset requires. harden-runner blocks the Ubuntu jobs'
outbound connections to any host outside the job's `allowed-endpoints`; on macOS
and Windows, it can only audit them.

`Cargo.lock` and `uv.lock` are committed, so CI builds and tests the exact
dependency versions you tested. Dependabot updates them, the pinned actions,
and the Python tools in `pyproject.toml`, in weekly PRs. The shared workflow's
zizmor comes from its action, so it can differ from `pyproject.toml`'s, which
`just zizmor` runs.

## Cleaning build artifacts

Cargo never deletes old artifacts, so `target/` keeps growing. The first
pre-push hook runs `just clean-stale`, which runs `cargo clean` when the last
clean is older than `CLEAN_MAX_AGE_DAYS` days (default 7) or `target/` exceeds
`CLEAN_MAX_SIZE_GIB` GiB (default 10).

## Style

Python (plan §5.10):

- Every public module, class, function, method and constant has a numpy-style
  docstring, enforced by `ruff check` (the `D` rules, `convention = "numpy"`)
  and `numpydoc lint`. A function or method documents every parameter, its
  return and every exception it can raise, and has a short example, with
  keyword arguments, unless that would be complicated. Examples are doctests,
  which `just test` runs. A stub (plan §10) skips the `numpydoc lint` checks
  its one-line docstring fails with a `# numpydoc ignore=` comment, which you
  remove with its `TODO(` when you finish it.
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
