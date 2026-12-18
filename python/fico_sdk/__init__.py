"""
Official Python SDK for the FICO® platform.

`fico_sdk` is a thin layer over the FICO® Rust SDK, `fico-sdk`: every call,
validation and default is the Rust SDK's, and this package gives it a typed,
documented Python interface. Every call blocks until it ends, with the
interpreter released, so threads and `asyncio.to_thread` run calls in
parallel.

- `fico_sdk.decision`: the `decision` capability. Its operations are methods
  of `Platform`, on the platform, and of `Local`, on this machine, and
  return plain data: the models of `fico_sdk.decision`.
  `fico_sdk.decision.runtime` is for a workspace's own code: it reads a
  run's input and options and writes its output, metrics and assets.
- `fico_sdk.config`: the profiles in `config.yaml`, and their resolution,
  with the environment, into an endpoint and a credential.
- `fico_sdk.auth`: PKCE logins and their tokens.
- `fico_sdk.cache`: the dependency cache that push bundles Python packages
  from.
- `fico_sdk.uv`: the SDK's pinned `uv`, which push and local Python runs use.
- `fico_sdk.mcp`: the MCP server, which serves the operations as tools
  (`fico_sdk.tool`).
- `fico_sdk.tool`: the operations as tools that an agent can call, for hosts
  that run their own agent loop.
- `fico_sdk.Client`: the HTTP transport under `Platform`, with retries and
  time limits.
- `fico_sdk.errors`: the exceptions, all of them `FicoError`s, which this
  package also exports.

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

from fico_sdk import _core, errors, http
from fico_sdk._models import FicoModel
from fico_sdk.errors import *  # noqa: F403
from fico_sdk.http import *  # noqa: F403

__all__ = ["RUST_SDK_VERSION", "VERSION", "FicoModel"]
__all__ += errors.__all__
__all__ += http.__all__

VERSION: Final[str] = _core.VERSION
"""The version of this package, `fico-sdk`, e.g. `0.1.0`."""

RUST_SDK_VERSION: Final[str] = _core.RUST_SDK_VERSION
"""The version of the Rust SDK, `fico-sdk`, that this package is built on, e.g. `0.1.0`."""
