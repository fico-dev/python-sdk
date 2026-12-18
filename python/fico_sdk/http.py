"""
The HTTP client of the FICO SDK, for calls that the SDK doesn't model.

- `Client`: the HTTP transport under `Platform`, with retries and time
  limits.
- `Response`: the answer to a request, with its body in memory.
- `RetryPolicy`: whether and how a client retries failed requests.
- `Method`: an HTTP request method.
"""

import builtins
from collections.abc import Mapping, Sequence
from enum import StrEnum
from typing import Any

from fico_sdk import _core
from fico_sdk._convert import _json, _parse_any

__all__ = ["Client", "Method", "Response", "RetryPolicy"]

_Query = Mapping[str, object] | Sequence[tuple[str, object]]
"""Query parameters: a mapping, or a sequence of `(name, value)` pairs."""


class Method(StrEnum):
    """
    An HTTP request method.

    You can import `Method` directly from `fico_sdk`:

    ```python
    from fico_sdk import Method
    ```

    Attributes
    ----------
    GET : str
        `GET`.
    POST : str
        `POST`.
    PUT : str
        `PUT`.
    PATCH : str
        `PATCH`.
    DELETE : str
        `DELETE`.

    Examples
    --------
    >>> from fico_sdk import Method
    >>> Method("POST") is Method.POST
    True
    """

    GET = "GET"
    """`GET`."""
    POST = "POST"
    """`POST`."""
    PUT = "PUT"
    """`PUT`."""
    PATCH = "PATCH"
    """`PATCH`."""
    DELETE = "DELETE"
    """`DELETE`."""


