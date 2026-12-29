"""
Auth: API keys and PKCE logins, the tokens of PKCE sessions, teams and the SSO lookup.

API keys need nothing here: a profile's client sends them as a fixed bearer token (`fico_sdk.config`). PKCE profiles
share a login per session (`sessions`). `login` returns the URL for the caller to open in a browser, and its
`PendingLogin.complete` waits for the identity provider's callback on a loopback port; the tokens are stored in
`<home>/auth/<session>/tokens.json`. A client that `Platform.from_profile` builds asks for them before each request and
refreshes them 30 seconds before they expire, so building it makes no request. `logout` deletes them.

Nothing here prints or opens a browser: the caller does, e.g. with `webbrowser.open`, in the `on_login` callback of
`login_profiles` and `fico_sdk.config.create_profile`. No error and no `repr()` shows a token, a code, the PKCE verifier
or an API key.

- `Session`: a PKCE session and the profiles that use it, which log in once; `sessions` lists them.
- `login` and `PendingLogin`: a PKCE login, waiting for the browser, and `LoggedIn`, the session that logged in.
- `login_profiles` and `logout_profiles`: log in and out the sessions of a profile, or of every PKCE profile, in one
  call each, with a `SessionLogin` or `SessionLogout` per session.
- `ensure_token`: a session's bearer token, refreshed first if need be.
- `logout`: delete a session's tokens.
- `Team`, `list_teams` and `resolve_team`: the teams of the user who logged in, one of which a PKCE profile acts for.
- `sso_provider`: the SSO provider of an email domain.
- `BROWSER_TIMEOUT`, `DEFAULT_CALLBACK_PORT` and `SCOPES`: the login's constants.

Examples
--------
Log in every PKCE profile, opening each login's URL in the browser:

>>> import webbrowser
>>> from fico_sdk import auth
>>> results = auth.login_profiles(
...     on_login=lambda login: webbrowser.open(login.authorization_url),
... )  # doctest: +SKIP
>>> [result.outcome for result in results]  # doctest: +SKIP
['logged_in']
"""

import os
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Annotated, Any, Final, Literal, TypeAlias

import pydantic_core
from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk import _core
from fico_sdk._convert import _adapter, _json, _parse, _parse_any
from fico_sdk._models import FicoModel
from fico_sdk.http import Client

__all__ = [
    "BROWSER_TIMEOUT",
    "DEFAULT_CALLBACK_PORT",
    "SCOPES",
    "LoggedIn",
    "PendingLogin",
    "Session",
    "SessionLoggedIn",
    "SessionLoggedOut",
    "SessionLogin",
    "SessionLoginFailed",
    "SessionLoginSkipped",
    "SessionLogout",
    "SessionLogoutFailed",
    "Team",
    "ensure_token",
    "list_teams",
    "login",
    "login_profiles",
    "logout",
    "logout_profiles",
    "resolve_team",
    "sessions",
    "sso_provider",
]

BROWSER_TIMEOUT: Final[float] = _core.BROWSER_TIMEOUT
"""How long a login waits for the browser, in seconds: 300. `PendingLogin.with_timeout` changes it."""

DEFAULT_CALLBACK_PORT: Final[int] = _core.DEFAULT_CALLBACK_PORT
"""The port that a login listens on for its callback when the endpoint's OIDC settings set none: 56734."""

SCOPES: Final[str] = _core.SCOPES
"""The scopes a login asks for: `email openid profile`."""


