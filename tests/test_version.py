import tomllib
from importlib.metadata import version
from pathlib import Path

import fico_sdk

CARGO_LOCK = Path(__file__).parents[1] / "Cargo.lock"


def test_versions_are_set() -> None:
    assert isinstance(fico_sdk.VERSION, str)
    assert fico_sdk.VERSION
    assert isinstance(fico_sdk.RUST_SDK_VERSION, str)
    assert fico_sdk.RUST_SDK_VERSION


def test_version_is_the_package_version() -> None:
    assert fico_sdk.VERSION == version("fico-sdk")


def test_rust_sdk_version_is_the_locked_one() -> None:
    lock = tomllib.loads(CARGO_LOCK.read_text())
    locked = [package["version"] for package in lock["package"] if package["name"] == "fico-sdk"]
    assert locked == [fico_sdk.RUST_SDK_VERSION]