class RetryPolicy:
    """
    Whether and how a `Client` retries failed requests.

    A request is retried when it fails with a connection error or a timeout,
    or when the server answers with one of the retryable status codes, and
    only if its method is one of the retryable methods. `POST` and `PATCH`
    are not idempotent, and the server may already have processed a request
    that timed out or got another status, so they are only retried on
    connection errors, which include running out of the connect limit, and
    on `429` or `503` answers.

    Two budgets limit the retries of a request: `max_retries` caps all of
    them, and `max_transport_retries` the retries after an attempt that
    failed without an answer, with `ConnectError`, `RequestTimeoutError` or
    `RequestError`, such as a reset connection. So a server that can't be
    reached fails fast, while one that answers `502`, `503` or `504`, e.g.
    during a deploy, is retried for longer.

    Before retry `n` (starting at 1), the client waits
    `min(backoff_factor * 2^(n - 1), max_backoff) + random(0..=jitter)`
    seconds. For a retry after a failure without an answer, `n` counts only
    those retries; for a retry after an answer, it counts all of them.

    The server can ask for a wait of its own, which replaces the backoff: a
    `429` answer in its JSON body's `detail.retry_in_milliseconds`, else a
    `429` or `503` answer in its `Retry-After` header. The client then waits
    that long plus jitter. If the server asks for longer than `max_backoff`,
    or a `429` body sets `detail.should_retry` to `false`, the request is not
    retried, and fails with `StatusError`.

    Every parameter left `None` keeps the default: up to 10 retries, at most
    2 of them after a failure without an answer, with a backoff factor of 1
    second, 0.1 seconds of jitter and a 60-second cap, on status codes `429`,
    `502`, `503` and `504`, for `GET`, `POST`, `PUT` and `DELETE` requests.

    You can import `RetryPolicy` directly from `fico_sdk`:

    ```python
    from fico_sdk import RetryPolicy
    ```

    Parameters
    ----------
    max_retries : int, optional
        Most retries per request, of any kind, which also caps
        `max_transport_retries`. `0` disables retries. When `None`, 10.
    max_transport_retries : int, optional
        Most retries per request after an attempt that failed without an
        answer. They count towards `max_retries` too. `0` disables them,
        but not the retries after an answer. When `None`, 2.
    backoff_factor : float, optional
        Base wait before a retry, in seconds, which doubles with every
        retry. When `None`, 1 second.
    jitter : float, optional
        Upper bound, in seconds, of the random wait added to every wait. It
        does not grow with the backoff. When `None`, 0.1 seconds.
    max_backoff : float, optional
        Longest wait before a single retry, in seconds, without the jitter.
        A longer wait that the server asks for stops the retries. When
        `None`, 60 seconds.
    statuses : Sequence[int], optional
        Status codes of the answers to retry. For `POST` and `PATCH`
        requests, codes other than `429` and `503` are ignored. When `None`,
        `429`, `502`, `503` and `504`.
    methods : Sequence[Method or str], optional
        Methods of the requests that may be retried. When `None`, `GET`,
        `POST`, `PUT` and `DELETE`.

    Raises
    ------
    ValueError
        If a wait is negative or not finite, or a method is not a `Method`.

    Examples
    --------
    >>> from fico_sdk import Method, RetryPolicy
    >>> RetryPolicy(max_retries=3, backoff_factor=0.5, statuses=[429, 503], methods=[Method.GET])
    RetryPolicy(max_retries=3, backoff_factor=0.5, statuses=[429, 503], methods=[<Method.GET: 'GET'>])
    """

    _inner: _core.RetryPolicy
    _arguments: dict[str, object]

    def __init__(
        self,
        max_retries: int | None = None,
        max_transport_retries: int | None = None,
        backoff_factor: float | None = None,
        jitter: float | None = None,
        max_backoff: float | None = None,
        statuses: Sequence[int] | None = None,
        methods: Sequence[Method | str] | None = None,
    ) -> None:
        names = None if methods is None else [Method(method).value for method in methods]
        self._inner = _core.RetryPolicy(
            max_retries, max_transport_retries, backoff_factor, jitter, max_backoff, statuses, names
        )
        arguments: dict[str, object] = {
            "max_retries": max_retries,
            "max_transport_retries": max_transport_retries,
            "backoff_factor": backoff_factor,
            "jitter": jitter,
            "max_backoff": max_backoff,
            "statuses": None if statuses is None else list(statuses),
            "methods": None if methods is None else [Method(method) for method in methods],
        }
        self._arguments = {name: value for name, value in arguments.items() if value is not None}

    @classmethod
    def none(cls) -> "RetryPolicy":
        """
        Return a policy that never retries.

        Returns
        -------
        RetryPolicy
            The default policy with no retries, the same as
            `RetryPolicy(max_retries=0)`.

        Examples
        --------
        >>> from fico_sdk import RetryPolicy
        >>> RetryPolicy.none() == RetryPolicy(max_retries=0)
        True
        """
        policy = cls.__new__(cls)
        policy._inner = _core.RetryPolicy.none()
        policy._arguments = {"max_retries": 0}
        return policy

    def __eq__(self, other: object) -> bool:
        """Return whether `other` is a `RetryPolicy` with the same settings."""
        if not isinstance(other, RetryPolicy):
            return NotImplemented
        return self._inner == other._inner

    def __repr__(self) -> str:
        """Return the policy's arguments, but those left `None`."""
        arguments = ", ".join(f"{name}={value!r}" for name, value in self._arguments.items())
        return f"RetryPolicy({arguments})"


