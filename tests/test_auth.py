"""`fico_sdk.auth` and the PKCE path of `config.create_profile`, in a temporary FICO home.

The mock server plays the identity provider and the platform, and `urllib` plays the browser, as in the Rust SDK's own
tests. Those cover the rules of logins, tokens and sessions, so these check the wiring: every function reaches Rust and
comes back, the login callback runs on the caller's thread, the errors keep their classes, and nothing shows a token.
"""

import base64
import hashlib
import json
import subprocess
import sys
import threading
import time
import urllib.request
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest
from pydantic import SecretStr

from fico_sdk import (
    Client,
    InvalidError,
    IoError,
    LoginError,
    NotFoundError,
    NotLoggedInError,
    ProfileError,
    WaitError,
    _core,
    auth,
    config,
)
from fico_sdk.auth import (
    LoggedIn,
    PendingLogin,
    Session,
    SessionLoggedIn,
    SessionLoggedOut,
    SessionLoginFailed,
    SessionLoginSkipped,
    SessionLogoutFailed,
    Team,
)
from fico_sdk.config import ApiKeyProfile, Config, EndpointOidc, Env, PkceProfile, SessionUsed
from fico_sdk.decision import Platform
from fico_sdk.errors import ProfileProblemKind
from mock_server import MockServer, Request, Response

CLIENT_ID = "client-1"
"""The OAuth2 client ID of the tests' identity provider."""

TEAMS = [{"id": "team-1", "name": "Routing", "role": "admin"}, {"id": "team-2", "name": "Scheduling"}]
"""The teams that the platform lists for the user who logged in."""

BROWSER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
"""The browser: it reaches the login's loopback callback directly, never through a proxy."""


@pytest.fixture(autouse=True)
def no_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Clear the variables that `Env.from_process` reads, so that the caller's environment never reaches a test."""
    for name in (config.PROFILE_ENV, config.ENDPOINT_ENV, config.API_KEY_ENV):
        monkeypatch.delenv(name, raising=False)
    yield


