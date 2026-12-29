import io
import json
import signal
import stat
import subprocess
import sys
import tarfile
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError

from fico_sdk import FicoModel, _core, cache
from fico_sdk.decision import (
    BuildCommand,
    BundlingStarted,
    CommandOutput,
    Compressing,
    CopyingFiles,
    DependenciesCached,
    DependenciesDownloading,
    DirectRequirementsBuilding,
    InstallingUv,
    ManifestRuntime,
    Packaged,
    PrePushCommand,
    Pushed,
    PushEvent,
    PushStarted,
    UnknownPushEvent,
    Uploading,
)
from fico_sdk.errors import CommandError, InvalidError
from mock_server import MockServer, Response
from support import TOKEN, core_platform, platform

posix_only = pytest.mark.skipif(
    sys.platform == "win32", reason="runs a shell or checks processes, as the Rust SDK's tests do on Unix only"
)

EVENTS: TypeAdapter[PushEvent] = TypeAdapter(PushEvent)

PYTHON = sys.executable
"""The Python that the workspaces' commands run, so that they run the same on every OS."""

SAMPLES: list[tuple[type[FicoModel], dict[str, Any]]] = [
    (PushStarted, {"event": "push_started", "workspace_id": "routing"}),
    (BuildCommand, {"event": "build_command", "command": "make build"}),
    (PrePushCommand, {"event": "pre_push_command", "command": "make check"}),
    (CommandOutput, {"event": "command_output", "text": "built"}),
    (CopyingFiles, {"event": "copying_files"}),
    (Compressing, {"event": "compressing"}),
    (Packaged, {"event": "packaged", "files": 3, "bytes": 1024, "with_dependencies": False}),
    (Uploading, {"event": "uploading", "workspace_id": "routing"}),
    (Pushed, {"event": "pushed", "workspace_id": "routing"}),
    (InstallingUv, {"event": "installing_uv", "version": "0.13.5"}),
    (BundlingStarted, {"event": "bundling_started", "cache": True}),
    (DependenciesCached, {"event": "dependencies_cached", "cached": 1, "total": 2}),
    (DependenciesDownloading, {"event": "dependencies_downloading", "count": 1}),
    (DirectRequirementsBuilding, {"event": "direct_requirements_building", "count": 1}),
]
"""One event of each kind, as the Rust SDK writes it."""

FAKE_UV = """\
import re
import sys
from pathlib import Path

here = Path(__file__).parent
args = sys.argv[1:]
if args[:2] == ["pip", "compile"]:
    sys.stdout.write((here / "lockfile").read_text())
elif args[:2] == ["pip", "install"]:
    package = Path(args[args.index("--target") + 1]) / re.sub("[^A-Za-z0-9]", "_", args[2])
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(args[2])
"""
"""A fake `uv`, as the Rust SDK's tests have: `pip compile` prints the `lockfile` next to it, and `pip install` writes
`<target>/<requirement, as a name>/__init__.py`."""

LOCKFILE = "--index-url https://packages.example.com/simple\nsolver==1.2.0\n./local\n"
"""What the fake `uv` pins: one package from the index, and one local requirement that is built from source."""


def fake_uv(directory: Path) -> Path:
    """Write the fake `uv` of `FAKE_UV` into `directory`, and return its path."""
    directory.mkdir()
    (directory / "fake_uv.py").write_text(FAKE_UV)
    (directory / "lockfile").write_text(LOCKFILE)
    uv = directory / "uv"
    uv.write_text(f'#!/bin/sh\nexec "{PYTHON}" "{directory / "fake_uv.py"}" "$@"\n')
    uv.chmod(uv.stat().st_mode | stat.S_IXUSR)
    return uv


def workspace(directory: Path, manifest: str, files: dict[str, str]) -> Path:
    """Write a workspace into `directory`: `workspace.yaml` with `manifest`, and `files`, by name."""
    directory.mkdir(parents=True)
    for name, contents in {"workspace.yaml": manifest, **files}.items():
        # As it is on every OS, so that the bundle holds the same bytes.
        (directory / name).write_text(contents, encoding="utf-8", newline="")
    return directory


def python(code: str) -> str:
    """Return a manifest command that runs `code`, which has no whitespace, with this Python, as a YAML string."""
    return json.dumps(f"{PYTHON} -c {code}")