class Team(FicoModel):
    """
    A team that the user who logged in belongs to.

    A PKCE profile acts for one team, whose ID it stores as its `team_id`.

    You can import `Team` directly from `fico_sdk.auth`:

    ```python
    from fico_sdk.auth import Team
    ```

    Attributes
    ----------
    team_id : str
        The team's ID (API: `id`), which a PKCE profile stores as its `team_id` and sends in the
        `fico_sdk.config.ACCOUNT_HEADER` header.
    name : str
        The team's name, to show the user.
    role : str, optional
        The user's role in the team.
    pending_invite : bool, default=False
        Whether the user's invitation to the team is still pending.

    Examples
    --------
    >>> from fico_sdk.auth import Team
    >>> Team.from_dict({"id": "team-123", "name": "Routing"}).team_id
    'team-123'
    """

    model_config = ConfigDict(frozen=True)

    team_id: str = Field(validation_alias=AliasChoices("id", "team_id"), serialization_alias="id")
    """The team's ID (API: `id`), which a PKCE profile stores as its `team_id`."""
    name: str
    """The team's name, to show the user."""
    role: str | None = None
    """The user's role in the team."""
    pending_invite: bool = False
    """Whether the user's invitation to the team is still pending."""


class LoggedIn(FicoModel):
    """
    A session that logged in.

    `PendingLogin.complete` returns it, and so does a `SessionLoggedIn` of `login_profiles`.

    You can import `LoggedIn` directly from `fico_sdk.auth`:

    ```python
    from fico_sdk.auth import LoggedIn
    ```

    Attributes
    ----------
    session : str
        The session's name.
    endpoint : str
        The endpoint its tokens are for.
    profiles : list of str
        The profiles that use it.
    expires_at : datetime
        When its access token expires, in UTC. It is refreshed on use.

    Examples
    --------
    >>> from fico_sdk.auth import LoggedIn
    >>> logged_in = LoggedIn.from_dict(
    ...     {
    ...         "session": "work",
    ...         "endpoint": "https://api.example.com",
    ...         "profiles": ["work"],
    ...         "expires_at": "2026-01-02T03:04:05Z",
    ...     }
    ... )
    >>> logged_in.expires_at.year
    2026
    """

    model_config = ConfigDict(frozen=True)

    session: str
    """The session's name."""
    endpoint: str
    """The endpoint its tokens are for."""
    profiles: list[str]
    """The profiles that use it."""
    expires_at: datetime
    """When its access token expires, in UTC. It is refreshed on use."""


