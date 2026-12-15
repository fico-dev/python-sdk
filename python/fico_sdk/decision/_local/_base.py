"""The base of `Local`'s mixins."""

from fico_sdk import _core

__all__: list[str] = []


class _LocalBase:
    """The base of `Local`'s mixins: the bridge's `Local`, which every method calls."""

    _inner: _core.Local
