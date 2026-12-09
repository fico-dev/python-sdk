"""
Official Python SDK for the FICO® platform.

`fico_sdk` is a thin layer over the FICO® Rust SDK, `fico-sdk`: every call,
validation and default is the Rust SDK's, and this package gives it a typed,
documented Python interface.

Attributes
----------
VERSION : str
    The version of this package, `fico-sdk`.
RUST_SDK_VERSION : str
    The version of the Rust SDK, `fico-sdk`, that this package is built on.

Examples
--------
>>> import fico_sdk
>>> fico_sdk.VERSION  # doctest: +ELLIPSIS
'...'
"""

from typing import Final

from fico_sdk import _core

__all__ = ["RUST_SDK_VERSION", "VERSION"]

VERSION: Final[str] = _core.VERSION
"""The version of this package, `fico-sdk`, e.g. `0.1.0`."""

RUST_SDK_VERSION: Final[str] = _core.RUST_SDK_VERSION
"""The version of the Rust SDK, `fico-sdk`, that this package is built on, e.g. `0.1.0`."""