class PendingLogin:
    """
    A PKCE login waiting for the browser.

    Open `authorization_url` in a browser (and show it, for machines without one), then call `complete`, which waits
    for the identity provider to send the browser back to `redirect_uri`. Until then, the login listens on that
    loopback port; it stops when the login is completed or garbage-collected. It is safe to share between threads.

    `login` starts one: a `PendingLogin` can't be built directly. The `on_login` callback of `login_profiles` and
    `fico_sdk.config.create_profile` gets one too, to show or open its URL; the call that started it completes it, so
    its `complete` and `with_timeout` raise `RuntimeError`.

    Its `repr()` shows the session, the redirect URI and `sso_lookup_failed` only: the URL holds the login's state.

    You can import `PendingLogin` directly from `fico_sdk.auth`:

    ```python
    from fico_sdk.auth import PendingLogin
    ```

    Raises
    ------
    TypeError
        If the class is called directly.

    See Also
    --------
    login : Start a PKCE login.

    Examples
    --------
    >>> import webbrowser
    >>> from fico_sdk import auth, config
    >>> session = auth.sessions(config=config.Config.load(), profile="work")[0]  # doctest: +SKIP
    >>> login = auth.login(session=session)  # doctest: +SKIP
    >>> webbrowser.open(login.authorization_url)  # doctest: +SKIP
    True
    >>> login.complete().session  # doctest: +SKIP
    'work'
    """

    __slots__ = ("_inner",)

    _inner: _core.PendingLogin
    """The bridge's login."""

    def __init__(self) -> None:
        raise TypeError("`PendingLogin` can't be built directly: `fico_sdk.auth.login` starts a login")

    @classmethod
    def _from_core(cls, inner: _core.PendingLogin) -> "PendingLogin":
        """Return the login of the bridge's login `inner`."""
        login = object.__new__(cls)
        login._inner = inner
        return login

    @property
    def authorization_url(self) -> str:
        """
        The URL to open in a browser.

        It holds the login's S256 challenge and state, never the PKCE verifier.

        Returns
        -------
        str
            The URL of the identity provider's login, or of its logout first with `force`.
        """
        return self._inner.authorization_url

    @property
    def redirect_uri(self) -> str:
        """
        The redirect URI that the identity provider sends the browser back to.

        Returns
        -------
        str
            The loopback URI that the login listens on, `http://127.0.0.1:<port>`.
        """
        return self._inner.redirect_uri

    @property
    def sso_lookup_failed(self) -> bool:
        """
        Whether the SSO lookup of the session's `sso_domain` failed, so the login fell back to the standard one.

        The caller warns about it.

        Returns
        -------
        bool
            `True` if the lookup failed.
        """
        return self._inner.sso_lookup_failed

    @property
    def session(self) -> "Session":
        """
        The session that logs in.

        Returns
        -------
        Session
            The session, with the profiles that use it.
        """
        return _parse(Session, self._inner.session)

    def with_timeout(self, timeout: float) -> "PendingLogin":
        """
        Wait at most `timeout` seconds for the browser, instead of `BROWSER_TIMEOUT`.

        It changes this login, and returns it, so calls can be chained.

        Parameters
        ----------
        timeout : float
            How long `complete` waits for the browser, in seconds.

        Returns
        -------
        PendingLogin
            This login.

        Raises
        ------
        ValueError
            If `timeout` is negative or not finite.
        RuntimeError
            If the login was completed already, or was handed to `on_login`, whose call completes it.

        Examples
        --------
        >>> from fico_sdk import auth
        >>> logged_in = auth.login(session=session).with_timeout(timeout=60).complete()  # doctest: +SKIP
        """
        self._inner.with_timeout(timeout)
        return self

    def complete(self) -> LoggedIn:
        """
        Wait for the identity provider's callback, then exchange its code for tokens, and store them.

        The callback is checked in this order: an `error` fails the login, then a `state` that is not this login's,
        then a missing `code`. The tokens are checked as a refresh checks them: a `token_type` of `bearer`, and an ID
        token issued for the client (`aud`) that has not expired (`exp`), read without checking its signature. A login
        completes once.

        Returns
        -------
        LoggedIn
            The session that logged in, and when its access token expires.

        Raises
        ------
        WaitError
            If no callback comes in time.
        LoginError
            If the callback or the tokens fail the checks, or the tokens have no ID token.
        StatusError
            With only the OAuth2 error, if the identity provider refuses the exchange.
        IoError
            If the tokens can't be stored.
        ConnectError
            If the identity provider can't be reached, as for the other errors of the transport (see `Client`).
        RuntimeError
            If the login was completed already, or was handed to `on_login`, whose call completes it.

        Examples
        --------
        >>> from fico_sdk import auth
        >>> logged_in = auth.login(session=session).complete()  # doctest: +SKIP
        """
        return _parse(LoggedIn, self._inner.complete())

    def __repr__(self) -> str:
        """Return the login's session, redirect URI and `sso_lookup_failed`, as the Rust SDK's `Debug` shows them."""
        return (
            f"PendingLogin(session={self.session.session!r}, redirect_uri={self.redirect_uri!r}, "
            f"sso_lookup_failed={self.sso_lookup_failed!r})"
        )


def _login_callback(
    on_login: Callable[[PendingLogin], object] | None,
) -> Callable[[_core.PendingLogin], object] | None:
    """Return the bridge's callback that hands each login to `on_login` as a `PendingLogin`."""
    if on_login is None:
        return None

    def _callback(inner: _core.PendingLogin) -> None:
        """Hand the bridge's login `inner` to `on_login`."""
        on_login(PendingLogin._from_core(inner))

    return _callback


# `fico_sdk.config` imports `Team`, `PendingLogin` and `_login_callback` from this module, and this module needs its
# `Config`, `EndpointOidc`, `_Error` and `_dump`: it is imported once those are defined, so that either module can be
# imported first.
from fico_sdk.config import Config, EndpointOidc, _dump, _Error  # noqa: E402


