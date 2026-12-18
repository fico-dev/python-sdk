"""
The exceptions that the FICO SDK raises.

Every exception is a `FicoError`, one class per error of the Rust SDK, and
also a subclass of the matching builtin where there is one, so that
`except ValueError` and `except OSError` catch them too. An exception's
message is the Rust SDK's text, and its attributes are the error's data.
`__cause__` holds the error's underlying causes, each a `FicoError` with its
text.

Every method of `Platform` raises the transport's errors: `StatusError` when
the platform answers 4xx or 5xx, `ConnectError`, `RequestTimeoutError` or
`RequestError` when a request fails after its retries, `RedirectError`,
`DecodeError` for an answer that is not what the method expects,
`PaginationError` for a malformed page of a list, and `InvalidError` for an
ID that can't be part of a path.

Python's own errors stay Python's: a wrong argument type is a `TypeError`,
or a Pydantic `ValidationError`, raised before the call.

- `FicoError`: the base of every error of the FICO SDK.
- `InvalidUrlError`, `InvalidHeaderError`, `EncodeError` and `InitError`: a
  client or a request that can't be built.
- `ConnectError`, `RequestTimeoutError`, `RequestError`, `StatusError`,
  `RedirectError`, `DecodeError` and `PaginationError`: a request that
  failed, or whose answer is an error.
- `InvalidError`: an argument or a call that was rejected before any
  request.
- `IoError`, `ManifestError`, `CommandError` and `NotFoundError`: local
  files, manifests, commands and resources.
- `NotLoggedInError`, `LoginError` and `ProfileError`, with its
  `ProfileProblem`: logins and profiles.
- `WaitError`: polling that ended without the change it waited for.
- `ServeError`: the MCP server.

Examples
--------
>>> from fico_sdk import FicoError, InvalidError
>>> issubclass(InvalidError, FicoError) and issubclass(InvalidError, ValueError)
True
"""

import os
from enum import StrEnum
from pathlib import Path
from typing import Any

from pydantic import ConfigDict

from fico_sdk._models import FicoModel

__all__ = [
    "CommandError",
    "ConnectError",
    "DecodeError",
    "EncodeError",
    "FicoError",
    "InitError",
    "InvalidError",
    "InvalidHeaderError",
    "InvalidUrlError",
    "IoError",
    "LoginError",
    "ManifestError",
    "NotFoundError",
    "NotLoggedInError",
    "PaginationError",
    "ProfileError",
    "ProfileProblem",
    "ProfileProblemKind",
    "RedirectError",
    "RequestError",
    "RequestTimeoutError",
    "ServeError",
    "StatusError",
    "WaitError",
]


class FicoError(Exception):
    """
    The base of every error of the FICO SDK.

    A Rust SDK error that this version of the Python SDK doesn't know is a
    plain `FicoError` with its text, and so is an internal error of the SDK.

    You can import `FicoError` directly from `fico_sdk`:

    ```python
    from fico_sdk import FicoError
    ```

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.

    Examples
    --------
    >>> from fico_sdk import FicoError
    >>> str(FicoError("could not decode response"))
    'could not decode response'
    """

    def __init__(self, message: str) -> None:
        super().__init__(message)

    def __reduce__(self) -> tuple[Any, ...]:
        """
        Pickle the error with its attributes.

        `BaseException.__reduce__` rebuilds `cls(*args)`, and `args` holds only the message, so an error with
        attributes would not unpickle, e.g. one raised in a worker process.
        """
        state = dict(vars(self))
        if isinstance(self, OSError):
            # `OSError`'s own attributes are slots, not `__dict__` entries.
            state.update(errno=self.errno, strerror=self.strerror, filename=self.filename)
        return (_restore_error, (type(self), self.args, state))


def _restore_error(cls: type[FicoError], args: tuple[Any, ...], state: dict[str, Any]) -> FicoError:
    """Rebuild an error that `FicoError.__reduce__` took apart, without calling its `__init__`."""
    error = cls.__new__(cls, *args)
    BaseException.__init__(error, *args)
    for name, value in state.items():
        setattr(error, name, value)
    return error