def respond(server: MockServer) -> None:
    """Queue the platform's answers to one push: an upload URL on `server`, the upload, and the requirements."""
    server.respond(
        Response.json({"upload_url": f"{server.url}/bundle?X-Amz-Signature=abc"}),
        Response(200),
        Response(204),
    )


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def bundle(server: MockServer) -> dict[str, str]:
    """Return the files of the bundle that the last push uploaded, by name."""
    upload = [request for request in server.requests if request.path == "/bundle"][-1]
    files: dict[str, str] = {}
    with tarfile.open(fileobj=io.BytesIO(upload.body), mode="r:gz", ignore_zeros=True) as archive:
        for member in archive.getmembers():
            extracted = archive.extractfile(member)
            if extracted is not None:
                files[member.name] = extracted.read().decode()
    return files


def bundle_size(server: MockServer) -> int:
    """Return the size of the bundle that the last push uploaded."""
    return len([request for request in server.requests if request.path == "/bundle"][-1].body)


def test_push_workspace_sends_every_parameter(server: MockServer, tmp_path: Path) -> None:
    command = f"{PYTHON} -c print('built')"
    build = python("print('built')")
    manifest = f"type: go\nruntime: {ManifestRuntime.DEFAULT.value}\nfiles: [main]\nbuild:\n  command: {build}\n"
    src = workspace(tmp_path / "routing", "type: python\n", {"main": "binary"})
    manifest_path = tmp_path / "manifests" / "go.yaml"
    manifest_path.parent.mkdir()
    manifest_path.write_text(manifest, encoding="utf-8", newline="")
    respond(server)
    events: list[PushEvent] = []

    platform(server).push_workspace(
        workspace_id="routing",
        src=src,
        manifest=manifest_path,
        no_cache=True,
        progress=events.append,
    )

    assert calls(server) == [
        "GET /v1/applications/routing/binary",
        "PUT /bundle",
        "PUT /v1/applications/routing/binary",
    ]
    get, upload, requirements = server.requests
    assert get.headers["authorization"] == f"Bearer {TOKEN}"
    # The presigned URL takes no token.
    assert upload.query == {"X-Amz-Signature": ["abc"]}
    assert "authorization" not in upload.headers
    assert upload.headers["content-type"] == "application/octet-stream"
    assert requirements.headers["authorization"] == f"Bearer {TOKEN}"
    assert requirements.json() == {
        "requirements": {
            "executable_type": "go",
            "runtime": ManifestRuntime.DEFAULT.value,
            "io_configuration": {"format": "json"},
        },
    }
    # The manifest from another path is bundled as `workspace.yaml`, instead of the one in `src`.
    assert bundle(server) == {"workspace.yaml": manifest, "main": "binary"}
    assert events == [
        PushStarted(workspace_id="routing"),
        BuildCommand(command=command),
        CommandOutput(text="built"),
        CopyingFiles(),
        Compressing(),
        Packaged(files=2, bytes=bundle_size(server), with_dependencies=False),
        Uploading(workspace_id="routing"),
        Pushed(workspace_id="routing"),
    ]