class Response:
    """
    The answer to a request, with its whole body in memory.

    `Client.request` and its verbs return it. Its status is below 400: a
    4xx or 5xx answer raises `StatusError` instead. The whole body is held
    in memory, so it is meant for API answers, not large downloads.

    You can import `Response` directly from `fico_sdk`:

    ```python
    from fico_sdk import Response
    ```

    Attributes
    ----------
    status : int
        The HTTP status code, e.g. `200`.
    url : str
        The final URL of the response, after any redirects.
    bytes : bytes
        The raw body.

    Examples
    --------
    >>> from fico_sdk import Client
    >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
    >>> response = client.get(path="/v1/applications")  # doctest: +SKIP
    >>> response.status  # doctest: +SKIP
    200
    >>> response.header(name="content-type")  # doctest: +SKIP
    'application/json'
    """

    status: int
    """The HTTP status code, e.g. `200`."""
    url: str
    """The final URL of the response, after any redirects."""
    bytes: builtins.bytes
    """The raw body."""
    _inner: _core.Response

    @classmethod
    def _wrap(cls, inner: _core.Response) -> "Response":
        """Return the `Response` of the bridge's `inner`, with its status, URL and body."""
        response = cls.__new__(cls)
        response._inner = inner
        response.status = inner.status()
        response.url = inner.url()
        response.bytes = inner.bytes()
        return response

    def header(self, name: str) -> str | None:
        """
        Get the value of a header.

        Parameters
        ----------
        name : str
            Name of the header, in any case, e.g. `content-type`.

        Returns
        -------
        str or None
            The value of the first header named `name`, or `None` if there
            is none, or if its value is not valid UTF-8.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
        >>> response = client.get(path="/v1/applications")  # doctest: +SKIP
        >>> response.header(name="Content-Type")  # doctest: +SKIP
        'application/json'
        """
        return self._inner.header(name)

    def text(self) -> str:
        """
        Get the body as text.

        Returns
        -------
        str
            The body, decoded as UTF-8.

        Raises
        ------
        DecodeError
            If the body is not valid UTF-8.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
        >>> client.get(path="/v1/health").text()  # doctest: +SKIP
        'ok'
        """
        return self._inner.text()

    def json(self) -> Any:  # noqa: ANN401
        """
        Get the body as JSON.

        An empty body, e.g. of a `204 No Content` answer, is read as `null`.

        Returns
        -------
        Any
            The body, parsed as free JSON: `None` for an empty body.

        Raises
        ------
        DecodeError
            If the body is not valid JSON.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
        >>> client.get(path="/v1/applications/routing").json()  # doctest: +SKIP
        {'id': 'routing', 'name': 'Routing'}
        """
        return _parse_any(self._inner.json())

    def __repr__(self) -> str:
        """Return the response's status, never its URL, whose query may hold credentials."""
        return f"Response(status={self.status})"