class Session(FicoModel):
    """
    A PKCE session and the profiles that use it, which log in once.

    `sessions` returns them, and `login`, `ensure_token` and `PendingLogin.session` take or return one.

    You can import `Session` directly from `fico_sdk.auth`:

    ```python
    from fico_sdk.auth import Session
    ```

    Attributes
    ----------
    session : str
        The session's name, in lowercase, e.g. `default`.
    endpoint : str
        The endpoint the session's tokens are for, normalized, e.g. `https://api.example.com`.
    profiles : list of str
        The PKCE profiles that use the session with this endpoint, the default profile first.
    oidc : fico_sdk.config.EndpointOidc, optional
        The OIDC settings of the endpoint. `None` when it has none, so the session can't log in. `to_dict()` leaves
        them out, as the Rust SDK's JSON does.
    sso_domain : str, optional
        The email domain whose SSO provider the login goes through: the first one that the session's profiles set.

    Examples
    --------
    >>> from fico_sdk.auth import Session
    >>> Session(session="work", endpoint="https://api.example.com", profiles=["work"]).to_dict()
    {'session': 'work', 'endpoint': 'https://api.example.com', 'profiles': ['work']}
    """

    session: str
    """The session's name, in lowercase, e.g. `default`."""
    endpoint: str
    """The endpoint the session's tokens are for, normalized, e.g. `https://api.example.com`."""
    profiles: list[str]
    """The PKCE profiles that use the session with this endpoint, the default profile first."""
    oidc: EndpointOidc | None = Field(default=None, exclude=True)
    """The OIDC settings of the endpoint. `None` when it has none, so the session can't log in."""
    sso_domain: str | None = None
    """The email domain whose SSO provider the login goes through: the first one that the session's profiles set."""


class SessionLoggedIn(FicoModel):
    """
    A session that `login_profiles` logged in.

    It is one of the results of `SessionLogin`, with `outcome` set to `"logged_in"`.

    You can import `SessionLoggedIn` directly from `fico_sdk.auth`:

    ```python
    from fico_sdk.auth import SessionLoggedIn
    ```

    Attributes
    ----------
    outcome : {"logged_in"}
        What `login_profiles` did with the session.
    logged_in : LoggedIn
        The session that logged in, and when its access token expires.
    """

    model_config = ConfigDict(frozen=True)

    outcome: Literal["logged_in"]
    """What `login_profiles` did with the session: it logged in."""
    logged_in: LoggedIn
    """The session that logged in, and when its access token expires."""


class SessionLoginFailed(FicoModel):
    """
    A session whose login failed. `login_profiles` went on with the other sessions.

    It is one of the results of `SessionLogin`, with `outcome` set to `"failed"`. `to_dict()` writes `error` as its
    text.

    You can import `SessionLoginFailed` directly from `fico_sdk.auth`:

    ```python
    from fico_sdk.auth import SessionLoginFailed
    ```

    Attributes
    ----------
    outcome : {"failed"}
        What `login_profiles` did with the session.
    session : Session
        The session, with the profiles that use it.
    error : FicoError
        Why it failed, e.g. a `WaitError` when the browser never called back.
    """

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    outcome: Literal["failed"]
    """What `login_profiles` did with the session: its login failed."""
    session: Session
    """The session, with the profiles that use it."""
    error: _Error
    """Why it failed."""


class SessionLoginSkipped(FicoModel):
    """
    A session that `login_profiles` did not try, because its endpoint has no OIDC settings.

    Creating a profile for the endpoint stores them. It is one of the results of `SessionLogin`, with `outcome` set to
    `"skipped"`.

    You can import `SessionLoginSkipped` directly from `fico_sdk.auth`:

    ```python
    from fico_sdk.auth import SessionLoginSkipped
    ```

    Attributes
    ----------
    outcome : {"skipped"}
        What `login_profiles` did with the session.
    session : Session
        The session, with the profiles that use it.
    """

    model_config = ConfigDict(frozen=True)

    outcome: Literal["skipped"]
    """What `login_profiles` did with the session: it skipped it."""
    session: Session
    """The session, with the profiles that use it."""