def test_push_workspace_with_the_defaults(server: MockServer, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    src = workspace(tmp_path / "routing", "type: go\nfiles: [main]\n", {"main": "binary", "notes.txt": "left out"})
    monkeypatch.chdir(src)
    respond(server)

    platform(server).push_workspace(workspace_id="routing")

    assert calls(server) == [
        "GET /v1/applications/routing/binary",
        "PUT /bundle",
        "PUT /v1/applications/routing/binary",
    ]
    # `src` defaults to the current directory, and `manifest` to its `workspace.yaml`.
    assert bundle(server) == {"workspace.yaml": "type: go\nfiles: [main]\n", "main": "binary"}


@posix_only
def test_push_workspace_bundles_python_dependencies_with_the_cache(
    server: MockServer, tmp_path: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FICO_UV", str(fake_uv(tmp_path / "uv")))
    manifest = "type: python\nfiles: [main.py]\npython:\n  pip-requirements: [solver]\n"
    src = workspace(tmp_path / "routing", manifest, {"main.py": "print()"})
    events: list[PushEvent] = []
    respond(server)

    platform(server).push_workspace(workspace_id="routing", src=src, progress=events.append)

    assert events == [
        PushStarted(workspace_id="routing"),
        BundlingStarted(cache=True),
        DependenciesDownloading(count=1),
        DirectRequirementsBuilding(count=1),
        CopyingFiles(),
        Compressing(),
        Packaged(files=2, bytes=bundle_size(server), with_dependencies=True),
        Uploading(workspace_id="routing"),
        Pushed(workspace_id="routing"),
    ]
    files = bundle(server)
    assert files["main.py"] == "print()"
    assert files["workspace.yaml"] == manifest
    installed = {name.rsplit("/", 2)[-2]: contents for name, contents in files.items() if name.endswith("__init__.py")}
    assert installed == {"solver__1_2_0": "solver==1.2.0", "__local": "./local"}
    # The package from the index went into the cache of the FICO home that `FICO_HOME` names.
    assert cache.info().num_dependencies == 1

    # The second push takes it from the cache.
    events.clear()
    respond(server)
    platform(server).push_workspace(workspace_id="routing", src=src, progress=events.append)
    assert DependenciesCached(cached=1, total=1) in events
    assert DependenciesDownloading(count=1) not in events

    # Without the cache, it downloads it again.
    events.clear()
    respond(server)
    platform(server).push_workspace(workspace_id="routing", src=src, no_cache=True, progress=events.append)
    assert events[1:3] == [BundlingStarted(cache=False), DependenciesDownloading(count=1)]


@posix_only
def test_the_models_write_the_json_that_the_rust_sdk_emits(
    server: MockServer, tmp_path: Path, home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FICO_UV", str(fake_uv(tmp_path / "uv")))
    manifest = (
        "type: python\nfiles: [main.py]\npython:\n  pip-requirements: [solver]\n"
        "build:\n  command: printf built\\nmain\\r\\n\npre-push: echo one; echo two >&2; printf three\n"
    )
    src = workspace(tmp_path / "routing", manifest, {"main.py": "print()"})
    # The second push takes the package from the cache, so together they emit every kind of event but the download
    # of the SDK's `uv`, which `FICO_UV` stands in for.
    pushes: list[list[bytes]] = [[], []]
    for emitted in pushes:
        respond(server)
        _core.platform_push_workspace(core_platform(server), "routing", src, None, False, emitted.append)

    kinds = set()
    for data in pushes[0] + pushes[1]:
        event = EVENTS.validate_json(data)
        assert not isinstance(event, UnknownPushEvent), data
        assert event.to_dict() == json.loads(data)
        kinds.add(event.event)
    assert kinds == {model.model_fields["event"].default for model, _ in SAMPLES} - {"installing_uv"}
    first = [EVENTS.validate_json(data) for data in pushes[0]]
    assert [event.text for event in first if isinstance(event, CommandOutput)] == ["built", "main", "one", "three"]


def test_push_workspace_raises_a_failing_build_command(server: MockServer, tmp_path: Path) -> None:
    code = "__import__('sys').stderr.write('broken');__import__('sys').exit(3)"
    pre_push = python("open('pushed','w')")
    manifest = f"type: go\nfiles: [main]\nbuild:\n  command: {python(code)}\npre-push: {pre_push}\n"
    src = workspace(tmp_path / "routing", manifest, {"main": "binary"})
    events: list[PushEvent] = []

    with pytest.raises(CommandError) as raised:
        platform(server).push_workspace(workspace_id="routing", src=src, progress=events.append)

    assert raised.value.program == f"{PYTHON} -c {code}"
    assert raised.value.status == 3
    assert raised.value.stderr == "broken"
    assert events == [PushStarted(workspace_id="routing"), BuildCommand(command=raised.value.program)]
    # The pre-push command never ran, and nothing was uploaded.
    assert not (src / "pushed").exists()
    assert server.requests == []


def test_push_workspace_checks_the_id_before_running_anything(server: MockServer, tmp_path: Path) -> None:
    build = python("open('built','w')")
    manifest = f"type: go\nfiles: [main]\nbuild:\n  command: {build}\n"
    src = workspace(tmp_path / "routing", manifest, {"main": "binary"})
    events: list[PushEvent] = []

    with pytest.raises(InvalidError):
        platform(server).push_workspace(workspace_id="a/b", src=src, progress=events.append)

    assert events == []
    assert not (src / "built").exists()
    assert server.requests == []


def test_push_workspace_prints_nothing(server: MockServer, tmp_path: Path, capfd: pytest.CaptureFixture[str]) -> None:
    code = "print('out');__import__('sys').stderr.write('err')"
    src = workspace(tmp_path / "routing", f"type: go\nfiles: [main]\nbuild:\n  command: {python(code)}\n", {"main": ""})
    events: list[PushEvent] = []
    respond(server)

    platform(server).push_workspace(workspace_id="routing", src=src, progress=events.append)

    assert capfd.readouterr() == ("", "")
    assert CommandOutput(text="out") in events


def test_an_exception_in_progress_cancels_the_push(server: MockServer, tmp_path: Path) -> None:
    build = python("__import__('time').sleep(30)")
    manifest = f"type: go\nfiles: [main]\nbuild:\n  command: {build}\n"
    src = workspace(tmp_path / "routing", manifest, {"main": "binary"})
    respond(server)

    def stop(event: PushEvent) -> None:
        if isinstance(event, BuildCommand):
            raise RuntimeError("stopped by the callback")

    started = time.monotonic()
    with pytest.raises(RuntimeError, match="stopped by the callback"):
        platform(server).push_workspace(workspace_id="routing", src=src, progress=stop)

    # The push didn't wait for its command, and never uploaded.
    assert time.monotonic() - started < 10
    assert server.requests == []


def _is_running(pid: str) -> bool:
    """Whether the process `pid` is alive and not a zombie, as `ps` tells."""
    ps = subprocess.run(["ps", "-o", "stat=", "-p", pid], capture_output=True, text=True, check=False)
    return ps.returncode == 0 and not ps.stdout.strip().startswith("Z")


@posix_only
def test_ctrl_c_cancels_the_push_and_kills_its_commands(server: MockServer, tmp_path: Path) -> None:
    # The pre-push shell starts `sleep`, which outlives it unless the whole process group is killed.
    manifest = "type: go\nfiles: [main]\npre-push: sh -c 'echo $$ > sleep.pid; exec sleep 30'; true\n"
    src = workspace(tmp_path / "routing", manifest, {"main": "binary"})
    pid_file = src / "sleep.pid"

    def interrupt() -> None:
        """Raise SIGINT, as a Ctrl-C in the terminal does, once `sleep` runs, or after 5 seconds."""
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not (pid_file.exists() and pid_file.read_text().endswith("\n")):
            time.sleep(0.02)
        signal.raise_signal(signal.SIGINT)

    interrupter = threading.Thread(target=interrupt)
    interrupter.start()
    with pytest.raises(KeyboardInterrupt):
        platform(server).push_workspace(workspace_id="routing", src=src)
    interrupter.join()

    pid = pid_file.read_text().strip()
    deadline = time.monotonic() + 5
    while _is_running(pid) and time.monotonic() < deadline:
        time.sleep(0.02)
    survived = _is_running(pid)
    if survived:
        subprocess.run(["kill", "-KILL", pid], check=False)
    assert not survived, "`sleep` outlived the cancelled push"
    assert server.requests == []


@pytest.mark.parametrize(("model", "sample"), SAMPLES, ids=[model.__name__ for model, _ in SAMPLES])
def test_each_event_reads_and_writes_the_rust_json(model: type[FicoModel], sample: dict[str, Any]) -> None:
    event = EVENTS.validate_json(json.dumps(sample))
    assert type(event) is model
    assert event.to_dict() == sample
    assert EVENTS.validate_python(sample) == event


def test_an_unknown_event_is_read_with_its_fields() -> None:
    sample = {"event": "verifying", "files": 3, "checks": ["size"]}
    event = EVENTS.validate_json(json.dumps(sample))
    assert isinstance(event, UnknownPushEvent)
    assert event.event == "verifying"
    assert event.model_extra == {"files": 3, "checks": ["size"]}
    assert event.to_dict() == sample
    assert EVENTS.validate_python(event) is event


def test_a_known_event_with_missing_fields_is_an_error() -> None:
    with pytest.raises(ValidationError):
        EVENTS.validate_json(b'{"event": "packaged", "files": 3}')
    with pytest.raises(ValidationError):
        EVENTS.validate_json(b'{"event": "packaged", "files": -1, "bytes": 1, "with_dependencies": false}')


def test_events_are_frozen() -> None:
    event = Packaged(files=3, bytes=1024, with_dependencies=False)
    with pytest.raises(ValidationError):
        event.files = 4
    with pytest.raises(ValidationError):
        UnknownPushEvent(event="verifying").event = "other"
