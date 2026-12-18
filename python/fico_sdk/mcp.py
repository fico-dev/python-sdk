"""
The MCP server of the FICO SDK, which serves the SDK's operations as tools.

Any MCP client, such as Claude Code, Cursor or VS Code, can then work with
the FICO® platform and this machine through the tools of `fico_sdk.tool`.
The server acts with the credentials of a profile, as `fico mcp serve` does,
and blocks until its transport closes.

- `serve_stdio`: serve the tools on stdin and stdout, as MCP clients start
  a local server.
- `serve_http`: serve the tools over streamable HTTP, without the local
  tools.
- `Mode`: which tools the server advertises.

Examples
--------
A script that an MCP client starts, e.g. with
`claude mcp add fico -- python serve.py`:

```python
from fico_sdk import mcp

mcp.serve_stdio(profile="ci")
```
"""

import os
from collections.abc import Sequence
from enum import StrEnum

from fico_sdk import _core
from fico_sdk.decision import Local

__all__ = ["Mode", "serve_http", "serve_stdio"]


class Mode(StrEnum):
    """
    Which tools an MCP server advertises.

    You can import `Mode` directly from `fico_sdk.mcp`:

    ```python
    from fico_sdk.mcp import Mode
    ```

    Attributes
    ----------
    DEFAULT : str
        The curated workflow tools, e.g. `decision_run_create`, which starts
        a platform run and waits for it, plus the four `fico_operation_*`
        tools for everything else: 20 tools over stdio and 15 over HTTP.
    MINIMAL : str
        Only the four `fico_operation_*` tools: `fico_operation_search`
        finds operations by keyword, and `fico_operation_read`,
        `fico_operation_write` and `fico_operation_destructive` call them,
        one tool per risk level.
    GRANULAR : str
        Every operation as its own tool, e.g. `decision_platform_run_get`,
        for clients that search their tools.
    """

    DEFAULT = "default"
    """The curated workflow tools, plus the four `fico_operation_*` tools for everything else."""
    MINIMAL = "minimal"
    """Only the four `fico_operation_*` tools, which find operations by keyword and call them."""
    GRANULAR = "granular"
    """Every operation as its own tool, e.g. `decision_platform_run_get`."""


def serve_stdio(
    profile: str | None = None,
    home: str | os.PathLike[str] | None = None,
    mode: Mode = Mode.DEFAULT,
    read_only: bool = False,
    admin: bool = False,
) -> None:
    """
    Serve the tools on stdin and stdout, until stdin closes (local mode).

    This is how most MCP clients start a local server: the client runs the
    process and talks to it over its stdin and stdout. stdout carries the
    protocol, so nothing else in the process may write to it, e.g. with
    `print`. The local tools, which run workspaces and read and write files
    on this machine, are served too, through a `Local` over `home` whose
    runs are detached.

    Every call acts with the credentials of the profile (`FICO_PROFILE`,
    else `profile`, else the default profile), or of `FICO_API_KEY`, resolved
    once, when the server starts. A PKCE session's tokens are refreshed
    before they expire. Without any profile, only the local tools work: the
    others fail their calls. A client's own token is never sent to the
    platform.

    The call blocks until the client closes stdin. On Python's main thread,
    a Ctrl-C stops the server and raises `KeyboardInterrupt`.

    Parameters
    ----------
    profile : str, optional
        Name of the profile to act with. When `None`, the default profile.
    home : str or os.PathLike, optional
        The FICO home, with `config.yaml`, the PKCE tokens, the cache and
        the local registry. When `None`, `FICO_HOME`, else `$HOME/.fico`.
    mode : Mode, default=Mode.DEFAULT
        Which tools to advertise.
    read_only : bool, default=False
        Whether to advertise only the tools that read, leaving out every
        tool that starts, changes or deletes anything.
    admin : bool, default=False
        Whether to also serve the operations that administer the whole
        account: the account, SSO and integrations.

    Raises
    ------
    ValueError
        If `mode` is not a `Mode`.
    NotFoundError
        If the profile does not exist.
    ProfileError
        If the profile can't be used, e.g. it has no endpoint.
    InvalidError
        If `config.yaml` or the environment is not valid, e.g.
        `FICO_ENDPOINT` is not a valid endpoint.
    IoError
        If `config.yaml` or the home can't be read.
    ServeError
        If the transport fails.

    See Also
    --------
    serve_http : Serve the tools over streamable HTTP.

    Examples
    --------
    >>> from fico_sdk import mcp
    >>> mcp.serve_stdio(profile="ci", mode=mcp.Mode.GRANULAR, read_only=True)  # doctest: +SKIP
    """
    mode = Mode(mode)
    local = Local(home=home)
    _core.mcp_serve_stdio(local._inner, profile, home, mode.value, read_only, admin)


