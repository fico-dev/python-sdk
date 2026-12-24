"""`fico_sdk.config` and `Platform.from_profile`, in a temporary FICO home.

The Rust SDK's own tests cover the rules of profiles and their resolution, so these check the wiring: every function,
method and type reaches Rust and comes back, the errors keep their classes, and no `repr()` shows an API key.
"""

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from pydantic import BaseModel, SecretStr, ValidationError

import fico_sdk
from fico_sdk import InvalidError, IoError, NotFoundError, NotLoggedInError, ProfileError, _core, config
from fico_sdk.auth import Team
from fico_sdk.config import (
    ApiKeyProfile,
    Config,
    Credential,
    CredentialKind,
    EndpointOidc,
    Env,
    EnvOverride,
    EnvOverrideKind,
    NamedProfile,
    PkceProfile,
    ProfileCreated,
    ProfileDeleted,
    ProfileSet,
    Resolved,
    UnusedSession,
)
from fico_sdk.decision import Platform
from fico_sdk.errors import ProfileProblemKind
from mock_server import MockServer, Response

API_KEY = "test-key-5a7b9c1d"
"""The API key of the profiles that the tests create."""

OTHER_KEY = "test-key-0e2f4a6b"
"""Another API key, as `FICO_API_KEY`."""

OIDC = EndpointOidc(oidc_discovery_url="https://id.example.com", client_id="client-123")
"""The OIDC settings of the tests' PKCE profiles' endpoint."""

OIDC_URL = "https://id.example.com/.well-known/openid-configuration"
"""The discovery URL of `OIDC`, as `Config.set_endpoint_oidc` stores it."""


@pytest.fixture(autouse=True)
def no_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Clear the variables that `Env.from_process` reads, so that the caller's environment never reaches a test."""
    for name in (config.PROFILE_ENV, config.ENDPOINT_ENV, config.API_KEY_ENV):
        monkeypatch.delenv(name, raising=False)
    yield


def api_key_of(profile: object) -> str:
    """Return the API key of `profile`, an `ApiKeyProfile`."""
    assert isinstance(profile, ApiKeyProfile)
    return profile.api_key.get_secret_value()


def write_tokens(home: Path, session: str) -> Path:
    """Write a placeholder tokens file of `session` into `home`, which a logout deletes, and return its path."""
    tokens = home / "auth" / session / "tokens.json"
    tokens.parent.mkdir(parents=True)
    tokens.write_text("{}")
    return tokens


def pkce_config() -> Config:
    """Return a configuration with the PKCE profile `work`, on `api.example.com`, and that endpoint's OIDC settings."""
    pkce = Config()
    pkce.set_endpoint_oidc(endpoint="api.example.com", oidc=OIDC)
    pkce.set_profile(name="work", profile=PkceProfile(endpoint="api.example.com", auth_session="work"))
    return pkce


# Constants and the FICO home


def test_the_constants_are_the_rust_sdk_s() -> None:
    assert config.HOME_ENV == "FICO_HOME"
    assert config.PROFILE_ENV == "FICO_PROFILE"
    assert config.ENDPOINT_ENV == "FICO_ENDPOINT"
    assert config.API_KEY_ENV == "FICO_API_KEY"
    assert config.DEFAULT_SESSION == "default"
    assert config.ACCOUNT_HEADER == _core.ACCOUNT_HEADER != ""
    assert config.DEFAULT_ENDPOINT is None or config.DEFAULT_ENDPOINT.startswith("https://")


def test_the_home_is_fico_home(home: Path) -> None:
    assert config.home_dir() == home
    assert Config.path() == home / "config.yaml"
    assert Config.path(home="/srv/fico") == Path("/srv/fico") / "config.yaml"


def test_a_blank_fico_home_is_in_the_user_s_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("FICO_HOME", " ")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert config.home_dir() == tmp_path / ".fico"


# Env


def test_env_reads_the_process_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FICO_PROFILE", "ci")
    monkeypatch.setenv("FICO_ENDPOINT", " ")
    monkeypatch.setenv("FICO_API_KEY", API_KEY)
    assert Env.from_process() == Env(profile="ci", endpoint=None, api_key=SecretStr(API_KEY))
    monkeypatch.delenv("FICO_PROFILE")
    monkeypatch.delenv("FICO_API_KEY")
    assert Env.from_process() == Env()


