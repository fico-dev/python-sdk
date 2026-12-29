"""`fico_sdk.decision.runtime`: each helper's wiring, and Python workspaces that use them in local runs."""

import json
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest

from fico_sdk import InvalidError, IoError, ManifestError, _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision import (
    ContentFormat,
    FormatInput,
    Local,
    PollingOptions,
    RunCreated,
    RunLog,
    RunResult,
    RunStatus,
    runtime,
)
from fico_sdk.decision.runtime import RuntimeRun

SAMPLES = Path(__file__).parent / "drift" / "samples"

JSON_MANIFEST = """
type: python
files: [main.py]
configuration:
  content:
    format: json
  options:
    items:
      - {name: duration, option_type: int, default: 30}
      - {name: label, option_type: string}
"""

MULTI_FILE_MANIFEST = """
type: python
files: [main.py]
configuration:
  content:
    format: multi-file
"""

POLLING = PollingOptions(initial_delay=0, delay=0.05, backoff=0, jitter=0, max_delay=0.05, max_duration=120)
"""Polls a local run every 50 ms, for up to two minutes, which a Python workspace takes to start on a slow runner."""


def workspace(directory: Path, manifest: str, files: dict[str, str] | None = None) -> Path:
    """Write a workspace with `manifest` and `files` into `directory`, and return it, resolved."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "workspace.yaml").write_text(textwrap.dedent(manifest))
    for name, text in (files or {}).items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text))
    return directory.resolve()


def read_json(path: Path) -> Any:  # noqa: ANN401
    """The JSON in the file `path`."""
    return json.loads(path.read_text(encoding="utf-8"))


# load


def test_load_reads_a_json_input_and_the_options(tmp_path: Path) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST)
    input_file = tmp_path / "input.json"
    input_file.write_text('{"stops": [1, 2]}')

    run = runtime.load(workspace_dir=src, args=["-duration", "5", "--label=fast", "-other", "1"], input_path=input_file)

    assert run == RuntimeRun(
        workspace_dir=src,
        content_format=ContentFormat.JSON,
        input={"stops": [1, 2]},
        input_files=[],
        options={"duration": 5, "label": "fast"},
    )


def test_load_reads_the_options_from_sys_argv_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST, {"input.json": "{}"})
    monkeypatch.setattr(sys, "argv", ["main.py", "--duration", "7"])

    run = runtime.load(workspace_dir=src, input_path=src / "input.json")

    assert run.options == {"duration": 7, "label": None}


def test_load_finds_the_manifest_from_the_current_directory_upwards(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST, {"nested/input.json": "[]"})
    monkeypatch.chdir(src / "nested")

    run = runtime.load(args=[], input_path="input.json")

    assert run.workspace_dir == src
    assert run.input == []
    assert run.options == {"duration": 30, "label": None}


def test_load_lists_a_multi_file_input_and_creates_the_solutions_dir(tmp_path: Path) -> None:
    src = workspace(tmp_path / "src", MULTI_FILE_MANIFEST, {"inputs/b.csv": "b\n", "inputs/data/a.json": "{}"})

    run = runtime.load(workspace_dir=src, args=[])

    assert run == RuntimeRun(
        workspace_dir=src,
        content_format=ContentFormat.MULTI_FILE,
        input_dir=src / "inputs",
        input_files=[Path("b.csv"), Path("data") / "a.json"],
        solutions_dir=src / "outputs" / "solutions",
        options={},
    )
    assert (src / "outputs" / "solutions").is_dir()


def test_load_reads_a_multi_file_input_from_input_path(tmp_path: Path) -> None:
    src = workspace(tmp_path / "src", MULTI_FILE_MANIFEST)
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "c.txt").write_text("c")

    run = runtime.load(workspace_dir=src, args=[], input_path=elsewhere)

    assert run.input_dir == elsewhere.resolve()
    assert run.input_files == [Path("c.txt")]


def test_load_raises_invalid_error_for_an_input_that_is_not_json(tmp_path: Path) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST, {"input.json": "not json"})

    with pytest.raises(InvalidError, match="not JSON"):
        runtime.load(workspace_dir=src, args=[], input_path=src / "input.json")


def test_load_raises_invalid_error_for_an_option_of_the_wrong_type(tmp_path: Path) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST, {"input.json": "{}"})

    with pytest.raises(InvalidError, match="duration"):
        runtime.load(workspace_dir=src, args=["-duration", "soon"], input_path=src / "input.json")


def test_load_raises_io_error_for_a_missing_input(tmp_path: Path) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST)

    with pytest.raises(IoError) as raised:
        runtime.load(workspace_dir=src, args=[], input_path=src / "missing.json")
    assert raised.value.path == src / "missing.json"


def test_load_raises_manifest_error_for_an_invalid_manifest(tmp_path: Path) -> None:
    src = workspace(tmp_path / "src", "type: python\nfiles: []\n")

    with pytest.raises(ManifestError):
        runtime.load(workspace_dir=src, args=[])


# write


def test_write_writes_a_json_output_to_stdout(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST)
    asset = {"name": "plan", "content_type": "json", "content": [1, 2]}

    runtime.write(
        workspace_dir=src,
        output={"total": 3},
        metrics={"cost": 42.0, "nested": {"stops": 2}},
        assets=[asset],
        options={"duration": 5},
    )

    out, err = capfd.readouterr()
    assert out.endswith("\n")
    assert json.loads(out) == {
        "options": {"duration": 5},
        "solution": {"total": 3},
        "assets": [asset],
        "metrics": {"cost": 42.0, "nested": {"stops": 2}},
    }
    assert err == ""


def test_write_defaults_a_json_output_to_empty_objects(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST)

    runtime.write(workspace_dir=src)

    assert json.loads(capfd.readouterr().out) == {"options": {}, "solution": {}, "assets": [], "metrics": {}}


def test_write_writes_a_model_with_its_api_names(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST)

    runtime.write(workspace_dir=src, output=FormatInput(input_type=ContentFormat.MULTI_FILE))

    assert json.loads(capfd.readouterr().out)["solution"] == {"type": "multi-file"}


def test_write_writes_a_json_output_into_output_dir(tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST)
    out_dir = tmp_path / "out"

    runtime.write(workspace_dir=src, output=[1, 2], metrics={"cost": 1}, assets=[], output_dir=out_dir)

    assert read_json(out_dir / "solutions" / "solution.json")["solution"] == [1, 2]
    assert read_json(out_dir / "metrics.json") == {"metrics": {"cost": 1}}
    assert read_json(out_dir / "assets.json") == {"assets": []}
    assert capfd.readouterr() == ("", "")


def test_write_writes_a_multi_file_output_where_the_manifest_says(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    src = workspace(tmp_path / "src", MULTI_FILE_MANIFEST)
    asset = {"name": "plan", "content_type": "json", "content": {}}

    runtime.write(
        workspace_dir=src,
        output_files={"plan.json": {"stops": [1]}, "days/monday.json": []},
        metrics={"stops": 1},
        assets=[asset],
    )

    outputs = src / "outputs"
    assert read_json(outputs / "solutions" / "plan.json") == {"stops": [1]}
    assert read_json(outputs / "solutions" / "days" / "monday.json") == []
    assert read_json(outputs / "metrics.json") == {"metrics": {"stops": 1}}
    assert read_json(outputs / "assets.json") == {"assets": [asset]}
    assert capfd.readouterr() == ("", "")


def test_write_raises_invalid_error_for_output_files_of_a_json_workspace(tmp_path: Path) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST)

    with pytest.raises(InvalidError, match="output_files|output files"):
        runtime.write(workspace_dir=src, output_files={"plan.json": {}})


def test_write_raises_invalid_error_for_an_output_of_a_multi_file_workspace(tmp_path: Path) -> None:
    src = workspace(tmp_path / "src", MULTI_FILE_MANIFEST)

    with pytest.raises(InvalidError, match="output"):
        runtime.write(workspace_dir=src, output={"total": 3})


def test_write_raises_invalid_error_for_an_output_file_outside_the_solutions(tmp_path: Path) -> None:
    src = workspace(tmp_path / "src", MULTI_FILE_MANIFEST)

    with pytest.raises(InvalidError):
        runtime.write(workspace_dir=src, output_files={"../escape.json": {}})
    assert not (src / "outputs" / "escape.json").exists()


def test_write_raises_value_error_for_a_value_that_is_not_json(tmp_path: Path) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST)

    with pytest.raises(ValueError):
        runtime.write(workspace_dir=src, output={"when": object()})


# log and redirect_stdout


def test_log_writes_a_line_to_stderr(capfd: pytest.CaptureFixture[str]) -> None:
    runtime.log("Solving...")
    runtime.log("still solving")

    assert capfd.readouterr() == ("", "Solving...\nstill solving\n")


def test_redirect_stdout_sends_prints_to_stderr_and_keeps_the_output_on_stdout(
    tmp_path: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST)
    stdout = sys.stdout

    with runtime.redirect_stdout():
        print("a library's progress")
        runtime.write(workspace_dir=src, output={"total": 3})
        sys.stdout.flush()

    assert sys.stdout is stdout
    out, err = capfd.readouterr()
    assert json.loads(out)["solution"] == {"total": 3}
    assert err == "a library's progress\n"


def test_redirect_stdout_restores_stdout_after_an_exception() -> None:
    stdout = sys.stdout

    with pytest.raises(RuntimeError), runtime.redirect_stdout():
        raise RuntimeError("failed")

    assert sys.stdout is stdout


# RuntimeRun


def test_runtime_run_round_trips_its_samples() -> None:
    for sample in read_json(SAMPLES / "runtime.json")["RuntimeRun"]:
        assert RuntimeRun.from_dict(sample).to_dict() == sample


def test_runtime_run_leaves_out_what_a_json_run_does_not_have() -> None:
    run = RuntimeRun(workspace_dir=Path("work"), content_format=ContentFormat.JSON, input_files=[], options={})

    assert run.to_dict() == {"workspace_dir": "work", "content_format": "json", "input_files": [], "options": {}}


# Python workspaces that use the helpers, in attached local runs

SHIM = """
import runpy
import sys

