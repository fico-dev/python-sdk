"""
The dependency cache that push bundles Python packages from.

The cache, in `<home>/cache/deps`, holds the Python packages that
`Platform.push_workspace` bundles, so that later pushes reuse them. Each
entry is a directory named after its key, with the package's installed
files, compressed, as `installed.tar.gz`, and a `cache_info.json` that says
which package it is and when a push last used it. Push keeps at most 2,000
entries and 5 GiB, and evicts the least recently used first.

The functions take the FICO home, as `Platform` and `Local` do, so that push
and its host see the same cache. They need no profile. A `home` of `None` is
the default home: `FICO_HOME`, else `$HOME/.fico`.

- `info`: read the cache.
- `clear`: empty the cache.
- `CacheInfo`: what the cache holds.
- `CachedDependency`: a Python package in the cache.
- `CacheCleared`: what `clear` deleted.
"""

import os
from pathlib import Path
from typing import Annotated

from pydantic import ConfigDict, Field

from fico_sdk import _core
from fico_sdk._convert import _parse
from fico_sdk._models import FicoModel

__all__ = ["CacheCleared", "CacheInfo", "CachedDependency", "clear", "info"]


class CachedDependency(FicoModel):
    """
    A Python package in the dependency cache.

    You can import `CachedDependency` directly from `fico_sdk.cache`:

    ```python
    from fico_sdk.cache import CachedDependency
    ```

    Attributes
    ----------
    key : str
        The entry's key, which is the name of its directory.
    name : str
        The package's name, e.g. `pydantic-core`.
    version : str
        The package's version, e.g. `2.23.4`.
    python_version : str
        The Python version it was installed for, e.g. `3.11`.
    platform : str
        The platform it was installed for, e.g. `aarch64-manylinux_2_34`.
    last_used_at : str
        When a push last used it, as an RFC 3339 timestamp. Empty when the
        entry's `cache_info.json` doesn't say.
    size_bytes : int
        The size of its compressed files, in bytes.
    """

    model_config = ConfigDict(frozen=True)

    key: str
    """The entry's key, which is the name of its directory."""
    name: str
    """The package's name, e.g. `pydantic-core`."""
    version: str
    """The package's version, e.g. `2.23.4`."""
    python_version: str
    """The Python version it was installed for, e.g. `3.11`."""
    platform: str
    """The platform it was installed for, e.g. `aarch64-manylinux_2_34`."""
    last_used_at: str
    """When a push last used it, as an RFC 3339 timestamp. Empty when the entry's `cache_info.json` doesn't say."""
    size_bytes: Annotated[int, Field(ge=0)]
    """The size of its compressed files, in bytes."""


class CacheInfo(FicoModel):
    """
    What the dependency cache holds, as `info` reads it.

    You can import `CacheInfo` directly from `fico_sdk.cache`:

    ```python
    from fico_sdk.cache import CacheInfo
    ```

    Attributes
    ----------
    path : pathlib.Path
        The cache's directory, `<home>/cache/deps`.
    num_dependencies : int
        The number of cached dependencies.
    total_size_bytes : int
        The size of every file in the cache, in bytes.
    dependencies : list of CachedDependency
        The cached dependencies whose description can be read, most recently
        used first.
    """

    model_config = ConfigDict(frozen=True)

    path: Path
    """The cache's directory, `<home>/cache/deps`."""
    num_dependencies: Annotated[int, Field(ge=0)]
    """The number of cached dependencies."""
    total_size_bytes: Annotated[int, Field(ge=0)]
    """The size of every file in the cache, in bytes."""
    dependencies: list[CachedDependency]
    """The cached dependencies whose description can be read, most recently used first."""


class CacheCleared(FicoModel):
    """
    What `clear` deleted.

    You can import `CacheCleared` directly from `fico_sdk.cache`:

    ```python
    from fico_sdk.cache import CacheCleared
    ```

    Attributes
    ----------
    deleted_dependencies : int
        The number of dependencies deleted.
    deleted_bytes : int
        The size of the files deleted, in bytes.
    """

    model_config = ConfigDict(frozen=True)

    deleted_dependencies: Annotated[int, Field(ge=0)]
    """The number of dependencies deleted."""
    deleted_bytes: Annotated[int, Field(ge=0)]
    """The size of the files deleted, in bytes."""


def info(home: str | os.PathLike[str] | None = None) -> CacheInfo:
    """
    Read the dependency cache in a FICO home.

    Every entry counts toward the number and the size, but only the entries
    whose `cache_info.json` can be read are listed. A missing cache is
    empty.

    Parameters
    ----------
    home : str or os.PathLike, optional
        The FICO home whose cache to read. When `None`, the default home:
        `FICO_HOME`, else `$HOME/.fico`.

    Returns
    -------
    CacheInfo
        The cache's directory, the number and the size of its entries, and
        the dependencies it holds, most recently used first.

    Raises
    ------
    IoError
        If the cache's directory can't be read.
    InvalidError
        If `home` is `None`, `FICO_HOME` is unset and the user's home
        directory can't be found.

    See Also
    --------
    clear : Empty the dependency cache.

    Examples
    --------
    >>> import tempfile
    >>> from fico_sdk import cache
    >>> with tempfile.TemporaryDirectory() as home:
    ...     cache.info(home=home).num_dependencies
    0
    """
    return _parse(CacheInfo, _core.cache_info(home))


def clear(home: str | os.PathLike[str] | None = None) -> CacheCleared:
    """
    Empty the dependency cache in a FICO home.

    Deletes the cache, `<home>/cache`, and leaves an empty one. A missing
    cache gives zeros.

    Parameters
    ----------
    home : str or os.PathLike, optional
        The FICO home whose cache to empty. When `None`, the default home:
        `FICO_HOME`, else `$HOME/.fico`.

    Returns
    -------
    CacheCleared
        What it deleted, counted as `info` counts it.

    Raises
    ------
    IoError
        If the cache can't be read or deleted.
    InvalidError
        If `home` is `None`, `FICO_HOME` is unset and the user's home
        directory can't be found.

    See Also
    --------
    info : Read the dependency cache.

    Examples
    --------
    >>> import tempfile
    >>> from fico_sdk import cache
    >>> with tempfile.TemporaryDirectory() as home:
    ...     cache.clear(home=home)
    CacheCleared(deleted_dependencies=0, deleted_bytes=0)
    """
    return _parse(CacheCleared, _core.cache_clear(home))