# create_profile, get_profile, list_profiles and delete_profile


def test_create_profile_saves_an_api_key_profile(home: Path) -> None:
    created = config.create_profile(name=" dev ", api_key=f" {API_KEY} ", endpoint="API.example.com/", home=home)
    assert created.profile == NamedProfile(
        name="dev",
        profile=ApiKeyProfile(endpoint="https://api.example.com", api_key=SecretStr(config.mask_api_key(API_KEY))),
        default=True,
    )
    assert (created.oidc_overridden, created.session, created.team, created.stale_session) == (False, None, None, None)
    saved = Config.load(home=home)
    assert saved.default_profile == "dev"
    assert api_key_of(saved.profiles["dev"]) == API_KEY


def test_create_profile_uses_the_default_home(home: Path) -> None:
    config.create_profile(name="dev", api_key=API_KEY)
    assert (home / "config.yaml").is_file()
    assert config.get_profile(name="dev").name == "dev"


def test_create_profile_makes_the_first_profile_or_the_one_asked_the_default(home: Path) -> None:
    config.create_profile(name="a", api_key=API_KEY, home=home)
    assert not config.create_profile(name="b", api_key=API_KEY, home=home).profile.default
    assert config.create_profile(name="c", api_key=API_KEY, make_default=True, home=home).profile.default
    assert Config.load(home=home).default_profile == "c"


def test_create_profile_rejects_a_bad_api_key_before_any_change(home: Path) -> None:
    with pytest.raises(InvalidError, match="control characters") as caught:
        config.create_profile(name="dev", api_key="test\nkey", home=home)
    assert "test\nkey" not in str(caught.value)
    with pytest.raises(InvalidError, match="must not be empty"):
        config.create_profile(name="dev", api_key=" ", home=home)
    assert not (home / "config.yaml").exists()


def test_create_profile_over_a_pkce_profile_deletes_its_session_s_tokens(home: Path) -> None:
    pkce_config().save(home=home)
    tokens = write_tokens(home, "work")
    created = config.create_profile(name="work", api_key=API_KEY, home=home)
    assert created.stale_session == UnusedSession(session="work", deleted=True)
    assert not tokens.exists()


def test_get_profile_masks_the_api_key(home: Path) -> None:
    config.create_profile(name="dev", api_key=API_KEY, endpoint="api.example.com", home=home)
    profile = config.get_profile(name=" dev ", home=home)
    assert profile.name == "dev"
    assert profile.default
    assert api_key_of(profile.profile) == config.mask_api_key(API_KEY)


def test_get_profile_of_a_missing_profile_is_a_not_found_error(home: Path) -> None:
    with pytest.raises(NotFoundError) as caught:
        config.get_profile(name="missing", home=home)
    assert (caught.value.kind, caught.value.id) == ("profile", "missing")


def test_list_profiles_puts_the_default_first_and_masks_the_api_keys(home: Path) -> None:
    assert config.list_profiles(home=home) == []
    for name in ("b", "a", "c"):
        config.create_profile(name=name, api_key=API_KEY, make_default=name == "c", home=home)
    pkce = Config.load(home=home)
    pkce.set_profile(name="d", profile=PkceProfile(endpoint="api.example.com", auth_session="work"))
    pkce.save(home=home)
    profiles = config.list_profiles(home=home)
    assert [(profile.name, profile.default) for profile in profiles] == [
        ("c", True),
        ("a", False),
        ("b", False),
        ("d", False),
    ]
    assert {api_key_of(profile.profile) for profile in profiles[:3]} == {config.mask_api_key(API_KEY)}
    assert profiles[3].profile == PkceProfile(endpoint="https://api.example.com", auth_session="work")


def test_delete_profile_sets_the_new_default(home: Path) -> None:
    config.create_profile(name="a", api_key=API_KEY, home=home)
    config.create_profile(name="b", api_key=API_KEY, home=home)
    removed = config.delete_profile(name=" a ", new_default="b", home=home)
    assert (removed.name, removed.new_default, removed.unused_session) == ("a", "b", None)
    assert [profile.name for profile in config.list_profiles(home=home)] == ["b"]
    assert config.delete_profile(name="b", home=home).new_default is None