SessionLogin: TypeAlias = Annotated[
    SessionLoggedIn | SessionLoginFailed | SessionLoginSkipped, Field(discriminator="outcome")
]
"""What `login_profiles` did for one session: a `SessionLoggedIn`, `SessionLoginFailed` or `SessionLoginSkipped`, by its
`outcome`."""


class SessionLoggedOut(FicoModel):
    """
    A session whose tokens `logout_profiles` deleted.

    It is one of the results of `SessionLogout`, with `outcome` set to `"logged_out"`.

    You can import `SessionLoggedOut` directly from `fico_sdk.auth`:

    ```python
    from fico_sdk.auth import SessionLoggedOut
    ```

    Attributes
    ----------
    outcome : {"logged_out"}
        What `logout_profiles` did with the session.
    session : Session
        The session, with the profiles that use it.
    had_tokens : bool
        Whether it had tokens.
    """

    model_config = ConfigDict(frozen=True)

    outcome: Literal["logged_out"]
    """What `logout_profiles` did with the session: it deleted its tokens."""
    session: Session
    """The session, with the profiles that use it."""
    had_tokens: bool
    """Whether it had tokens."""


class SessionLogoutFailed(FicoModel):
    """
    A session whose tokens could not be deleted. `logout_profiles` went on with the other sessions.

    It is one of the results of `SessionLogout`, with `outcome` set to `"failed"`. `to_dict()` writes `error` as its
    text.

    You can import `SessionLogoutFailed` directly from `fico_sdk.auth`:

    ```python
    from fico_sdk.auth import SessionLogoutFailed
    ```

    Attributes
    ----------
    outcome : {"failed"}
        What `logout_profiles` did with the session.
    session : Session
        The session, with the profiles that use it.
    error : FicoError
        Why it failed, e.g. an `IoError`.
    """

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    outcome: Literal["failed"]
    """What `logout_profiles` did with the session: deleting its tokens failed."""
    session: Session
    """The session, with the profiles that use it."""
    error: _Error
    """Why it failed."""


SessionLogout: TypeAlias = Annotated[SessionLoggedOut | SessionLogoutFailed, Field(discriminator="outcome")]
"""What `logout_profiles` did for one session: a `SessionLoggedOut` or `SessionLogoutFailed`, by its `outcome`."""


def _session_json(session: Session) -> bytes:
    """Write `session` as JSON bytes for the bridge, with its `oidc`, which `to_dict()` leaves out."""
    data = session.to_dict()
    if session.oidc is not None:
        data["oidc"] = session.oidc.to_dict()
    return pydantic_core.to_json(data)


def _with_errors(type_: object, data: bytes, errors: list[BaseException | None]) -> list[Any]:
    """Read the JSON list `data` into `type_`, with each item's exception in `errors` as its `error`."""
    items = _parse_any(data)
    for item, error in zip(items, errors, strict=True):
        if error is not None:
            item["error"] = error
    results: list[Any] = _adapter(type_).validate_python(items)
    return results