# `uv run [--with <package> | --with-requirements <file>]... <script> <arguments>`, run with this Python.
args = sys.argv[1:]
assert args[0] == "run", args
args = args[1:]
while args[0] in ("--with", "--with-requirements"):
    args = args[2:]
sys.argv = args
runpy.run_path(args[0], run_name="__main__")
"""

JSON_MAIN = """
from fico_sdk.decision import runtime

run = runtime.load()
runtime.log(f"duration is {run.options['duration']}")
with runtime.redirect_stdout():
    print("a library's progress")
    runtime.write(
        output={"echo": run.input, "duration": run.options["duration"]},
        metrics={"cost": 42.0},
        assets=[{"name": "plan", "content_type": "json", "content": [1, 2]}],
        options=run.options,
    )
"""

MULTI_FILE_MAIN = """
import json

from fico_sdk.decision import runtime

run = runtime.load()
stops = []
for name in run.input_files:
    stops.extend(json.loads((run.input_dir / name).read_text())["stops"])
runtime.log(f"read {len(run.input_files)} files")
(run.solutions_dir / "summary.txt").write_text(f"{len(stops)} stops")
runtime.write(
    output_files={"plan.json": {"stops": sorted(stops)}},
    metrics={"stops": len(stops)},
    assets=[{"name": "plan", "content_type": "json", "content": sorted(stops)}],
)
"""


@pytest.fixture
def python_uv(tmp_path: Path) -> Path:
    """A fake `uv` that runs a Python workspace with this test's Python, which has `fico_sdk`, with no network."""
    directory = tmp_path / "uv"
    directory.mkdir()
    shim = directory / "shim.py"
    shim.write_text(SHIM)
    if sys.platform == "win32":
        path = directory / "uv.cmd"
        path.write_text(f'@"{sys.executable}" "{shim}" %*\r\n')
    else:
        path = directory / "uv"
        path.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{shim}" "$@"\n')
        path.chmod(0o755)
    return path


