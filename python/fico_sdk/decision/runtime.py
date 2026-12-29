"""
Helpers for a workspace's own code, which runs inside a run.

`load` reads the run's input and options, `write` writes its output, metrics and assets, and `log` writes a line
to the run's logs. They read and write where the local executor and the platform's runtime collect them, so the
same workspace code runs in both:

- **Input:** for the `json` content format, JSON on stdin; for `multi-file`, the files of the manifest's input
  directory, `inputs/` by default.
- **Output:** for `json`, one JSON object on stdout; for `multi-file`, files under the manifest's solutions
  directory, `outputs/solutions/` by default.
- **Metrics and assets:** for `json`, the `metrics` and `assets` keys of the output; for `multi-file`, the
  manifest's metrics and assets files, `outputs/metrics.json` and `outputs/assets.json` by default.
- **Logs:** stderr.
- **Options:** command-line arguments.

The manifest, `workspace.yaml`, decides the content format, the paths and the options. It is the one in the
`workspace_dir` that a function is given, or else the first one found from the current directory upwards, which
is where the executor and the platform put it. Without a manifest, a workspace has the `json` content format and
no options.

Nothing but `write`, and only for the `json` content format, ever writes to stdout, which is the output of a `json`
workspace. The Rust SDK reads stdin and writes stdout and stderr itself, through the process's file descriptors,
not through `sys.stdin`, `sys.stdout` and `sys.stderr`.

- `load`: read the run's input and options.
- `write`: write the run's output, metrics and assets.
- `log`: write a line to the run's logs.
- `redirect_stdout`: send what Python code prints to stdout to the run's logs instead.
- `RuntimeRun`: a run's input and options, as `load` reads them.

Examples
--------
The `main.py` of a `json` workspace whose manifest declares an `int` option named `duration`:

```python
from fico_sdk.decision import runtime

run = runtime.load()
runtime.log("Solving...")
with runtime.redirect_stdout():
    solution = {"duration": run.options["duration"], "input": run.input}
runtime.write(output=solution, metrics={"cost": 42.0}, options=run.options)
```

Outside a run, `output_dir` writes the output into a directory instead of stdout:

>>> import json
>>> import tempfile
>>> from pathlib import Path
>>> from fico_sdk.decision import runtime
>>> with tempfile.TemporaryDirectory() as workspace_dir, tempfile.TemporaryDirectory() as output_dir:
...     _ = (Path(workspace_dir) / "workspace.yaml").write_text("{type: python, files: [main.py]}")
...     runtime.write(workspace_dir=workspace_dir, output={"total": 3}, output_dir=output_dir)
...     json.loads((Path(output_dir) / "solutions" / "solution.json").read_text())["solution"]
{'total': 3}
"""

import contextlib
import os
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from pydantic import ConfigDict

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk._models import FicoModel
from fico_sdk.decision._types.run import ContentFormat

__all__ = ["RuntimeRun", "load", "log", "redirect_stdout", "write"]


class RuntimeRun(FicoModel):
    """
    A run's input and options, as `load` reads them.

    You can import `RuntimeRun` directly from `fico_sdk.decision.runtime`:

    ```python
    from fico_sdk.decision.runtime import RuntimeRun
    ```

    Attributes
    ----------
    workspace_dir : Path
        The workspace's directory, absolute: the one that holds the manifest, or the current directory when there is
        none.
    content_format : ContentFormat
        The manifest's content format, `json` without a manifest.
    input : Any, optional
        The input of a `json` workspace: what stdin held, or the file of `input_path`.
    input_dir : Path, optional
        The directory of a `multi-file` workspace's input, absolute.
    input_files : list of Path
        The files under `input_dir`, relative to it and sorted. They are not read: the workspace opens the ones it
        needs.
    solutions_dir : Path, optional
        The directory where a `multi-file` workspace writes its solution files, absolute. `load` creates it, so the
        workspace can write files of any format there. `write` puts JSON files in it too.
    options : dict of str to Any
        Every option that the manifest declares, by name, typed by the manifest: a `str`, a `bool`, an `int` or a
        `float`. An option with no value and no default is `None`.

    Examples
    --------
    >>> from fico_sdk.decision.runtime import RuntimeRun
    >>> run = RuntimeRun.from_dict(
    ...     {
    ...         "workspace_dir": "/work",
    ...         "content_format": "json",
    ...         "input": {"stops": 3},
    ...         "input_files": [],
    ...         "options": {"duration": 30},
    ...     }
    ... )
    >>> run.options["duration"]
    30
    """

    model_config = ConfigDict(frozen=True)

    workspace_dir: Path
    """The workspace's directory, absolute: the one that holds the manifest, else the current directory."""
    content_format: ContentFormat
    """The manifest's content format, `json` without a manifest."""
    input: Any = None
    """The input of a `json` workspace: what stdin held, or the file of `input_path`."""
    input_dir: Path | None = None
    """The directory of a `multi-file` workspace's input, absolute."""
    input_files: list[Path]
    """The files under `input_dir`, relative to it and sorted, not read: the workspace opens the ones it needs."""
    solutions_dir: Path | None = None
    """The directory where a `multi-file` workspace writes its solution files, absolute, which `load` creates."""
    options: dict[str, Any]
    """Every option that the manifest declares, by name, typed by the manifest; `None` with no value and no default."""