def sessions(config: Config, profile: str | None = None) -> list[Session]:
    """
    Return the PKCE sessions of `config`, each with the profiles that use it, so that each session logs in once.

    With `profile`, only that profile's session, with just that profile. Without one, the sessions of every PKCE
    profile: the default profile's first, then the others by profile name. Profiles are grouped by session and
    endpoint; a session that two endpoints share is an error, so their tokens never overwrite each other.

    A session whose endpoint has no OIDC settings is returned with `Session.oidc` unset, so the caller can warn about
    its profiles and still log them out.

    Parameters
    ----------
    config : fico_sdk.config.Config
        The configuration, e.g. from `fico_sdk.config.Config.load`.
    profile : str, optional
        The profile whose session to return. When `None`, the sessions of every PKCE profile.

    Returns
    -------
    list of Session
        The sessions, the default profile's first. Empty when there is no PKCE profile.

    Raises
    ------
    NotFoundError
        If `profile` does not exist.
    ProfileError
        With `NOT_PKCE`, if `profile` is not a PKCE profile.
    InvalidError
        If a profile breaks the rules of `fico_sdk.config.Config.set_profile`, a profile's name is blank or has leading
        or trailing whitespace, which only a hand-edited `config.yaml` can have, or a session is used with two
        endpoints.

    Examples
    --------
    >>> from fico_sdk import auth, config
    >>> settings = config.Config()
    >>> auth.sessions(config=settings)
    []
    """
    return _parse(list[Session], _core.auth_sessions(_dump(config), profile))


def login(session: Session, force: bool = False, home: str | os.PathLike[str] | None = None) -> PendingLogin:
    """
    Start the PKCE login of `session`, whose tokens go to the FICO home.

    It reads the endpoint's OIDC discovery document, makes a random verifier, its S256 challenge and a random state,
    and listens on `127.0.0.1:<port>`, the port of the endpoint's OIDC settings (`DEFAULT_CALLBACK_PORT` by default).
    With a `Session.sso_domain`, it first looks up the domain's SSO provider, whose login the URL then goes through;
    when the lookup fails, the login falls back to the standard one and `PendingLogin.sso_lookup_failed` says so.

    Opening the browser is the caller's job: nothing here prints.

    Parameters
    ----------
    session : Session
        The session to log in, from `sessions`.
    force : bool, default=False
        Whether to go through the identity provider's logout first, so the browser starts a fresh session instead of
        reusing a signed-in one.
    home : str or os.PathLike, optional
        The FICO home. When `None`, `fico_sdk.config.home_dir()`.

    Returns
    -------
    PendingLogin
        The login, waiting for the browser: open its `authorization_url`, then call its `complete`.

    Raises
    ------
    InvalidError
        If the session's endpoint has no OIDC settings (`Session.oidc`), or its name is not a valid session name.
    LoginError
        If the discovery document lacks an endpoint (or `force` needs a logout endpoint it lacks), or the callback
        port can't be bound, e.g. because another login holds it.
    StatusError
        If the identity provider answers the discovery request with an error status, as for the other errors of the
        transport (see `Client`).

    See Also
    --------
    login_profiles : Log in the sessions of a profile, or of every PKCE profile, in one call.

    Examples
    --------
    >>> import webbrowser
    >>> from fico_sdk import auth, config
    >>> session = auth.sessions(config=config.Config.load(), profile="work")[0]  # doctest: +SKIP
    >>> pending = auth.login(session=session)  # doctest: +SKIP
    >>> webbrowser.open(pending.authorization_url)  # doctest: +SKIP
    True
    >>> logged_in = pending.complete()  # doctest: +SKIP
    """
    return PendingLogin._from_core(_core.auth_login(home, _session_json(session), force))


def ensure_token(session: Session, home: str | os.PathLike[str] | None = None) -> str:
    """
    Return the bearer token of `session` in the FICO home, refreshed first when it expires within 30 seconds.

    It never logs in: a session without usable tokens raises `NotLoggedInError`, and the caller logs in, as
    `fico_sdk.config.create_profile` does.

    Parameters
    ----------
    session : Session
        The session, from `sessions`.
    home : str or os.PathLike, optional
        The FICO home. When `None`, `fico_sdk.config.home_dir()`.

    Returns
    -------
    str
        The bearer token: the session's ID token.

    Raises
    ------
    NotLoggedInError
        If the session has no usable tokens for its endpoint. An `invalid_grant` on refresh deletes them.
    InvalidError
        If the endpoint is `http` but not on this machine.
    LoginError
        If a refresh fails the checks of `PendingLogin.complete`.
    IoError
        If the tokens can't be read or stored.
    StatusError
        If the identity provider answers the refresh with an error status, as for the other errors of the transport
        (see `Client`).

    Examples
    --------
    >>> from fico_sdk import auth, config
    >>> session = auth.sessions(config=config.Config.load(), profile="work")[0]  # doctest: +SKIP
    >>> token = auth.ensure_token(session=session)  # doctest: +SKIP
    """
    return _core.auth_ensure_token(home, _session_json(session))