def test_deleting_the_default_profile_needs_a_new_default(home: Path) -> None:
    config.create_profile(name="a", api_key=API_KEY, home=home)
    config.create_profile(name="b", api_key=API_KEY, home=home)
    with pytest.raises(ProfileError) as caught:
        config.delete_profile(name="a", home=home)
    assert caught.value.profile == "a"
    assert caught.value.problem.kind == ProfileProblemKind.NEW_DEFAULT_NEEDED
    assert caught.value.problem.profiles == ["b"]
    with pytest.raises(NotFoundError):
        config.delete_profile(name="a", new_default="missing", home=home)
    assert len(config.list_profiles(home=home)) == 2


def test_delete_profile_deletes_the_tokens_of_an_unused_session(home: Path) -> None:
    pkce_config().save(home=home)
    tokens = write_tokens(home, "work")
    removed = config.delete_profile(name="work", home=home)
    assert removed.unused_session == UnusedSession(session="work", deleted=True)
    assert not tokens.exists()


def test_a_failure_to_delete_the_tokens_is_data_not_an_error(home: Path) -> None:
    pkce_config().save(home=home)
    # A directory where the tokens file should be, which deleting the file fails on.
    (home / "auth" / "work" / "tokens.json").mkdir(parents=True)
    removed = config.delete_profile(name="work", home=home)
    assert removed.unused_session is not None
    assert removed.unused_session.session == "work"
    assert not removed.unused_session.deleted
    assert isinstance(removed.unused_session.error, IoError)
    assert removed.to_dict()["unused_session"]["error"] == str(removed.unused_session.error)
    assert config.list_profiles(home=home) == []


# Config


def test_config_saves_and_loads_every_field(home: Path) -> None:
    written = pkce_config()
    written.set_profile(name="dev", profile=ApiKeyProfile(api_key=SecretStr(API_KEY)), make_default=True)
    written.save(home=home)
    assert Config.load(home=home) == written
    assert api_key_of(Config.load(home=home).profiles["dev"]) == API_KEY
    assert written.endpoints == {"api.example.com": EndpointOidc(oidc_discovery_url=OIDC_URL, client_id="client-123")}


def test_config_uses_the_default_home(home: Path) -> None:
    assert Config.load() == Config()
    pkce_config().save()
    assert Config.load() == pkce_config()
    assert Config.load(home=home) == pkce_config()


def test_an_invalid_file_is_an_invalid_error_that_names_it(home: Path) -> None:
    (home / "config.yaml").write_text(f"profiles:\n  dev:\n    auth_type: api_key\n    api_key: {API_KEY}\n  bad: 3\n")
    with pytest.raises(InvalidError, match="config.yaml") as caught:
        Config.load(home=home)
    assert API_KEY not in str(caught.value)


def test_set_profile_stores_the_profile_normalized_in_place() -> None:
    settings = Config()
    set_ = settings.set_profile(
        name=" work ",
        profile=PkceProfile(
            endpoint="API.example.com/", auth_session=" Work ", team_id=" team-123 ", sso_domain="ada@example.com"
        ),
    )
    assert set_ == ProfileSet(name="work", stale_session=None)
    assert settings == Config(
        default_profile="work",
        profiles={
            "work": PkceProfile(
                endpoint="https://api.example.com", auth_session="work", team_id="team-123", sso_domain="example.com"
            )
        },
    )
    set_ = settings.set_profile(name="work", profile=ApiKeyProfile(api_key=SecretStr(API_KEY)))
    assert set_ == ProfileSet(name="work", stale_session="work")


def test_set_profile_errors_leave_the_config_unchanged() -> None:
    settings = pkce_config()
    with pytest.raises(ProfileError) as caught:
        settings.set_profile(name="other", profile=PkceProfile(endpoint="api.other.example.com"))
    assert caught.value.problem.kind == ProfileProblemKind.NO_SESSION
    assert caught.value.problem.endpoint == "https://api.other.example.com"
    with pytest.raises(InvalidError, match="session"):
        settings.set_profile(name="other", profile=PkceProfile(endpoint="api.other.example.com", auth_session="work"))
    with pytest.raises(InvalidError, match="endpoint"):
        settings.set_profile(name="other", profile=ApiKeyProfile(endpoint="ftp://x", api_key=SecretStr(API_KEY)))
    assert settings == pkce_config()


