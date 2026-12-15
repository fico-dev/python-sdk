from collections.abc import Iterator
from pathlib import Path

import pytest

from mock_server import MockServer, serve


@pytest.fixture
def server() -> Iterator[MockServer]:
    """A running mock server."""
    with serve() as server:
        yield server


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A temporary FICO home, which `FICO_HOME` names, so that no test writes outside it."""
    home = tmp_path / "fico-home"
    home.mkdir()
    monkeypatch.setenv("FICO_HOME", str(home))
    return home