def load(
    workspace_dir: str | os.PathLike[str] | None = None,
    args: list[str] | None = None,
    input_path: str | os.PathLike[str] | None = None,
) -> RuntimeRun:
    """
    Read the run's input and options.

    **Options.** Only the options that the manifest declares are read. Each one takes the first of these that is
    set:

    1. The command-line argument. Without an options format (`configuration.options.format`), `-name value`,
       `-name=value`, `--name value` and `--name=value` all work. With one, the arguments are matched against its
       entries, with `{{name}}` and `{{value}}` standing for the option's name and value, and an entry that is only
       `{{value}}` may be missing at the end, as the executor and the platform leave out an empty argument. The last
       occurrence wins, and arguments that match no declared option are ignored.
    2. The environment variable named like the option, in upper case with `-` as `_`: `DURATION` for `duration`.
       Beware of names that the environment already uses, such as `path` or `home`.
    3. The option's default.

    A value is typed by the option's type: an `int` is a 64-bit integer, a `float` a finite number, and a `bool` is
    true for `true`, `1`, `t`, `y` and `yes` in any case, and false for anything else. A default that is text is
    read the same way.

    **Input.** A `json` workspace's input is all of the process's stdin, or the file of `input_path`, which must
    hold JSON. Stdin is read from its file descriptor, so whatever Python code already read from `sys.stdin` is
    not part of it. For `multi-file`, the files under the input directory are listed, not read, and the solutions
    directory is created.

    Parameters
    ----------
    workspace_dir : str or os.PathLike, optional
        Directory that holds the `workspace.yaml` to read, and that the manifest's paths are relative to. When
        `None`, the first directory from the current directory upwards that holds one, or else the current
        directory, with no manifest.
    args : list of str, optional
        The command-line arguments that carry the options, without the program. When `None`, `sys.argv[1:]`, the
        arguments of the Python program.
    input_path : str or os.PathLike, optional
        Where to read the input from instead of the default: for the `json` content format, a file instead of
        stdin, and for `multi-file`, a directory instead of the manifest's input path.

    Returns
    -------
    RuntimeRun
        The run's input, or the list of its input files, and its options.

    Raises
    ------
    IoError
        If the manifest, the input or a directory can't be read or created.
    ManifestError
        If the manifest is not valid.
    InvalidError
        If the input is not JSON, a manifest path is absolute or has a `..`, the manifest's options format has no
        `{{name}}`, an option's value or default does not fit its type, a required option has no value, or the
        content format is unknown.

    See Also
    --------
    write : Write the run's output, metrics and assets.

    Examples
    --------
    >>> import tempfile
    >>> from pathlib import Path
    >>> from fico_sdk.decision import runtime
    >>> manifest = '''
    ... type: python
    ... files: [main.py]
    ... configuration:
    ...   options:
    ...     items:
    ...       - {name: duration, option_type: int, default: 30}
    ... '''
    >>> with tempfile.TemporaryDirectory() as workspace_dir:
    ...     _ = (Path(workspace_dir) / "workspace.yaml").write_text(manifest)
    ...     _ = (Path(workspace_dir) / "input.json").write_text('{"stops": 3}')
    ...     run = runtime.load(
    ...         workspace_dir=workspace_dir,
    ...         args=["-duration", "5"],
    ...         input_path=Path(workspace_dir) / "input.json",
    ...     )
    >>> run.input
    {'stops': 3}
    >>> run.options
    {'duration': 5}
    """
    if args is None:
        args = sys.argv[1:]
    return _parse(RuntimeRun, _core.runtime_load(workspace_dir, _json(args), input_path))