def test_delete_profile_changes_the_config_in_place() -> None:
    settings = pkce_config()
    settings.set_profile(name="dev", profile=ApiKeyProfile(api_key=SecretStr(API_KEY)))
    assert settings.delete_profile(name="work", new_default="dev") == ProfileDeleted(
        new_default="dev", unused_session="work"
    )
    assert (settings.default_profile, list(settings.profiles)) == ("dev", ["dev"])
    with pytest.raises(InvalidError):
        settings.delete_profile(name="dev", new_default="dev")
    with pytest.raises(NotFoundError):
        settings.delete_profile(name="missing")


def test_set_endpoint_oidc_says_whether_it_replaced_other_settings() -> None:
    settings = Config()
    assert not settings.set_endpoint_oidc(endpoint="api.example.com", oidc=OIDC.model_copy(update={"callback_port": 0}))
    assert not settings.set_endpoint_oidc(
        endpoint="https://API.example.com/", oidc=OIDC.model_copy(update={"callback_port": 0})
    )
    assert settings.set_endpoint_oidc(endpoint="api.example.com", oidc=OIDC)
    assert settings.endpoints == {"api.example.com": EndpointOidc(oidc_discovery_url=OIDC_URL, client_id="client-123")}
    with pytest.raises(InvalidError, match="client ID"):
        settings.set_endpoint_oidc(endpoint="api.example.com", oidc=OIDC.model_copy(update={"client_id": " "}))


def test_endpoint_oidc_reads_the_stored_settings() -> None:
    settings = pkce_config()
    assert settings.endpoint_oidc(endpoint="https://api.example.com") == EndpointOidc(
        oidc_discovery_url=OIDC_URL, client_id="client-123"
    )
    assert settings.endpoint_oidc(endpoint="api.other.example.com") is None
    assert settings.endpoint_oidc(endpoint="ftp://api.example.com") is None


def test_masked_masks_a_copy() -> None:
    settings = pkce_config()
    settings.set_profile(name="dev", profile=ApiKeyProfile(api_key=SecretStr(API_KEY)))
    masked = settings.masked()
    assert api_key_of(masked.profiles["dev"]) == config.mask_api_key(API_KEY)
    assert masked.profiles["work"] == settings.profiles["work"]
    assert api_key_of(settings.profiles["dev"]) == API_KEY


def test_resolve_uses_the_default_profile() -> None:
    settings = Config()
    settings.set_profile(name="dev", profile=ApiKeyProfile(endpoint="api.example.com", api_key=SecretStr(API_KEY)))
    assert settings.resolve(env=Env()) == Resolved(
        profile="dev",
        endpoint="https://api.example.com",
        credential=Credential(kind=CredentialKind.API_KEY, api_key=SecretStr(API_KEY)),
    )


def test_resolve_applies_and_reports_the_environment_s_overrides() -> None:
    settings = Config()
    settings.set_profile(name="a", profile=ApiKeyProfile(api_key=SecretStr(API_KEY)))
    settings.set_profile(name="b", profile=ApiKeyProfile(endpoint="api.example.com", api_key=SecretStr(API_KEY)))
    env = Env(profile="b", endpoint="api.other.example.com", api_key=SecretStr(OTHER_KEY))
    resolved = settings.resolve(profile="a", env=env)
    assert resolved == Resolved(
        profile="b",
        endpoint="https://api.other.example.com",
        credential=Credential(kind=CredentialKind.API_KEY, api_key=SecretStr(OTHER_KEY)),
        overrides=[
            EnvOverride(kind=EnvOverrideKind.PROFILE, profile="b", given="a"),
            EnvOverride(kind=EnvOverrideKind.ENDPOINT, profile="b"),
            EnvOverride(kind=EnvOverrideKind.API_KEY, profile="b"),
        ],
    )


def test_resolve_of_a_pkce_profile_has_its_session_team_and_oidc() -> None:
    settings = pkce_config()
    settings.set_profile(
        name="work", profile=PkceProfile(endpoint="api.example.com", auth_session="work", team_id="team-123")
    )
    assert settings.resolve(env=Env()) == Resolved(
        profile="work",
        endpoint="https://api.example.com",
        credential=Credential(kind=CredentialKind.SESSION, session="work"),
        team_id="team-123",
        oidc=EndpointOidc(oidc_discovery_url=OIDC_URL, client_id="client-123"),
    )