class InvalidUrlError(FicoError, ValueError):
    """
    A URL could not be parsed or is not usable as an HTTP URL.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    url : str
        The offending URL.
    reason : str
        Why the URL was rejected.
    """

    url: str
    """The offending URL."""
    reason: str
    """Why the URL was rejected."""

    def __init__(self, message: str, url: str, reason: str) -> None:
        super().__init__(message)
        self.url = url
        self.reason = reason


class InvalidHeaderError(FicoError, ValueError):
    """
    A header name or value is not valid HTTP.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    name : str
        Name of the offending header.
    """

    name: str
    """Name of the offending header."""

    def __init__(self, message: str, name: str) -> None:
        super().__init__(message)
        self.name = name


class EncodeError(FicoError, ValueError):
    """
    A request body or query string could not be encoded.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    reason : str
        What could not be encoded, and why.
    """

    reason: str
    """What could not be encoded, and why."""

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message)
        self.reason = reason


class InitError(FicoError, RuntimeError):
    """
    The HTTP client could not be initialized, e.g. its TLS setup failed.

    Its message is the Rust SDK's text, and its `__cause__` the underlying
    error.
    """


class ConnectError(FicoError, ConnectionError):
    """
    A connection to the server could not be established.

    The connection was refused, the host is unknown, TLS failed, or the
    client's connect time limit ran out. The server never got the request.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    url : str
        URL of the request, with its query string redacted.
    """

    url: str
    """URL of the request, with its query string redacted."""

    def __init__(self, message: str, url: str) -> None:
        super().__init__(message)
        self.url = url


class RequestTimeoutError(FicoError, TimeoutError):
    """
    The request did not complete within a read limit or the whole-attempt limit.

    Running out of the connect limit is a `ConnectError` instead.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    url : str
        URL of the request, with its query string redacted.
    after : float
        The time limit that ran out, in seconds.
    """

    url: str
    """URL of the request, with its query string redacted."""
    after: float
    """The time limit that ran out, in seconds."""

    def __init__(self, message: str, url: str, after: float) -> None:
        super().__init__(message)
        self.url = url
        self.after = after


class RequestError(FicoError, ConnectionError):
    """
    The request failed for another transport-level reason.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    url : str
        URL of the request, with its query string redacted.
    """

    url: str
    """URL of the request, with its query string redacted."""

    def __init__(self, message: str, url: str) -> None:
        super().__init__(message)
        self.url = url


class StatusError(FicoError):
    """
    The server answered with an error status code (4xx or 5xx).

    A missing platform resource is a `StatusError` with status 404, not a
    `LookupError`: test `error.status == 404`.

    You can import `StatusError` directly from `fico_sdk`:

    ```python
    from fico_sdk import StatusError
    ```

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it. It shows only the first
        1 KiB of the body.
    status : int
        HTTP status code of the response.
    url : str
        URL of the request, with its query string redacted.
    body : str
        Response body, decoded lossily as UTF-8.

    Examples
    --------
    >>> from fico_sdk import StatusError
    >>> error = StatusError("not found", status=404, url="https://api.example.com/v1", body="{}")
    >>> error.status == 404
    True
    """

    status: int
    """HTTP status code of the response."""
    url: str
    """URL of the request, with its query string redacted."""
    body: str
    """Response body, decoded lossily as UTF-8."""

    def __init__(self, message: str, status: int, url: str, body: str) -> None:
        super().__init__(message)
        self.status = status
        self.url = url
        self.body = body


class RedirectError(FicoError):
    """
    The server answered with a redirect that was not followed.

    Redirects from the base URL's origin to another origin are not followed,
    so that default headers and the bearer token stay on the base origin.
    Send a new request to `location` to follow it.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    status : int
        HTTP status code of the response (3xx).
    url : str
        URL of the request, with its query string redacted.
    location : str
        Target of the redirect, from the `Location` header, resolved against
        the request's URL. It keeps its query string, which the message
        redacts.
    """

    status: int
    """HTTP status code of the response (3xx)."""
    url: str
    """URL of the request, with its query string redacted."""
    location: str
    """Target of the redirect, resolved against the request's URL."""

    def __init__(self, message: str, status: int, url: str, location: str) -> None:
        super().__init__(message)
        self.status = status
        self.url = url
        self.location = location


