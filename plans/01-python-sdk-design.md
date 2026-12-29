# Python SDK design

- **Rust SDK:** `fico-sdk` 0.0.3, from crates.io; its source is [`fico-dev/rust-sdk`](https://github.com/fico-dev/rust-sdk). This plan lists the Rust surface from the code at the pin (§6).
- **CLI:** [`fico-dev/cli`](https://github.com/fico-dev/cli), the other host of the Rust SDK. This plan copies its repo conventions (§8).
- **Python reference:** nextmv-py at `9c063d94` (v1.13.0), `nextmv/nextmv/`, for the Python idioms its users know. It is never the reference for behavior: the Rust SDK is (§3, R2).
- **Status:** the design that the tasks of §13 implement, with the answers of 2026-11-09 and 2026-11-10 (§4). It lives in this repo as `plans/01-python-sdk-design.md`, and every task's PR keeps it current (§9.2, step 6).

## 1. Summary

`fico-sdk` is the official FICO Python SDK: a thin Python layer over the Rust SDK, built with PyO3 and maturin into two wheels per platform: one for every CPython from 3.11, and one for the free-threaded builds from 3.15.

- **The Rust SDK holds the product.** Every API call, validation, default and data transformation is a Rust SDK function. The Python SDK converts values, names parameters, documents everything, and passes callbacks. It holds no rule of its own (R1).
- **Everything public in Rust reaches Python.** Every public function, method, type and constant of `fico-sdk` has a Python counterpart, or a recorded reason why not (§6.3), and the PR that moves the pin adds the items a new release brings (§9.1, rule 5).
- **The shape is the Rust SDK's.** `Platform` and `Local` are the only types with behavior. Their methods are flat, named `<verb>_<noun>` as in Rust (`platform.get_run(...)`), and return plain data: Pydantic models (§5.3, §5.4).
- **One binding per Rust function** (D3), most of them a one-line declaration in a small bridge that the scaffold writes (§5.2). A changed Rust signature stops the build. Data crosses the bridge as JSON bytes, which Pydantic parses in its Rust core (D4).
- **Sync, and safe to call from threads.** Every method blocks until the Rust call ends, with the interpreter released, so threads and `asyncio.to_thread` run calls in parallel. There is no async API (D8). Ctrl-C cancels the Rust call.
- **Local runs keep going after the script exits:** `Local` starts them through a Python entry point of this package (§5.7).
- **Runtime helpers for workspace code** (read the input and the options, write the output, metrics and assets) come from the Rust SDK's `decision::runtime` module (§12).
- **One home:** `$HOME/.fico` (or `FICO_HOME`), shared with the CLI and the MCP server: the same profiles, tokens, cache, `uv` and local registry.

## 2. Scope

**In scope:**

- The `decision` capability: `Platform` (104 methods), `Local` (18), `manifest`, and the runtime helpers.
- The root modules: `config`, `auth`, `cache`, `uv`, `mcp` (the server), `tool` (the operation catalog as callable tools), the HTTP `Client`, the errors and the version.
- The detached local executor.
- Tests against an in-house mock server, the drift tests (§7), and a live suite against the platform.
- The repo, its checks and CI, the wheels for the CLI's seven targets, PyPI, and the API reference for the docs site.

**Out of scope** (§14 has the full list):

- Product logic of any kind. A need the Rust SDK doesn't meet is a Rust SDK change (§12).
- A CLI. The CLI is `fico-cli`, also on PyPI.
- Batch experiments, run statistics, marketplace and the other features the Rust SDK leaves out.
- Implementing Rust traits in Python, such as a Python `TokenSource` or Python functions as MCP tools (§14).

## 3. Rules

Every task follows these rules.

| # | Rule |
| --- | --- |
| R1 | **Thin.** No product logic in Python or in the bridge: every API call, validation, default and transformation is the Rust SDK's. Python converts values, names parameters, documents and wires callbacks. A missing behavior is a Rust SDK change (§12), never Python code. |
| R2 | **The Rust SDK at the pin is the source of truth** for behavior, data and errors. nextmv-py is the reference for Python idioms only. When this plan and the Rust SDK disagree, the Rust SDK wins, and the PR fixes the plan. |
| R3 | **Parity.** Every public Rust item has a Python counterpart or a recorded reason (§6.3). The PR that moves the pin reads the Rust SDK's changelog and adds every new item, or records why not (§9.1, rule 5): a removed or changed item already breaks the bridge's build. |
| R4 | **Idiomatic and typed**: snake_case, Pydantic models, exceptions, `pathlib` and `datetime`. Every function and method, private ones too, has a type for every parameter and its return, `-> None` included, checked by `mypy --strict` and ruff's annotation rules (§5.10). |
| R5 | **Documented as nextmv-py is**: numpy-style docstrings on every public module, class, enum, field, member, method, function and constant. A method or function documents every parameter, its return and every exception it can raise, and has an example unless that would be complicated. A class documents its parameters; an enum its members. Examples call with keyword arguments (D6). §5.10 has the rules, and `just lint` enforces them. |
| R6 | **Plain parameters.** Required parameters come first, then the optional ones, each with a default (`None`, or the Rust default). No `/` or `*` markers: callers choose positional or keyword arguments (D6). |
| R7 | **Quiet.** The SDK never writes to stdout or stderr, never asks a question and never opens a browser. Progress, log lines and login URLs go to the caller's callbacks (§5.3). stdout is the MCP stdio channel and a JSON workspace's output (§5.9). |
| R8 | **Blocking and thread-safe.** Every call blocks with the interpreter released, and every root is safe to share between threads (§5.6). No async API, no event loop (D8). |
| R9 | **Python files mirror Rust files.** One Python module per Rust file (`decision/types/run.rs` → `_types/run.py`, `decision/platform/run.rs` → `_platform/run.py`), so parallel tasks never edit the same file (§5.1). The bridge stays small and does not mirror Rust (§5.2). |
| R10 | **No global state** except the bridge's one tokio runtime and the cached Pydantic adapters (§5.2). Constants are fine. |
| R11 | **Named for the task:** its branch and PR title name it, and its PR closes the task's GitHub issue when there is one (§9). |

## 4. Decisions

| # | Topic | Decision | Why |
| --- | --- | --- | --- |
| D1 | Names | PyPI distribution `fico-sdk`, import `fico_sdk`. | Chosen by the user (2026-11-09). PyPI's `fico` is an unrelated LaTeX figure package (0.1.1, 2024). `fico_sdk` matches the Rust crate and never suggests `pip install fico`. |
| D2 | Models | Pydantic v2 (`BaseModel`), with the API's wire names as aliases (§5.4). | Chosen by the user (2026-11-09), as in nextmv-py. Validation, JSON parsing in Rust (`model_validate_json`), and JSON Schemas that the drift test compares with the Rust types (§7). |
| D3 | Bridge | One PyO3 binding per public Rust function, most of them one line of a `bind!` macro, all written by the scaffold. Python models and methods are hand-written, one task per noun. | Chosen by the user (2026-11-09), for speed: a direct call has no schema check, task spawn or extra JSON copy per call, unlike a bridge through the tool catalog's `Tool::call`. A changed Rust signature stops the build. Declaring the bindings through a macro, instead of writing out about 4,000 lines over 50 files, was chosen by the user too (2026-11-10): as simple as possible, the same code once expanded. The other options (a generic call through the catalog, generated models, everything generated) were weighed against Polars, Pydantic, Temporal, Bitwarden's Secrets Manager SDK and UniFFI. |
| D4 | Data across the bridge | Scalars, strings and paths cross natively. Models, dicts and lists cross as JSON bytes: Python dumps with `model_dump_json(by_alias=True)`, Rust reads them with serde, and results come back as `serde_json::to_vec` bytes that Pydantic parses with `validate_json`. | The Rust types already serialize to the API's JSON, and Pydantic parses JSON in its Rust core, the fastest way to build its models: measured on 2026-11-10 with Pydantic 2.14, 0.8 µs for one `Run` (1.7 µs through `json.loads`), 0.7 ms for 1,000, and 15 ms for 8 MB of free JSON (`pydantic_core.from_json`; 29 ms through `json.loads`), against 50–500 ms for the request itself. Free JSON (`dict[str, Any]`, a run's output) is parsed with `pydantic_core.from_json` for the same reason. No `pythonize` crate (its 0.29 does not support PyO3 0.30). |
| D5 | API shape | Flat, as in Rust: `platform.get_run(workspace_id=…, run_id=…)`. | Chosen by the user (2026-11-10). The Python SDK, the CLI (`run get`) and the MCP tools (`decision_platform_run_get`) line up, with the same names. Workspace handles can be added later without breaking anything. |
| D6 | Parameters | Plain Python parameters, no `/` or `*`. Examples always use keyword arguments. Optional parameters get a default and say "optional". | Chosen by the user (2026-11-10): callers decide how to pass arguments. |
| D7 | Python versions | 3.11 and later: an `abi3` wheel built for 3.11 (`abi3-py311`) per target, and an `abi3t` wheel built for 3.15 (`abi3t-py315`, PEP 803), which the free-threaded build loads too. | Chosen by the user (2026-11-09). Python 3.10 reached its end of life in October 2026. Each stable-ABI wheel covers every later version, so two wheels per target cover every CPython from 3.11, free-threaded ones from 3.15 included; Pydantic already ships free-threaded wheels. The free-threaded 3.13 and 3.14 builds have no stable ABI, so they would need a wheel per version, and are left out (§14). 3.11's `-P` flag lets the detached executor start without the current directory on `sys.path` (§5.7). |
| D8 | No async API | Every method and function is a blocking call. Async code runs them with `asyncio.to_thread`, and parallel work with threads, since each call releases the interpreter (§5.6). | Chosen by the user (2026-11-10), replacing the `AsyncPlatform` and `AsyncLocal` of 2026-11-09: most users of the SDK write scripts and notebooks, as nextmv-py's (sync only), and an async API doubled the Python methods, their docs and tests, added an async form to every binding, the `pyo3-async-runtimes` crate and event-loop rules for callbacks. Adding it later breaks nothing (§14). |
| D9 | `uv` | The Rust SDK's own: it downloads its pinned `uv` into `<home>/bin/` on first use, or takes `FICO_UV` or the `uv` setting. The Python SDK adds no `uv` dependency and no `uv` logic: it passes `uv=` through. | Chosen by the user (2026-11-10): the Python SDK is a wrapper over what the Rust SDK already does. |
| D10 | Extras | In scope: a live platform suite and runtime helpers for workspace code. | Chosen by the user (2026-11-09). The async API was in scope too, until D8 dropped it (2026-11-10). |
| D11 | Runtime helpers | Their logic is a Rust SDK module first, `decision::runtime` (in `fico-sdk` 0.0.2); the Python task only binds it (§5.9, §12). | Chosen by the user (2026-11-09): no product logic in Python, and other SDKs can reuse it. |
| D12 | Rust SDK changes | Every Rust SDK change this SDK needs is made in the Rust SDK first, and blocks the Python task that needs it until a `fico-sdk` release has it, as for the CLI. | Chosen by the user (2026-11-09). |
| D13 | Errors | One exception class per Rust `Error` variant, under `FicoError`, each also a subclass of the matching builtin (`ValueError`, `OSError`, …) (§5.5). | Idiomatic `except` clauses, with the Rust data as attributes. nextmv-py raised bare `Exception`s and leaked `requests` errors. |
| D14 | Callbacks | Push progress, log following and the login URL are callbacks passed per call (`progress=`, `on_entry=`, `on_line=`, `on_login=`). | The Rust SDK uses callbacks. Rust sets push progress on `Platform` (`with_push_progress`); per call is the Python idiom, and the bridge sets it on a copy of the root for that call. |
| D15 | Local runs | Detached by default, through `python -P -m fico_sdk.decision._executor`, which the bridge registers with `Local::with_executor` (§5.7). | A run must outlive the script that starts it, as in nextmv-py. |
| D16 | No CLI | The package has no console script and no CLI dependencies. | The CLI is `fico-cli`. nextmv-py shipped its CLI inside the SDK, with `typer`, `rich` and `questionary`. |
| D17 | Wheels | The CLI's seven targets, each as an `abi3` and an `abi3t` wheel (D7), plus an sdist. | One build matrix for FICO's Rust artifacts. No Intel Mac wheel, as in the CLI. |
| D18 | Model names | Attributes are the Rust field names (FICO names, e.g. `workspace_id`); aliases are the wire names (e.g. `application_id`); `to_dict()` returns the same JSON as the Rust SDK (§5.4). | Python, Rust, the CLI and MCP all emit API names, and users code against FICO names. |
| D19 | Value types | Timestamps are `datetime`, paths are `pathlib.Path`, enums are `StrEnum`s with uppercase members, free-form JSON is `dict[str, Any]` or `Any`. Numbers keep the Rust SDK's units, which each docstring names; a Rust `Duration` (the client's and the login's time limits) is a `float` of seconds (§5.4). | Idiomatic Python (R4). Python's own timeouts are seconds as a `float`. |
| D20 | Waves | Release builds, docs and the release come after all feature work (§13). | As the CLI moved its distribution work to the end. |

## 5. Architecture

### 5.1 Repository and layout

The repo is `fico-dev/python-sdk`, created with Apache-2.0's `LICENSE`, a `README.md` and GitHub's Python `.gitignore`. It is one maturin project:

- **The Rust bridge**, a crate named `fico-sdk-python` in `src/`, built into the extension module `fico_sdk._core`. It is never published on its own; the wheel holds it.
- **The Python package** in `python/fico_sdk/`, which wraps `_core`.
- **`fico-sdk`** comes from crates.io, pinned to a version, as in the CLI.

```text
python-sdk/
├── plans/                       numbered plans; 01-python-sdk-design.md is this design
├── Cargo.toml  Cargo.lock       the bridge crate; the fico-sdk pin
├── pyproject.toml  uv.lock      maturin build, fico-sdk metadata, dev tools (§8)
├── rust-toolchain.toml  deny.toml  justfile  .python-version
├── .pre-commit-config.yaml  README.md  CONTRIBUTING.md  CHANGELOG.md  LICENSE
├── .github/workflows/           ci.yml (§8.2)  integration.yml (§7.3)  release.yml (§11.1)
├── scripts/                     setup.sh  clean.sh
├── src/                         the bridge (§5.2): about ten files, written by the scaffold
│   ├── lib.rs                   the #[pymodule] _core, and the bind! macro
│   ├── runtime.rs               the tokio runtime and the blocking call helper
│   ├── convert.rs               JSON bytes ↔ serde, paths, durations (D4)
│   ├── errors.rs                Rust Error → Python exception (§5.5)
│   ├── callback.rs              Python callables as Rust callbacks (§5.3)
│   ├── platform.rs              one bind! line per Platform method
│   ├── local.rs                 one bind! line per Local method
│   ├── modules.rs               manifest, cache, uv and runtime functions
│   ├── config.rs  auth.rs  mcp.rs  tool.rs  http.rs  logs.rs  push.rs   hand-written bindings (§5.2)
│   └── testing.rs               _core._testing, the tests' helpers, with the testing feature only (§7.2)
├── python/fico_sdk/
│   ├── __init__.py              VERSION, Client, the errors; the module map in its docstring
│   ├── _core.pyi                the bridge's type stubs, checked by stubtest (§8)
│   ├── py.typed
│   ├── errors.py  http.py  config.py  auth.py  cache.py  uv.py  mcp.py  tool.py
│   ├── _models.py               FicoModel, the base of every model (§5.4)
│   ├── _convert.py              _json and _parse: data to and from the bridge's JSON bytes (D4)
│   └── decision/
│       ├── __init__.py          re-exports the roots, every model and enum
│       ├── _platform/           <noun>.py: one mixin per noun, combined into Platform;
│       │                        profile.py: from_profile (§5.2)
│       ├── _local/              <noun>.py: alike, for Local
│       ├── _types/              <noun>.py: the models, one file per Rust types file
│       ├── platform.py  local.py  the roots
│       ├── manifest.py  runtime.py
│       └── _executor.py         the detached executor's entry point (§5.7)
└── tests/                       mock_server/  support/  test_<module>.py  test_decision_<root>_<noun>.py
                                 drift/ (§7.1)  integration/ (§7.3)
```

**Python files mirror Rust files (R9).** The Rust file `decision/platform/run.rs` of the Rust SDK has its Python methods in `python/fico_sdk/decision/_platform/run.py` and its tests in `tests/test_decision_platform_run.py`, and the Rust file `decision/types/run.rs` its models in `python/fico_sdk/decision/_types/run.py`. So every noun's task owns its own Python files, and parallel tasks never edit the same one. The bridge does not mirror Rust: it is small, and the scaffold writes it (§5.2).

**Mixins, as the Rust SDK splits `impl Platform` across files.** Each `_platform/<noun>.py` holds one mixin, e.g. `class RunMixin`, and `platform.py` combines them:

```python
class Platform(WorkspaceMixin, BuildMixin, InstanceMixin, RunMixin, …):
    """Entry point for the `decision platform` capability. …"""

```

The scaffold (§13, Wave 2) writes every mixin, base list and re-export once, so later tasks never edit `platform.py`, `local.py`, `decision/__init__.py` or `lib.rs`. A mixin is private (`_platform`), so users see only `Platform`, as nextmv-py's `Application` combined its `_run.py`, `_version.py`… mixins.

### 5.2 The bridge

Each public Rust function has one PyO3 function in the bridge (D3), named `<root>_<method>` or `<module>_<function>` (`platform_get_run`, `cache_info`), and one Python method or function that calls it. The bridge is small and has no logic: the scaffold (Wave 2) writes all of it, working.

**Declared, not written out.** Most bindings are one line of the `bind!` macro (`src/lib.rs`), which writes the PyO3 function from the Rust method, its path IDs and its params fields:

```rust
// src/platform.rs: one line per Platform method
bind!(platform_get_run = get_run(workspace_id, run_id) {
    RunGetParams { polling, output_dir }
} -> RunResult);
bind!(platform_get_build = get_build(workspace_id, build_id) -> Build);
bind!(platform_delete_build = delete_build(workspace_id, build_id) -> ());
```

`bind!` is a plain `macro_rules!` macro, with no helper crate: its declarations name both the Python function and the Rust method, so it needs no identifier pasting (and the `paste` crate is archived, RUSTSEC-2024-0436). It builds the params struct from the parameters, field by field with no `..Default::default()`, so a field that the Rust SDK adds breaks the build. Each parameter crosses as Python gives it: a string or a path as is, anything else as JSON bytes, which serde reads into the field's Rust type (D4). The result comes back as JSON bytes, `None`, a `bool` or a string.

**Hand-written bindings** are the few that a declaration can't express: the ones that take callbacks (`push_workspace`, both `follow_run_logs`, `config.create_profile`, `auth.login_profiles`), the ones that take or return Rust types that are not data (`PendingLogin`, `Client`, `Response`, the MCP servers, `Tool`), and the roots' constructors. They are in `config.rs`, `auth.rs`, `mcp.rs`, `tool.rs`, `http.rs`, `logs.rs` (both `follow_run_logs`) and `push.rs` (`push_workspace`), over the shared `callback.rs`; the scaffold writes each file with stubs, and each task that owns the Python side owns its file. The scaffold also declares the four Rust type helpers the models call (`SecretsCollection::without_values`, `Integration::without_provider_config`, and `is_terminal` on `RunStatus` and `ExperimentStatus`).

**The Python side** of every binding is hand-written, in its noun's mixin, with its docstring:

```python
# python/fico_sdk/decision/_platform/run.py
class RunMixin(_PlatformBase):
    def get_run(
        self,
        workspace_id: str,
        run_id: str,
        polling: PollingOptions | None = None,
        output_dir: str | os.PathLike[str] | None = None,
    ) -> RunResult:
        """Get a run, including its output.

        Reads the run's information, and its output once the run has
        succeeded: JSON output is returned inline, and multi-file output is
        unpacked into `output_dir`. With `polling`, waits until the run
        reaches a final status first.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.
        polling : PollingOptions, optional
            How to wait until the run reaches a final status. When `None`,
            makes one request and returns the run as it is now.
        output_dir : str or os.PathLike, optional
            Directory to unpack a succeeded run's multi-file output into.
            Required for multi-file output.

        Returns
        -------
        RunResult
            The run's information and metadata, its output when it is JSON,
            and its error log when it failed.

        Raises
        ------
        InvalidError
            If the run has multi-file output and `output_dir` is not set.
        WaitError
            If `polling` runs out of time or tries before the run ends.
        IoError
            If the multi-file output can't be written into `output_dir`.
        StatusError
            If the platform answers with an error status, e.g. 404 for a
            run that does not exist. See `Platform` for the errors that
            every method raises.

        See Also
        --------
        follow_run_logs : Hand over a run's logs while it runs.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions
        >>> platform = Platform.from_profile()
        >>> result = platform.get_run(
        ...     workspace_id="routing",
        ...     run_id="run-123",
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        >>> result.metadata.status  # doctest: +SKIP
        <RunStatus.SUCCEEDED: 'succeeded'>
        """
        return _parse(RunResult, _core.platform_get_run(
            self._inner, workspace_id, run_id, _json(polling), output_dir
        ))
```

Rules:

- **Parameters.** A params struct's fields become the method's parameters, in the struct's order, with path IDs first, as in Rust. A required Rust field is a required parameter; an `Option` is `X | None = None`; a field with a Rust default (`bool` false, an empty map) has that default (D6). A timestamp field, an RFC 3339 `String` in Rust, takes `datetime | str`: a `datetime` crosses as its `isoformat()`, and a string as it is, so the Rust SDK checks both (D19).
- **Returns.** A model, a list of them or free JSON is parsed by a cached `pydantic.TypeAdapter` (`_parse`), in Pydantic's Rust core (D4); `()`, `bool`, strings and paths cross natively, as `None`, `bool`, `str` and `Path`. `Option<T>` is `T | None`, and `Vec<T>` is `list[T]`.
- **The runtime.** One multi-threaded tokio runtime per process, started on first use, holds every call (R10). It records the process it started in, so the first call in a forked child starts a new one, and leaves the copy alone, which has no threads. On macOS, a child forked from a process that used libdispatch, as Rust's threads do, can't use it, so Python starts processes with `spawn` there.
- **Sync calls** detach from the interpreter (`py.detach`) for the whole call, so other Python threads run, and the free-threaded build never waits on it. The future runs on the runtime; the calling thread only waits for its result. A call made on Python's main thread also wakes every 50 ms to run `py.check_signals()`, since Python handles signals only there: a Ctrl-C raises `KeyboardInterrupt` and drops the future, which cancels the Rust call (push's commands are killed with their process group, a poll stops). A call made on another thread wakes only when its result is ready, as Python can't interrupt it anyway. The bridge installs no signal handler of its own.
- **Panics.** A Rust panic in a call is caught at the bridge (`catch_unwind` around each sync call, and the task's `JoinError` for each call on the runtime) and raised as `FicoError` ("internal error in the FICO SDK", with the panic message), never as PyO3's `PanicException`, which derives from `BaseException` and escapes `except Exception`. The Rust SDK's own MCP tools do the same. The module replaces the default panic hook with a silent one, since its report on stderr would break R7; each extension module links its own standard library, so the hook covers the bridge only.
- **Dependencies of the bridge:** `fico-sdk` (pinned version), `pyo3` 0.30, `tokio` (`rt-multi-thread`), `serde` and `serde_json`. Nothing else: no `pythonize` (D4), no `paste`, no `pyo3-async-runtimes` (D8). PyO3's ABI features are set per wheel (§11.1): `abi3-py311`, or `abi3t-py315` for the free-threaded wheel. Its deprecated `extension-module` feature is not used: maturin sets the build mode itself (`PYO3_BUILD_EXTENSION_MODULE`).
- **Free-threading.** The module declares `#[pymodule(gil_used = false)]`, PyO3's default since 0.28: the bridge holds no Python object across calls, and its few statics (the runtime, the cached adapters) are `OnceLock`s or `PyOnceLock`s.
- **The roots.** `Platform` holds a `_core.Platform` (a frozen `#[pyclass]` around `fico_sdk::decision::platform::Platform`, which is `Clone` and cheap: `Client` is `Arc`-backed). So does `Local`. They are safe to share between threads.
- **A pin bump** that changes a Rust signature breaks the build in the bridge's declarations. The task that moves the pin fixes them, with the Python side (§9.1, rule 5).

**Construction.** Rust builders become constructors with optional parameters. None of them makes a request, as in Rust.

| Python | Rust |
| --- | --- |
| `Client(base_url, bearer_token=None, user_agent=None, headers=None, timeout=None, connect_timeout=None, read_timeout=None, retry=None)` | `Client::builder(url)…build()` |
| `RetryPolicy(max_retries=None, max_transport_retries=None, backoff_factor=None, jitter=None, max_backoff=None, statuses=None, methods=None)`, `RetryPolicy.none()` | `RetryPolicy::default()` and its builder, `RetryPolicy::none()` |
| `Platform(client, home=None, uv=None, console_url=None)` | `Platform::new(client)`, `with_home`, `with_uv`, `with_console_url` |
| `Platform.from_profile(profile=None, home=None, env=None)` | `Config::load`, `Config::resolve`, `Resolved::client_builder(home)`, then `Platform::new`; it sets `with_home` to the same home, and `user_agent` to `fico-sdk-python/<version> fico-sdk/<rust version>` |
| `Local(home=None, uv=None, detached=True)` | `Local::new()` or `Local::with_home`, `with_uv`, `with_executor` (§5.7) |

`from_profile` is the one root function with no Rust counterpart of the same name. It lives in `_platform/profile.py`, a mixin like the nouns', with its hand-written binding in `src/config.rs`, so its task never edits `platform.py`. It calls only Rust SDK functions, in the order the Rust SDK's own crate example uses (`src/lib.rs`), so it holds no rule (R1). Without a profile and without `FICO_API_KEY`, it raises `InvalidError`, as the Rust SDK's `ProfileProvider::from_profile` does, which says to run `fico configuration create` or set `FICO_API_KEY`.

### 5.3 Callbacks

| Python | Rust | Callback |
| --- | --- | --- |
| `platform.push_workspace(…, progress=None)` | `with_push_progress(PushProgress)` on a copy of the root, then `push_workspace` | `progress(event: PushEvent) -> None` |
| `platform.follow_run_logs(…, on_entry=None)` | `follow_run_logs(…, on_entry)` | `on_entry(entry: TimestampedRunLog) -> None` |
| `local.follow_run_logs(…, on_line=None)` | `follow_run_logs(…, on_line)` | `on_line(line: str) -> None` |
| `config.create_profile(…, on_login=None)`, `auth.login_profiles(…, on_login=None)` | `on_login(&PendingLogin)` | `on_login(login: PendingLogin) -> object`, which shows or opens `login.authorization_url` |

Rules:

- **Callbacks run on the caller's thread,** in order, as Rust calls them on the calling task. The Rust callback only sends each event, entry or line through a channel, and never touches Python; the calling thread, waiting for the call's result (§5.2), wakes for each one and calls the Python function. So a callback may use anything the caller can, the SDK included, with no deadlock and no lock held, and a slow callback never stalls the Rust side: events queue until the callback is ready.
- An exception in a callback cancels the call: the bridge drops the Rust future and raises it from the method, as a Ctrl-C does.
- `follow_run_logs` also returns every entry or line, as Rust does, so `on_entry` and `on_line` are optional. A generator form (`for entry in platform.follow_run_logs(…)`) is not added: the Rust function takes a callback, and a method that returns a list is what the CLI and MCP see too.
- The login callback gets a `PendingLogin` with `authorization_url`, `redirect_uri`, `session` and `sso_lookup_failed`, read from Rust's `PendingLogin`. Rust lends it to the callback and completes it itself, so the callback's `PendingLogin` is a snapshot, whose `complete()` and `with_timeout()` raise `RuntimeError`. The SDK never opens the browser (R7); the caller does, e.g. with `webbrowser.open`.

### 5.4 Models

Every Rust data type has one Pydantic model or enum, in the `_types/<noun>.py` of its Rust file (R9). They are re-exported from `fico_sdk.decision` (or their module, e.g. `fico_sdk.cache.CacheInfo`), so users write `from fico_sdk.decision import Run, RunStatus`, as Rust users write `fico_sdk::decision::{Run, RunStatus}`.

```python
# python/fico_sdk/decision/_types/run.py
class Metadata(FicoModel):
    """The metadata of a run: its status, timing, sizes and configuration."""

    workspace_id: str = Field(alias="application_id")
    """ID of the workspace (API: `application_id`)."""
    instance_id: str = Field(alias="application_instance_id")
    """ID of the instance the run used (API: `application_instance_id`)."""
    status: RunStatus = Field(alias="status_v2")
    """Status of the run (API: `status_v2`)."""
    created_at: datetime
    """When the run was created."""
    duration: float
    """How long the run took, in milliseconds."""
    queuing_priority: int | None = None
    """Priority of the run in the queue, from 1 to 9, if it was set."""
    …
```

Rules:

- **`FicoModel`** (`python/fico_sdk/_models.py`) is the base of every model: `ConfigDict(validate_by_name=True, validate_by_alias=True, serialize_by_alias=True, extra="ignore", use_enum_values=False)`. It adds `to_dict()` and `to_json()`, which return the JSON the Rust SDK emits (wire names, no `None` fields), and `from_dict()`. A model has no other methods, as Rust types have none but a few helpers.
- **Names (D18).** An attribute is the Rust field's name, a FICO name. When the Rust field has `#[serde(rename = …)]`, the model's field reads both names and writes the wire one, as nextmv-py declares its aliases: `Field(validation_alias=AliasChoices("application_id", "workspace_id"), serialization_alias="application_id")`. So `Metadata(workspace_id="routing", …)` and `Metadata.model_validate({"application_id": "routing", …})` both work, and the class's signature, which IDEs, `help()` and the docstring check read, has `workspace_id`. A plain `alias=` would put `application_id` there. Docstrings name the wire key as the Rust docs do ("API: `application_id`"). The one exception is a Rust name that a `BaseModel` attribute already has, which Pydantic warns about when the class is built: `RunAssetVisual.schema` is `visual_schema`, with the wire name `schema`, as `visual_type` is for `type`.
- **Shapes.** `Option<T>` is `T | None = None`; a Rust field with `#[serde(default)]` gets its default (`False`, `[]`, `{}`); a struct that `#[serde(flatten)]`s another inherits from its model, as nextmv-py's `RunResult(RunInformation)` does, so `result.metadata` reads the flattened field (Rust: `result.information.metadata`); a flattened map is `extra="allow"` on that model only; a tagged enum is a discriminated union of models (`Field(discriminator="outcome")`); an untagged one is a plain union. A struct that flattens a tagged enum, as `RunSyncResult` flattens `RunSyncOutcome`, is the union itself, of one model per variant with the struct's fields too (`RunSynced`, `RunAlreadySynced`, `RunSkipped`), exported under the struct's name as an annotated alias. Serde attributes that change the JSON are kept: an empty string that Rust reads as `None` is a `BeforeValidator`, `skip_serializing_if = "Not::not"`, `"Vec::is_empty"` or `"BTreeMap::is_empty"` is `exclude_if=operator.not_` (Pydantic 2.12, the floor), and a required free-JSON field that is `null` is still written, which `exclude_none` would drop (`MetricsIndicator.value`).
- **Order.** A model comes after the models its fields use, even where the Rust file has them in another order: a forward reference leaves a Pydantic model's signature empty until its first use.
- **Response-only types** are `frozen=True`, as Rust marks them `#[non_exhaustive]`: users read them. **Input-side types** (params' nested types, such as `RunConfiguration`, `Metric`, `Secret`, `PollingOptions`) are mutable, with the Rust defaults, so users build them.
- **Enums** are `StrEnum`s with uppercase members (`RunStatus.SUCCEEDED == "succeeded"`). Every Rust enum that has an `Unknown` variant (response enums and those with `OrUnknown`) has an `UNKNOWN = "unknown"` member: the Rust SDK reads values it doesn't know as `Unknown` and writes them as `"unknown"`, so Python never sees a value it can't parse. Python reads them the same way everywhere, through the `OrUnknown` base's `_missing_` (strings only: `None` and numbers are refused, as in Rust), so `RunStatus("paused")` is `RunStatus.UNKNOWN` too: one rule, with nothing to forget per field. `UNKNOWN` is never valid in a request: the Rust SDK refuses it wherever it reads the enum strictly, as it does for tool arguments. An enum without an `Unknown` variant, such as `TrackedRunStatus`, has no `UNKNOWN` and refuses other values.
- **Field types.** RFC 3339 strings are `datetime` (Rust keeps them as text; Pydantic parses them, and drops digits past microseconds), except `fico_sdk.cache.CachedDependency.last_used_at`, a `str` as in Rust, since a cache entry's description may lack it, which Rust reads as empty (§15). `PathBuf` is `Path`. `serde_json::Value` is `Any`, and a JSON object `dict[str, Any]`. Rust's non-finite statistics (`"nan"`, `"+inf"`, `"-inf"`) are `float`, which Pydantic reads from those strings. Integers keep their Rust range as `Annotated[int, Field(ge=0)]` for unsigned types. Numbers keep the Rust SDK's units, which the docstrings name (a run's `duration` is in milliseconds, `PollingOptions` in seconds).
- **Secrets stay hidden.** `Secret.value`, API keys and tokens are `SecretStr` where the Rust type redacts them in `Debug`, so `repr()` never prints them. `to_dict()`, `to_json()` and the bridge still write the real value, which the Rust call needs, through a field serializer (`_Secret` in `_models.py`), since Pydantic masks a `SecretStr` by default. Every model that holds one, directly or nested, sets `hide_input_in_errors=True`, since a `ValidationError` message prints its input otherwise: Pydantic takes the setting from the model being validated, not from the nested one. It hides the input in the message only; `errors()` and `json()` still include it (`include_input=False` drops it). A mutable model that holds one (`Secret`, `ApiKeyProfile`, `Env`, `Config`) also sets `validate_assignment=True`, so assigning a string makes a `SecretStr`.
- **No logic.** A model never validates beyond its types, never computes a default the Rust SDK computes, and never adds a field. A Rust helper method becomes a model method that calls the bridge: `SecretsCollection.without_values()`, `Integration.without_provider_config()`, `RunStatus.is_terminal()`, `ExperimentStatus.is_terminal()`.

**Params structs are not models.** Their fields are the method's parameters (§5.2). Where Rust has a params enum (`ProfileParams::{ApiKey, Pkce}`), Python has one function with every field and Rust's rule on which go together, enforced by the Rust call, e.g. `config.create_profile(name, api_key=None, endpoint=None, auth_session=None, …)`.

### 5.5 Errors

`fico_sdk.errors` has one exception class per Rust `Error` variant (D13). The bridge raises it with the variant's fields as attributes and the Rust `Display` text as its message, so a Python error reads like the CLI's.

| Python | Rust | Also a | Attributes |
| --- | --- | --- | --- |
| `FicoError` | every `Error` | `Exception` | — |
| `InvalidUrlError` | `InvalidUrl` | `ValueError` | `url`, `reason` |
| `InvalidHeaderError` | `InvalidHeader` | `ValueError` | `name` |
| `EncodeError` | `Encode` | `ValueError` | `reason` |
| `InitError` | `Init` | `RuntimeError` | — |
| `ConnectError` | `Connect` | `ConnectionError` | `url` |
| `RequestTimeoutError` | `Timeout` | `TimeoutError` | `url`, `after` (seconds) |
| `RequestError` | `Request` | `ConnectionError` | `url` |
| `StatusError` | `Status` | — | `status`, `url`, `body` |
| `RedirectError` | `Redirect` | — | `status`, `url`, `location` |
| `DecodeError` | `Decode` | `ValueError` | `url` |
| `PaginationError` | `Pagination` | — | `reason` |
| `InvalidError` | `Invalid` | `ValueError` | `reason` |
| `IoError` | `Io` | `OSError` (with `errno` and `filename`) | `path` |
| `ManifestError` | `Manifest` | `ValueError` | `path`, `reason` |
| `CommandError` | `Command` | — | `program`, `status`, `stderr` |
| `NotFoundError` | `NotFound` | `LookupError` | `kind`, `id` |
| `NotLoggedInError` | `NotLoggedIn` | — | `session` |
| `LoginError` | `Login` | — | `reason` |
| `ProfileError` | `Profile` | `ValueError` | `profile`, `problem` (a `ProfileProblem` model: `kind` and its fields, e.g. `teams`) |
| `WaitError` | `Wait` | `TimeoutError` | `reason` |
| `ServeError` | `Serve` | `OSError` | `reason` |

Rules:

- `__cause__` holds the Rust `source()` chain as a `FicoError` with its text, so tracebacks show it.
- `StatusError` is not a `LookupError` for 404: callers test `error.status == 404`, as Rust callers match `Error::Status { status: 404, .. }`.
- A Rust `Error` variant the bridge doesn't know yet (the enum is `#[non_exhaustive]`) is a plain `FicoError` with its text. Until the Rust SDK drops `Unimplemented`, it is `NotImplementedError`.
- Python's own errors stay Python's: a wrong argument type is `TypeError` or Pydantic's `ValidationError`, raised before the Rust call.
- `FicoError.__str__` never holds a token, code or API key, since the Rust messages never do.
- `Tool.call` (§5.8) raises `ToolError` for Rust's `ToolError::InvalidArguments` and `ToolError::Panicked` (its `kind` says which), and the inner error's own class for `ToolError::Failed`.

### 5.6 Threads and asyncio

Every method blocks until its Rust call ends, and releases the interpreter while it waits (§5.2), so other Python threads run, and the roots are safe to share between them. There is no async API (D8). The docs show the two ways to run calls in parallel:

```python
# From sync code: a thread pool.
from concurrent.futures import ThreadPoolExecutor

with ThreadPoolExecutor() as pool:
    results = list(pool.map(
        lambda run_id: platform.get_run(workspace_id="routing", run_id=run_id),
        run_ids,
    ))

# From async code (FastAPI, an agent framework): a worker thread per call.
result = await asyncio.to_thread(
    platform.get_run, workspace_id="routing", run_id="run-123"
)
```

- A Ctrl-C reaches only calls on Python's main thread (§5.2); a call on a worker thread runs until it ends, as any blocking call does in Python.
- Cancelling an asyncio task that awaits `asyncio.to_thread` doesn't stop the call: the thread finishes it, as for any blocking function. Use `polling`'s `max_duration` (and the client's time limits) to bound a call.
- **Adding an async API later** breaks nothing: an `AsyncPlatform` and `AsyncLocal` would wrap the same Rust calls through `pyo3-async-runtimes`, as the 2026-11-09 version of this plan described.

### 5.7 Local runs and the executor

A local run goes on after the Python process that started it exits, as in nextmv-py (`local/runner.py` re-executes Python with `start_new_session=True`). The Rust SDK supports this through a host entry point:

- `Local(detached=True)`, the default, calls `with_executor(sys.executable, ["-P", "-m", "fico_sdk.decision._executor"])`. `-P` keeps the run's directory off `sys.path`, so a workspace file named like a stdlib module is never imported by the executor (D7).
- `fico_sdk/decision/_executor.py` reads its stdin and passes it to `Local::execute_run` through the bridge, then exits with 0, or with 1 after printing the error to stderr, which the Rust SDK sends to the run's logs. It is private: it has no public function and no docs page.
- `Local(detached=False)` registers no executor: the run is attached, and the calling process must stay alive until it ends, as Rust's default.
- `uv=` passes through to `Local::with_uv` (D9).
- The executor runs in a new process group, so a Ctrl-C in the terminal doesn't reach it, and with no stdout.

### 5.8 Root modules

| Python | Rust | Notes |
| --- | --- | --- |
| `fico_sdk.VERSION` | `env!("CARGO_PKG_VERSION")` of the bridge | This package's version, e.g. `0.1.0` |
| `fico_sdk.RUST_SDK_VERSION` | `fico_sdk::VERSION` | The Rust SDK's version |
| `fico_sdk.Client`, `RetryPolicy`, `Method`, `Response` | `fico_sdk::{Client, ClientBuilder, RetryPolicy, Method, Response}` | `Client.request(method, path, …)` and `get`/`post`/`put`/`patch`/`delete` return a `Response` (`status`, `url`, `bytes`, `header(name)`, `text()`, `json()`: Rust's `Response` has `header`, not a header map); `paginate(…)` returns every item. For calls the SDK doesn't model; `Paginator` and `RequestBuilder` become parameters (§6.3). |
| `fico_sdk.config` | `fico_sdk::config` | `home_dir()`, `Config` (a model, with `path`, `load`, `save`, `set_profile`, `delete_profile`, `set_endpoint_oidc`, `endpoint_oidc`, `masked`, `resolve`), `Env.from_process()`, `Resolved`, `create_profile`, `get_profile`, `list_profiles`, `delete_profile`, `mask_api_key`, `email_domain`, and the constants |
| `fico_sdk.auth` | `fico_sdk::auth` | `sessions(config, profile=None)`, `login(session, force=False, home=None)` (returns a `PendingLogin`, whose `complete()` waits for the browser), `login_profiles(profile=None, home=None, force=False, on_login=None)`, `logout(session, home=None)`, `logout_profiles(profile=None, home=None)`, `ensure_token(session, home=None)`, `list_teams(client)`, `resolve_team(teams, name)`, `sso_provider(endpoint, domain)`, and the constants. `LoginOptions` is the `force` parameter, and `ProfileProvider` is what `fico_sdk.mcp` serves with, not a Python type (§6.3) |
| `fico_sdk.cache` | `fico_sdk::cache` | `info(home=None)`, `clear(home=None)` |
| `fico_sdk.uv` | `fico_sdk::uv` | `install(home=None)`, `path(home=None)`, `UV_VERSION`, `UV_ENV` |
| `fico_sdk.mcp` | `fico_sdk::mcp` | `serve_stdio(profile=None, home=None, mode=…, read_only=False, admin=False)` and `serve_http(…, host, port, allowed_hosts, allowed_origins)`, over `ProfileProvider` with a `Local`, as `fico mcp serve` does. They block until the transport closes; `Mode` and `SurfaceOptions` are a `StrEnum` and parameters. |
| `fico_sdk.tool` | `fico_sdk::tool` | `tools()` returns every catalog row as a `Tool` (`name`, `title`, `description`, `input_schema`, the hints); `Tool.call(arguments, platform=None, local=None)` calls it through `Tool::call`, for hosts that build their own agent loop. `ToolError` is a `FicoError` (§5.5). |

`home=None` means `config.home_dir()` everywhere (`FICO_HOME`, else `$HOME/.fico`), as in the CLI.

### 5.9 Runtime helpers

The runtime helpers run inside a workspace's code, not in a host: they read the run's input and options, write its output, metrics and assets where the Rust SDK's executor and the platform's runtime collect them, and log to stderr, which goes to the run's logs, never to stdout, which is a JSON workspace's output (§6.4). Their logic is the Rust SDK's (D11): its `decision::runtime` module, in `fico-sdk` 0.0.2 (§12). The Python SDK binds it as `fico_sdk.decision.runtime`:

```python
from fico_sdk.decision import runtime

run = runtime.load()                    # the input, and the options from workspace.yaml and the arguments
runtime.log("Solving...")               # to stderr: the run's logs
with runtime.redirect_stdout():         # what a library prints goes to the run's logs too
    solution = solve(run.input, duration=run.options["duration"])
runtime.write(
    output=solution,
    metrics={"cost": 42.0},
    assets=[…],
    options=run.options,
)
```

`load`, `write` and `log` are the Rust module's functions, one binding each, and `RuntimeRun` is the model that `load` returns. `redirect_stdout()` is the one helper of Python's own (§12): it points `sys.stdout` at `sys.stderr` for a block, so that a library that prints doesn't break a JSON workspace's output.

### 5.10 Docstrings and types

Every public item is documented as nextmv-py documents its own (R5): numpy-style docstrings, in Markdown, with the sections numpy's format defines. The text comes from the Rust SDK's rustdoc for the same item, so the two read alike, adapted to Python names and types. A docstring never documents private items, the tasks of §13 or this plan.

**Functions and methods** have, in this order:

1. A one-line summary, in the imperative ("Get a run, including its output."), as numpydoc's check requires, then a longer description when the item needs one.
2. **Parameters:** every parameter, as `name : type`, then its meaning. An optional parameter says `optional` when its default is `None`, and `default=<value>` otherwise, e.g. `polling : PollingOptions, optional` and `exist_ok : bool, default=False`, as nextmv-py writes them. Types use Python's names (`str`, `list[str]`, `os.PathLike`), not Rust's.
3. **Returns:** the type and what it holds; `None` returns need none. A generator has **Yields**.
4. **Raises:** every exception the call can raise, with when: the method's own errors from its Rust `# Errors` section (e.g. `InvalidError` for a bad argument), then the transport's, which every `Platform` method shares and its class docstring lists (`StatusError`, `ConnectError`, `RequestTimeoutError`…), named once as "and the errors that every `Platform` method raises".
5. **Examples:** a short, runnable example with keyword arguments, in doctest form (`>>>`), unless that would take more than a few lines of setup, as for SSO or push; then the section is left out, and the class's docstring or the reference docs show it.
6. **See Also**, optional, for the closest related method (`get_run` → `follow_run_logs`).

**Classes** have a summary, a description, "You can import `X` directly from `fico_sdk.decision`" with the import line as nextmv-py shows it, a **Parameters** section with every constructor parameter, and an example when it can be built simply. A model documents every field in an **Attributes** section instead, in the field's order, with its alias in the text: a Pydantic model has no `__init__` of its own, so numpydoc reports its Parameters as unknown (`PR02`). **Every field** of a model also has its own docstring right under it, the Rust field's rustdoc, as nextmv-py has, so IDEs show it on hover.

**Enums** have a summary, an **Attributes** section with every member and its value's meaning, and a docstring under each member, as nextmv-py's `StatusV2`. `UNKNOWN` says it stands for a value this SDK version doesn't know.

**Modules** have a summary and a bulleted list of their classes and functions, as nextmv-py's modules have; numpydoc rejects **Classes** and **Functions** sections (`GL06`). `fico_sdk/__init__.py`'s docstring maps the package, as the Rust crate's root does.

**Types (R4).** Every function and method has a type for each parameter and its return, `-> None` included, also private ones and tests, and `_core.pyi` types every binding. `mypy --strict` checks them, and `stubtest` checks the stubs against the built module (§8.2). `Any` appears only where the Rust SDK has free-form JSON (`serde_json::Value`).

**Enforced by `just lint`** (§8.2), on every push and in CI:

- `ruff check` with the `D` (pydocstyle, `convention = "numpy"`) and `ANN` (annotations) rules: every public item has a docstring, and every parameter and return has a type.
- `numpydoc lint`, with `numpydoc`'s validation, over the public API (its `exclude` setting skips private names and special methods, such as `__init__`, whose parameters the class documents): every parameter is documented and no other, in order; the summary is imperative and ends with a period; Returns and Raises are there; the types in the docstring match the signature's. It skips only the checks numpydoc marks optional that this plan leaves to judgment (`EX01`, examples; `SA01`, see also; `ES01`, an extended summary) and an enum's inherited `*values`. A stub skips the checks its one-line docstring fails until its task finishes it (§10).
- `pytest --doctest-modules`, which runs every example that needs no platform; the others are marked `+SKIP` (§7.2).

## 6. The Rust surface, mapped

This section lists every public item of `fico-sdk` at the pin (0.0.3) and its Python counterpart. The PR that moves the pin adds the items a new release brings (§9.1, rule 5).

### 6.1 `Platform` (104 methods) and `Local` (18 methods)

Each method keeps its Rust name and returns its Rust type's model (§5.2). "Task" is the §13 task that finishes the noun.

| Root | Rust file | # | Methods | Task |
| --- | --- | --- | --- | --- |
| `Platform` | `workspace` | 7 | `create_workspace`, `get_workspace`, `workspace_exists`, `list_workspaces`, `update_workspace`, `delete_workspace`, `push_workspace` | Reference slice; `push_workspace`: Workspace push |
| `Platform` | `build` | 6 | `create_build`, `get_build`, `build_exists`, `list_builds`, `update_build`, `delete_build` | Reference slice |
| `Platform` | `instance` | 6 | `create_instance`, `get_instance`, `instance_exists`, `list_instances`, `update_instance`, `delete_instance` | Instances |
| `Platform` | `run` | 12 | `get_run`, `get_run_information`, `get_run_input`, `get_run_logs`, `list_runs`, `update_run`, `cancel_run`, `delete_run`, `create_run`, `clone_run`, `compare_runs`, `track_run` | Platform runs |
| `Platform` | `run_asset` | 3 | `list_run_assets`, `get_run_asset`, `delete_run_asset` | Platform runs |
| `Platform` | `run_logs` | 1 | `follow_run_logs` | Following run logs |
| `Platform` | `upload` | 1 | `create_upload` | Platform runs |
| `Platform` | `data` | 1 | `upload_data` | Platform runs |
| `Platform` | `console` | 2 | `run_console_url`, `workspace_console_url` | Platform runs |
| `Platform` | `acceptance` | 5 | `create_acceptance`, `get_acceptance`, `list_acceptances`, `update_acceptance`, `delete_acceptance` | Acceptance tests |
| `Platform` | `scenario` | 6 | `create_scenario`, `get_scenario`, `list_scenarios`, `get_scenario_metadata`, `update_scenario`, `delete_scenario` | Scenario tests |
| `Platform` | `shadow` | 8 | `create_shadow`, `get_shadow`, `list_shadows`, `get_shadow_metadata`, `start_shadow`, `stop_shadow`, `update_shadow`, `delete_shadow` | Shadow tests |
| `Platform` | `switchback` | 8 | `create_switchback`, `get_switchback`, `list_switchbacks`, `get_switchback_metadata`, `start_switchback`, `stop_switchback`, `update_switchback`, `delete_switchback` | Switchback tests |
| `Platform` | `ensemble` | 5 | `create_ensemble`, `get_ensemble`, `list_ensembles`, `update_ensemble`, `delete_ensemble` | Ensembles |
| `Platform` | `input_set` | 5 | `create_input_set`, `get_input_set`, `list_input_sets`, `update_input_set`, `delete_input_set` | Input sets and managed inputs |
| `Platform` | `managed_input` | 5 | `create_managed_input`, `get_managed_input`, `list_managed_inputs`, `update_managed_input`, `delete_managed_input` | Input sets and managed inputs |
| `Platform` | `secrets` | 5 | `create_secrets`, `get_secrets`, `list_secrets`, `update_secrets`, `delete_secrets` | Secrets |
| `Platform` | `integration` | 7 | `create_integration`, `get_integration`, `integration_exists`, `list_integrations`, `update_integration`, `delete_integration`, `get_integration_health` | Integrations |
| `Platform` | `account` | 4 | `create_account`, `get_account`, `update_account`, `delete_account` | Account and SSO |
| `Platform` | `sso` | 7 | `create_sso`, `get_sso`, `enable_sso`, `disable_sso`, `update_sso`, `delete_sso`, `delete_sso_domain` | Account and SSO |
| `Local` | `workspace` | 7 | `delete_workspace`, `get_workspace`, `list_workspaces`, `register_workspace`, `workspace_registered`, `update_workspace`, `sync_workspace` | Local workspaces |
| `Local` | `run` | 9 | `create_run`, `get_run`, `get_run_information`, `get_run_input`, `get_run_logs`, `list_runs`, `clone_run`, `compare_runs`, `get_run_visuals` | Local runs and the executor |
| `Local` | `run_logs` | 1 | `follow_run_logs` | Following run logs |
| `Local` | `executor` | 1 | `execute_run`, which only the executor calls (§5.7); `with_executor` is `detached=` | Local runs and the executor |

The construction methods (`Platform::new`, `with_home`, `with_uv`, `with_console_url`, `with_push_progress`, `Local::new`, `with_home`, `with_uv`, `with_executor`) are the constructors' parameters and the per-call `progress=` (§5.2, §5.3).

**Local workspaces.** A `Local` method takes a `LocalWorkspaceRef` (an ID, a source directory or both) first, as Rust does. Python takes it as two parameters, `workspace_id=None` and `src=None`, which the binding puts into the struct, so `local.get_run(src=".", run_id="local-1234")` works with no extra type. The Rust SDK checks that at least one is set.

**Platform runs' input.** `create_run` and `clone_run` take Rust's input fields as they are: `input` (a `dict`), `input_file`, `input_dir`, `managed_input_id` or `upload_id`, exactly one, which the Rust SDK checks. `upload_data` also takes `bytes`, the SDK-only source that the tool schema leaves out.

**`sync_workspace`** takes the `Platform` it syncs to as a parameter, as Rust does: `local.sync_workspace(platform=platform, workspace_id=…, platform_workspace_id=…)`.

### 6.2 Module functions and types

| Rust | Python | Task |
| --- | --- | --- |
| `decision::manifest::{init, validate, write}` | `fico_sdk.decision.manifest.init(…)`, `validate(…)`, `write(workspace_dir, manifest)` | Manifest |
| `decision::tools()`, `tool::{Tool, ToolError, Context}` | `fico_sdk.tool.tools()`, `Tool`, `Tool.call(arguments, platform=None, local=None)`, `ToolError` (§5.8) | MCP server and tool catalog |
| `mcp::{serve_stdio, serve_http, Mode, SurfaceOptions, HttpOptions, RequestInfo}` | `fico_sdk.mcp.serve_stdio(…)`, `serve_http(…)`, `Mode` (§5.8). `RequestInfo` is not exposed: only a provider reads it, and the provider is `ProfileProvider` (§14) | MCP server and tool catalog |
| `config::{Config, Profile, EndpointOidc, Env, Resolved, Credential, EnvOverride, ProfileSet, ProfileDeleted, NamedProfile, ProfileRemoved, UnusedSession, SessionUsed, ProfileCreated, ProfileParams, PkceParams}`, `config::{home_dir, mask_api_key, email_domain, create_profile, get_profile, list_profiles, delete_profile}`, the constants | `fico_sdk.config`, one model per type (`Profile` is `ApiKeyProfile \| PkceProfile`), and `create_profile` with flat parameters for `ProfileParams` (§5.4). `ProfileCreated.team` is `fico_sdk.auth.Team` | Config and profiles; `create_profile`'s PKCE path: Auth |
| `auth::{sessions, login, ensure_token, logout, list_teams, resolve_team, sso_provider, login_profiles, logout_profiles, Session, LoginOptions, PendingLogin, LoggedIn, Team, SessionLogin, SessionLogout}`, the constants | `fico_sdk.auth` (§5.8). `PendingLogin.complete()` blocks until the browser calls back. `SessionLogin` and `SessionLogout` are discriminated unions whose `Failed` variant holds the `FicoError` | Auth |
| `cache::{info, clear, CacheInfo, CachedDependency, CacheCleared}` | `fico_sdk.cache` | Cache and uv |
| `uv::{install, path, UvInstalled, UV_VERSION, UV_ENV}` | `fico_sdk.uv` | Cache and uv |
| `Client`, `ClientBuilder`, `RequestBuilder`, `Response`, `Paginator`, `RetryPolicy`, `Method`, `TokenSource` | `fico_sdk.Client`, `Response`, `RetryPolicy`, `Method` (§5.8). `ClientBuilder` is the constructor, and `RequestBuilder` and `Paginator` are `Client.request()`'s parameters (`query`, `json`, `body`, `headers`, `bearer_token`, `no_auth`, `timeout`, `read_timeout`, `retry`) and `Client.paginate()`'s (the same but `json` and `body`, then `items_key` and `max_pages`). A `headers` value of `None` is `remove_header`, and `retry=RetryPolicy.none()` is `no_retry()`. `TokenSource` is not exposed (§14) | HTTP client |
| `Error`, `ProfileProblem`, `Result` | `fico_sdk.errors` (§5.5) | Full scaffolding |
| `VERSION` | `fico_sdk.RUST_SDK_VERSION`; `fico_sdk.VERSION` is this package's (§5.8) | Full scaffolding |
| `decision::platform::{DEFAULT_INSTANCE_ID, LATEST_INSTANCE_ID}` | Constants of `fico_sdk.decision` | Instances |
| `decision::runtime::{load, write, log, RuntimeLoadParams, RuntimeRun, RuntimeWriteParams}` | `fico_sdk.decision.runtime` (§5.9): `load`, `write` and `log`, whose parameters are the params structs' fields; `RuntimeRun` is a model; and `redirect_stdout()`, Python's own (§12) | Runtime helpers |
| `decision::platform::{PushProgress, PushEvent}` | `progress=` on `push_workspace`, and `PushEvent`, a discriminated union of one model per event, in `_types/push.py` (Rust keeps it in `platform/workspace.rs`, whose Python file is the reference slice's) | Workspace push |
| Every data type in `decision::types` (136 structs and enums) | One model or enum each (§5.4) | The task of its noun; shared run, polling and experiment types: Shared run types and polling |

### 6.3 Not exposed

Each item here has its reason.

- `LoginOptions` (`new`, `force`): its one field is the `force` parameter of `auth.login` and `auth.login_profiles`, as a params struct's fields are parameters (§5.2).
- `TokenSource`, and `ClientBuilder::token_source`: a Python token source would call Python from the transport on each request; `Platform.from_profile` already gives a token source that refreshes PKCE tokens. A later task adds it if a user needs it.
- `RequestInfo`, `ProfileProvider` (`new`, `from_profile`, `with_local`, `context`): they serve an MCP provider. `fico_sdk.mcp.serve_stdio` and `serve_http` build one from a profile, as `fico mcp serve` does, so Python never handles it.
- `Tool::new`, `Tool::with_title`, `local_only`, `read_only`, `read_only_in_remote_mode`, `destructive`: they build Rust tools; Python reads the catalog only (§14).
- `BoxFuture`: a Rust type alias.
- `Paginator::next`: `Client.paginate()` returns every item, as `collect` does.
- `Response::into_bytes`: `Response.bytes` holds them.
- `RequestBuilder::send_json`: `Client.request(…).json()` reads the same JSON.
- `RequestBuilder::remove_header` and `no_retry`: a `headers` value of `None`, and `retry=RetryPolicy.none()`.
- `Local::with_executor`: `Local(detached=…)` sets it to this package's executor (§5.7).
- `Resolved::client_builder`: `Resolved` is `#[non_exhaustive]`, so the bridge can't rebuild one from Python data; `Platform.from_profile` resolves and builds the client in one call. A later task adds a `Platform.from_resolved`-style binding (resolving again in Rust) if a user needs a client from an in-memory `Config`.
- `RunSyncOutcome`: it only appears flattened into `RunSyncResult`, whose Python union has one model per outcome, with the run's ID (§5.4).
- `impl From<ContentFormat> for Format`: Python builds `Format(format_input=FormatInput(input_type=…))`.

### 6.4 What workspace code reads and writes

This is the contract between the Rust SDK's local executor and a workspace's code, which the runtime helpers (§5.9) serve. It is fixed by the Rust SDK (`decision/local/executor.rs`, `decision/manifest.rs`) and the platform's runtime, not by this SDK.

- **Options:** command-line arguments, `-<name> <value>` per option, or the manifest's `configuration.options.format`.
- **Input:** a `json` workspace reads its input on stdin; a `multi-file` one in its `inputs/` directory, or the manifest's `multi-file` input path.
- **Output:** a `json` workspace writes its output on stdout; a `multi-file` one under `outputs/solutions/` or the manifest's solutions path. stderr goes to the run's logs.
- **Metrics and assets:** `outputs/metrics.json` and `outputs/assets.json`, or the manifest's `multi-file` paths.
- **Environment:** `PYTHONUNBUFFERED=1`, `PYTHONIOENCODING=utf-8`, `UV_SYSTEM_CERTS=true`.

## 7. Testing

Tests are behavior tests of the Python API, in `tests/`, with pytest. No test reaches the platform except the live suite (§7.3), and none writes outside a temporary `FICO_HOME`.

### 7.1 Drift: the models match the Rust types

The Rust signatures are checked when the bridge compiles; the models are not, so two tests compare them with the Rust SDK:

- **Schemas.** The bridge's `testing` feature (§7.2), which `just test` builds and the wheels leave out, gets `_core._testing.schema(type_name)`: the JSON Schema of a Rust type that derives `JsonSchema`, made with `schemars` (already in the tree through `fico-sdk`), as the Rust SDK makes its tool schemas. `tests/drift/test_models.py` compares each with its model's `model_json_schema(by_alias=True, mode="validation")`: the same properties, the same required ones, the same enum values (with `UNKNOWN`, which Rust leaves out), and compatible types. Types without `JsonSchema` (most root-module types) are checked by the round trip only.
- **Round trip.** For every model, `tests/drift/test_round_trip.py` sends a sample JSON through the Rust type and back (`_core._testing.round_trip(type_name, json)`, behind the same feature), then through the model and back, and checks both give the same JSON. The samples are the Rust SDK's own test fixtures where they exist, else the scaffold's.
- **Every type, by name.** `src/testing.rs` lists every type of `decision::types`, and the root-module types that serde reads and writes (`RuntimeRun`, `CacheInfo`, `CachedDependency`, `CacheCleared`, `UvInstalled`, `Config`, `Profile`, `EndpointOidc`, `Team`), so no later task edits it. `tests/drift/__init__.py` finds the models in `fico_sdk.decision` and in the root modules that exist yet, by the Rust type's name: every model of `fico_sdk.decision` must be a Rust type, and the root modules' models that the bridge doesn't list are left alone. A model is checked as soon as its task adds it.
- **Samples.** `tests/drift/samples/<rust file>.json` holds `{"<type name>": [<sample>, …]}`, one file per file of the Rust SDK's types, which each noun's task adds; every enum gets a sample per value from its members. Every finished model needs a sample, which a test checks. Timestamps are written as Pydantic writes them back (`Z`, six digits of microseconds or none), since a model reads them as `datetime` and Rust keeps their text.
- **Stubs.** A scaffold stub whose class still has its `TODO(` (§10) skips both tests, until its task finishes it.

### 7.2 Behavior: each method against a mock server

- `tests/mock_server/` is an in-house HTTP server (stdlib `http.server` on a free port, in a thread), as the Rust SDK has its own: it records requests and answers with queued responses. No test dependency beyond pytest.
- `tests/support/` builds a `Platform` on it (`platform(server)`, and `core_platform(server)` for the bridge's own root), a `Local` (`local(home)`) and a fake `uv` (`fake_uv(directory)`); `tests/conftest.py` has the `server` fixture and the `home` fixture, a temporary `FICO_HOME`. The tests import them as `mock_server` and `support` (pytest's `pythonpath`). The tasks that need workspaces add them there.
- **Per method:** one test that calls it with every parameter set, asserts the request (method, path, query, body), and decodes a realistic response, so a parameter that doesn't reach Rust fails. The Rust SDK's own tests already cover the rules (R1), so these tests check the wiring, not the behavior.
- **Cross-cutting tests** (the scaffold's `tests/test_bridge.py`, which calls the bindings of `_core` directly): arguments and results convert both ways (D4); errors map to their classes with their attributes and causes (§5.5), each through a real call, since the Rust `Error` variants can't be built outside the Rust SDK; a Rust panic is a `FicoError`, not a `BaseException`; Ctrl-C cancels a blocked call (`SIGINT` to the test process during a call that polls), and a call on another thread is never woken by a timer; a call through `asyncio.to_thread` doesn't block the event loop; callbacks run on the calling thread, in order, may call the SDK, and a callback's exception cancels the call; calls from many threads at once work, on the regular and the free-threaded build; a forked child starts its own runtime (Linux only: on macOS, a child forked from a process that used libdispatch, as Rust's threads do, can't use it); nothing is printed to stdout or stderr (R7); `repr()` and error messages never show the bearer token. The panic, callback and wait paths have no real call yet, so the bridge's `testing` feature adds `_core._testing` (`panic`, `emit`, `sleep`, `wakeups`, `emits_cancelled`), which `just develop` builds and the wheels leave out.
- **Local runs** run a shell-script `binary` workspace and a Python workspace with the fake `uv`, end to end, attached and detached, on Linux and macOS.
- **Docstrings:** `pytest --doctest-modules` runs the examples that need no platform, such as building a model; the ones that need the platform or a workspace are marked `# doctest: +SKIP`. Their checks are §5.10's.

### 7.3 Live suite

A full feature run-through of the platform, live against the API, as nextmv-py runs `tests/integration/cloud/test_integration_cloud.py` and the Rust SDK runs its port of it (`tests/decision_platform_integration/`). It runs the built wheel, not the source tree, with `FICO_API_KEY` (and `FICO_ENDPOINT`, by default the Rust suite's), on a JSON and a multi-file workspace at the same time, each with its own workspace and FICO home, from the Rust suite's fixtures (`python-hello-world` and `python-ortools-multiknapsack-multiexcel`, copied).

Its stages are nextmv-py's, in its dependency order, plus the two that the Rust suite added:

| Stage | After | What it checks |
| --- | --- | --- |
| `init_workspace` | — | Create the workspace (nextmv-py's `init_app`). |
| `push` | `init_workspace` | Push the fixture, with its progress events, the SDK's `uv` installed into the new FICO home, then a second push that takes every dependency from the cache (nextmv-py's `community_push`). |
| `builds` | `push` | Create, check, get, list, update and delete builds (`versions`). |
| `instances` | `builds` | Create two instances, check, get, list, update, lock and unlock them, and set the workspace's default. |
| `runs` | `instances` | Create runs with each input type (inline, uploaded, managed input), follow their logs, wait for them, read their information, input, logs and output, list and compare them. |
| `clone_runs` | `runs` | Clone runs with and without a new input or configuration. |
| `managed_inputs` | `runs` | Create managed inputs from a run and an upload, get, list, update, delete. |
| `input_sets` | `instances`, `runs` | Create input sets from runs and managed inputs. |
| `scenario_tests` | `input_sets` | Create, wait for, read, update and delete a scenario test. |
| `acceptance_tests` | `input_sets` | Create, wait for, read, update and delete an acceptance test. |
| `shadow_tests` | `instances` | Create, start, read, stop, update and delete a shadow test. |
| `switchback_tests` | `shadow_tests` | The same for a switchback test, after the shadow test, so the two don't share runs. |
| `secrets` | `push` | Create a secrets collection, run with it, get it (masked values), list, update and delete it. |
| `ensembles` | `instances` | Create an ensemble definition, run it, get, list, update and delete it. |
| `track_runs` | `instances` | Track external runs, read and delete one (Rust suite). |
| `local_sync` | `push` | Run the fixture locally, detached, and sync the run to the platform. |
| `cleanup` | every stage | Delete the instances and the workspace, even when a stage failed; print the workspace ID if that fails. |

- **Stages run in parallel** where nextmv-py's `@needs` allow, on a thread pool (`concurrent.futures`), as the Rust suite does with `tokio::join!`. So the suite also tests the SDK from many threads at once, and takes minutes, not the sum of its stages.
- **It is the Rust suite's, stage for stage.** Where that suite found the platform differs from nextmv-py's (masked secrets, the shadow test's baseline instance, deleting a tracked run, since the platform refuses to delete a run that an experiment holds), the Python suite does what the Rust one does, and says so in a comment.
- `just integration [json|multi_file]` runs it; it is marked `integration`, which pytest skips by default.
- `.github/workflows/integration.yml` runs each suite in its own job, as the Rust SDK's does, with the `FICO_API_KEY` repository secret, on pushes to `main` and by hand, without `cancel-in-progress`, since a cancelled run leaves its workspaces behind.

## 8. Building and checks

### 8.1 Contributor setup

```sh
git clone https://github.com/fico-dev/python-sdk.git && cd python-sdk
just setup        # scripts/setup.sh: the tools, the toolchains, the venv, the pre-push hooks
just develop      # maturin develop: builds the bridge into .venv, editable
just verify       # every check of §8.2
just hooks        # every pre-push hook, by hand
```

It needs rustup (`rust-toolchain.toml` pins the Rust SDK's toolchain), `just`, `cargo-deny`, `uv`, `git` and a C compiler (the Rust SDK's TLS stack builds `aws-lc-sys`). `uv` installs Python (`.python-version`: 3.11, the oldest supported, so the checks catch newer syntax) and the dev tools, pinned in `pyproject.toml`'s `dev` group and `uv.lock`: `maturin`, `pytest`, `ruff`, `mypy`, `numpydoc`, `pre-commit` and `zizmor`. `Cargo.lock` and `uv.lock` are committed.

`pyproject.toml` holds the package metadata (`fico-sdk`, Apache-2.0, `requires-python = ">=3.11"`, one runtime dependency: `pydantic>=2.12,<3`; the version is `Cargo.toml`'s, `dynamic = ["version"]`, so `fico_sdk.VERSION` is always the wheel's), maturin's settings (`python-source = "python"`, `module-name = "fico_sdk._core"`, `features = ["abi3"]` by default, with the release passing `abi3t` for the free-threaded wheel, §11.1; no `pyo3/extension-module`, which PyO3 0.30 deprecates), and the tools' settings. uv manages `.venv` and the dev tools but never builds the project (`[tool.uv] package = false`, as in the CLI): `just develop` is `maturin develop --uv`, and `just test` and `just typecheck` run it first, so `uv run` never starts a release build of its own.

### 8.2 Checks

Each check is a `just` recipe, a pre-push hook and a CI job of the same name, as in rust-sdk and cli.

| Check | Recipe | Command |
| --- | --- | --- |
| Formatting | `just fmt-check` | `cargo fmt --check` and `ruff format --check`; `just fmt` rewrites |
| Lint | `just lint` | `cargo clippy --all-targets --features abi3,testing -- -D warnings`, `ruff check` (with the `D` docstring rules, numpy convention, and the `ANN` annotation rules) and `numpydoc lint` over the public API: every item documented, every parameter, return and exception in its docstring, every parameter and return typed (§5.10) |
| Types | `just typecheck` | `mypy --strict python tests` (no untyped definition, no implicit `Any`), and `python -m mypy.stubtest fico_sdk._core`, which checks `_core.pyi` against the built module |
| Build | `just build` | `maturin build --release`: the optimized wheel, as users get it |
| Tests | `just test` | `maturin develop` with the `testing` feature, then `pytest` (§7.1 and §7.2, doctests included) |
| Dependencies | `just deny` | `cargo deny check` against `deny.toml` |
| Workflows | `just zizmor` | `zizmor` over the workflows and the Dependabot config: unpinned actions, template injection and the like |

- **Hooks.** `.pre-commit-config.yaml` has one `local` hook per check (`stages: [pre-push]`, `always_run`, `pass_filenames: false`), plus `just clean-stale` first, with the CLI's comments and its rules for small output. `scripts/setup.sh` installs them from a venv in the git dir that every worktree shares, as the CLI does.
- **CI.** `.github/workflows/ci.yml`, "CI/CD checks", on pull requests and pushes to `main`: one job per check, named `python-sdk / <check>`, on `ubuntu-24.04`, with the CLI's pinned actions and harden-runner, `rustup toolchain install`, `just` and `uv`. The build job also runs on `macos-15` and `windows-2025`, and so does the test job, since the executor and paths differ there, on Python 3.11 and the newest release, and on the newest free-threaded release (`3.15t`) with the `abi3t` build. Dependabot (`.github/dependabot.yml`) updates the actions, `Cargo.lock` and `uv.lock` weekly, and `.github/CODEOWNERS` gives the build and CI files to `@fico-dev/dev`, as in the CLI.
- **Docs.** The Reference docs task (Wave 5) adds `just doc`, which builds the API reference (§11.3) and fails on a warning, with its hook and its CI job.
- **The pin.** `fico-sdk`'s version in `Cargo.toml` names a crates.io release. A task that needs a newer Rust SDK moves it, runs `cargo update -p fico-sdk` and reads the Rust SDK's changelog for new public items (§9.1, rule 5).

## 9. Recipe: implementing a task

### 9.1 Ground rules

Every task follows them, without exception.

1. **Named for the task** (R11).
    - Branch: the task's name in kebab case, e.g. `instances`, after the number of the task's GitHub issue when there is one, e.g. `12-instances`.
    - Commits: every commit pushed on the branch has an imperative subject under 72 characters, e.g. `Add the instance models`.
    - PR title: `Wave N — <name>`, the task's name, e.g. `Wave 4 — Instances`.
    - PR description: its first line is `Closes #N.` when the task has a GitHub issue.
2. **One git worktree per task:** `git worktree add ../python-sdk-<branch> -b <branch> origin/main`, removed with `git worktree remove ../python-sdk-<branch>` after the merge.
3. **The Rust SDK at the pin is the source of truth** (R2). A Rust SDK behavior that looks wrong is reported to the Rust SDK and fixed there, never worked around in Python (R1).
4. **Stay in your files** (R9). A task edits only the files it owns. Shared files (`Cargo.toml`, `pyproject.toml`, every file in `src/`, `_core.pyi`, `platform.py`, `local.py`, `decision/__init__.py`, `errors.py`, `tests/support/`, `tests/mock_server/`) take small additive changes only, and the scaffold writes their lines ahead of time so most tasks never touch them. Before merging, rebase onto `main` and run `just verify` again.
5. **The pin.** A task that needs a Rust SDK change moves the `fico-sdk` pin to the first release that has it, runs `cargo update -p fico-sdk`, and fixes what the new version breaks: the bridge's declarations, and the Python side of its own items. It also reads the Rust SDK's changelog: every public item the new version adds gets a row in §6 and its Python counterpart, or a reason in §6.3. On a conflict, keep the newer version.
6. **The checks.** The pre-push hooks run on every push, and `just verify` passes before the PR opens (§8.2). Never push with `--no-verify`.
7. **No product logic** (R1) and **no output** (R7).

### 9.2 Steps for a noun's task

1. Read the Rust files of the noun at the pin: the methods (`decision/platform/<noun>.rs` or `decision/local/<noun>.rs`), their params structs, their types (`decision/types/<noun>.rs`), their rustdoc and their tests.
2. **Models.** Write `_types/<noun>.py` (§5.4), which the scaffold left empty but for the stubs of the types that other tasks use too: every field, with its type, alias, default and docstring, taken from the Rust field's rustdoc, and each class's and enum's numpy docstring (§5.10): summary, import line, Parameters (or Attributes for an enum) with every field, and an example when one is short.
3. **Methods.** Write the methods in the mixin of `_<root>/<noun>.py`, which the scaffold left empty: every parameter of the Rust params, required ones first, optional ones with their defaults (D6), and the numpy docstring of §5.10, from the method's rustdoc: an imperative summary, every parameter, the return, every exception from the method's own `# Errors` section and the shared ones, and a short example with keyword arguments unless that would be complicated. Every parameter and the return are typed. The bindings are the scaffold's and already work (§5.2): a noun's task writes no Rust, unless its methods take a callback or a Rust type that is not data, which its description says.
4. **Tests.** `tests/test_decision_<root>_<noun>.py` against the mock server (§7.2), and the noun's samples for the round-trip test (§7.1).
5. **Remove the stubs** in your files: every `TODO(<branch>)`, every `# numpydoc ignore=`, every `raise NotImplementedError` and every one-line stub docstring of §10. `just verify` passes, with its docstring and type checks, and so do the drift tests for your items.
6. **Mark the task done in this plan** (§15), in the same PR: replace its `To do` with `✅ Done ([#N](PR link)).`, add `As built:` with the decisions later tasks rely on, and fix every section the task built differently. Edit only your own §15 entry; the blank lines between entries let parallel PRs merge without conflicts.

Tasks that are not about a noun (bootstrap, CI, scaffolding, runtime, executor, auth, release) follow steps 1, 5 and 6, with the rest in their own descriptions.

## 10. Stub convention (scaffold)

The scaffold (Wave 2) writes the whole bridge, working: every `bind!` declaration of `platform.rs`, `local.rs` and `modules.rs` from the Rust signatures at the pin (§5.2), and the hand-written bindings as stubs. On the Python side, it writes every shared file once, so that later tasks never edit them: `fico_sdk/__init__.py`, `errors.py`, `_models.py`, `_convert.py`, `decision/__init__.py`, `platform.py`, `local.py` and `_core.pyi`, which types every binding. Every noun's mixin and types module exists, nearly empty, with a TODO naming the task that writes it, so each task writes its models and methods in its own files:

```python
# python/fico_sdk/decision/_platform/instance.py
class InstanceMixin(_PlatformBase):
    """The instance methods of `Platform`."""

    # TODO(instances): add the instance methods: `create_instance`, `get_instance`,
    # `instance_exists`, `list_instances`, `update_instance` and `delete_instance`.
```

```python
# python/fico_sdk/decision/_types/instance.py
__all__: list[str] = []

# TODO(instances): add the instance models and enums.
```

`decision/__init__.py` re-exports each types module with `*` and adds its `__all__`, so a task adds names only in its own file's `__all__`. The root modules that a task owns (`config.py`, `auth.py`, `cache.py`, `uv.py`, `mcp.py`, `tool.py`, `decision/manifest.py`, `decision/runtime.py`) are its own to create.

- **The TODO** names the task that writes the item, by its branch name without the issue number (§9.1), and the item.
- **The types that more than one task uses** are stubs in their own file, so parallel tasks don't wait for each other: `ContentFormat`, `Format`, `FormatInput` and `FormatOutput` (run), `PollingOptions` (polling), `ControlType` and `ManifestOptionType` (manifest), `AccountMemberRole` (account), `StopIntent` (shadow), and `InputSet` and `ManagedInput` (input set), which the scenario tests use. A stub enum is complete: every member, with `UNKNOWN` where Rust has one. A stub model has the Rust fields, with their types, aliases and defaults, and a one-line docstring each; its task checks them against the Rust types, which the drift tests then enforce. A type that only tasks blocked by its own task use is not a stub (§13).
- **A hand-written binding's stub** (callbacks, Rust types that are not data) raises `NotImplementedError` with the item's Python name. It never panics.
- **Stub docstrings are one line** (the imperative summary) and every stub is fully typed, so `ruff` and `mypy` pass from the start.
- **numpydoc skips a stub** through numpydoc's own inline ignore: right under the TODO, `# numpydoc ignore=` lists the checks the one-line docstring fails: `PR01` when the stub has parameters, which it doesn't document, and `RT01` when it returns a value, since it has no Returns section. A stub that fails neither has no comment. numpydoc applies the comment to the last `def` or `class` before it, so it comes before any nested one, and it reads the rest of the line as check codes, so nothing follows them. The task that finishes the item removes it with the TODO, so the item's checks start when the task lands.
- **Release gate.** Before 0.1.0, CI fails on any `TODO(` and any `NotImplementedError` in `src/` and `python/`, and on any `numpydoc ignore` in `python/`, so `numpydoc lint` checks every public item from then on (Wave 6).

## 11. Distribution

### 11.1 Wheels

- **Targets:** the CLI's seven: Linux amd64 and arm64, each a manylinux (glibc 2.17 on amd64, 2.28 on arm64) and a musllinux wheel; macOS arm64; Windows amd64 and arm64. No Intel Mac wheel (D17).
- **Two wheels per target** (D7): `cp311-abi3`, which every CPython from 3.11 installs, and `cp315-abi3t`, which the free-threaded build of CPython from 3.15 installs (and the regular one could, but pip picks `abi3`). They are the same code, built with PyO3's `abi3-py311` or `abi3t-py315` feature through a cargo feature of the bridge each (`abi3`, `abi3t`), which maturin passes per build. The `abi3t` wheel must be built with a free-threaded CPython 3.15 interpreter (`maturin build --features abi3t -i python3.15t`), and maturin 1.16 tags it `cp315-abi3.abi3t`; with any other interpreter, `--features abi3t` builds a version-specific wheel (`cp311-cp311`). Plus an sdist, which builds from source with a Rust toolchain.
- **Built by** `PyO3/maturin-action` in `.github/workflows/release.yml`, the Linux ones in manylinux and musllinux containers, as in the CLI. Building `aws-lc-sys` in those containers is the first risk the release task checks.
- **Smoke test:** each wheel is installed in a fresh venv, the `abi3` one on CPython 3.11 and the newest release and the `abi3t` one on the newest free-threaded release (`3.15t`), and imported, and `fico_sdk.VERSION` and `fico_sdk.RUST_SDK_VERSION` are printed, on its own runner. On `3.15t` it also checks that importing it leaves the GIL off (`sys._is_gil_enabled()` is false).

### 11.2 Versions and publishing

- SemVer, staying on `0.x` until the SDK is stable. `fico_sdk.VERSION` is the package's version, independent of the Rust SDK's (`RUST_SDK_VERSION`).
- A `v<version>` tag on `main` starts `release.yml`: it builds every wheel and the sdist, runs the smoke tests, publishes the GitHub release, then uploads to PyPI with trusted publishing.
- `CHANGELOG.md` gets an entry per release.
- PyPI's `fico-sdk` is free on 2026-11-09. Whoever holds FICO's PyPI account claims it with trusted publishing for `fico-dev/python-sdk`; until then the publish job is skipped, with a warning, as the CLI's channels are.
- Installing is `pip install fico-sdk` or `uv add fico-sdk`.

### 11.3 Docs

- Every public item's docstring is its reference (R5). The API reference is generated from the built package's docstrings and `_core.pyi` (the Reference docs task picks the generator among the ones that read numpy docstrings and render Markdown, for Zensical, which the docs site uses).
- `just doc` builds it; the docs site pulls it in, with `llms.txt`.
- `README.md` has the install command, a quick start (a profile, a push, a run) and links; `CONTRIBUTING.md` has §8.1, the checks and the ground rules.

## 12. What the Python SDK needs from the Rust SDK

Each need below is a Rust SDK change, made there first, that blocks the Python task that needs it (D12). It doesn't move the Python task to a later wave; the task waits inside its wave until a `fico-sdk` release has it (§13).

| # | Need | For | Status |
| --- | --- | --- | --- |
| P1 | **Runtime helpers for workspace code** (`decision::runtime`): read a run's input (stdin for `json`, `inputs/` or the manifest's path for `multi-file`), resolve its options from `workspace.yaml` and the command line (`-name value`, or the manifest's options `format`) with their types and defaults, write the output (stdout or the solutions path), the metrics (`outputs/metrics.json`) and the assets (`outputs/assets.json`), all as the local executor and the platform read them (§6.4), and log a line to stderr, the run's logs. Never prints anything but the output to stdout. nextmv-py's `input.py`, `options.py`, `output.py` and `logger.py` are the behavior reference, without statistics, text and CSV formats, and without `redirect_stdout`, which only the Python side can do: the Python task adds it, as a context manager over `sys.stdout`, if a workspace's own libraries print to stdout. | Runtime helpers (§5.9) | Released in `fico-sdk` 0.0.2, as `decision::runtime` |

Nothing else: every other Python task uses the Rust SDK as it is at the pin. A task that finds a new need adds a row here and asks for the Rust SDK change, instead of writing Python code (R1).

P1 also keeps the binding thin: the Rust functions take and return data (JSON values, paths and plain structs), not Rust-only types, so another SDK binds them without wrapping any Rust type.

## 13. Tasks

Every task is titled `Wave N — <name>` and lists its direct blockers. Each can be done on its own: it owns the files of its row, reads its Rust items and their files at the pin, and follows the ground rules (§9). This plan has the full rules.

**Waves.** A wave holds every task that can run in parallel once the earlier waves have merged: a task's wave is one more than the latest wave among its blockers. A Rust SDK change (§12) doesn't move a task to a later wave; the task waits inside its wave until a `fico-sdk` release has it. Tasks of the same wave own different files (R9), so their PRs don't conflict.

**Wave 0**

| Task | Owns | Blocked by |
| --- | --- | --- |
| Design for the Python SDK | This plan, `plans/01-python-sdk-design.md`, and the tasks of this section | — |

**Wave 1**

| Task | Owns | Blocked by |
| --- | --- | --- |
| Repo bootstrap | `Cargo.toml` (the bridge crate, the `fico-sdk` pin, PyO3 0.30 with the bridge's `abi3` and `abi3t` features, §11.1, `tokio`, `serde`, `serde_json`, the lints of rust-sdk), `Cargo.lock`, `rust-toolchain.toml` (rust-sdk's pin), `pyproject.toml` (§8.1: metadata, maturin, the `dev` group, and the ruff, mypy, numpydoc and pytest settings of §5.10 and §8.2), `uv.lock`, `.python-version`, the `justfile` (`setup`, `develop`, `build`, `test`, `fmt`, `fmt-check`, `lint`, `typecheck`), `scripts/setup.sh` (the tool checks, the toolchain, `cargo fetch`, `uv sync`), `README.md`, `CONTRIBUTING.md` (prerequisites, setup, common tasks, style), `.gitignore`, a minimal `src/lib.rs` and `python/fico_sdk/__init__.py` with `VERSION` and `RUST_SDK_VERSION`, and one test that imports them | Design for the Python SDK |

**Wave 2**

| Task | Owns | Blocked by |
| --- | --- | --- |
| CI/CD checks and pre-push hooks | §8.2: `.github/workflows/ci.yml`, `.github/dependabot.yml`, `.github/CODEOWNERS`, `.gitattributes`, `.pre-commit-config.yaml`, `deny.toml`, `scripts/clean.sh`, the `justfile` recipes `deny`, `zizmor`, `clean`, `clean-stale`, `hooks` and `verify`, the hook steps of `scripts/setup.sh`, and the CONTRIBUTING sections on hooks and cleaning | Repo bootstrap |
| Full scaffolding | All of §5.1 and §10. The whole bridge (`src/`), working and tested (`tests/test_bridge.py`, §7.2): the runtime, the conversions, the callbacks, the `bind!` macro and every declaration in `platform.rs`, `local.rs` and `modules.rs`, the errors of §5.5, the roots and their constructors (`Platform(client, home, uv, console_url)`, `Local(home, uv, detached)` with the executor's registration, §5.7), and `Client(base_url, bearer_token=…)`, since every test builds a `Platform` on the mock server; the other hand-written bindings as stubs, and the `testing` feature's helpers. `_core.pyi`. The shared Python files (`__init__.py`, `errors.py`, `_models.py`, `_convert.py`, `decision/__init__.py`, `platform.py`, `local.py`), every mixin and types module, nearly empty, the stubs of the types that more than one task uses (§10), `_executor.py` as a stub, `tests/mock_server/` and `tests/support/` | Repo bootstrap |

**Wave 3.** Every task is blocked by both Wave 2 tasks: CI/CD checks and pre-push hooks, and Full scaffolding.

| Task | Owns | Blocked by |
| --- | --- | --- |
| Reference slice: workspaces and builds | `Platform`'s workspace (all but `push_workspace`) and build methods: `_platform/{workspace,build}.py`, `_types/{workspace,build}.py` and their tests. It is the pattern every Wave 4 noun copies, and its PR says what the others should copy | Both Wave 2 tasks |
| Shared run types and polling | `_types/{run,polling,experiment}.py` and the drift tests (§7.1: `schema` and `round_trip` in the bridge's `testing` feature, `test_models.py`, `test_round_trip.py`), so the nouns that use `Format`, `RunConfiguration`, `PollingOptions` or `ExperimentStatus` find them done | Both Wave 2 tasks |
| Manifest | `fico_sdk.decision.manifest` (`init`, `validate`, `write`) and `_types/manifest.py` | Both Wave 2 tasks |
| Config and profiles | `fico_sdk.config` (every function and type of §6.2 but the PKCE login inside `create_profile`, which is Auth's), and `from_profile` on both platform roots (`_platform/profile.py`), with their bindings in `src/config.rs` | Both Wave 2 tasks |
| Cache and uv | `fico_sdk.cache`, `fico_sdk.uv` | Both Wave 2 tasks |
| HTTP client | The rest of `fico_sdk.Client` (`request`, `get`, `post`, `put`, `patch`, `delete`, `paginate`, `with_bearer_token`, and the constructor's other parameters), `Response`, `RetryPolicy`, `Method`: `http.py` and its bindings in `src/http.rs` | Both Wave 2 tasks |
| MCP server and tool catalog | `fico_sdk.mcp` and `fico_sdk.tool` (§5.8), with their bindings in `src/mcp.rs` and `src/tool.rs`. Their tests write a profile into a temporary `FICO_HOME` by hand, so they don't wait for Config and profiles | Both Wave 2 tasks |

**Wave 4.** Every task but Auth is blocked by the Reference slice, because it is the pattern, and by Shared run types and polling when it uses its types.

| Task | Owns | Blocked by |
| --- | --- | --- |
| Instances | `_platform/instance.py`, `_types/instance.py` | Reference slice, Shared run types and polling |
| Input sets and managed inputs | `_platform/{input_set,managed_input}.py`, `_types/input_set.py` | Reference slice, Shared run types and polling |
| Ensembles | `_platform/ensemble.py`, `_types/ensemble.py` | Reference slice |
| Secrets | `_platform/secrets.py`, `_types/secrets.py`, with `SecretStr` values and `without_values()` | Reference slice |
| Shadow tests | `_platform/shadow.py`, `_types/shadow.py` | Reference slice, Shared run types and polling |
| Switchback tests | `_platform/switchback.py`, `_types/switchback.py` | Reference slice, Shared run types and polling |
| Acceptance tests | `_platform/acceptance.py`, `_types/acceptance.py` | Reference slice, Shared run types and polling |
| Scenario tests | `_platform/scenario.py`, `_types/scenario.py` | Reference slice, Shared run types and polling |
| Account and SSO | `_platform/{account,sso}.py`, `_types/{account,sso}.py` | Reference slice |
| Integrations | `_platform/integration.py`, `_types/integration.py` | Reference slice |
| Platform runs | `_platform/{run,run_asset,upload,data,console}.py`, `_types/upload.py` | Reference slice, Shared run types and polling |
| Following run logs | `follow_run_logs` on both roots (`_platform/run_logs.py`, `_local/run_logs.py`), with their bindings in `src/logs.rs` and the callback rules of §5.3. Its local tests write a run directory with `tests/support`, so it doesn't wait for Local runs | Reference slice, Shared run types and polling |
| Workspace push | `push_workspace` (its one method in `_platform/workspace.py`) with `progress=` and its binding in `src/push.rs`, and the `PushEvent` models in `_types/push.py` | Reference slice |
| Local workspaces | `_local/workspace.py`, `sync_workspace` included, and `_types/local_workspace.py` | Reference slice, Shared run types and polling |
| Local runs and the executor | `_local/run.py`, `_executor.py` and the `execute_run` binding (§5.7), and the end-to-end local tests, attached and detached | Reference slice, Shared run types and polling |
| Auth | `fico_sdk.auth`, `PendingLogin`, and the PKCE path of `config.create_profile`, with their bindings in `src/auth.rs`, tested with the mock server as the identity provider | Config and profiles |
| Runtime helpers | `fico_sdk.decision.runtime` (§5.9) | Reference slice |
| Agent workflow and guardrails | The repo's agent guide and skills, as the Rust SDK has its own: how to add a method, a model or a field, and run the checks | Reference slice, Shared run types and polling |

**Wave 5**

| Task | Owns | Blocked by |
| --- | --- | --- |
| Live integration suite | §7.3: nextmv-py's full feature run-through, stage for stage, in `tests/integration/`, with its fixtures, `.github/workflows/integration.yml` and the `integration` recipe | Reference slice, and the Wave 4 tasks its stages use: Instances to Scenario tests, and Platform runs to Local runs and the executor |
| Release builds | §11.1: `.github/workflows/release.yml` with the seven targets, the sdist, the smoke tests and a skipped PyPI job, `CHANGELOG.md`. In Wave 5 by D20, though its blockers would allow it earlier | Both Wave 2 tasks |
| Reference docs | §11.3: the generator, `just doc` with its hook and CI job (§8.2), the hand-off to the docs site. It documents what is finished when it lands, and everything by the release gate | Reference slice, Shared run types and polling |

**Wave 6**

| Task | Owns | Blocked by |
| --- | --- | --- |
| Release gate and 0.1.0 | The checks of §10 (no `TODO(`, no `NotImplementedError`, no `numpydoc ignore`, so `numpydoc lint` checks every public item), PyPI trusted publishing, removing every plan and nextmv mention from code comments, and publishing `v0.1.0` | Every other task |

**Rust SDK changes** (§12): the runtime helpers (P1), released in `fico-sdk` 0.0.2.

In all, 33 tasks: 1 in Wave 0, 1 in Wave 1, 2 in Wave 2, 7 in Wave 3, 18 in Wave 4, 3 in Wave 5 and 1 in Wave 6.

## 14. Out of scope

- **Product logic** of any kind (R1). A need is a Rust SDK change (§12).
- **What the Rust SDK leaves out:** batch experiments, run statistics, marketplace, community apps (the examples are the CLI's), the text and CSV content formats, `app.yaml` (deprecated for `workspace.yaml`), the account queue, deprecated aliases, visuals of platform runs.
- **nextmv-py's patterns that this SDK fixes:**
    - `*_with_polling` and `*_with_result` variants: polling is a parameter, and a create is followed by a get with `polling`.
    - `no_pagination`: lists page through everything.
    - Data that holds a client (`Application`, whose methods make requests): models are plain data, and `Platform` and `Local` have the behavior (D5).
    - Bare `Exception`s and leaked `requests` errors: §5.5.
    - Printing (`verbose=True`, `rich`): the SDK never prints (R7); push reports progress to a callback.
    - The CLI, its dependencies (`typer`, `rich`, `questionary`) and the plotting ones (`folium`, `plotly`): D16. The Rust SDK renders local visuals itself.
    - `safe_id`, `from_dict` with class information, `BaseModel.from_dict`: the Rust SDK generates IDs, and models parse with Pydantic.
- **An async API** (`AsyncPlatform`, `AsyncLocal`): dropped by D8. Async code uses `asyncio.to_thread` (§5.6). A later task can add it without breaking anything.
- **Python implementations of Rust traits:** a Python `TokenSource`, a custom MCP provider, Python functions as MCP tools (§6.3). A later task adds one if a user needs it.
- **Other interpreters:** PyPy and GraalPy, and the free-threaded builds of 3.13 and 3.14 (`cp313t`, `cp314t`), which have no stable ABI and would need a wheel per version (D7). A later task adds them if users ask; PyO3 0.30 supports them.
- **Intel Macs** (D17), as in the CLI.
- **Frozen applications** (PyInstaller): `sys.executable` is not a Python there, so they use `Local(detached=False)`.

## 15. Progress

One entry per §13 task, in §13 order. The PR that implements a task marks it done here (§9.2, step 6).

* **Design for the Python SDK** (Wave 0): ✅ Done.

* **Repo bootstrap** (Wave 1): ✅ Done. As built:
    - **Build:** `maturin develop --uv --locked` builds `fico_sdk._core` into `.venv`, editable; uv never builds the project (`[tool.uv] package = false`). `fico_sdk.VERSION` is `Cargo.toml`'s version (`dynamic = ["version"]`), and a test checks it against the installed metadata, and `RUST_SDK_VERSION` against `Cargo.lock`.
    - **Stubs:** `python/fico_sdk/_core.pyi` and `py.typed` exist from this wave, since `mypy --strict` and `stubtest` need them; the scaffold extends the stub. PyO3 adds `__all__` to `_core`, so the stub declares it too.
    - **Lint:** `numpydoc lint` takes files, not directories: the recipe passes it every `.py` file under `python/`. ruff also formats Markdown's Python blocks, so `plans/` is excluded. Line length is 120, as nextmv-py's. clippy runs with `--features abi3`.
    - **Free-threaded wheel:** built with `-i python3.15t --features abi3t`, tagged `cp315-abi3.abi3t`; it imports on 3.15t with the GIL off (§11.1).
    - **Rust SDK:** `fico-sdk` 0.0.2 comes from crates.io, so building needs no access to any git repository.

* **CI/CD checks and pre-push hooks** (Wave 2): ✅ Done. As built:
    - **Checks:** `just verify` runs `fmt-check`, `lint`, `typecheck`, `build`, `test`, `deny` and `zizmor`; each is a pre-push hook and a CI job, with the hook `clean` (`just clean-stale`) first. `zizmor` joins the checks of §8.2, as in the CLI and the Rust SDK, and is a dev tool in `pyproject.toml`.
    - **Pythons:** `UV_PYTHON` picks the Python that `just test` builds `.venv` with, and `just features=abi3t test` passes the bridge's `abi3t` feature to `maturin develop`. The test job runs on 3.11, 3.14 and 3.15t, on each OS: CI's `uv` (0.12.5, as in the CLI) knows 3.15 only as a release candidate, so 3.14 is the newest stable release there.
    - **Hooks:** `scripts/setup.sh` installs `pre-commit` from `.git/pre-commit-venv`, as the CLI does, then runs every hook once from `.venv`, so the hooks' recipes build into the worktree's venv.
    - **Dependencies:** `deny.toml` is the Rust SDK's, with its `chrono` exception. Its first run found advisories in `serde_json` 1.0.154 and `url` 2.5.8, so `Cargo.lock` moved to 1.0.157 and 2.5.9.
    - **Stubs:** `numpydoc lint` skips a stub through numpydoc's inline `# numpydoc ignore=` comment (§10), checked with numpydoc 1.11.0. Marking finished items in `rust_surface.toml` instead would need a script that imports the built package, a build before `just lint`, and an edit to that shared file by every task. `just lint` is unchanged.
    - **Not here:** `just doc` and its job come with the Reference docs task, `integration.yml` with the Live integration suite, and `release.yml` with Release builds.

* **Full scaffolding** (Wave 2): ✅ Done ([#7](https://github.com/fico-dev/python-sdk/pull/7)). As built:
    - **Slim:** the scaffold writes the bridge in full and every shared Python file once, but no stub of each model and method: each noun's task writes its own, in its own files (§10). Only the types that more than one task uses are stubs. The root modules (`config`, `auth`, `cache`, `uv`, `mcp`, `tool`, `decision.manifest`, `decision.runtime`) are their tasks' to create.
    - **No parity test:** it would only catch the items a pin bump adds, since a removed or changed item already breaks the bridge's build, and its list needs a nightly toolchain and an exception for every item meant to stay Rust-only. The PR that moves the pin reads the Rust SDK's changelog instead (R3, §9.1, rule 5).
    - **`bind!`:** `bind!(platform <name> = <method>(<id>: String, …) { <Params> { <field>, … } } -> <Type>)`; `local` takes `@workspace` first, the `LocalWorkspaceRef` that Python passes as `workspace_id` and `src`; `fn` binds a module function by its path; `sync` binds the infallible sync ones. Positional arguments are `String`, `PathBuf`, `Json<T>` (JSON bytes read into a `&T`), `Home` (a FICO home, `None` for `config::home_dir()`) or `PlatformArg`. The params struct is named, not a path (a `path` fragment can't start a struct literal), so each file imports its params with a glob. The four type helpers are plain `#[pyfunction]`s in `modules.rs`.
    - **Arguments:** every binding takes its arguments positionally, path IDs first, then the params fields in the struct's order, with the Rust names, which `stubtest` checks against `_core.pyi`. `None`, `bool`, `int`, `float`, `str` and paths become JSON values that serde reads into the field's type, `bytes` are JSON, and a `bytearray` is raw data (`upload_data`'s `bytes`). Python passes every field, with the Rust default for one that isn't an `Option` (`False`, `b"{}"`, `b"[]"`).
    - **Results:** JSON bytes with the Rust SDK's wire names (`id`, `application_id`); `_convert._parse(Model, data)` reads one into its model with a cached `TypeAdapter`, `_parse_any` reads free JSON, and `_json(value)` writes a model or a list of models with their wire names and without `None` fields, and free JSON as it is. `()`, `bool`, `String`, `PathBuf` and their `Option` cross natively.
    - **Callbacks:** a callback binding calls `runtime::block_on_events(py, |sink| future, |py, event| callback::call(py, &callback, event))`, and its Rust callback calls `sink.send(event)`.
    - **`testing` feature:** `_core._testing` (`panic`, `emit`, `sleep`, `wakeups`, `emits_cancelled`), set as an attribute so that it stays out of `__all__`, and typed in `_core.pyi` as a `type_check_only` protocol. `just develop` builds `--features testing,abi3`, or `testing,<features>`, and clippy runs with `abi3,testing`. The drift tests add `schema` and `round_trip` to `src/testing.rs` and the protocol.
    - **Runtime:** a call on the main thread, found through `threading`, wakes every 50 ms; a forked child starts its own runtime, from the process ID that the runtime records, not `os.register_at_fork`; the module's panic hook is silent (§5.2).
    - **Errors:** `errors.py` is done. `IoError` is an `OSError` with `errno`, `strerror` and `filename`, but its `str()` is the Rust text; `ProfileProblem` is one frozen model, whose `kind` says which problem it is.
    - **Hand-written stubs:** `client_request`, `platform_from_profile`, `auth_sessions`, `platform_follow_run_logs`, `local_follow_run_logs`, `platform_push_workspace`, `mcp_serve_stdio` and `tool_tools` are placeholders, which their tasks rename and retype in their own `src/` file and in `_core.pyi`. `Client` takes `base_url` and `bearer_token`; its other parameters raise `NotImplementedError` until the HTTP client task.
    - **Constants:** `fico_sdk.decision.DEFAULT_INSTANCE_ID` and `LATEST_INSTANCE_ID` are done; `_core.UV_VERSION` and `_core.UV_ENV` wait for `fico_sdk.uv`.
    - **numpydoc:** its `exclude` setting skips private names and special methods; modules list their classes as bullets and models document their fields under Attributes (§5.10).
    - **Tests:** pytest's `pythonpath` is `tests`, so tests import `mock_server` and `support`; `tests/conftest.py` has the `server` and `home` fixtures. A paginated list answers `{"items": [...]}`, or the method's own key, such as `runs`. The Ctrl-C test interrupts `delete_workspace` with `polling`, whose fixture is the smallest one, `{"id": …}`.

* **Reference slice: workspaces and builds** (Wave 3): ✅ Done ([#14](https://github.com/fico-dev/python-sdk/pull/14)). As built, the pattern every noun copies:
    - **Models** (`_types/<noun>.py`): one class per Rust type, each after the models its fields use (§5.4). Response types have `model_config = ConfigDict(frozen=True)`; input-side ones, such as `WorkspaceSettings` and `WorkspaceLink`, are mutable, with Rust's defaults. A renamed field is `Field(validation_alias=AliasChoices("<wire>", "<name>"), serialization_alias="<wire>")`, with `default=None` when it is an `Option`. `WorkspaceLink.tags`, which Rust leaves out when empty, is `Field(default=[], exclude_if=operator.not_)` (§5.4). `WorkspaceType` subclasses `OrUnknown`, as every enum with `UNKNOWN` does. The class docstring has the summary, the import line, an **Attributes** entry per field in the field's order (`name : str, optional`, `locked : bool, default=False`), and an example when it is short; each field has its own docstring. `__all__` lists the module's models and enums, sorted.
    - **Methods** (`_platform/<noun>.py`): the params' fields in Rust's order, after the path IDs, each `X | None = None` or with its Rust default. The body is one call: `return _parse(Model, _core.platform_<method>(self._inner, …))`, `_parse(list[Model], …)` for a list, and the binding's own result for `bool` and `None`; a model argument goes through `_json(…)`. The docstring follows the rustdoc: an imperative summary, Parameters, Returns, then Raises with the Rust `# Errors` first (`InvalidError`: "Before any request, if …"; `WaitError` for polling), and last `StatusError`, which names a 404 only where the rustdoc does and ends "See `Platform` for the errors that every method raises." Examples call with keyword arguments; every line that needs a platform is `# doctest: +SKIP`, `Platform.from_profile()` included; model examples run.
    - **Tests** (`tests/test_decision_platform_<noun>.py`): a `sample(rust_file, type_name)` reader of the first drift sample of a type; per method, a test with every parameter set that asserts each request (`METHOD path`, the query of a list, the JSON body) and the decoded model, compared with `Model.from_dict(sample)`; a test with the defaults; the `InvalidError`s raised before any request, with no request recorded; unknown enum values, which reach Python as `unknown` through the Rust SDK; and the sample's round trip through the model (`to_dict() == sample`). Polling tests use `PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=5)`.
    - **Samples:** `tests/drift/samples/workspace.json` and `build.json` (§7.1), with a sample of every model; the first `Workspace` and `Build` are the full ones that the method tests answer with.
    - **Bridge:** unchanged. The scaffold's bindings and `_core.pyi` were enough, as for every noun without callbacks (§9.2, step 3).

* **Shared run types and polling** (Wave 3): ✅ Done ([#17](https://github.com/fico-dev/python-sdk/pull/17)). As built:
    - **Models:** every type of the Rust SDK's `decision/types/{run,polling,experiment}.rs`, in `_types/{run,polling,experiment}.py`. `#[non_exhaustive]` structs are frozen; the others (`Format`, `FormatInput`, `FormatOutput`, `RunTypeConfiguration`, `RunQueuing`, `RunConfiguration`, `ExternalRunResult`, `TrackedRun`, `PollingOptions`) are mutable, with the Rust defaults. Unsigned Rust integers are `Annotated[int, Field(ge=0)]`.
    - **Unknown values:** each enum with `UNKNOWN` subclasses `OrUnknown` (`fico_sdk/_models.py`), which reads an unknown string as `UNKNOWN` in `_missing_` (§5.4) and refuses non-strings, as Rust's `or_unknown` does; later enums subclass it and write no `_missing_`.
    - **`is_terminal()`** is a method on `RunStatus` and `ExperimentStatus`. `run_status_is_terminal` in `src/modules.rs` now takes a string and reads one that `RunStatus` doesn't read as `Unknown`, since Rust's `Unknown` is `skip_deserializing` and `RunStatus.UNKNOWN.is_terminal()` failed.
    - **`RunSyncResult`** is an annotated union of `RunSynced`, `RunAlreadySynced` and `RunSkipped` (§5.4); `RunSyncOutcome` has no Python type (§6.3). `RunAssetVisual.schema` is `visual_schema` (§5.4).
    - **Drift tests:** `_core._testing.schema` returns JSON bytes, or `None` for a type without a JSON Schema, and `round_trip` returns JSON bytes; both raise `KeyError` for a name that the bridge doesn't list. `tests/drift/test_models.py` reduces both schemas to the shape of the data they accept (`$ref`s inlined, nullable forms and enums folded, a struct that flattens an enum merged into each variant) and compares the shapes. `schemars` is an optional dependency of the bridge, for the `testing` feature only.
    - **Samples:** `tests/drift/samples/run.json` and `polling.json`. `experiment.rs` has only an enum, whose samples come from its members.

* **Manifest** (Wave 3): ✅ Done ([#12](https://github.com/fico-dev/python-sdk/pull/12)). As built:
    - **Functions:** `fico_sdk.decision.manifest` has `init(workspace_dir=None, manifest_type=ManifestType.PYTHON, content_format=ContentFormat.JSON, with_options=True, overwrite=False)`, `validate(workspace_dir=None)` and `write(workspace_dir, manifest)`, each one call to its `_core` binding; `write` passes `manifest.to_json()`. Callers import the module with `from fico_sdk.decision import manifest`: `decision/__init__.py` doesn't import it, so it stays as the scaffold wrote it.
    - **Enum parameters** take the enum type only (`manifest_type: ManifestType`), so `mypy --strict` checks them; a plain string still works at runtime, since the enums are `StrEnum`s. Other tasks' enum parameters do the same.
    - **Models:** one per type of `decision/types/manifest.rs`, mutable, with the Rust defaults (`default_factory` for nested models). serde's extra aliases (`pre_push`, `pip_requirements`, `multi_file`, and an option's `type`) are more `AliasChoices`; `option_type` is both the Rust name and the wire name. `ManifestPipRequirements`, an untagged enum, is a type alias, `str | list[str]`. `ManifestType`, `ManifestRuntime` and `ManifestPythonArch` have no `UNKNOWN`, since their Rust enums have no `Unknown` variant.
    - **`UNKNOWN` values** never reach the Rust SDK's own checks (`Invalid` in `init`, `Manifest` in `write`): serde rejects them as the bridge reads the arguments, with a plain `ValueError` that names the argument (`content_format`, or `argument` for `write`'s manifest), which the docstrings name.
    - **`errno`:** `IoError.errno` is the raw OS error, so on Windows it is the Win32 code (80 for an existing file, not `errno.EEXIST`). The docstrings promise the `errno` constants on POSIX only, and the `overwrite` test expects 80 on Windows. A portable `errno` would be a bridge change, which this task leaves out.
    - **Unknown values:** `ControlType` and `ManifestOptionType` subclass `OrUnknown`, so a model reads a control or option type it doesn't know as `UNKNOWN`, as a build's options need; the Rust SDK still refuses it in a manifest file and in `write`. `ManifestType`, `ManifestRuntime` and `ManifestPythonArch` stay plain `StrEnum`s.
    - **Drift:** `tests/drift/samples/manifest.json` has samples of every manifest model, with the keys' other spellings (`pre_push`, `pip_requirements`, `multi_file`, an option's `type`). It has no `null`s and no text over several lines: the Rust SDK reads `null` as the default in some fields and folds multi-line text, and the models do neither, since they read the Rust SDK's own JSON. `tests/test_decision_manifest.py` also checks that `to_dict()` gives the Rust SDK's JSON for every sample of `init`, and round-trips models through `write` and `validate`.

* **Config and profiles** (Wave 3): ✅ Done ([#15](https://github.com/fico-dev/python-sdk/pull/15)). As built:
    - **Bindings:** all hand-written, in `src/config.rs`: `Config`'s methods are `config_config_<method>` and the module's functions `config_<function>`, so the two `delete_profile`s don't clash. `Config`, `Profile`, `EndpointOidc`, `NamedProfile` and `Team` cross as their serde JSON; the results without serde (`ProfileSet`, `ProfileDeleted`, `Resolved`, `Credential`, `EnvOverride`, `ProfileRemoved`, `UnusedSession`, `SessionUsed`, `ProfileCreated`) are written as JSON in the shape of their Python models, and an `Env` crosses as its three strings. The constants are in `_core` with their Rust names.
    - **`Config`** is a mutable model. `set_profile`, `delete_profile` and `set_endpoint_oidc` send it to Rust, which returns the changed one, and update it in place, as `&mut self` does. `load`, `save` and `path` (added for parity, R3) take `home=None`; `resolve(profile=None, env=None)` reads `Env.from_process()` when `env` is `None`.
    - **Variants:** `Profile` is `Annotated[ApiKeyProfile | PkceProfile, Field(discriminator="auth_type")]`, the wire format of `config.yaml`. `Credential` and `EnvOverride` have no wire format, so each is one frozen model whose `kind` (`CredentialKind`, `EnvOverrideKind`, with `UNKNOWN`) says which variant it is, as `ProfileProblem` does. `NamedProfile` has `name`, `profile` and `default`, as in Rust, and reads and writes the flattened JSON of the Rust SDK through a `before` validator and a `wrap` serializer. `UnusedSession` holds the Rust `Result<bool>` as `deleted` and `error`, the `FicoError`, which `to_dict()` writes as its text.
    - **Secrets:** API keys are `SecretStr` with a `PlainSerializer` that writes the real value (`_Secret`, now in `_models.py`), so `repr()` hides them and `to_dict()`, `to_json()` and the bridge write them, as §5.4 says. The Secrets task can copy it.
    - **`create_profile`** binds the API-key path only, so `api_key` is required. The Auth task makes it optional, adds the PKCE parameters and `on_login`, and the `ProfileParams::Pkce` path of `config_create_profile` (its `TODO(auth)`).
    - **`from_profile`** is one binding, `platform_from_profile`: `Resolved` is `#[non_exhaustive]`, so the bridge can't rebuild it from Python data. It loads, resolves, builds the client from `client_builder(home)` with the user agent `fico-sdk-python/<version> fico-sdk/<Rust SDK version>`, and returns `Platform::new(client).with_home(home)`. It doesn't report the environment's overrides (R7); `Config.resolve` returns them.
    - **`fico_sdk.auth`** starts with `Team`, which `ProfileCreated.team` needs, and a `TODO(auth)` for the rest of the module.
    - **Tests:** `tests/test_config.py` runs in the `home` fixture's FICO home, with `FICO_PROFILE`, `FICO_ENDPOINT` and `FICO_API_KEY` cleared for every test. The `from_profile` tests call `_core.platform_list_workspaces`, since the Python method is the Reference slice's. The drift samples of `Config`, `Profile` and `EndpointOidc` are in `tests/drift/samples/config.json`, and `Team`'s in `teams.json`; these types have no `JsonSchema`, so only the round trip checks them.

* **Cache and uv** (Wave 3): ✅ Done ([#11](https://github.com/fico-dev/python-sdk/pull/11)). As built:
    - **Models:** `CacheInfo`, `CachedDependency` and `CacheCleared` live in `cache.py`, and `UvInstalled` in `uv.py`, as the Rust SDK keeps them in `cache.rs` and `uv.rs` (R9), with no `_types` file. They are frozen, since Rust marks them `#[non_exhaustive]`; `u64` fields are `Annotated[int, Field(ge=0)]`, and paths are `Path`.
    - **`last_used_at`** is a `str`, not a `datetime` (§5.4): Rust reads a key that an entry's `cache_info.json` lacks as empty, and a `datetime` would make `cache.info()` fail on that entry.
    - **`FICO_UV`:** `uv.install` and `uv.path` ignore it, as the Rust SDK's do: only `Platform` and `Local` read it, when they pick the `uv` to run. `install` downloads unless `<home>/bin/uv-<UV_VERSION>/uv` (`uv.exe` on Windows) exists, so the tests put a binary there, and never download.
    - **Examples** run as doctests over a `tempfile.TemporaryDirectory()` home; `install`'s is skipped, since it downloads.
    - **Drift:** the round-trip samples are in `tests/drift/samples/cache.json` and `uv.json`, with one-segment paths, which read and write the same on every OS.
    - **No re-export:** `fico_sdk/__init__.py` is unchanged; users import `from fico_sdk import cache, uv`. The bindings and `_core.pyi` were the scaffold's, unchanged.

* **HTTP client** (Wave 3): ✅ Done ([#16](https://github.com/fico-dev/python-sdk/pull/16)). As built:
    - **Python:** `Client`, `Response`, `RetryPolicy` and `Method` are in `http.py`, and `fico_sdk` re-exports them. `Client` wraps `_core.Client`, `RetryPolicy` `_core.RetryPolicy` and `Response` `_core.Response`, three frozen `#[pyclass]`es around the Rust types; `Method` is a `StrEnum` whose values are Rust's `Display` names (`GET`).
    - **Bindings:** `src/http.rs` has `Client(…)` and `with_bearer_token`, `RetryPolicy(…)` and `none()`, `Response`'s accessors, `client_request` and `client_paginate`. Each calls the builder method of every argument that is set, in the order of the arguments, and leaves the Rust default for the others, so Python holds no default of its own. Times are `float` seconds, read with `Duration::try_from_secs_f64`, so a negative or non-finite one is a `ValueError`. `query` and `json` cross as JSON bytes (D4), `body` as `bytes`, and headers as `(name, value)` pairs.
    - **`Response`:** `header(name)` instead of the `headers` of §5.8, since Rust's `Response` exposes only `header`. `status`, `url` and `bytes` are read once, as attributes; `text()` and `json()` call Rust, so a body that isn't UTF-8 or JSON is a `DecodeError`, and an empty one reads as `None`. `json()` and a request's `json` cross as the JSON text itself (`serde_json`'s `raw_value`), so the order of the keys and the integers are kept; `paginate`'s items are read as `Value` inside the Rust SDK, so they are not. Its `repr` shows the status only: a URL's query can hold a presigned URL's credentials.
    - **Parity (R3):** `request` and the verbs also take `bearer_token` (`RequestBuilder::bearer_token`); a `headers` value of `None` removes the header, client defaults such as `User-Agent` included (`remove_header`); `retry=RetryPolicy.none()` stands for `no_retry()` (§6.3). Options apply in parameter order, as a builder chain would: `body` replaces `json`, and `no_auth` overrides `bearer_token`. Every verb takes every option of `request`.
    - **`paginate`:** always a `GET`, with `request`'s options but `json` and `body`, then `items_key` and `max_pages`; it returns the items as free JSON.
    - **`RetryPolicy`:** `==` is Rust's `PartialEq`, and `repr` shows the arguments that were set, since Rust has no getters.
    - **Tests:** `tests/test_http.py`. The mock server's `Response` has a `delay`, for the time limits' tests.
    - **Pin:** still `fico-sdk` 0.0.2: 0.0.3 changes nothing in the HTTP transport, and the PR that moves the pin handles its other changes.

* **MCP server and tool catalog** (Wave 3): ✅ Done ([#13](https://github.com/fico-dev/python-sdk/pull/13)). As built:
    - **Profile:** `mcp.serve_stdio` and `serve_http` resolve the profile once, when they start, with `Config::load` and `Config::resolve` from `Env::from_process()`, into `ProfileProvider::new`, whose client sends the user agent of `Platform.from_profile` (`fico-sdk-python/<version> fico-sdk/<rust version>`, written in `src/mcp.rs`). As `fico mcp serve` does, without a profile stdio serves a context with only the `Local`, so only the local tools work, and HTTP raises `ProfileProvider::from_profile`'s `InvalidError` (`no profile is configured`), since the bridge can't build a `non_exhaustive` Rust error. Unlike the CLI, nothing warns (R7).
    - **Local:** the stdio server's `Local` is Python's `Local(home=home)`, detached, so its local runs use this package's executor (§5.7).
    - **Parameters:** `SurfaceOptions` and `HttpOptions` are parameters, and `Mode` crosses as its value. `host` must be an IP address, as a `SocketAddr` needs (`ValueError` otherwise). `allowed_hosts=None` and `allowed_origins=None` keep the Rust defaults, and a list is passed as it is, so `allowed_hosts=[]` turns the `Host` check off, as in Rust (the CLI keeps the defaults when it is given none).
    - **Blocking:** both run on the runtime as any call does, so a Ctrl-C on the main thread stops the server; on another thread, `serve_http` serves until the process exits.
    - **Tools:** `tools()` returns the 119 rows of `decision::tools()`. `Tool` wraps a `_core.Tool` and can't be built directly. Its hints keep the Rust accessors' names, as properties: `is_local_only`, `is_read_only`, `is_read_only_in_remote_mode` and `is_destructive`. `input_schema` is parsed on each access, so a caller can't change the tool's. No row sets a `title` at the pin.
    - **Errors:** `ToolError` and `ToolErrorKind` (`INVALID_ARGUMENTS`, `PANICKED`) live in `fico_sdk.tool`, as Rust's live in `tool.rs`, not in `errors.py`. `ToolError` has `kind` and `reason`, the message that the Rust variant holds. No tool panics on purpose, so `_core._testing.tool_error` raises each kind.
    - **Tests:** the servers run in child processes, since the stdio one owns the process's stdin and stdout and neither returns while it serves. `tests/test_mcp.py` writes an API key profile on the mock server into the temporary `FICO_HOME`, and unsets `FICO_PROFILE`, `FICO_ENDPOINT` and `FICO_API_KEY`. The tool counts are the Rust SDK's own: over stdio, 20 (default), 4 (minimal), 101 (granular) and 119 (granular with `admin`); over HTTP, 15 (default).

* **Instances** (Wave 4): ✅ Done ([#24](https://github.com/fico-dev/python-sdk/pull/24)). As built:
    - **Pin:** `fico-sdk` 0.0.3, whose one API change renames environments to instances ([fico-dev/rust-sdk#15](https://github.com/fico-dev/rust-sdk/pull/15)), with no aliases. `cargo update -p fico-sdk` moved nothing else. The bridge follows the rename: the instance bindings, the renamed params fields of the acceptance, input set, run, workspace and local sync bindings (`baseline_instance_id`, `candidate_instance_id`, `instance_id`, `default_instance_id`, `default_experiment_instance`), `DEFAULT_INSTANCE_ID` and `LATEST_INSTANCE_ID`, and the drift types `Instance`, `InstanceConfiguration` and `ComparisonInstance`. So does `_core.pyi`. The JSON on the wire is the same.
    - **Renamed Python names:** the mixin and types modules are `_platform/instance.py` and `_types/instance.py`, after the Rust files (R9). `Workspace.default_instance_id` (API: `default_instance`), `Workspace.default_experiment_instance`, `Run.instance_id` and `Metadata.instance_id` (API: `application_instance_id`), and `SyncedRun.instance_id`, with the parameters of `create_workspace` and `update_workspace`. A field whose name is now its wire name has no alias, as Rust dropped its `rename`. Tasks that bind an instance field (input sets, acceptance, shadow and switchback tests, platform and local runs) name it `instance_id`.
    - **Models:** `Instance` is frozen; `InstanceConfiguration` is mutable, every field `None` by default, as Rust's `Default`. `options` is a `dict[str, str]`.
    - **Methods:** `create_instance(workspace_id, build_id, instance_id=None, name=None, description=None, configuration=None, exist_ok=False)` and `update_instance(workspace_id, instance_id, name=None, description=None, build_id=None, configuration=None, locked=None)`, each one call, as the reference slice's. Every rule is the Rust SDK's (R1): the reserved `default`, `exist_ok`, the lock order, the queuing priority's range, the integration's execution class, an `UNKNOWN` input format and the empty update. Its `InvalidError`s come before any request, but the locked instance's, which needs its GET.
    - **Tests:** `tests/test_decision_platform_instance.py`; the samples are in `tests/drift/samples/instance.json`, and its first `Instance` follows the Rust SDK test's. The bridge needed no other change.

* **Input sets and managed inputs** (Wave 4): ✅ Done ([#21](https://github.com/fico-dev/python-sdk/pull/21)). As built:
    - **Pin:** `fico-sdk` 0.0.3, which the Instances task moved to with the rename of environments to instances (above). This task made the same move, and its merge with `main` kept the Instances task's; the input set methods use the 0.0.3 names (`instance_id`).
    - **Models:** `InputSet` is frozen (`#[non_exhaustive]`); `ManagedInput` is mutable, since `inputs` takes a list of them, and every field but its ID is optional. `InputSet.workspace_id` is the wire `app_id`. Their timestamps are `datetime`.
    - **Methods:** one binding call each. `create_input_set`'s `start_time` and `end_time` take `datetime | str` (§5.2): a `datetime` crosses as its `isoformat()` (`_timestamp` in `_platform/input_set.py`), so one without a time zone is the Rust SDK's `InvalidError`. The sources and limits (one source, at most 20 `run_ids`, at most 1,000 inputs or `maximum_runs`) and the `default` instance, which reads the workspace first, are the Rust SDK's. `create_managed_input` takes `content_format: ContentFormat | None`; `ContentFormat.UNKNOWN` is a plain `ValueError` from the bridge, as for the manifest functions.
    - **Tests:** `tests/test_decision_platform_{input_set,managed_input}.py`, with the reference slice's pattern, and the samples in `tests/drift/samples/input_set.json`, whose first `InputSet` and `ManagedInput` are the full ones.
    - **Bridge:** unchanged: the scaffold's bindings were enough.

* **Ensembles** (Wave 4): ✅ Done ([#22](https://github.com/fico-dev/python-sdk/pull/22)). As built:
    - **Pin:** `fico-sdk` 0.0.3, which the Instances task moved to with the rename of environments to instances (above). This task made the same move, and its merge with `main` kept the Instances task's; `RunGroup.instance_id` is the 0.0.3 name.
    - **Models:** `EnsembleDefinition` is frozen; `RunGroup`, `EvaluationRule` and `RuleTolerance`, which `create_ensemble` takes, are mutable. Their fields that serde requires stay required, though the Rust types derive `Default`, since the drift test compares the required fields. `RunGroup.instance_id` has no alias: its Rust name is its wire name. `index` and `repetitions` are `Annotated[int, Field(ge=0)]`.
    - **Methods:** `create_ensemble(workspace_id, run_groups, rules, ensemble_id=None, name=None, description=None)` takes the required `run_groups` and `rules` before the optional fields, though the Rust params list them last (R6); the binding still takes them in the struct's order. Lists of models cross through `_json(…)`.
    - **Unknown values:** an `UNKNOWN` objective or tolerance type reaches the Rust SDK's own check, which reads it as `Unknown` and raises `InvalidError` before any request, as the docstring says.
    - **Bridge:** unchanged for ensembles: the scaffold's bindings and `_core.pyi` were enough.

* **Secrets** (Wave 4): ✅ Done ([#20](https://github.com/fico-dev/python-sdk/pull/20)). As built:
    - **Methods:** `create_secrets(workspace_id, secrets, collection_id=None, name=None, description=None)`: `secrets` is required, so it comes before the optional fields, unlike its place in `SecretsCreateParams` (R6); the bridge's arguments keep the Rust order. `update_secrets(workspace_id, collection_id, name=None, description=None, secrets=None, keep_existing=False)`. The generated ID, every check and the update's `PATCH` operations are the Rust SDK's.
    - **Models:** `SecretType` (an `OrUnknown`), `Secret`, mutable, `SecretsCollectionSummary`, frozen, and `SecretsCollection`, which inherits from it, as Rust flattens the summary into it. `without_values()` returns a copy, from `_core.secrets_collection_without_values`.
    - **`Secret.value`** is `_Secret | None = None`: serde reads a missing or `null` value as `None`, as `without_values()` leaves it. Its JSON Schema is a required string, as Rust's `#[schemars(required)]` writes it, through a model-level `json_schema_extra`, so the drift test matches. `secret_type` (API: `type`) and `location` are required, as serde requires them.
    - **Hidden in errors:** `Secret`, `SecretsCollection`, and the config models that hold an API key, directly or nested (`ApiKeyProfile`, `Env`, `Credential`, `Resolved`, `Config`, `NamedProfile` and `ProfileCreated`), set `hide_input_in_errors=True` (§5.4). `_Secret` moved from `config.py` to `_models.py`, for both modules; a later model that holds one does the same.
    - **`_json`** has typing overloads, so a model or a sequence of models is `bytes`, as a binding's required argument needs, and `None` is `None`.
    - **Tests:** `tests/test_decision_platform_secrets.py` ports the Rust SDK's tests of the methods, and checks that no value shows in a `repr()`, a `str()`, a `ValidationError` or an `InvalidError`, while `to_dict()`, `to_json()` and the requests carry it; `tests/test_config.py` checks the config models' validation errors. The samples are in `tests/drift/samples/secrets.json`.
    - **Bridge:** unchanged.

* **Shadow tests** (Wave 4): To do.

* **Switchback tests** (Wave 4): To do.

* **Acceptance tests** (Wave 4): ✅ Done ([#23](https://github.com/fico-dev/python-sdk/pull/23)). As built:
    - **Pin:** `fico-sdk` 0.0.3, which the Instances task moved to with the rename of environments to instances (above). This task made the same move, and its merge with `main` kept the Instances task's; the acceptance methods and models use the 0.0.3 names (`baseline_instance_id`, `candidate_instance_id`, `ComparisonInstance`).
    - **Models:** every type of `decision/types/acceptance.rs`, in `_types/acceptance.py`. Response types are frozen; `Metric`, `MetricParams` and `MetricTolerance` are mutable, with every field required, since serde requires them (as `TrackedRun.status`). `MetricToleranceType.UNDEFINED` is `""`. `results_status` reads `""` as `None` with run's `_empty_as_none`, and the counts are run's `_UnsignedInt`.
    - **Non-finite statistics:** `_Statistic` is a `float` with a JSON-mode `PlainSerializer` that writes `"nan"`, `"+inf"` and `"-inf"`, as Rust's `non_finite` does, since Pydantic writes `null`; Pydantic reads those strings (and `"inf"`) itself. Its `WithJsonSchema` is the Rust schema's number or string. A model with `nan` is not equal to itself, so the tests compare such models through `to_dict()`.
    - **`metric_pairs`:** `dict[str, tuple[float | None, float | None]]`. Pydantic writes a tuple's schema as `prefixItems`, which the drift reducer reads as an array of anything, so its `WithJsonSchema` is the Rust schema's array of two.
    - **Methods:** the required `baseline_instance_id`, `candidate_instance_id`, `input_set_id` and `metrics` come first, then `acceptance_id`, `name` and `description`. `metrics` goes through `_json`, whose overloads (Secrets, above) type it as `bytes`; this task added the same overloads, and its merge with `main` kept the Secrets task's.
    - **Unknown values:** a `Metric` with an `UNKNOWN` value reaches the Rust SDK's own check, an `InvalidError` that names the field (`metrics[0].params.operator`), since the bridge reads its arguments with `or_unknown`, unlike the tool catalog's strict arguments.
    - **Samples:** `tests/drift/samples/acceptance.json`. The first `AcceptanceTest` is the JSON the Rust SDK emits, with its results, a `nan` statistic and a run, which leaves out a run's legacy `status` and an empty `run_type.type`; the second has the create's empty `results_status`.
    - **No `rust_surface.toml`:** numpydoc checks the finished items as soon as their stubs' `TODO(` comments go (§10), so there was nothing to mark.

* **Scenario tests** (Wave 4): ✅ Done ([#26](https://github.com/fico-dev/python-sdk/pull/26)). As built:
    - **Pin:** `fico-sdk` 0.0.3, which the Instances task moved to with the rename of environments to instances (above). This task made the same move, and its merge with `main` kept the Instances task's; the scenario models use the 0.0.3 names (`Scenario.instance_id`, `ScenarioTest.instance_ids`), which are also the wire names.
    - **Models:** every type of `decision/types/scenario.rs`, in `_types/scenario.py`. `ScenarioTest`, `ScenarioTestMetadata`, `ScenarioTestInformation` and `ScenarioTestCreated` are frozen; `Scenario`, `ScenarioInput` and `ScenarioConfiguration` are mutable, and their required Rust fields stay required, as serde reads them. `ScenarioInputType` is a plain `StrEnum`, without `UNKNOWN`: its Rust enum has no `Unknown` variant. `ScenarioInput.scenario_input_data` is free JSON (`Any`) that a wrap serializer writes even when it is `None`, as `MetricsIndicator.value` does (§5.4), so the Rust SDK reports a missing input as `InvalidError`, not as a field serde can't find.
    - **Methods:** `create_scenario(workspace_id, scenarios, scenario_id=None, name=None, description=None, repetitions=None)`: `scenarios` is required, so it comes before the optional fields, unlike the params struct's order (R6); the binding still takes them in Rust's order. `scenarios` crosses as a JSON list of models. The other five methods follow the reference slice, with `polling` on `get_scenario` and `delete_scenario`.
    - **Tests:** `tests/test_decision_platform_scenario.py` ports the Rust SDK's scenario tests: create on input sets with every parameter, on managed inputs and on new data (its uploads go to a second mock server), with the defaults, and its `InvalidError`s before any request; get across run pages and with polling; list across pages; metadata; update; delete with polling, and its `WaitError`s. The samples are in `tests/drift/samples/scenario.json`.

* **Account and SSO** (Wave 4): To do.

* **Integrations** (Wave 4): To do.

* **Platform runs** (Wave 4): To do.

* **Following run logs** (Wave 4): To do.

* **Workspace push** (Wave 4): To do.

* **Local workspaces** (Wave 4): ✅ Done ([#36](https://github.com/fico-dev/python-sdk/pull/36)). As built:
    - **Pin:** built on `fico-sdk` 0.0.3, whose pin move and instance rename came with the Instances task ([#24](https://github.com/fico-dev/python-sdk/pull/24)), so `sync_workspace` takes `instance_id`.
    - **Methods:** `_local/workspace.py`, each one call to its binding. The `LocalWorkspaceRef` that Rust takes first is `workspace_id=None, src=None`, after the required parameters (R6): `register_workspace(src, workspace_id=None, description=None)` takes its params as they are, and `sync_workspace(platform, platform_workspace_id, workspace_id=None, src=None, run_ids=None, instance_id=None)`, which passes `platform._inner` and sends `run_ids=None` as the Rust default, `[]`.
    - **Models:** `LocalWorkspace` is frozen, with `src` a `Path`, `content_format` a `ContentFormat` (`UNKNOWN` for a format the SDK doesn't know) and the timestamps `datetime`s. `LocalWorkspaceRef` is a mutable model for parity (R3); no method takes it.
    - **Raises:** the methods that change or read the registry also list `IoError` for the registry's own files, which some Rust `# Errors` sections leave out.
    - **Tests:** `tests/support` has `write_workspace(directory, manifest=JSON_MANIFEST)`, `write_local_run(src, run_id, status=…, created_at=…, …)` and `local_run_dir(src, run_id)`: a workspace and a finished JSON run in the Rust SDK's run-directory layout (`<src>/.fico/runs/<run_id>/`), written as bytes so that Windows writes no `\r\n`. The sync tests answer the presigned uploads from a second mock server, the `bucket` fixture, and compare paths with `samefile`, since the registry resolves symlinks (with the `\\?\` prefix on Windows).
    - **Samples:** `tests/drift/samples/local_workspace.json`, with one-segment `src` paths, which read and write the same on every OS.

* **Local runs and the executor** (Wave 4): To do.

* **Auth** (Wave 4): ✅ Done ([#34](https://github.com/fico-dev/python-sdk/pull/34)). As built:
    - **Bindings:** hand-written, in `src/auth.rs`, as `auth_<function>`. `Session` has no `Deserialize`, and its `Serialize` skips `oidc`, so it crosses as a bridge-side struct with `oidc`; `LoggedIn` and `Team` cross as their serde JSON. `SessionLogin` and `SessionLogout` are written as JSON objects whose `outcome` names the variant, with each `Failed` one's error as an exception next to the JSON, as `UnusedSession`'s is; a variant that the bridge doesn't know is a plain `FicoError`. The constants are in `_core` with their Rust names; `BROWSER_TIMEOUT` is a `float` of seconds (D19).
    - **`PendingLogin`** wraps `_core.PendingLogin`, a frozen `#[pyclass]` that holds the Rust login until `complete()` takes it, so a second `complete()` raises `RuntimeError`. It can't be built directly. `with_timeout(seconds)` changes the login in place and returns it, the closest Python form of Rust's move and return; a negative or non-finite time is a `ValueError`. Its `repr` shows what Rust's `Debug` shows: the session, the redirect URI and `sso_lookup_failed`, never the URL, which holds the state.
    - **`on_login`:** the Rust callback sends a snapshot of the `PendingLogin` through the call's `Sink` (§5.3), and the waiting thread hands it to the Python callback as a `PendingLogin` whose `complete()` and `with_timeout()` raise `RuntimeError`: the Rust SDK completes the login itself. `auth::block_on_logins` does this for `login_profiles` and `config.create_profile`. The callback's type is `Callable[[PendingLogin], object]`, so `lambda login: webbrowser.open(…)` fits.
    - **Signatures:** `LoginOptions` is the `force=False` parameter of `login` and `login_profiles` (§6.3). `login_profiles(profile=None, home=None, force=False, on_login=None)` and `logout_profiles(profile=None, home=None)` follow the order of `Platform.from_profile`. `ensure_token` returns a plain `str`, as Rust returns a plain `String`.
    - **Models:** `Session` is mutable, since Rust's isn't `#[non_exhaustive]` and calls take it; its `oidc` is read from the bridge but left out of `to_dict()` (`Field(exclude=True)`), as the Rust JSON leaves it out, and `auth.py` writes it for the bridge itself. `LoggedIn` is frozen, with `expires_at` a `datetime`. `SessionLogin` is an annotated union of `SessionLoggedIn` (`logged_in`), `SessionLoginFailed` (`session`, `error`) and `SessionLoginSkipped` (`session`), and `SessionLogout` of `SessionLoggedOut` (`session`, `had_tokens`) and `SessionLogoutFailed` (`session`, `error`), by `outcome`. None of them derives `Deserialize` in Rust, so the drift tests leave them out.
    - **`create_profile`** takes the fields of both `ProfileParams` variants: `create_profile(name, api_key=None, endpoint=None, auth_session=None, sso_email=None, oidc_discovery_url=None, client_id=None, team=None, make_default=False, home=None, on_login=None)`. `api_key` picks the API-key path; with a PKCE-only parameter too, it is a `ValueError` before any call, since the Rust enum can't hold both.
    - **Imports:** `fico_sdk.config` imports `Team`, `PendingLogin` and `_login_callback` from `fico_sdk.auth`, which imports `Config`, `EndpointOidc`, `_Error` and `_dump` from it. Each imports the other once the names the other needs are defined (`# noqa: E402`), so either module can be imported first, which a test checks in a subprocess.
    - **Pin:** no change of its own. Written against `fico-sdk` 0.0.2 and merged onto the move to 0.0.3, whose `auth` sources are the same.
    - **Tests:** `tests/test_auth.py`, with the mock server as the identity provider (its discovery document points at itself) and the platform, and `urllib` without proxies as the browser. Endpoints' OIDC settings set `callback_port=0`, so each login listens on a free port.

* **Runtime helpers** (Wave 4): ✅ Done ([#35](https://github.com/fico-dev/python-sdk/pull/35)). As built:
    - **Functions:** `fico_sdk.decision.runtime` has `load(workspace_dir=None, args=None, input_path=None)`, `write(workspace_dir=None, output=None, output_files=None, metrics=None, assets=None, options=None, output_dir=None)` and `log(message)`, each one call to the scaffold's binding, with the params' fields in Rust's order. `write` passes the Rust default, `{}`, for `output_files=None`, and writes a model given as `output` with its API names (`_json`). Callers import the module with `from fico_sdk.decision import runtime`, as for `manifest`.
    - **`args`:** `None` passes `sys.argv[1:]`, the Python program's arguments. Rust's `std::env::args` is empty in an extension module on musl, one of the wheels' targets, and holds the interpreter's own flags elsewhere.
    - **`RuntimeRun`** is a frozen model in `runtime.py`, as Rust keeps it in `runtime.rs` (R9), with no `_types` file. Its samples are in `tests/drift/samples/runtime.json`; it has no `JsonSchema`, so only the round trip checks it.
    - **File descriptors:** the Rust SDK reads stdin and writes stdout and stderr through the process's file descriptors, not `sys.stdin`, `sys.stdout` and `sys.stderr`. So `write` still writes a JSON workspace's output inside `redirect_stdout()`, which is a `contextlib.redirect_stdout(sys.stderr)`; native code that writes to the stdout descriptor itself is not redirected, since an fd-level redirect would redirect `write` too. In-process tests read both with `capfd`.
    - **Tests:** `tests/test_decision_runtime.py` checks each parameter's wiring, and runs a `json` and a `multi-file` Python workspace that use the helpers as attached local runs, through `_core.local_create_run` and `local_get_run`, since `Local`'s run methods are the Local runs task's. A fake `uv`, a `sh` or `.cmd` script over a Python shim, runs `main.py` with the test's own Python, which has `fico_sdk`, so the runs need no network. They check the output, metrics, assets and logs in the run's directory.
    - **Pin:** `fico-sdk` 0.0.3, which the Instances task moved to with the rename of environments to instances (above). This task made the same move, and its merge with `main` kept the Instances task's; `decision::runtime` is the same in 0.0.2 and 0.0.3.

* **Agent workflow and guardrails** (Wave 4): To do.

* **Live integration suite** (Wave 5): To do.

* **Release builds** (Wave 5): To do.

* **Reference docs** (Wave 5): To do.

* **Release gate and 0.1.0** (Wave 6): To do.

## 16. Open questions

1. **`Platform.from_profile`** composes Rust SDK calls (load, resolve, build the client, set the home), as the Rust SDK's crate example and the CLI's `configuration::platform` do. It holds no rule, but the CLI and this SDK now both write it. If a third host needs it, the Rust SDK can add `Platform::from_profile`, and both call that.
2. **The FICO placeholders** come from the Rust SDK and need nothing here: the default endpoint and its OIDC settings, the account header and the console URL. The wheels pick them up when the pin moves.

## Appendix A. How other Rust-core Python packages are built

Checked on 2026-11-09 in each project's source (`gh api` against the live repos), for D3. They split by what their Rust side does.

| Project | Rust side | How Python calls Rust | Python models | Notes |
| --- | --- | --- | --- | --- |
| Polars, LanceDB, delta-rs | Compute engines | One hand-written PyO3 binding per class and method (`crates/polars-python/src/`, `python/src/`) | None: live objects, not data | A JSON round trip per call would cost them; every call is in a hot loop. |
| Pydantic | Validation engine | A few generic classes (`SchemaValidator`, `SchemaSerializer`) that take a schema | Hand-written (`core_schema.py`, about 4,700 lines) | mypy's `stubtest` checks the hand-written stubs against the compiled module, as §8.2 does. `pydantic-core` now lives in the `pydantic` repo; its own repo is archived. |
| Temporal (`sdk-python`) | Client of a remote API, plus workers | Five generic calls with protobuf bytes (`call_workflow_service`, …), from a generated `client_rpc_generated.rs` | Generated from the protobuf files | PyO3 0.29 and `pyo3-async-runtimes` with the tokio runtime: Temporal's SDK is async first. |
| Bitwarden Secrets Manager SDK | Client of a REST API, the closest to FICO's | One method, `run_command(json) -> json` | Generated by quicktype from the Rust SDK's JSON Schemas | Generated names such as `ResponseForSecretResponse`; errors are bare `Exception`s. |
| Mozilla Glean (UniFFI) | Any | Generated | Generated, also for Kotlin and Swift | The least hand work; the API follows the generator. |

API clients send serialized requests through generic calls, since the network costs far more than the copy; compute engines bind each method. The FICO SDK is an API client, but the user chose one binding per function (D3) for the lowest overhead per call and compile-time checks, declared through a macro so the bridge stays small, with the models hand-written and checked by the drift tests (§7.1), as Pydantic checks its stubs.