def base64url(data: bytes) -> str:
    """Return `data` in base64url, without padding."""
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def id_token(expires_in: int) -> str:
    """Return an ID token for `CLIENT_ID` that expires in `expires_in` seconds, as an unsigned JWT."""
    header = base64url(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    claims = {"aud": CLIENT_ID, "exp": int(time.time()) + expires_in, "sub": "ada"}
    return f"{header}.{base64url(json.dumps(claims).encode())}.signature"


def discovery(url: str) -> Response:
    """Return the OIDC discovery document of an identity provider at `url`."""
    return Response.json(
        {
            "issuer": url,
            "authorization_endpoint": f"{url}/oauth2/authorize",
            "token_endpoint": f"{url}/oauth2/token",
            "end_session_endpoint": f"{url}/logout",
        }
    )


def token_response(token: str, refresh_token: str = "refresh-1") -> Response:
    """Return the identity provider's tokens, with the ID token `token`, that expire in an hour."""
    return Response.json(
        {
            "access_token": "access-1",
            "id_token": token,
            "refresh_token": refresh_token,
            "token_type": "Bearer",
            "expires_in": 3600,
        }
    )


def oidc(server: MockServer) -> EndpointOidc:
    """Return the OIDC settings of `server` as the identity provider, with a free callback port."""
    return EndpointOidc(
        oidc_discovery_url=f"{server.url}/.well-known/openid-configuration", client_id=CLIENT_ID, callback_port=0
    )


def work_config(server: MockServer, team_id: str | None = None, sso_domain: str | None = None) -> Config:
    """Return a configuration whose profile `work` logs in to session `work` on `server`, its identity provider."""
    settings = Config()
    settings.set_endpoint_oidc(endpoint=server.url, oidc=oidc(server))
    settings.set_profile(
        name="work",
        profile=PkceProfile(endpoint=server.url, auth_session="work", team_id=team_id, sso_domain=sso_domain),
    )
    return settings


def work_session(server: MockServer, sso_domain: str | None = None) -> Session:
    """Return the session `work` of `work_config(server)`."""
    (session,) = auth.sessions(config=work_config(server, sso_domain=sso_domain))
    return session


def query(url: str) -> dict[str, str]:
    """Return the query parameters of `url`."""
    return {name: values[0] for name, values in parse_qs(urlsplit(url).query).items()}


def form(request: Request) -> dict[str, str]:
    """Return the form fields of `request`'s body."""
    return {name: values[0] for name, values in parse_qs(request.body.decode()).items()}


def browser(login: PendingLogin, **params: str) -> int:
    """
    Send the browser back to `login`'s callback, as the identity provider does after the login.

    Without `params`, it sends the code `code-1` and the login's state. Returns the status of the callback's page.
    """
    params = params or {"code": "code-1", "state": query(login.authorization_url)["state"]}
    with BROWSER.open(f"{login.redirect_uri}/?{urlencode(params)}", timeout=10) as page:
        status: int = page.status
        return status


def tokens_path(home: Path, session: str = "work") -> Path:
    """Return the path of the token file of `session` in `home`."""
    return home / "auth" / session / "tokens.json"


def stored(home: Path) -> dict[str, Any] | None:
    """Return the stored tokens of session `work`, or `None` if it has none."""
    path = tokens_path(home)
    if not path.exists():
        return None
    tokens: dict[str, Any] = json.loads(path.read_text())
    return tokens


def logged_in(home: Path, server: MockServer, expires_in: int) -> str:
    """
    Store tokens for session `work` on `server`, as a login would, whose access token expires in `expires_in` seconds.

    The ID token stays valid for an hour longer. Returns it.
    """
    token = id_token(max(expires_in, 1) + 3600)
    expires_at = datetime.fromtimestamp(time.time() + expires_in, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    path = tokens_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    tokens = {
        "endpoint": server.url,
        "token_type": "Bearer",
        "access_token": "access-0",
        "id_token": token,
        "refresh_token": "refresh-0",
        "expires_at": expires_at,
    }
    path.write_text(json.dumps(tokens))
    return token


# Sessions


def test_sessions_group_profiles_by_session_with_the_default_first() -> None:
    settings = Config()
    endpoint, other = "https://api.example.com", "https://other.example.com"
    discovery_url = "https://id.example.com/.well-known/openid-configuration"
    settings.set_endpoint_oidc(endpoint=endpoint, oidc=EndpointOidc(oidc_discovery_url=discovery_url, client_id="c"))
    settings.set_profile(name="beta", profile=PkceProfile(endpoint=endpoint, auth_session="work"))
    settings.set_profile(
        name="alpha", profile=PkceProfile(endpoint=endpoint, auth_session="work", sso_domain="example.com")
    )
    settings.set_profile(name="ci", profile=ApiKeyProfile(endpoint=endpoint, api_key=SecretStr("test-key-5a7b9c1d")))
    settings.set_profile(name="solo", profile=PkceProfile(endpoint=other, auth_session="solo"), make_default=True)

    solo, work = auth.sessions(config=settings)
    assert solo == Session(session="solo", endpoint=other, profiles=["solo"])
    assert (work.session, work.endpoint, work.profiles, work.sso_domain) == (
        "work",
        endpoint,
        ["alpha", "beta"],
        "example.com",
    )
    assert work.oidc is not None and work.oidc.client_id == "c"
    # The Rust SDK's JSON of a session has no OIDC settings.
    assert work.to_dict() == {
        "session": "work",
        "endpoint": endpoint,
        "profiles": ["alpha", "beta"],
        "sso_domain": "example.com",
    }

    (beta,) = auth.sessions(config=settings, profile="beta")
    assert beta.profiles == ["beta"]
    with pytest.raises(NotFoundError):
        auth.sessions(config=settings, profile="missing")
    with pytest.raises(ProfileError) as caught:
        auth.sessions(config=settings, profile="ci")
    assert caught.value.problem.kind == ProfileProblemKind.NOT_PKCE
    assert auth.sessions(config=Config()) == []


# The login


def test_logs_in_through_the_browser(server: MockServer, home: Path, capfd: pytest.CaptureFixture[str]) -> None:
    token = id_token(3600)
    server.respond(discovery(server.url), token_response(token))
    session = work_session(server)

    login = auth.login(session=session, home=home)
    url = login.authorization_url
    assert url.startswith(f"{server.url}/oauth2/authorize?")
    params = query(url)
    assert (params["response_type"], params["client_id"], params["scope"]) == ("code", CLIENT_ID, auth.SCOPES)
    assert params["code_challenge_method"] == "S256"
    assert params["redirect_uri"] == login.redirect_uri
    assert login.redirect_uri.startswith("http://127.0.0.1:")
    assert "identity_provider" not in params
    assert not login.sso_lookup_failed
    assert login.session == session
    # The URL holds the login's state, which its `repr()` never shows.
    assert repr(login) == f"PendingLogin(session='work', redirect_uri={login.redirect_uri!r}, sso_lookup_failed=False)"

    assert browser(login) == 200
    result = login.complete()
    assert (result.session, result.endpoint, result.profiles) == ("work", server.url, ["work"])
    assert result.expires_at.tzinfo is not None

    # The exchange sends the verifier of the challenge, which the URL never holds.
    discovered, exchange = server.requests
    assert (discovered.method, discovered.path) == ("GET", "/.well-known/openid-configuration")
    assert (exchange.method, exchange.path) == ("POST", "/oauth2/token")
    fields = form(exchange)
    assert (fields["grant_type"], fields["client_id"], fields["code"]) == ("authorization_code", CLIENT_ID, "code-1")
    assert fields["redirect_uri"] == login.redirect_uri
    verifier = fields["code_verifier"]
    assert base64url(hashlib.sha256(verifier.encode()).digest()) == params["code_challenge"]
    assert verifier not in url

    tokens = stored(home)
    assert tokens is not None
    assert (tokens["id_token"], tokens["endpoint"]) == (token, server.url)
    assert capfd.readouterr() == ("", "")

    # A login completes once.
    with pytest.raises(RuntimeError, match="completed already"):
        login.complete()
    with pytest.raises(RuntimeError, match="completed already"):
        login.with_timeout(timeout=1)


def test_a_login_gives_up_without_a_callback(server: MockServer, home: Path) -> None:
    server.respond(discovery(server.url), discovery(server.url))
    login = auth.login(session=work_session(server), home=home)
    assert login.with_timeout(timeout=0.05) is login
    with pytest.raises(WaitError):
        login.complete()
    with pytest.raises(ValueError, match="timeout"):
        auth.login(session=work_session(server), home=home).with_timeout(timeout=-1)


def test_a_login_rejects_a_callback_with_an_error(server: MockServer, home: Path) -> None:
    server.respond(discovery(server.url))
    login = auth.login(session=work_session(server), home=home)
    browser(login, error="access_denied", error_description="no")
    with pytest.raises(LoginError, match="access_denied"):
        login.complete()
    assert len(server.requests) == 1
    assert stored(home) is None


def test_a_forced_login_goes_through_the_logout_endpoint(server: MockServer, home: Path) -> None:
    server.respond(discovery(server.url))
    login = auth.login(session=work_session(server), force=True, home=home)
    assert login.authorization_url.startswith(f"{server.url}/logout?")
    assert query(login.authorization_url)["client_id"] == CLIENT_ID


def test_a_login_goes_through_the_sso_provider_of_the_domain(server: MockServer, home: Path) -> None:
    server.respond(discovery(server.url), Response.json({"enabled": True, "domain_identifier": "AcmeOkta"}))
    login = auth.login(session=work_session(server, sso_domain="acme.com"), home=home)
    assert query(login.authorization_url)["identity_provider"] == "AcmeOkta"
    assert not login.sso_lookup_failed
    lookup = server.requests[1]
    assert (lookup.path, lookup.query) == ("/v1/enterprise/sso/domain", {"domain": ["acme.com"]})

    server.respond(discovery(server.url), Response(404))
    login = auth.login(session=work_session(server, sso_domain="acme.com"), home=home)
    assert login.sso_lookup_failed
    assert "identity_provider" not in query(login.authorization_url)


def test_a_login_needs_the_oidc_settings_of_the_endpoint(server: MockServer, home: Path) -> None:
    with pytest.raises(InvalidError, match="OIDC"):
        auth.login(session=Session(session="work", endpoint=server.url, profiles=["work"]), home=home)
    assert server.requests == []


def test_pending_logins_are_built_by_login_only() -> None:
    with pytest.raises(TypeError, match="auth.login"):
        PendingLogin()


# Logging in and out profiles


def test_login_profiles_hands_the_login_to_on_login(server: MockServer, home: Path) -> None:
    token = id_token(3600)
    server.respond(discovery(server.url), token_response(token))
    work_config(server).save(home=home)
    shown: list[tuple[PendingLogin, int]] = []

    def on_login(login: PendingLogin) -> None:
        shown.append((login, threading.get_ident()))
        assert browser(login) == 200

    (result,) = auth.login_profiles(on_login=on_login)
    assert isinstance(result, SessionLoggedIn)
    assert (result.logged_in.session, result.logged_in.profiles) == ("work", ["work"])
    tokens = stored(home)
    assert tokens is not None and tokens["id_token"] == token

    # The callback runs on the calling thread, with a login that the call completes.
    ((login, thread),) = shown
    assert thread == threading.get_ident()
    assert login.session.profiles == ["work"]
    with pytest.raises(RuntimeError, match="on_login"):
        login.complete()
    with pytest.raises(RuntimeError, match="on_login"):
        login.with_timeout(timeout=1)


def test_login_profiles_reports_failed_and_skipped_sessions(server: MockServer, home: Path) -> None:
    server.respond(discovery(server.url))
    settings = work_config(server)
    # An endpoint without OIDC settings, so its session is skipped.
    settings.set_profile(name="other", profile=PkceProfile(endpoint="http://127.0.0.1:9", auth_session="other"))
    settings.save(home=home)

    def on_login(login: PendingLogin) -> None:
        browser(login, error="access_denied", error_description="no")

    failed, skipped = auth.login_profiles(home=home, on_login=on_login)
    assert isinstance(failed, SessionLoginFailed)
    assert failed.session.session == "work"
    assert isinstance(failed.error, LoginError)
    assert failed.to_dict()["error"] == str(failed.error)
    assert isinstance(skipped, SessionLoginSkipped)
    assert skipped.session.profiles == ["other"]
    assert skipped.session.oidc is None


def test_an_exception_in_on_login_stops_the_login(server: MockServer, home: Path) -> None:
    server.respond(discovery(server.url))
    work_config(server).save(home=home)

    class Stop(Exception):
        pass

    def on_login(login: PendingLogin) -> None:
        raise Stop

    started = time.monotonic()
    with pytest.raises(Stop):
        auth.login_profiles(profile="work", home=home, on_login=on_login)
    assert time.monotonic() - started < auth.BROWSER_TIMEOUT
    assert stored(home) is None


def test_login_profiles_checks_the_profile(home: Path) -> None:
    config.create_profile(name="ci", api_key="test-key-5a7b9c1d", endpoint="api.example.com")
    with pytest.raises(ProfileError):
        auth.login_profiles(profile="ci")
    with pytest.raises(NotFoundError):
        auth.logout_profiles(profile="missing")
    assert auth.login_profiles(home=home / "empty") == []


def test_logs_out_sessions(server: MockServer, home: Path) -> None:
    work_config(server).save(home=home)
    logged_in(home, server, expires_in=3600)
    assert auth.logout(session="WORK", home=home)
    assert not tokens_path(home).exists()
    assert not auth.logout(session="work")
    with pytest.raises(InvalidError):
        auth.logout(session="../work", home=home)

    logged_in(home, server, expires_in=3600)
    (result,) = auth.logout_profiles(home=home)
    assert isinstance(result, SessionLoggedOut)
    assert (result.session.session, result.had_tokens) == ("work", True)
    assert result.to_dict() == {
        "outcome": "logged_out",
        "session": {"session": "work", "endpoint": server.url, "profiles": ["work"]},
        "had_tokens": True,
    }
    (again,) = auth.logout_profiles(profile="work", home=home)
    assert isinstance(again, SessionLoggedOut) and not again.had_tokens

    # Tokens that can't be deleted fail their session only.
    tokens_path(home).mkdir(parents=True)
    (failed,) = auth.logout_profiles(home=home)
    assert isinstance(failed, SessionLogoutFailed)
    assert isinstance(failed.error, IoError)


# Tokens


def test_ensure_token_refreshes_tokens_that_expire_soon(server: MockServer, home: Path) -> None:
    logged_in(home, server, expires_in=10)
    token = id_token(3600)
    server.respond(discovery(server.url), token_response(token, refresh_token="refresh-2"))
    session = work_session(server)

    assert auth.ensure_token(session=session, home=home) == token
    refresh = form(server.requests[1])
    assert (refresh["grant_type"], refresh["client_id"], refresh["refresh_token"]) == (
        "refresh_token",
        CLIENT_ID,
        "refresh-0",
    )
    tokens = stored(home)
    assert tokens is not None and (tokens["id_token"], tokens["refresh_token"]) == (token, "refresh-2")

    # Fresh tokens need no request.
    assert auth.ensure_token(session=session) == token
    assert len(server.requests) == 2


def test_a_session_without_tokens_is_not_logged_in(server: MockServer, home: Path) -> None:
    with pytest.raises(NotLoggedInError) as caught:
        auth.ensure_token(session=work_session(server), home=home)
    assert caught.value.session == "work"
    assert server.requests == []


def test_a_logged_in_pkce_profile_sends_its_token_and_team(server: MockServer, home: Path) -> None:
    work_config(server, team_id="team-1").save(home=home)
    token = logged_in(home, server, expires_in=3600)
    platform = Platform.from_profile(env=Env())
    server.respond(Response.json({"items": []}))
    assert json.loads(_core.platform_list_workspaces(platform._inner)) == []
    headers = server.requests[-1].headers
    assert headers["authorization"] == f"Bearer {token}"
    assert headers[config.ACCOUNT_HEADER.lower()] == "team-1"
    assert token not in repr(platform)


# Teams and SSO


def test_lists_and_resolves_teams(server: MockServer) -> None:
    server.respond(Response.json(TEAMS))
    teams = auth.list_teams(client=Client(base_url=server.url, bearer_token="test-token-6f1c2d"))
    assert teams == [Team(team_id="team-1", name="Routing", role="admin"), Team(team_id="team-2", name="Scheduling")]
    (request,) = server.requests
    assert (request.method, request.path) == ("GET", "/v1/internal/me/organization")
    assert request.headers["authorization"] == "Bearer test-token-6f1c2d"

    assert auth.resolve_team(teams=teams, name=" routing ").team_id == "team-1"
    assert auth.resolve_team(teams=tuple(teams), name="SCHEDULING").team_id == "team-2"
    with pytest.raises(InvalidError, match="the teams are: `Routing`, `Scheduling`"):
        auth.resolve_team(teams=teams, name="billing")
    with pytest.raises(InvalidError, match="the teams are: none"):
        auth.resolve_team(teams=[], name="billing")


def test_reads_the_sso_provider_of_a_domain(server: MockServer) -> None:
    server.respond(
        Response.json({"enabled": True, "domain_identifier": "AcmeOkta"}),
        Response.json({"enabled": False, "domain_identifier": "AcmeOkta"}),
    )
    assert auth.sso_provider(endpoint=server.url, domain=" acme.com ") == "AcmeOkta"
    assert auth.sso_provider(endpoint=server.url, domain="acme.com") is None
    first = server.requests[0]
    assert (first.path, first.query) == ("/v1/enterprise/sso/domain", {"domain": ["acme.com"]})
    assert "authorization" not in first.headers
    with pytest.raises(InvalidError):
        auth.sso_provider(endpoint="http://api.example.com", domain="acme.com")


# The PKCE path of config.create_profile


def test_create_profile_logs_in_then_needs_a_team(server: MockServer, home: Path) -> None:
    token = id_token(3600)
    server.respond(discovery(server.url), token_response(token), Response.json(TEAMS))
    # The endpoint's OIDC settings, with a free callback port, which `create_profile` keeps.
    stored_oidc = Config()
    stored_oidc.set_endpoint_oidc(endpoint=server.url, oidc=oidc(server))
    stored_oidc.save(home=home)
    shown: list[PendingLogin] = []

    def on_login(login: PendingLogin) -> None:
        shown.append(login)
        assert browser(login) == 200

    with pytest.raises(ProfileError) as caught:
        config.create_profile(name="work", endpoint=server.url, auth_session="work", on_login=on_login)
    problem = caught.value.problem
    assert (problem.kind, problem.team, problem.teams) == (ProfileProblemKind.TEAM, None, ["Routing", "Scheduling"])
    assert "the teams are: `Routing`, `Scheduling`" in str(caught.value)
    assert len(shown) == 1
    assert "work" not in Config.load(home=home).profiles
    teams_request = server.requests[2]
    assert (teams_request.path, teams_request.headers["authorization"]) == (
        "/v1/internal/me/organization",
        f"Bearer {token}",
    )

    # The tokens are kept, so the second call does not log in.
    server.respond(Response.json(TEAMS))
    created = config.create_profile(
        name="work", endpoint=server.url, auth_session="work", team="scheduling", on_login=on_login
    )
    assert len(shown) == 1
    assert created.team == Team(team_id="team-2", name="Scheduling")
    assert created.session == SessionUsed(session="work", endpoint=server.url, logged_in=False)
    assert not created.oidc_overridden
    profile = config.get_profile(name="work", home=home).profile
    assert isinstance(profile, PkceProfile)
    assert (profile.team_id, profile.auth_session) == ("team-2", "work")


def test_create_profile_of_a_pkce_profile_needs_oidc_settings(server: MockServer, home: Path) -> None:
    with pytest.raises(ProfileError) as caught:
        config.create_profile(name="work", endpoint=server.url, auth_session="work")
    assert caught.value.problem.kind == ProfileProblemKind.NO_OIDC
    assert server.requests == []


def test_create_profile_with_an_api_key_takes_no_pkce_parameter(home: Path) -> None:
    with pytest.raises(ValueError, match="`auth_session`, `team`"):
        config.create_profile(name="dev", api_key="test-key-5a7b9c1d", auth_session="work", team="Routing")
    assert not (home / "config.yaml").exists()


# Models and modules


def test_session_results_read_their_outcome() -> None:
    session = {"session": "work", "endpoint": "https://api.example.com", "profiles": ["work"]}
    logged_in = {**session, "expires_at": "2026-01-02T03:04:05Z"}
    assert LoggedIn.from_dict(logged_in).to_dict() == logged_in
    result = SessionLoggedIn.from_dict({"outcome": "logged_in", "logged_in": logged_in})
    assert result.to_dict() == {"outcome": "logged_in", "logged_in": logged_in}
    assert SessionLoginSkipped.from_dict({"outcome": "skipped", "session": session}).session == Session.from_dict(
        session
    )


@pytest.mark.parametrize("first", ["fico_sdk.auth", "fico_sdk.config"])
def test_auth_and_config_import_in_either_order(first: str) -> None:
    code = f"import {first}; from fico_sdk import auth, config; assert config.ProfileCreated.model_fields['team']"
    subprocess.run([sys.executable, "-c", code], check=True)