class DecodeError(FicoError, ValueError):
    """
    The response body could not be decoded.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    url : str
        URL of the request, with its query string redacted.
    """

    url: str
    """URL of the request, with its query string redacted."""

    def __init__(self, message: str, url: str) -> None:
        super().__init__(message)
        self.url = url


class PaginationError(FicoError):
    """
    A paginated response was malformed or exceeded the page limit.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    reason : str
        What went wrong.
    """

    reason: str
    """What went wrong."""

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message)
        self.reason = reason


class InvalidError(FicoError, ValueError):
    """
    An argument was rejected before any request was sent.

    Also raised when an operation needs a context that is not configured.

    You can import `InvalidError` directly from `fico_sdk`:

    ```python
    from fico_sdk import InvalidError
    ```

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    reason : str
        Why the argument or the call was rejected.
    """

    reason: str
    """Why the argument or the call was rejected."""

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message)
        self.reason = reason


class IoError(FicoError, OSError):
    """
    A local file or directory could not be read or written.

    As an `OSError`, it has the underlying error's `errno` and `strerror`,
    and the path as its `filename`; its message is the Rust SDK's.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    path : str or os.PathLike
        The file or directory.
    errno : int, optional
        The operating system's error number, if the error has one.
    strerror : str, optional
        The underlying error's text.
    """

    path: Path
    """The file or directory."""

    def __init__(
        self,
        message: str,
        path: str | os.PathLike[str],
        errno: int | None = None,
        strerror: str | None = None,
    ) -> None:
        super().__init__(message)
        self.path = Path(path)
        self.errno = errno
        self.strerror = strerror
        self.filename = os.fspath(path)

    def __str__(self) -> str:
        """Return the Rust SDK's message, not `OSError`'s format."""
        return str(self.args[0])


class ManifestError(FicoError, ValueError):
    """
    A workspace manifest, `workspace.yaml`, is invalid.

    A manifest that can't be read is an `IoError` instead.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    path : str or os.PathLike
        The manifest file.
    reason : str
        What is wrong with it.
    """

    path: Path
    """The manifest file."""
    reason: str
    """What is wrong with it."""

    def __init__(self, message: str, path: str | os.PathLike[str], reason: str) -> None:
        super().__init__(message)
        self.path = Path(path)
        self.reason = reason


class CommandError(FicoError):
    """
    A child process failed: a build or pre-push command, or a local run.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it. It shows only the first
        1 KiB of stderr.
    program : str
        The program that was run.
    status : int, optional
        Its exit code, or `None` if a signal ended it.
    stderr : str
        What it wrote to stderr.
    """

    program: str
    """The program that was run."""
    status: int | None
    """Its exit code, or `None` if a signal ended it."""
    stderr: str
    """What it wrote to stderr."""

    def __init__(self, message: str, program: str, status: int | None, stderr: str) -> None:
        super().__init__(message)
        self.program = program
        self.status = status
        self.stderr = stderr


class NotFoundError(FicoError, LookupError):
    """
    A local resource, such as a registered workspace or a local run, does not exist.

    A missing platform resource is a `StatusError` with status 404 instead.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    kind : str
        What kind of resource it is, e.g. `local run`.
    id : str
        The ID that was looked up.
    """

    kind: str
    """What kind of resource it is, e.g. `local run`."""
    id: str
    """The ID that was looked up."""

    def __init__(self, message: str, kind: str, id: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.id = id


class NotLoggedInError(FicoError):
    """
    A PKCE session has no valid tokens: log in again.

    It never logged in, logged out, or its refresh token was rejected, which
    deletes its tokens.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    session : str
        The session, e.g. `default`.
    """

    session: str
    """The session, e.g. `default`."""

    def __init__(self, message: str, session: str) -> None:
        super().__init__(message)
        self.session = session


class LoginError(FicoError):
    """
    A PKCE login failed.

    Its callback port is taken, or the identity provider reported an error,
    the callback did not match the login, or the tokens it issued are not
    valid for this client. The reason never quotes a token or a code.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    reason : str
        Why the login failed.
    """

    reason: str
    """Why the login failed."""

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message)
        self.reason = reason