def logout(session: str, home: str | os.PathLike[str] | None = None) -> bool:
    """
    Log the session `session` out of the FICO home: delete its tokens.

    Nothing is revoked at the identity provider, so its browser session stays: a login with `force` starts a fresh
    one. Call it for the `fico_sdk.config.ProfileSet.stale_session` and the
    `fico_sdk.config.ProfileDeleted.unused_session` that changing a `Config` reports, whose tokens no profile uses
    anymore.

    Parameters
    ----------
    session : str
        The session's name, in any case.
    home : str or os.PathLike, optional
        The FICO home. When `None`, `fico_sdk.config.home_dir()`.

    Returns
    -------
    bool
        Whether the session had tokens.

    Raises
    ------
    InvalidError
        If `session` is not a valid session name.
    IoError
        If its tokens can't be deleted.

    Examples
    --------
    >>> import tempfile
    >>> from fico_sdk import auth
    >>> with tempfile.TemporaryDirectory() as home:
    ...     auth.logout(session="work", home=home)
    False
    """
    return _core.auth_logout(home, session)


def list_teams(client: Client) -> list[Team]:
    """
    Return the teams that the user of `client` belongs to.

    It is `GET /v1/internal/me/organization`. Build `client` with a session's token, e.g. from `ensure_token`.

    Parameters
    ----------
    client : fico_sdk.Client
        A client of the session's endpoint, with its bearer token.

    Returns
    -------
    list of Team
        The user's teams.

    Raises
    ------
    StatusError
        If the platform answers with an error status, as for the other errors of the transport (see `Client`).

    Examples
    --------
    >>> from fico_sdk import Client, auth
    >>> client = Client(base_url=session.endpoint, bearer_token=auth.ensure_token(session=session))  # doctest: +SKIP
    >>> names = [team.name for team in auth.list_teams(client=client)]  # doctest: +SKIP
    """
    return _parse(list[Team], _core.auth_list_teams(client._inner))


def resolve_team(teams: Sequence[Team], name: str) -> Team:
    """
    Return the team named `name` among `teams`, ignoring case and surrounding whitespace.

    Parameters
    ----------
    teams : list of Team
        The teams, e.g. from `list_teams`.
    name : str
        The team's name, in any case.

    Returns
    -------
    Team
        The first team with that name.

    Raises
    ------
    InvalidError
        If no team has that name. Its message lists the names of `teams`, so the user can pick one.

    Examples
    --------
    >>> from fico_sdk import auth
    >>> teams = [auth.Team(team_id="team-1", name="Routing"), auth.Team(team_id="team-2", name="Scheduling")]
    >>> auth.resolve_team(teams=teams, name="routing").team_id
    'team-1'
    """
    return _parse(Team, _core.auth_resolve_team(_json(list(teams)) or b"[]", name))


def sso_provider(endpoint: str, domain: str) -> str | None:
    """
    Return the SSO provider of the email domain `domain` on `endpoint`: the identity provider a login goes through.

    It is `GET /v1/enterprise/sso/domain?domain=<domain>`, with no token. `login` calls it for a session's
    `Session.sso_domain`, and falls back to the standard login when it fails.

    Parameters
    ----------
    endpoint : str
        The platform endpoint, e.g. `https://api.example.com`.
    domain : str
        The email domain, e.g. `example.com`.

    Returns
    -------
    str or None
        The identity provider's name, or `None` when the domain has no SSO enabled.

    Raises
    ------
    InvalidError
        If `endpoint` is `http` but not on this machine, or is not a URL.
    StatusError
        If the platform answers with an error status, as for the other errors of the transport (see `Client`).

    Examples
    --------
    >>> from fico_sdk import auth
    >>> provider = auth.sso_provider(endpoint="https://api.example.com", domain="example.com")  # doctest: +SKIP
    """
    return _core.auth_sso_provider(endpoint, domain)