def write(
    workspace_dir: str | os.PathLike[str] | None = None,
    output: Any = None,  # noqa: ANN401
    output_files: dict[str, Any] | None = None,
    metrics: dict[str, Any] | None = None,
    assets: list[Any] | None = None,
    options: dict[str, Any] | None = None,
    output_dir: str | os.PathLike[str] | None = None,
) -> None:
    """
    Write the run's output, metrics and assets where the run collects them from.

    A `json` workspace writes one JSON object to stdout, followed by a newline:
    `{"options": …, "solution": …, "assets": […], "metrics": {…}}`, with `output` as `solution`. The executor and
    the platform take the metrics and the assets out of it. Call it once, as the last thing the workspace prints.
    It writes to the process's stdout file descriptor, not to `sys.stdout`, so it reaches the run's output inside
    `redirect_stdout` too.

    A `multi-file` workspace writes its solution files, `{"metrics": …}` to the manifest's metrics path and
    `{"assets": […]}` to its assets path, the last two only when they are set and not empty. Paths that the
    manifest leaves empty take their defaults, `outputs/metrics.json` and `outputs/assets.json`. An empty solutions
    path is the workspace directory, as for `RuntimeRun.solutions_dir` and the executor.

    Files are written atomically, creating their directories. With `output_dir`, they are written there instead,
    and nothing goes to stdout.

    Parameters
    ----------
    workspace_dir : str or os.PathLike, optional
        Directory that holds the `workspace.yaml` to read, as for `load`. When `None`, the first directory from the
        current directory upwards that holds one, or else the current directory, with no manifest.
    output : Any, optional
        The output of a `json` workspace, its `solution`: free JSON, or a model, which is written with its API
        names. When `None`, `{}`. A `multi-file` workspace has none: it writes `output_files`.
    output_files : dict of str to Any, optional
        The solution files of a `multi-file` workspace, by path relative to its solutions directory, each written
        as a JSON file. Files of any other format are written by the workspace itself into
        `RuntimeRun.solutions_dir`. A `json` workspace has none.
    metrics : dict of str to Any, optional
        The run's metrics: a JSON object, which can be nested.
    assets : list of Any, optional
        The run's assets, each a JSON object with a `name`, a `content_type`, `content` and, optionally, a
        `description` and a `visual`.
    options : dict of str to Any, optional
        The options to record in the `options` key of a `json` output, usually `RuntimeRun.options`. When `None`,
        `{}`.
    output_dir : str or os.PathLike, optional
        A directory to write everything to instead of where the run collects it from, in the layout of a finished
        local run's `outputs/`: `solutions/`, `metrics.json` and `assets.json`. For a `json` workspace,
        `solutions/solution.json` holds what would go to stdout. Use it to write the output without a run, or to
        point a host at a directory.

    Raises
    ------
    IoError
        If the manifest or a file can't be read or written, or stdout can't be written.
    ManifestError
        If the manifest is not valid.
    InvalidError
        If a `multi-file` workspace has an `output` or a `json` workspace has `output_files`, a manifest path or the
        name of an output file is absolute or has a `..`, or the content format is unknown.
    ValueError
        If a value can't be written as JSON.

    See Also
    --------
    load : Read the run's input and options.

    Examples
    --------
    >>> import json
    >>> import tempfile
    >>> from pathlib import Path
    >>> from fico_sdk.decision import runtime
    >>> with tempfile.TemporaryDirectory() as workspace_dir, tempfile.TemporaryDirectory() as output_dir:
    ...     _ = (Path(workspace_dir) / "workspace.yaml").write_text(
    ...         "{type: python, files: [main.py], configuration: {content: {format: multi-file}}}"
    ...     )
    ...     runtime.write(
    ...         workspace_dir=workspace_dir,
    ...         output_files={"plan.json": {"stops": [1, 2]}},
    ...         metrics={"cost": 42.0},
    ...         output_dir=output_dir,
    ...     )
    ...     sorted(path.name for path in Path(output_dir).rglob("*.json"))
    ['metrics.json', 'plan.json']
    """
    _core.runtime_write(
        workspace_dir,
        _json(output),
        _json(output_files) or b"{}",
        _json(metrics),
        _json(assets),
        _json(options),
        output_dir,
    )


def log(message: str) -> None:
    """
    Write `message` and a newline to stderr, which becomes a line of the run's logs.

    Nothing is written to stdout, which is a `json` workspace's output. It writes to the process's stderr file
    descriptor, not to `sys.stderr`. A failure to write is ignored: a log line never fails the run.

    Parameters
    ----------
    message : str
        The line to write.

    Examples
    --------
    >>> from fico_sdk.decision import runtime
    >>> runtime.log("Solving...")
    """
    _core.runtime_log(message)


@contextlib.contextmanager
def redirect_stdout() -> Iterator[None]:
    """
    Send what Python code prints to stdout to stderr, the run's logs, for as long as the block runs.

    A `json` workspace's stdout is its output, so a library that prints its progress there would break it. Inside
    the block, `sys.stdout` is `sys.stderr`, so `print` and anything else that writes to `sys.stdout` goes to the run's
    logs. `write` writes to the process's stdout file descriptor itself, so it still writes the output inside the
    block.

    It changes `sys.stdout` for the whole process, as `contextlib.redirect_stdout` does, so other threads print to
    stderr too while it runs. Native code that writes to the stdout file descriptor itself, not through
    `sys.stdout`, is not redirected.

    Yields
    ------
    None
        Nothing: the block runs with `sys.stdout` redirected.

    Examples
    --------
    >>> import sys
    >>> from fico_sdk.decision import runtime
    >>> with runtime.redirect_stdout():
    ...     redirected = sys.stdout is sys.stderr
    >>> redirected
    True
    """
    with contextlib.redirect_stdout(sys.stderr):
        yield
