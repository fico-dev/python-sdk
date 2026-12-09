"""Type stubs for `fico_sdk._core`, the extension module built from the Rust bridge in `src/`."""

from typing import Final

__all__ = ["RUST_SDK_VERSION", "VERSION"]

VERSION: Final[str]
"""The version of this package, `fico-sdk`, from the bridge crate's `Cargo.toml`."""

RUST_SDK_VERSION: Final[str]
"""The version of the Rust SDK, `fico-sdk`, that the bridge is built on."""
