"""
Helpers that move a local run along by hand, in the Rust SDK's layout, so a test can follow it while it runs.

A local run lives in `local_run_dir(src, run_id)`: its information in `<run_id>.json`, with API names, and what the
workspace wrote to stderr in `logs/logs.log`. Without an `exit.json`, the Rust SDK leaves the status as it is written.
`support.write_workspace` writes the workspace, and `support.write_local_run` a run that has ended.
"""

import json
import os
import sys
import time
from pathlib import Path

from support import local_run_dir

__all__ = ["RUN_ID", "append_log", "set_status"]

RUN_ID = "local-3k9x0q2a"
"""The ID of the run that the helpers write by default."""


def set_status(src: Path, status: str, run_id: str = RUN_ID) -> None:
    """Write the information file of the run `run_id` in `src`, with `status`, atomically, as executors do."""
    directory = local_run_dir(src, run_id)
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
    logs = local_run_dir(src, run_id) / "logs"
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
