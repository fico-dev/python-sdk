"""Helpers that build the SDK's roots on the mock server, a temporary FICO home, a fake `uv` and local workspaces."""

import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

from fico_sdk import Client, _core
from fico_sdk.decision import Local, Platform
from mock_server import MockServer

__all__ = [
    "JSON_MANIFEST",
    "TOKEN",
    "core_local",
    "core_platform",
    "fake_uv",
    "local",
    "local_run_dir",
    "platform",
    "write_local_run",
    "write_workspace",
]

TOKEN = "test-token-6f1c2d"
"""The bearer token of the clients that `platform` builds."""

JSON_MANIFEST = "files: [main.py]\n"
"""The manifest of a workspace with JSON input and output."""


def platform(server: MockServer, token: str | None = TOKEN, console_url: str | None = None) -> Platform:
    """Return a `Platform` that sends every request to `server`."""
    return Platform(client=Client(base_url=server.url, bearer_token=token), console_url=console_url)


def core_platform(server: MockServer, token: str | None = TOKEN, console_url: str | None = None) -> _core.Platform:
    """Return the bridge's `Platform` of `platform(server)`, for the tests that call the bindings directly."""
    return platform(server, token, console_url)._inner


def local(home: str | os.PathLike[str], detached: bool = False) -> Local:
    """Return a `Local` over the FICO home `home`, attached by default."""
    return Local(home=home, detached=detached)


def core_local(home: str | os.PathLike[str], detached: bool = False) -> _core.Local:
    """Return the bridge's `Local` of `local(home)`."""
    return local(home, detached)._inner


def fake_uv(directory: Path) -> Path:
    """Write a fake `uv` into `directory`, which records its arguments in `uv-calls.txt` next to it and succeeds."""
    calls = directory / "uv-calls.txt"
    if sys.platform == "win32":
        path = directory / "uv.cmd"
        path.write_text(f'@echo off\r\necho %* >> "{calls}"\r\nexit /b 0\r\n')
    else:
        path = directory / "uv"
        path.write_text(f'#!/bin/sh\necho "$@" >> "{calls}"\nexit 0\n')
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


def write_workspace(directory: Path, manifest: str = JSON_MANIFEST) -> Path:
    """Write a workspace into `directory`, with `manifest` as its `workspace.yaml`, and return the directory."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "workspace.yaml").write_bytes(manifest.encode())
    return directory


def local_run_dir(src: Path, run_id: str) -> Path:
    """Return the directory of the local run `run_id` of the workspace in `src`, as the Rust SDK lays it out."""
    return src / ".fico" / "runs" / run_id


def write_local_run(
    src: Path,
    run_id: str,
    status: str = "succeeded",
    created_at: str = "2026-10-13T15:00:01.123456Z",
    run_input: str = '{"stops": ["a"]}',
    output: str = '{"routes": []}',
    logs: str = "solving\n",
) -> Path:
    """
    Write a local JSON run of the workspace in `src` that ended in `status`, and return its directory.

    The run is laid out as the Rust SDK's local runs are: its information file, `<run_id>.json`, with the metadata
    that the executor writes, `inputs/input.json`, `outputs/solutions/solution.json` if it succeeded, and
    `logs/logs.log`.
    """
    run_dir = local_run_dir(src, run_id)
    error = "Run failed, please check logs for details." if status == "failed" else ""
    information: dict[str, Any] = {
        "id": run_id,
        "name": f"local run {run_id}",
        "description": f"Local run created at {created_at}",
        "user_email": "",
        "console_url": "",
        "metadata": {
            "application_id": src.name,
            "application_instance_id": "",
            "application_version_id": "",
            "created_at": created_at,
            "duration": 1250.7,
            "error": error,
            "execution_class": "local",
            "execution_duration": 1250.7,
            "experiment_id": "",
            "experiment_type": "",
            "format": {"input": {"type": "json"}, "output": {"type": "json"}},
            "initiated_at": created_at,
            "input_size": float(len(run_input)),
            "output_size": 0.0,
            "queuing_disabled": True,
            "queuing_priority": 0,
            "run_type": {"type": "standard", "definition_id": "", "reference_id": ""},
            "runtime": "local",
            "secrets_collection_id": "",
            "status_v2": status,
            "tracking": {"cloned_run_id": "", "input_id": ""},
        },
    }
    files = {f"{run_id}.json": json.dumps(information, indent=2), "inputs/input.json": run_input, "logs/logs.log": logs}
    if status == "succeeded":
        files["outputs/solutions/solution.json"] = output
    for relative, contents in files.items():
        path = run_dir / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        # As bytes, so that Windows writes no `\r\n`.
        path.write_bytes(contents.encode())
    return run_dir