class ProfileProblemKind(StrEnum):
    """
    What kind of problem a `ProfileProblem` is.

    Attributes
    ----------
    NOT_PKCE : str
        The profile is not a PKCE profile, so it has no login.
    NO_ENDPOINT : str
        The profile has no endpoint, and there is no default endpoint.
    NO_SESSION : str
        A PKCE profile on an endpoint other than the default one needs a
        session other than `default`.
    NO_OIDC : str
        The endpoint has no OIDC settings.
    TEAM : str
        The team is missing or unknown.
    NEW_DEFAULT_NEEDED : str
        The profile is the default one and others exist.
    UNKNOWN : str
        A problem that this version of the SDK doesn't know.
    """

    NOT_PKCE = "not_pkce"
    """The profile is not a PKCE profile, so it has no login."""
    NO_ENDPOINT = "no_endpoint"
    """The profile has no endpoint, and there is no default endpoint."""
    NO_SESSION = "no_session"
    """A PKCE profile on an endpoint other than the default one needs a session other than `default`."""
    NO_OIDC = "no_oidc"
    """The endpoint has no OIDC settings: give its discovery URL and client ID."""
    TEAM = "team"
    """The team is missing or unknown."""
    NEW_DEFAULT_NEEDED = "new_default_needed"
    """The profile is the default one and others exist: name the profile that becomes the default."""
    UNKNOWN = "unknown"
    """A problem that this version of the SDK doesn't know."""


class ProfileProblem(FicoModel):
    """
    What is wrong with a profile, in a `ProfileError`.

    `kind` says which problem it is, and the fields that the problem has are
    set. The data never holds a token, a code, a verifier or an API key.

    Attributes
    ----------
    kind : ProfileProblemKind
        Which problem it is.
    auth_type : str, optional
        For `NOT_PKCE`: the profile's `auth_type`, e.g. `api_key`.
    endpoint : str, optional
        For `NO_SESSION`, `NO_OIDC` and `TEAM`: the endpoint, normalized.
    team : str, optional
        For `TEAM`: the team name that was given, if any.
    teams : list of str, default=[]
        For `TEAM`: the names of the user's teams, sorted. The user logged in
        already, so a second call with one of them needs no new login.
    profiles : list of str, default=[]
        For `NEW_DEFAULT_NEEDED`: the names of the other profiles, sorted.
    """

    model_config = ConfigDict(frozen=True)

    kind: ProfileProblemKind
    """Which problem it is."""
    auth_type: str | None = None
    """For `NOT_PKCE`: the profile's `auth_type`, e.g. `api_key`."""
    endpoint: str | None = None
    """For `NO_SESSION`, `NO_OIDC` and `TEAM`: the endpoint, normalized."""
    team: str | None = None
    """For `TEAM`: the team name that was given, if any."""
    teams: list[str] = []
    """For `TEAM`: the names of the user's teams, sorted."""
    profiles: list[str] = []
    """For `NEW_DEFAULT_NEEDED`: the names of the other profiles, sorted."""


class ProfileError(FicoError, ValueError):
    """
    A profile can't be used for the call.

    It breaks a rule, or a choice is missing: `problem` says which.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    profile : str
        Name of the profile.
    problem : ProfileProblem
        What is wrong.
    """

    profile: str
    """Name of the profile."""
    problem: ProfileProblem
    """What is wrong."""

    def __init__(self, message: str, profile: str, problem: ProfileProblem) -> None:
        super().__init__(message)
        self.profile = profile
        self.problem = problem


class WaitError(FicoError, TimeoutError):
    """
    Polling ended without the change it waited for.

    It ran out of time or tries, or the platform reports that the change
    failed, such as a delete that the platform could not finish.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    reason : str
        Why polling ended, e.g. the time limit it ran out of.
    """

    reason: str
    """Why polling ended, e.g. the time limit it ran out of."""

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message)
        self.reason = reason


class ServeError(FicoError, OSError):
    """
    The MCP server could not listen on its address, or its transport failed.

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it.
    reason : str
        What failed, e.g. `could not listen on 127.0.0.1:8080`.
    """

    reason: str
    """What failed, e.g. `could not listen on 127.0.0.1:8080`."""

    def __init__(self, message: str, reason: str) -> None:
        super().__init__(message)
        self.reason = reason