def wait_for(local: Local, src: Path, run_id: str, output_dir: Path | None = None) -> RunResult:
    """Wait for the local run `run_id` of `src` to end, and return it, with its logs if it did not succeed."""
    result = _parse(RunResult, _core.local_get_run(local._inner, None, src, run_id, _json(POLLING), output_dir))
    if result.metadata.status != RunStatus.SUCCEEDED:
        logs = _parse(RunLog, _core.local_get_run_logs(local._inner, None, src, run_id, None))
        pytest.fail(f"the run {result.metadata.status}: {result.metadata.error}\n{logs.log}")
    return result


def test_a_json_workspace_reads_and_writes_through_the_runtime(home: Path, tmp_path: Path, python_uv: Path) -> None:
    src = workspace(tmp_path / "src", JSON_MANIFEST, {"main.py": JSON_MAIN})
    local = Local(home=home, uv=python_uv, detached=False)

    created = _parse(
        RunCreated,
        _core.local_create_run(
            local._inner, None, src, b'{"stops": [1, 2]}', None, None, None, None, None, b'{"duration": "5"}'
        ),
    )
    result = wait_for(local, src, created.run_id)

    assert result.output is not None
    assert result.output["solution"] == {"echo": {"stops": [1, 2]}, "duration": 5}
    assert result.output["options"] == {"duration": 5, "label": None}
    assert result.metadata.metrics == {"cost": 42.0}
    outputs = src / ".fico" / "runs" / created.run_id / "outputs"
    assert read_json(outputs / "metrics.json") == {"metrics": {"cost": 42.0}}
    assert read_json(outputs / "assets.json") == {
        "assets": [{"name": "plan", "content_type": "json", "content": [1, 2]}]
    }
    logs = _parse(RunLog, _core.local_get_run_logs(local._inner, None, src, created.run_id, None)).log
    assert "duration is 5" in logs
    assert "a library's progress" in logs