def test_resolve_without_a_profile_needs_an_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    assert Config().resolve(env=Env()) is None
    assert Config().resolve() is None
    monkeypatch.setenv("FICO_API_KEY", OTHER_KEY)
    monkeypatch.setenv("FICO_ENDPOINT", "api.example.com")
    assert Config().resolve() == Resolved(
        endpoint="https://api.example.com",
        credential=Credential(kind=CredentialKind.API_KEY, api_key=SecretStr(OTHER_KEY)),
    )
    with pytest.raises(NotFoundError):
        Config().resolve(profile="missing", env=Env())


# The module's helpers and types


def test_mask_api_key_and_email_domain() -> None:
    assert config.mask_api_key(api_key="abcd1234wxyz") == "ab****yz"
    assert config.mask_api_key(api_key="abcd") == "****"
    assert config.email_domain(email=" ada@example.com ") == "example.com"
    assert config.email_domain(email="@example.com") == "example.com"
    assert config.email_domain(email=" @ ") is None


def test_reprs_never_show_an_api_key() -> None:
    profile = ApiKeyProfile(api_key=SecretStr(API_KEY))
    settings = Config(profiles={"dev": profile})
    resolved = settings.resolve(profile="dev", env=Env(api_key=SecretStr(OTHER_KEY)))
    for value in (profile, settings, Env(api_key=SecretStr(OTHER_KEY)), resolved):
        assert API_KEY not in repr(value)
        assert OTHER_KEY not in repr(value)


@pytest.mark.parametrize(
    ("model", "data"),
    [
        (ApiKeyProfile, {"api-key": API_KEY}),
        (Env, [("api_key", API_KEY)]),
        (Credential, {"api_key": API_KEY}),
        (Resolved, {"endpoint": "https://api.example.com", "credential": {"api_key": API_KEY}}),
        (Config, {"profiles": {"dev": {"auth_type": "apikey", "api_key": API_KEY}}}),
        (NamedProfile, {"name": "dev", "auth_type": "api_key", "api_key": API_KEY}),
        (
            ProfileCreated,
            {"profile": {"name": "dev", "auth_type": "api_key", "api_key": API_KEY}, "oidc_overridden": False},
        ),
    ],
    ids=lambda value: value.__name__ if isinstance(value, type) else "",
)
def test_validation_errors_never_show_an_api_key(model: type[BaseModel], data: object) -> None:
    # Each error is one whose message would show the input, with the API key, unless the model hides it.
    with pytest.raises(ValidationError) as caught:
        model.model_validate(data)
    assert API_KEY not in str(caught.value)
    assert API_KEY not in repr(caught.value)


def test_assigning_a_string_to_an_api_key_keeps_it_hidden() -> None:
    profile = ApiKeyProfile(api_key=SecretStr(API_KEY))
    profile.api_key = OTHER_KEY  # type: ignore[assignment]
    assert OTHER_KEY not in repr(profile)
    assert profile.to_dict()["api_key"] == OTHER_KEY
    env = Env(api_key=SecretStr(API_KEY))
    env.api_key = OTHER_KEY  # type: ignore[assignment]
    assert OTHER_KEY not in repr(env)
    assert env.to_dict()["api_key"] == OTHER_KEY
    settings = Config()
    settings.profiles = {"dev": {"auth_type": "api_key", "api_key": OTHER_KEY}}  # type: ignore[dict-item]
    assert isinstance(settings.profiles["dev"], ApiKeyProfile)
    assert OTHER_KEY not in repr(settings)
    assert settings.to_dict()["profiles"]["dev"]["api_key"] == OTHER_KEY


def test_models_write_the_real_api_key_for_the_rust_sdk() -> None:
    profile = ApiKeyProfile(api_key=SecretStr(API_KEY))
    assert profile.to_dict() == {"auth_type": "api_key", "api_key": API_KEY}
    assert json.loads(profile.to_json()) == {"auth_type": "api_key", "api_key": API_KEY}
    assert ApiKeyProfile.from_dict(profile.to_dict()) == profile


def test_named_profiles_read_and_write_the_rust_sdk_s_json(home: Path) -> None:
    config.create_profile(name="dev", api_key=API_KEY, endpoint="api.example.com", home=home)
    rust = json.loads(_core.config_get_profile(home, "dev"))
    assert rust == {
        "name": "dev",
        "auth_type": "api_key",
        "endpoint": "https://api.example.com",
        "api_key": config.mask_api_key(API_KEY),
        "default": True,
    }
    named = config.get_profile(name="dev", home=home)
    assert named.to_dict() == rust
    assert NamedProfile.from_dict(rust) == named
    assert NamedProfile.from_dict(named.model_dump()) == named


