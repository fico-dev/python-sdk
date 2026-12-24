"""
Helpers that write a local run's directory in the Rust SDK's layout, so a test can follow or read a run without one.

A local run lives in `<src>/.fico/runs/<run_id>/`: its information in `<run_id>.json`, with API names, and what the
workspace wrote to stderr in `logs/logs.log`. Without an `exit.json`, the Rust SDK leaves the status as it is written.
"""

import json
import os
import sys
import time
from pathlib import Path

__all__ = ["RUN_ID", "append_log", "run_dir", "set_status", "workspace"]

RUN_ID = "local-3k9x0q2a"
"""The ID of the run that the helpers write by default."""


def workspace(directory: Path) -> Path:
    """Write a workspace with a minimal `workspace.yaml` into `directory`, and return its resolved path."""
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "workspace.yaml").write_text("files: [main.py]\n", encoding="utf-8")
    return directory.resolve()


def run_dir(src: Path, run_id: str = RUN_ID) -> Path:
    """Return the directory of the local run `run_id` of the workspace in `src`."""
    return src / ".fico" / "runs" / run_id


def set_status(src: Path, status: str, run_id: str = RUN_ID) -> None:
    """Write the information file of the run `run_id` in `src`, with `status`, atomically, as executors do."""
    directory = run_dir(src, run_id)
    directory.mkdir(parents=True, exist_ok=True)
    information = {
        "id": run_id,
        "description": "",
        "name": "",
        "user_email": "",
        "console_url": "",
        "metadata": {
            "application_id": "routing",
            "application_instance_id": "",
            "application_version_id": "",
            "created_at": "2026-10-13T15:00:00.123456Z",
            "duration": 0.0,
            "error": "",
            "execution_class": "local",
            "format": {"input": {"type": "json"}, "output": {"type": "json"}},
            "input_size": 18.0,
            "output_size": 0.0,
            "status_v2": status,
        },
    }
    temporary = directory / f"{run_id}.json.tmp"
    temporary.write_text(json.dumps(information), encoding="utf-8")
    _replace(temporary, directory / f"{run_id}.json")


def append_log(src: Path, text: str | bytes, run_id: str = RUN_ID) -> None:
    """Append `text` to the `logs/logs.log` of the run `run_id` of the workspace in `src`, creating it."""
    logs = run_dir(src, run_id) / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    with (logs / "logs.log").open("ab") as file:
        file.write(text.encode() if isinstance(text, str) else text)


def _replace(source: Path, target: Path) -> None:
    """Move `source` over `target`, retrying on Windows while a reader has `target` open."""
    for _ in range(50):
        try:
            os.replace(source, target)
            return
        except PermissionError:
            if sys.platform != "win32":
                raise
            time.sleep(0.01)
    os.replace(source, target)
