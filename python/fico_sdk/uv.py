"""
The SDK's own `uv`, which push and local Python runs use.

The SDK needs no `uv` on the `PATH`. It pins one version, `UV_VERSION`,
downloads that release from GitHub the first time it is needed, checks it
against the SHA-256 the SDK pins for the platform, and keeps it in the FICO
home, `<home>/bin/uv-<version>/`. `install` does that ahead of time, for a
host that wants to, and `path` says where it is. A `home` of `None` is the
default home: `FICO_HOME`, else `$HOME/.fico`.

On a machine that can't reach GitHub, set `FICO_UV` (`UV_ENV`) to a `uv`
binary, or give one to `Platform` and `Local` as their `uv` parameter. Only
they read `FICO_UV`: `install` and `path` work on the SDK's own `uv`.

- `install`: install the SDK's `uv` into a FICO home.
- `path`: the SDK's `uv` in a FICO home, if it is installed.
- `UvInstalled`: what `install` did.

Attributes
----------
UV_VERSION : str
    The version of `uv` that the SDK installs and runs.
UV_ENV : str
    The environment variable that names a `uv` binary to run instead of the
    one the SDK installs, `FICO_UV`.

Examples
--------
>>> from fico_sdk import uv
>>> uv.UV_ENV
'FICO_UV'
"""

import os
from pathlib import Path
from typing import Final

from pydantic import ConfigDict

from fico_sdk import _core
from fico_sdk._convert import _parse
from fico_sdk._models import FicoModel

__all__ = ["UV_ENV", "UV_VERSION", "UvInstalled", "install", "path"]

UV_VERSION: Final[str] = _core.UV_VERSION
"""The version of `uv` that the SDK installs and runs, e.g. `0.13.5`."""

UV_ENV: Final[str] = _core.UV_ENV
"""
The environment variable that names a `uv` binary to run instead of the one the SDK installs, `FICO_UV`.

It is for a machine that can't reach GitHub. A blank value counts as unset.
"""


class UvInstalled(FicoModel):
    """
    What `install` did.

    You can import `UvInstalled` directly from `fico_sdk.uv`:

    ```python
    from fico_sdk.uv import UvInstalled
    ```

    Attributes
    ----------
    path : pathlib.Path
        The `uv` binary.
    version : str
        Its version, `UV_VERSION`.
    downloaded : bool
        Whether it was downloaded now, rather than installed already.
    """

    model_config = ConfigDict(frozen=True)

    path: Path
    """The `uv` binary."""
    version: str
    """Its version, `UV_VERSION`."""
    downloaded: bool
    """Whether it was downloaded now, rather than installed already."""


def install(home: str | os.PathLike[str] | None = None) -> UvInstalled:
    """
    Install the SDK's `uv` into a FICO home, unless it is there already.

    Downloads `uv`'s release of `UV_VERSION` for this platform from GitHub,
    checks it against the SHA-256 the SDK pins before it unpacks anything,
    and puts the `uv` binary in `<home>/bin/uv-<version>/`. Installs that
    run at the same time, from several processes too, leave one working
    binary. `FICO_UV` doesn't change it.

    Parameters
    ----------
    home : str or os.PathLike, optional
        The FICO home to install `uv` into. When `None`, the default home:
        `FICO_HOME`, else `$HOME/.fico`.

    Returns
    -------
    UvInstalled
        Where the `uv` binary is, its version, and whether it was downloaded
        now.

    Raises
    ------
    InvalidError
        If `uv` publishes no release for this platform (set `FICO_UV` to a
        `uv` binary then), if the download doesn't match its SHA-256 or
        holds no `uv`, or if `home` is `None`, `FICO_HOME` is unset and the
        user's home directory can't be found.
    IoError
        If the binary can't be written.
    ConnectError, RequestTimeoutError, RequestError
        If the download fails.
    StatusError
        If GitHub answers the download with an error status.
    RedirectError
        If the download is redirected more than once.

    See Also
    --------
    path : The SDK's `uv` in a FICO home, if it is installed.

    Examples
    --------
    >>> from fico_sdk import uv
    >>> installed = uv.install()  # doctest: +SKIP
    >>> installed.downloaded  # doctest: +SKIP
    True
    """
    return _parse(UvInstalled, _core.uv_install(home))


def path(home: str | os.PathLike[str] | None = None) -> Path | None:
    """
    Return the `uv` binary that `install` put in a FICO home, if any.

    Does no I/O beyond checking that the file exists. `FICO_UV` doesn't
    change it.

    Parameters
    ----------
    home : str or os.PathLike, optional
        The FICO home to look in. When `None`, the default home:
        `FICO_HOME`, else `$HOME/.fico`.

    Returns
    -------
    pathlib.Path or None
        The `uv` binary, in `<home>/bin/uv-<version>/`, or `None` if it is
        not installed.

    Raises
    ------
    InvalidError
        If `home` is `None`, `FICO_HOME` is unset and the user's home
        directory can't be found.

    See Also
    --------
    install : Install the SDK's `uv` into a FICO home.

    Examples
    --------
    >>> import tempfile
    >>> from fico_sdk import uv
    >>> with tempfile.TemporaryDirectory() as home:
    ...     print(uv.path(home=home))
    None
    """
    return _core.uv_path(home)