def test_teams_read_and_write_the_wire_names() -> None:
    team = Team.from_dict({"id": "team-123", "name": "Routing", "role": "admin"})
    assert (team.team_id, team.pending_invite) == ("team-123", False)
    assert team.to_dict() == {"id": "team-123", "name": "Routing", "role": "admin", "pending_invite": False}


# Platform.from_profile


def list_workspaces(platform: Platform, server: MockServer) -> dict[str, str]:
    """List the workspaces through `platform`'s bridge root, and return the request's headers."""
    server.respond(Response.json({"items": []}))
    assert json.loads(_core.platform_list_workspaces(platform._inner)) == []
    return server.requests[-1].headers


def test_from_profile_sends_the_profile_s_api_key_and_the_sdk_s_user_agent(
    server: MockServer, home: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    config.create_profile(name="dev", api_key=API_KEY, endpoint=server.url)
    platform = Platform.from_profile()
    assert isinstance(platform, Platform)
    headers = list_workspaces(platform, server)
    assert headers["authorization"] == f"Bearer {API_KEY}"
    assert headers["user-agent"] == f"fico-sdk-python/{fico_sdk.VERSION} fico-sdk/{fico_sdk.RUST_SDK_VERSION}"
    assert API_KEY not in repr(platform)
    assert capfd.readouterr() == ("", "")


def test_from_profile_takes_the_profile_and_the_home(server: MockServer, home: Path, tmp_path: Path) -> None:
    other = tmp_path / "other-home"
    config.create_profile(name="dev", api_key=API_KEY, endpoint="api.example.com", home=other)
    config.create_profile(name="local", api_key=OTHER_KEY, endpoint=server.url, home=other)
    headers = list_workspaces(Platform.from_profile(profile="local", home=other, env=Env()), server)
    assert headers["authorization"] == f"Bearer {OTHER_KEY}"


def test_from_profile_applies_the_environment(server: MockServer, home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    config.create_profile(name="dev", api_key=API_KEY, endpoint="api.example.com", home=home)
    env = Env(endpoint=server.url, api_key=SecretStr(OTHER_KEY))
    assert list_workspaces(Platform.from_profile(env=env), server)["authorization"] == f"Bearer {OTHER_KEY}"
    monkeypatch.setenv("FICO_ENDPOINT", server.url)
    assert list_workspaces(Platform.from_profile(), server)["authorization"] == f"Bearer {API_KEY}"


def test_from_profile_needs_only_an_api_key(server: MockServer, home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FICO_API_KEY", OTHER_KEY)
    monkeypatch.setenv("FICO_ENDPOINT", server.url)
    assert list_workspaces(Platform.from_profile(), server)["authorization"] == f"Bearer {OTHER_KEY}"
    assert not (home / "config.yaml").exists()


def test_from_profile_without_a_profile_is_an_invalid_error(home: Path) -> None:
    with pytest.raises(InvalidError, match="no profile is configured") as caught:
        Platform.from_profile(env=Env())
    assert "FICO_API_KEY" in caught.value.reason
    assert str(caught.value) == f"invalid argument: {caught.value.reason}"


def test_from_profile_of_a_missing_profile_is_a_not_found_error(home: Path) -> None:
    config.create_profile(name="dev", api_key=API_KEY, home=home)
    with pytest.raises(NotFoundError):
        Platform.from_profile(profile="missing", env=Env())
    with pytest.raises(NotFoundError):
        Platform.from_profile(env=Env(profile="missing"))


def test_from_profile_of_a_pkce_profile_reads_its_session_s_tokens(server: MockServer, home: Path) -> None:
    pkce = Config()
    pkce.set_endpoint_oidc(endpoint=server.url, oidc=OIDC)
    pkce.set_profile(name="work", profile=PkceProfile(endpoint=server.url, auth_session="work", team_id="team-123"))
    pkce.save(home=home)
    platform = Platform.from_profile(env=Env())
    with pytest.raises(NotLoggedInError) as caught:
        _core.platform_list_workspaces(platform._inner)
    assert caught.value.session == "work"
    assert server.requests == []
