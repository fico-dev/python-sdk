"""
The HTTP client of the FICO SDK, for calls that the SDK doesn't model.

- `Client`: the HTTP transport under `Platform`, with retries and time
  limits.
"""

from collections.abc import Mapping

from fico_sdk import _core

__all__ = ["Client"]


class Client:
    """
    The HTTP transport under `Platform`, with retries and time limits.

    Building a client makes no request. A client is safe to share between
    threads, and never shows its bearer token.

    You can import `Client` directly from `fico_sdk`:

    ```python
    from fico_sdk import Client
    ```

    Parameters
    ----------
    base_url : str
        Base URL of the API, e.g. `https://api.example.com`.
    bearer_token : str, optional
        Token sent in the `Authorization` header of every request.
    user_agent : str, optional
        The `User-Agent` header of every request.
    headers : Mapping, optional
        Headers sent with every request.
    timeout : float, optional
        Time limit of each attempt, in seconds.
    connect_timeout : float, optional
        Time limit to connect, in seconds.
    read_timeout : float, optional
        Time limit of each read, in seconds.
    retry : object, optional
        How to retry failed requests.

    Raises
    ------
    InvalidUrlError
        If `base_url` is not a usable HTTP URL.

    Examples
    --------
    >>> from fico_sdk import Client
    >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
    """

    # TODO(http-client): complete `Client`: its other parameters, `RetryPolicy`,
    # `request`, `get`, `post`, `put`, `patch`, `delete`, `paginate` and
    # `with_bearer_token`.

    def __init__(
        self,
        base_url: str,
        bearer_token: str | None = None,
        user_agent: str | None = None,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
        connect_timeout: float | None = None,
        read_timeout: float | None = None,
        retry: object | None = None,
    ) -> None:
        unsupported = {
            "user_agent": user_agent,
            "headers": headers,
            "timeout": timeout,
            "connect_timeout": connect_timeout,
            "read_timeout": read_timeout,
            "retry": retry,
        }
        for name, value in unsupported.items():
            if value is not None:
                raise NotImplementedError(f"`Client({name}=...)` is not implemented yet")
        self._base_url = base_url
        self._inner = _core.Client(base_url, bearer_token)

    def __repr__(self) -> str:
        """Return the client's base URL, never its token."""
        return f"Client(base_url={self._base_url!r})"