def serve_http(
    host: str = "127.0.0.1",
    port: int = 8080,
    allowed_hosts: Sequence[str] | None = None,
    allowed_origins: Sequence[str] | None = None,
    profile: str | None = None,
    home: str | os.PathLike[str] | None = None,
    mode: Mode = Mode.DEFAULT,
    read_only: bool = False,
    admin: bool = False,
) -> None:
    """
    Serve the tools over streamable HTTP on `host` and `port` (remote mode).

    The server is stateless: each request stands alone. It serves no local
    tool, so no call reads or writes this machine's files, and it checks
    each request's `Host` and `Origin` headers against `allowed_hosts` and
    `allowed_origins`; other requests get `403 Forbidden`.

    Every call acts with the credentials of the profile (`FICO_PROFILE`,
    else `profile`, else the default profile), or of `FICO_API_KEY`, resolved
    once, when the server starts. There is no login: anyone who can reach
    the server acts with these credentials, so by default it listens on this
    machine only. A request's own `Authorization` header is never read, so
    it is never sent to the platform.

    The call blocks while the server runs: it returns only by raising. On
    Python's main thread, a Ctrl-C stops the server, closes its connections
    and raises `KeyboardInterrupt`.

    Parameters
    ----------
    host : str, default="127.0.0.1"
        IP address to listen on, e.g. `0.0.0.0` for every IPv4 interface.
    port : int, default=8080
        Port to listen on.
    allowed_hosts : Sequence of str, optional
        Host names, or `host:port` authorities, that a request's `Host`
        header may name. When `None`, `localhost`, `127.0.0.1` and `::1`,
        which protect a server on this machine from DNS rebinding, so a
        public deployment gives its own. An empty list turns the check off
        and accepts every host.
    allowed_origins : Sequence of str, optional
        Browser origins that a request's `Origin` header may name, each with
        its scheme and port, e.g. `https://app.example.com:443` (`:*`
        matches any port). Requests without an `Origin` header, such as
        those of non-browser clients, always pass. When `None`, none: every
        request with an `Origin` header is refused.
    profile : str, optional
        Name of the profile to act with. When `None`, the default profile.
    home : str or os.PathLike, optional
        The FICO home, with `config.yaml`, the PKCE tokens and the cache.
        When `None`, `FICO_HOME`, else `$HOME/.fico`.
    mode : Mode, default=Mode.DEFAULT
        Which tools to advertise.
    read_only : bool, default=False
        Whether to advertise only the tools that read, leaving out every
        tool that starts, changes or deletes anything.
    admin : bool, default=False
        Whether to also serve the operations that administer the whole
        account: the account, SSO and integrations.

    Raises
    ------
    ValueError
        If `host` is not an IP address, or `mode` is not a `Mode`.
    TypeError
        If `allowed_hosts` or `allowed_origins` is a `str`, not a sequence
        of them.
    OverflowError
        If `port` is not between 0 and 65535.
    InvalidError
        If no profile is configured and `FICO_API_KEY` is not set, or if
        `config.yaml` or the environment is not valid.
    NotFoundError
        If the profile does not exist.
    ProfileError
        If the profile can't be used, e.g. it has no endpoint.
    IoError
        If `config.yaml` can't be read.
    ServeError
        If the server can't listen on `host` and `port`, e.g. because the
        port is in use.

    See Also
    --------
    serve_stdio : Serve the tools on stdin and stdout.

    Examples
    --------
    >>> from fico_sdk import mcp
    >>> mcp.serve_http(
    ...     host="0.0.0.0",
    ...     port=9090,
    ...     allowed_hosts=["mcp.example.com"],
    ...     read_only=True,
    ... )  # doctest: +SKIP
    """
    _core.mcp_serve_http(host, port, allowed_hosts, allowed_origins, profile, home, Mode(mode).value, read_only, admin)