def test_a_multi_file_workspace_reads_and_writes_through_the_runtime(
    home: Path, tmp_path: Path, python_uv: Path
) -> None:
    src = workspace(tmp_path / "src", MULTI_FILE_MANIFEST, {"main.py": MULTI_FILE_MAIN})
    inputs = tmp_path / "inputs"
    inputs.mkdir()
    (inputs / "monday.json").write_text('{"stops": [3, 1]}')
    (inputs / "tuesday.json").write_text('{"stops": [2]}')
    local = Local(home=home, uv=python_uv, detached=False)

    created = _parse(
        RunCreated,
        _core.local_create_run(local._inner, None, src, None, None, inputs, None, None, None, b"{}"),
    )
    result = wait_for(local, src, created.run_id, output_dir=tmp_path / "output")

    assert result.metadata.metrics == {"stops": 3}
    outputs = src / ".fico" / "runs" / created.run_id / "outputs"
    assert read_json(outputs / "solutions" / "plan.json") == {"stops": [1, 2, 3]}
    assert (outputs / "solutions" / "summary.txt").read_text() == "3 stops"
    assert read_json(outputs / "metrics.json") == {"metrics": {"stops": 3}}
    assert read_json(outputs / "assets.json") == {
        "assets": [{"name": "plan", "content_type": "json", "content": [1, 2, 3]}]
    }
    assert read_json(tmp_path / "output" / "plan.json") == {"stops": [1, 2, 3]}
    logs = _parse(RunLog, _core.local_get_run_logs(local._inner, None, src, created.run_id, None)).log
    assert "read 2 files" in logs
