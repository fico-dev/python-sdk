"""Helpers that build the SDK's roots on the mock server, a temporary FICO home and a fake `uv`."""

import os
import stat
import sys
from pathlib import Path

from fico_sdk import Client, _core
from fico_sdk.decision import Local, Platform
from mock_server import MockServer

__all__ = ["TOKEN", "core_local", "core_platform", "fake_uv", "local", "platform"]

TOKEN = "test-token-6f1c2d"
"""The bearer token of the clients that `platform` builds."""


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
