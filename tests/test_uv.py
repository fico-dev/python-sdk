"""`fico_sdk.uv`: the SDK's own `uv` in a temporary FICO home, which no test downloads."""

import sys
from pathlib import Path

import pytest

from fico_sdk import _core, uv
from fico_sdk.uv import UvInstalled
from support import fake_uv


def place_uv(home: Path) -> Path:
    """Put a `uv` binary where `install` puts the SDK's own in `home`, so that `install` finds it installed."""
    directory = home / "bin" / f"uv-{uv.UV_VERSION}"
    directory.mkdir(parents=True)
    binary = directory / ("uv.exe" if sys.platform == "win32" else "uv")
    binary.write_bytes(b"a uv binary")
    return binary


def test_the_constants_are_the_rust_sdks() -> None:
    assert uv.UV_VERSION == _core.UV_VERSION
    assert uv.UV_VERSION
    assert uv.UV_ENV == "FICO_UV"


def test_path_is_none_until_uv_is_installed(home: Path) -> None:
    assert uv.path(home=home) is None
    assert uv.path() is None


def test_path_is_the_installed_binary(home: Path) -> None:
    binary = place_uv(home)

    assert uv.path(home=home) == binary
    assert uv.path() == binary


def test_install_keeps_an_installed_binary(home: Path) -> None:
    binary = place_uv(home)
    installed = UvInstalled(path=binary, version=uv.UV_VERSION, downloaded=False)

    assert uv.install(home=home) == installed
    assert uv.install() == installed
    assert binary.read_bytes() == b"a uv binary"


def test_fico_uv_changes_neither_install_nor_path(home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(uv.UV_ENV, str(fake_uv(tmp_path)))
    assert uv.path(home=home) is None

    binary = place_uv(home)

    assert uv.path(home=home) == binary
    assert uv.install(home=home) == UvInstalled(path=binary, version=uv.UV_VERSION, downloaded=False)
