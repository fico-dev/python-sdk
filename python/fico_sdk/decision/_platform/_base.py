"""The base of `Platform`'s mixins."""

from fico_sdk import _core

__all__: list[str] = []


class _PlatformBase:
    """The base of `Platform`'s mixins: the bridge's `Platform`, which every method calls."""

    _inner: _core.Platform