class Client:
    """
    The HTTP transport under `Platform`, with retries and time limits.

    Use it for the calls that the SDK doesn't model. Building a client makes
    no request. It holds a connection pool, so build one and reuse it: it is
    safe to share between threads, and never shows its bearer token.

    **Time limits.** Each attempt of a request has three limits.
    `connect_timeout` limits opening a connection; running out of it is a
    `ConnectError`, since the server never got the request. `read_timeout`
    limits each wait for the server: the response head must arrive within
    the connect limit plus the read limit of the start of the attempt, plus
    another read limit for a request with a body, and each chunk of the
    response body within the read limit of the previous one. `timeout`
    limits the whole attempt, from connecting until the response body is
    read. Running out of either of the last two is a `RequestTimeoutError`,
    whose `after` is the limit that ran out. The `retry` policy decides
    whether to retry the attempt. With no `timeout`, a server that keeps
    sending a few bytes within each read limit holds the request open for as
    long as it keeps sending.

    **Proxies.** Requests go through the proxies that the `HTTPS_PROXY`,
    `HTTP_PROXY` and `ALL_PROXY` environment variables name, except for the
    hosts that `NO_PROXY` lists; each variable may also be lowercase. The
    operating system's proxy settings are not read.

    The bearer token and `headers` go only to the base URL's origin.
    Redirects from it to another origin are not followed, so they never
    leave it: such a request fails with `RedirectError` instead.

    You can import `Client` directly from `fico_sdk`:

    ```python
    from fico_sdk import Client
    ```

    Parameters
    ----------
    base_url : str
        Base URL of the API, e.g. `https://api.example.com`: an absolute
        `http` or `https` URL. Its query and fragment are dropped.
    bearer_token : str, optional
        Token sent as `Authorization: Bearer <token>` with every request to
        the base URL's origin.
    user_agent : str, optional
        The `User-Agent` header of every request. When `None`, the Rust
        SDK's, `fico-sdk/<version>`.
    headers : Mapping[str, str], optional
        Headers sent with every request to the base URL's origin.
    timeout : float, optional
        Time limit of each whole attempt of a request, in seconds. When
        `None`, there is none.
    connect_timeout : float, optional
        Time limit to open a connection, TLS and a proxy's tunnel included,
        in seconds. When `None`, 10 seconds.
    read_timeout : float, optional
        Time limit of each wait for the server, in seconds: for sending the
        request body, for the response head and for each chunk of the
        response body. Raise it for large uploads, or for requests that the
        server takes long to answer. When `None`, 20 seconds.
    retry : RetryPolicy, optional
        How to retry failed requests. When `None`, `RetryPolicy()`.

    Raises
    ------
    InvalidUrlError
        If `base_url` is not an absolute `http` or `https` URL.
    InvalidHeaderError
        If a header, the bearer token or the user agent is not a valid
        header value.
    InitError
        If the underlying HTTP client can't be initialized.
    ValueError
        If a time limit is negative or not finite.

    Examples
    --------
    >>> from fico_sdk import Client, RetryPolicy
    >>> client = Client(
    ...     base_url="https://api.example.com",
    ...     bearer_token="TOKEN",
    ...     read_timeout=60,
    ...     retry=RetryPolicy(max_retries=3),
    ... )
    """

    _base_url: str
    _inner: _core.Client

    def __init__(
        self,
        base_url: str,
        bearer_token: str | None = None,
        user_agent: str | None = None,
        headers: Mapping[str, str] | None = None,
        timeout: float | None = None,
        connect_timeout: float | None = None,
        read_timeout: float | None = None,
        retry: RetryPolicy | None = None,
    ) -> None:
        self._base_url = base_url
        self._inner = _core.Client(
            base_url,
            bearer_token,
            user_agent,
            [] if headers is None else list(headers.items()),
            timeout,
            connect_timeout,
            read_timeout,
            None if retry is None else retry._inner,
        )

    def with_bearer_token(self, token: str) -> "Client":
        """
        Get a client like this one that sends another bearer token.

        The new client sends `Authorization: Bearer <token>` to the base URL's
        origin, instead of this client's token. It shares this client's
        connection pool, headers, time limits and retry policy.

        Parameters
        ----------
        token : str
            The bearer token of the new client.

        Returns
        -------
        Client
            The new client. This one is unchanged.

        Raises
        ------
        InvalidHeaderError
            If `token` is not a valid header value.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> client = Client(base_url="https://api.example.com")
        >>> other = client.with_bearer_token(token="TOKEN")
        """
        client = Client.__new__(Client)
        client._base_url = self._base_url
        client._inner = self._inner.with_bearer_token(token)
        return client

    def request(
        self,
        method: Method | str,
        path: str,
        query: _Query | None = None,
        json: object = None,
        body: bytes | None = None,
        headers: Mapping[str, str | None] | None = None,
        bearer_token: str | None = None,
        no_auth: bool = False,
        timeout: float | None = None,
        read_timeout: float | None = None,
        retry: RetryPolicy | None = None,
    ) -> Response:
        """
        Send a request, and read its answer.

        Every option starts from the client's and can be overridden here.
        The options apply in the order of the parameters, so `body` replaces
        `json`, and `no_auth` overrides `bearer_token`.

        Parameters
        ----------
        method : Method or str
            Method of the request, e.g. `Method.GET` or `"GET"`.
        path : str
            Path of the request, appended to the base URL's path: `/v1/apps`
            on a client for `https://host/api` is `https://host/api/v1/apps`.
            It must be percent-encoded already, since `?` and `#` start the
            query and the fragment. An absolute `http://` or `https://` URL
            is used as it is, and gets the client's token and headers only if
            it has the base URL's origin.
        query : Mapping or Sequence, optional
            Query parameters, added to those of `path`: a mapping, or a
            sequence of `(name, value)` pairs. A value is a `str`, a number,
            a `bool` or a list of them, which repeats the name; `None` values
            are left out.
        json : object, optional
            Body of the request as JSON, with `Content-Type:
            application/json`: free JSON, or a model, which is written with
            its wire names.
        body : bytes, optional
            Raw body of the request, which replaces `json`. Set its
            `Content-Type` in `headers` if needed.
        headers : Mapping[str, str or None], optional
            Headers of the request, which replace the client's of the same
            name. A value of `None` removes the header, client defaults such
            as `User-Agent` included.
        bearer_token : str, optional
            Token sent as `Authorization: Bearer <token>` instead of the
            client's, to any URL.
        no_auth : bool, default=False
            Whether to send no bearer token at all.
        timeout : float, optional
            Time limit of each whole attempt, in seconds, instead of the
            client's.
        read_timeout : float, optional
            Time limit of each wait for the server, in seconds, instead of
            the client's.
        retry : RetryPolicy, optional
            How to retry the request, instead of the client's policy.
            `RetryPolicy.none()` disables retries.

        Returns
        -------
        Response
            The answer, with its body in memory.

        Raises
        ------
        StatusError
            If the server answers 4xx or 5xx, after all retries.
        RedirectError
            If the server redirects to another origin, which the client
            doesn't follow.
        ConnectError
            If the connection fails, after all retries.
        RequestTimeoutError
            If an attempt runs out of time, after all retries.
        RequestError
            If the request fails otherwise, e.g. on a reset connection, after
            all retries.
        InvalidUrlError
            If `path` is not a usable URL, or leaves the base URL's path.
        InvalidHeaderError
            If a header or `bearer_token` is not a valid header.
        EncodeError
            If `query` is not a mapping or a sequence of pairs of plain
            values.
        ValueError
            If `method` is not a `Method`, or a time limit is negative or not
            finite.

        See Also
        --------
        paginate : Get every item of a paginated list.

        Examples
        --------
        >>> from fico_sdk import Client, Method
        >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
        >>> response = client.request(
        ...     method=Method.POST,
        ...     path="/v1/runs",
        ...     query={"application_id": "routing"},
        ...     json={"input": {"value": 10}},
        ...     headers={"X-Request-Id": "abc-123"},
        ...     read_timeout=60,
        ... )  # doctest: +SKIP
        >>> response.json()  # doctest: +SKIP
        {'run_id': 'run-123'}
        """
        return Response._wrap(
            _core.client_request(
                self._inner,
                Method(method).value,
                path,
                _query(query),
                _json(json),
                body,
                _headers(headers),
                bearer_token,
                no_auth,
                timeout,
                read_timeout,
                None if retry is None else retry._inner,
            )
        )

    def get(
        self,
        path: str,
        query: _Query | None = None,
        json: object = None,
        body: bytes | None = None,
        headers: Mapping[str, str | None] | None = None,
        bearer_token: str | None = None,
        no_auth: bool = False,
        timeout: float | None = None,
        read_timeout: float | None = None,
        retry: RetryPolicy | None = None,
    ) -> Response:
        """
        Send a `GET` request, and read its answer.

        The same as `request` with `Method.GET`.

        Parameters
        ----------
        path : str
            Path of the request, appended to the base URL's path, or an
            absolute URL. See `request`.
        query : Mapping or Sequence, optional
            Query parameters: a mapping, or a sequence of `(name, value)`
            pairs. See `request`.
        json : object, optional
            Body of the request as JSON: free JSON, or a model.
        body : bytes, optional
            Raw body of the request, which replaces `json`.
        headers : Mapping[str, str or None], optional
            Headers of the request, which replace the client's. A value of
            `None` removes the header.
        bearer_token : str, optional
            Token sent instead of the client's, to any URL.
        no_auth : bool, default=False
            Whether to send no bearer token at all.
        timeout : float, optional
            Time limit of each whole attempt, in seconds.
        read_timeout : float, optional
            Time limit of each wait for the server, in seconds.
        retry : RetryPolicy, optional
            How to retry the request, instead of the client's policy.

        Returns
        -------
        Response
            The answer, with its body in memory.

        Raises
        ------
        StatusError
            If the server answers 4xx or 5xx, after all retries.
        RedirectError
            If the server redirects to another origin.
        ConnectError
            If the connection fails, after all retries.
        RequestTimeoutError
            If an attempt runs out of time, after all retries.
        RequestError
            If the request fails otherwise, after all retries.
        InvalidUrlError
            If `path` is not a usable URL, or leaves the base URL's path.
        InvalidHeaderError
            If a header or `bearer_token` is not a valid header.
        EncodeError
            If `query` is not a mapping or a sequence of pairs of plain
            values.
        ValueError
            If a time limit is negative or not finite.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
        >>> client.get(path="/v1/applications/routing").json()  # doctest: +SKIP
        {'id': 'routing', 'name': 'Routing'}
        """
        return self.request(
            Method.GET, path, query, json, body, headers, bearer_token, no_auth, timeout, read_timeout, retry
        )

    def post(
        self,
        path: str,
        query: _Query | None = None,
        json: object = None,
        body: bytes | None = None,
        headers: Mapping[str, str | None] | None = None,
        bearer_token: str | None = None,
        no_auth: bool = False,
        timeout: float | None = None,
        read_timeout: float | None = None,
        retry: RetryPolicy | None = None,
    ) -> Response:
        """
        Send a `POST` request, and read its answer.

        The same as `request` with `Method.POST`.

        Parameters
        ----------
        path : str
            Path of the request, appended to the base URL's path, or an
            absolute URL. See `request`.
        query : Mapping or Sequence, optional
            Query parameters: a mapping, or a sequence of `(name, value)`
            pairs. See `request`.
        json : object, optional
            Body of the request as JSON: free JSON, or a model.
        body : bytes, optional
            Raw body of the request, which replaces `json`.
        headers : Mapping[str, str or None], optional
            Headers of the request, which replace the client's. A value of
            `None` removes the header.
        bearer_token : str, optional
            Token sent instead of the client's, to any URL.
        no_auth : bool, default=False
            Whether to send no bearer token at all.
        timeout : float, optional
            Time limit of each whole attempt, in seconds.
        read_timeout : float, optional
            Time limit of each wait for the server, in seconds.
        retry : RetryPolicy, optional
            How to retry the request, instead of the client's policy.

        Returns
        -------
        Response
            The answer, with its body in memory.

        Raises
        ------
        StatusError
            If the server answers 4xx or 5xx, after all retries.
        RedirectError
            If the server redirects to another origin.
        ConnectError
            If the connection fails, after all retries.
        RequestTimeoutError
            If an attempt runs out of time, after all retries.
        RequestError
            If the request fails otherwise, after all retries.
        InvalidUrlError
            If `path` is not a usable URL, or leaves the base URL's path.
        InvalidHeaderError
            If a header or `bearer_token` is not a valid header.
        EncodeError
            If `query` is not a mapping or a sequence of pairs of plain
            values.
        ValueError
            If a time limit is negative or not finite.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
        >>> client.post(path="/v1/applications", json={"id": "routing", "name": "Routing"})  # doctest: +SKIP
        Response(status=201)
        """
        return self.request(
            Method.POST, path, query, json, body, headers, bearer_token, no_auth, timeout, read_timeout, retry
        )

    def put(
        self,
        path: str,
        query: _Query | None = None,
        json: object = None,
        body: bytes | None = None,
        headers: Mapping[str, str | None] | None = None,
        bearer_token: str | None = None,
        no_auth: bool = False,
        timeout: float | None = None,
        read_timeout: float | None = None,
        retry: RetryPolicy | None = None,
    ) -> Response:
        """
        Send a `PUT` request, and read its answer.

        The same as `request` with `Method.PUT`.

        Parameters
        ----------
        path : str
            Path of the request, appended to the base URL's path, or an
            absolute URL. See `request`.
        query : Mapping or Sequence, optional
            Query parameters: a mapping, or a sequence of `(name, value)`
            pairs. See `request`.
        json : object, optional
            Body of the request as JSON: free JSON, or a model.
        body : bytes, optional
            Raw body of the request, which replaces `json`.
        headers : Mapping[str, str or None], optional
            Headers of the request, which replace the client's. A value of
            `None` removes the header.
        bearer_token : str, optional
            Token sent instead of the client's, to any URL.
        no_auth : bool, default=False
            Whether to send no bearer token at all.
        timeout : float, optional
            Time limit of each whole attempt, in seconds.
        read_timeout : float, optional
            Time limit of each wait for the server, in seconds.
        retry : RetryPolicy, optional
            How to retry the request, instead of the client's policy.

        Returns
        -------
        Response
            The answer, with its body in memory.

        Raises
        ------
        StatusError
            If the server answers 4xx or 5xx, after all retries.
        RedirectError
            If the server redirects to another origin.
        ConnectError
            If the connection fails, after all retries.
        RequestTimeoutError
            If an attempt runs out of time, after all retries.
        RequestError
            If the request fails otherwise, after all retries.
        InvalidUrlError
            If `path` is not a usable URL, or leaves the base URL's path.
        InvalidHeaderError
            If a header or `bearer_token` is not a valid header.
        EncodeError
            If `query` is not a mapping or a sequence of pairs of plain
            values.
        ValueError
            If a time limit is negative or not finite.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
        >>> client.put(path="/v1/applications/routing", json={"name": "Routing"})  # doctest: +SKIP
        Response(status=200)
        """
        return self.request(
            Method.PUT, path, query, json, body, headers, bearer_token, no_auth, timeout, read_timeout, retry
        )

    def patch(
        self,
        path: str,
        query: _Query | None = None,
        json: object = None,
        body: bytes | None = None,
        headers: Mapping[str, str | None] | None = None,
        bearer_token: str | None = None,
        no_auth: bool = False,
        timeout: float | None = None,
        read_timeout: float | None = None,
        retry: RetryPolicy | None = None,
    ) -> Response:
        """
        Send a `PATCH` request, and read its answer.

        The same as `request` with `Method.PATCH`.

        Parameters
        ----------
        path : str
            Path of the request, appended to the base URL's path, or an
            absolute URL. See `request`.
        query : Mapping or Sequence, optional
            Query parameters: a mapping, or a sequence of `(name, value)`
            pairs. See `request`.
        json : object, optional
            Body of the request as JSON: free JSON, or a model.
        body : bytes, optional
            Raw body of the request, which replaces `json`.
        headers : Mapping[str, str or None], optional
            Headers of the request, which replace the client's. A value of
            `None` removes the header.
        bearer_token : str, optional
            Token sent instead of the client's, to any URL.
        no_auth : bool, default=False
            Whether to send no bearer token at all.
        timeout : float, optional
            Time limit of each whole attempt, in seconds.
        read_timeout : float, optional
            Time limit of each wait for the server, in seconds.
        retry : RetryPolicy, optional
            How to retry the request, instead of the client's policy.

        Returns
        -------
        Response
            The answer, with its body in memory.

        Raises
        ------
        StatusError
            If the server answers 4xx or 5xx, after all retries.
        RedirectError
            If the server redirects to another origin.
        ConnectError
            If the connection fails, after all retries.
        RequestTimeoutError
            If an attempt runs out of time, after all retries.
        RequestError
            If the request fails otherwise, after all retries.
        InvalidUrlError
            If `path` is not a usable URL, or leaves the base URL's path.
        InvalidHeaderError
            If a header or `bearer_token` is not a valid header.
        EncodeError
            If `query` is not a mapping or a sequence of pairs of plain
            values.
        ValueError
            If a time limit is negative or not finite.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
        >>> client.patch(path="/v1/applications/routing", json={"name": "Routing"})  # doctest: +SKIP
        Response(status=200)
        """
        return self.request(
            Method.PATCH, path, query, json, body, headers, bearer_token, no_auth, timeout, read_timeout, retry
        )

    def delete(
        self,
        path: str,
        query: _Query | None = None,
        json: object = None,
        body: bytes | None = None,
        headers: Mapping[str, str | None] | None = None,
        bearer_token: str | None = None,
        no_auth: bool = False,
        timeout: float | None = None,
        read_timeout: float | None = None,
        retry: RetryPolicy | None = None,
    ) -> Response:
        """
        Send a `DELETE` request, and read its answer.

        The same as `request` with `Method.DELETE`.

        Parameters
        ----------
        path : str
            Path of the request, appended to the base URL's path, or an
            absolute URL. See `request`.
        query : Mapping or Sequence, optional
            Query parameters: a mapping, or a sequence of `(name, value)`
            pairs. See `request`.
        json : object, optional
            Body of the request as JSON: free JSON, or a model.
        body : bytes, optional
            Raw body of the request, which replaces `json`.
        headers : Mapping[str, str or None], optional
            Headers of the request, which replace the client's. A value of
            `None` removes the header.
        bearer_token : str, optional
            Token sent instead of the client's, to any URL.
        no_auth : bool, default=False
            Whether to send no bearer token at all.
        timeout : float, optional
            Time limit of each whole attempt, in seconds.
        read_timeout : float, optional
            Time limit of each wait for the server, in seconds.
        retry : RetryPolicy, optional
            How to retry the request, instead of the client's policy.

        Returns
        -------
        Response
            The answer, with its body in memory.

        Raises
        ------
        StatusError
            If the server answers 4xx or 5xx, after all retries.
        RedirectError
            If the server redirects to another origin.
        ConnectError
            If the connection fails, after all retries.
        RequestTimeoutError
            If an attempt runs out of time, after all retries.
        RequestError
            If the request fails otherwise, after all retries.
        InvalidUrlError
            If `path` is not a usable URL, or leaves the base URL's path.
        InvalidHeaderError
            If a header or `bearer_token` is not a valid header.
        EncodeError
            If `query` is not a mapping or a sequence of pairs of plain
            values.
        ValueError
            If a time limit is negative or not finite.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
        >>> client.delete(path="/v1/applications/routing")  # doctest: +SKIP
        Response(status=204)
        """
        return self.request(
            Method.DELETE, path, query, json, body, headers, bearer_token, no_auth, timeout, read_timeout, retry
        )

    def paginate(
        self,
        path: str,
        query: _Query | None = None,
        headers: Mapping[str, str | None] | None = None,
        bearer_token: str | None = None,
        no_auth: bool = False,
        timeout: float | None = None,
        read_timeout: float | None = None,
        retry: RetryPolicy | None = None,
        items_key: str | None = None,
        max_pages: int | None = None,
    ) -> list[Any]:
        """
        Get every item of a paginated list.

        Sends a `GET` request for each page, with `pagereturn=true` and the
        same options, reads the page's items from its `items_key` field, and
        asks for the next page by sending the page's `next_page_token` back
        as `pagetoken`, until a page has no token.

        The Rust SDK reads each page as free JSON, so an integer beyond the
        64-bit range comes back as a `float`, and the keys of an object come
        back sorted. Use `request` for a body that must be kept as it is.

        Parameters
        ----------
        path : str
            Path of the list, appended to the base URL's path, or an absolute
            URL. See `request`.
        query : Mapping or Sequence, optional
            Query parameters of every page: a mapping, or a sequence of
            `(name, value)` pairs. See `request`.
        headers : Mapping[str, str or None], optional
            Headers of every page, which replace the client's. A value of
            `None` removes the header.
        bearer_token : str, optional
            Token sent instead of the client's, to any URL.
        no_auth : bool, default=False
            Whether to send no bearer token at all.
        timeout : float, optional
            Time limit of each whole attempt, in seconds.
        read_timeout : float, optional
            Time limit of each wait for the server, in seconds.
        retry : RetryPolicy, optional
            How to retry each page, instead of the client's policy.
        items_key : str, optional
            Field of each page that holds its items. When `None`, `items`.
        max_pages : int, optional
            Most pages to fetch: needing more is a `PaginationError`, which
            guards against a pagination loop. When `None`, 500.

        Returns
        -------
        list
            Every item of every page, in order, as free JSON.

        Raises
        ------
        PaginationError
            If a page is not a JSON object, its `items_key` field is not a
            list or its `next_page_token` is not a string, or if the list
            needs more than `max_pages` pages.
        DecodeError
            If a page is not valid JSON.
        StatusError
            If the server answers 4xx or 5xx, after all retries.
        RedirectError
            If the server redirects to another origin.
        ConnectError
            If the connection fails, after all retries.
        RequestTimeoutError
            If an attempt runs out of time, after all retries.
        RequestError
            If a request fails otherwise, after all retries.
        InvalidUrlError
            If `path` is not a usable URL, or leaves the base URL's path.
        InvalidHeaderError
            If a header or `bearer_token` is not a valid header.
        EncodeError
            If `query` is not a mapping or a sequence of pairs of plain
            values.
        ValueError
            If a time limit is negative or not finite.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> client = Client(base_url="https://api.example.com", bearer_token="TOKEN")
        >>> runs = client.paginate(path="/v1/runs", items_key="runs", max_pages=10)  # doctest: +SKIP
        >>> len(runs)  # doctest: +SKIP
        42
        """
        items: list[Any] = _parse_any(
            _core.client_paginate(
                self._inner,
                path,
                _query(query),
                _headers(headers),
                bearer_token,
                no_auth,
                timeout,
                read_timeout,
                None if retry is None else retry._inner,
                items_key,
                max_pages,
            )
        )
        return items

    def __repr__(self) -> str:
        """Return the client's base URL, never its token."""
        return f"Client(base_url={self._base_url!r})"


def _query(query: _Query | None) -> bytes | None:
    """Write `query`, a mapping or a sequence of pairs, as JSON bytes for the bridge."""
    if query is None:
        return None
    if isinstance(query, Mapping):
        return _json(dict(query))
    return _json(list(query))


def _headers(headers: Mapping[str, str | None] | None) -> list[tuple[str, str | None]]:
    """Return `headers` as `(name, value)` pairs for the bridge."""
    return [] if headers is None else list(headers.items())