def login_profiles(
    profile: str | None = None,
    home: str | os.PathLike[str] | None = None,
    force: bool = False,
    on_login: Callable[[PendingLogin], object] | None = None,
) -> list[SessionLogin]:
    """
    Log in the PKCE session of the profile `profile`, or the sessions of every PKCE profile, in the FICO home.

    Profiles that share a session log in once. The sessions are those of `sessions`: the default profile's first.
    Each one logs in on its own, one after the other, and `on_login` gets each `PendingLogin` to show or open its
    authorization URL, on the calling thread; the call then waits for the browser. A session whose endpoint has no
    OIDC settings is a `SessionLoginSkipped`, and one that fails is a `SessionLoginFailed`; neither stops the others.
    An exception that `on_login` raises stops the call, and is raised from it.

    Parameters
    ----------
    profile : str, optional
        The profile whose session to log in. When `None`, the sessions of every PKCE profile.
    home : str or os.PathLike, optional
        The FICO home. When `None`, `fico_sdk.config.home_dir()`.
    force : bool, default=False
        Whether each login goes through the identity provider's logout first, so the browser starts a fresh session.
    on_login : callable, optional
        Called with each session's `PendingLogin`, to show or open its `authorization_url`. When `None`, each login
        waits for a browser that nobody showed the URL to, until `BROWSER_TIMEOUT`.

    Returns
    -------
    list of SessionLogin
        One result per session, in that order. Empty when there is no PKCE profile.

    Raises
    ------
    NotFoundError
        If `profile` does not exist.
    ProfileError
        With `NOT_PKCE`, if `profile` is not a PKCE profile.
    InvalidError
        For the other rules of `sessions`, and if `config.yaml` is not a valid configuration.
    IoError
        If `config.yaml` can't be read.

    See Also
    --------
    login : Start one session's login, and complete it yourself.

    Examples
    --------
    >>> import webbrowser
    >>> from fico_sdk import auth
    >>> results = auth.login_profiles(
    ...     profile="work",
    ...     on_login=lambda login: webbrowser.open(login.authorization_url),
    ... )  # doctest: +SKIP
    """
    data, errors = _core.auth_login_profiles(home, profile, force, _login_callback(on_login))
    return _with_errors(list[SessionLogin], data, errors)


def logout_profiles(profile: str | None = None, home: str | os.PathLike[str] | None = None) -> list[SessionLogout]:
    """
    Log out the PKCE session of the profile `profile`, or the sessions of every PKCE profile, in the FICO home.

    It deletes their tokens, as `logout` does. Profiles that share a session are logged out together. A session whose
    tokens can't be deleted is a `SessionLogoutFailed`, and does not stop the others.

    Parameters
    ----------
    profile : str, optional
        The profile whose session to log out. When `None`, the sessions of every PKCE profile.
    home : str or os.PathLike, optional
        The FICO home. When `None`, `fico_sdk.config.home_dir()`.

    Returns
    -------
    list of SessionLogout
        One result per session, sorted by session name. Empty when there is no PKCE profile.

    Raises
    ------
    NotFoundError
        If `profile` does not exist.
    ProfileError
        With `NOT_PKCE`, if `profile` is not a PKCE profile.
    InvalidError
        For the other rules of `sessions`, and if `config.yaml` is not a valid configuration.
    IoError
        If `config.yaml` can't be read.

    Examples
    --------
    >>> import tempfile
    >>> from fico_sdk import auth
    >>> with tempfile.TemporaryDirectory() as home:
    ...     auth.logout_profiles(home=home)
    []
    """
    data, errors = _core.auth_logout_profiles(home, profile)
    return _with_errors(list[SessionLogout], data, errors)
