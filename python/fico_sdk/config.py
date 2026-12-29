"""
Profiles and `config.yaml`: the file, its profiles, and their resolution into an endpoint and a credential.

The file is `<home>/config.yaml`, where `<home>` is the FICO home (`home_dir`). The FICO CLI, the MCP server and this
SDK share it, so `Config.save` writes it atomically, with mode 0600 on Unix. Changes take no lock: when two processes
change the file at the same time, the last one to save wins. A profile resolves, with the environment, into an endpoint
and a credential (`Config.resolve`). Nothing here prints, and no error quotes an API key.

- `Config`: the contents of `config.yaml`, which `Config.load` reads, `Config.set_profile`, `Config.delete_profile` and
  `Config.set_endpoint_oidc` change, `Config.save` writes and `Config.resolve` resolves.
- `ApiKeyProfile` and `PkceProfile`: the two kinds of profile, which `Profile` joins.
- `EndpointOidc`: the OIDC settings of an endpoint, which a PKCE login on it needs.
- `Env`: the environment variables that `Config.resolve` reads, and `Resolved`, `Credential` and `EnvOverride`: what it
  resolves to.
- `ProfileSet` and `ProfileDeleted`: what `Config.set_profile` and `Config.delete_profile` did.
- `create_profile`, `get_profile`, `list_profiles` and `delete_profile`: whole-call profile management over the FICO
  home, with their results `ProfileCreated`, `NamedProfile`, `ProfileRemoved`, `UnusedSession` and `SessionUsed`.
- `home_dir`, `mask_api_key` and `email_domain`.

`home=None` means `home_dir()` everywhere.

Attributes
----------
DEFAULT_ENDPOINT : str or None
    The default platform endpoint, which profiles without an endpoint use, and which a resolution without a profile
    falls back to. `None` when there is none.
ACCOUNT_HEADER : str
    The header that carries a PKCE profile's team ID.
DEFAULT_SESSION : str
    The session of PKCE profiles that set none.
HOME_ENV : str
    The environment variable with the FICO home, `FICO_HOME`, which `home_dir` reads.
PROFILE_ENV : str
    The environment variable with a profile name, `FICO_PROFILE`, which `Env.from_process` reads.
ENDPOINT_ENV : str
    The environment variable with an endpoint, `FICO_ENDPOINT`, which `Env.from_process` reads.
API_KEY_ENV : str
    The environment variable with an API key, `FICO_API_KEY`, which `Env.from_process` reads.

Examples
--------
>>> from fico_sdk import config
>>> config.mask_api_key(api_key="abcd1234wxyz")
'ab****yz'
"""

import os
from collections.abc import Callable, Mapping
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, Final, Literal, Self, TypeAlias, TypeVar

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)

from fico_sdk import _core
from fico_sdk._convert import _parse, _parse_any
from fico_sdk._models import FicoModel, _Secret
from fico_sdk.errors import FicoError

__all__ = [
    "ACCOUNT_HEADER",
    "API_KEY_ENV",
    "DEFAULT_ENDPOINT",
    "DEFAULT_SESSION",
    "ENDPOINT_ENV",
    "HOME_ENV",
    "PROFILE_ENV",
    "ApiKeyProfile",
    "Config",
    "Credential",
    "CredentialKind",
    "EndpointOidc",
    "Env",
    "EnvOverride",
    "EnvOverrideKind",
    "NamedProfile",
    "PkceProfile",
    "Profile",
    "ProfileCreated",
    "ProfileDeleted",
    "ProfileRemoved",
    "ProfileSet",
    "Resolved",
    "SessionUsed",
    "UnusedSession",
    "create_profile",
    "delete_profile",
    "email_domain",
    "get_profile",
    "home_dir",
    "list_profiles",
    "mask_api_key",
]

DEFAULT_ENDPOINT: Final[str | None] = _core.DEFAULT_ENDPOINT
"""The default platform endpoint, which profiles without an endpoint use. `None` when there is none."""

ACCOUNT_HEADER: Final[str] = _core.ACCOUNT_HEADER
"""The header that carries a PKCE profile's team ID."""

DEFAULT_SESSION: Final[str] = _core.DEFAULT_SESSION
"""The session of PKCE profiles that set none. It belongs to the default endpoint."""

HOME_ENV: Final[str] = _core.HOME_ENV
"""The environment variable with the FICO home, which `home_dir` reads."""

PROFILE_ENV: Final[str] = _core.PROFILE_ENV
"""The environment variable with a profile name, which `Env.from_process` reads."""

ENDPOINT_ENV: Final[str] = _core.ENDPOINT_ENV
"""The environment variable with an endpoint, which `Env.from_process` reads."""

API_KEY_ENV: Final[str] = _core.API_KEY_ENV
"""The environment variable with an API key, which `Env.from_process` reads."""

_ModelT = TypeVar("_ModelT", bound=BaseModel)


_Error: TypeAlias = Annotated[FicoError, PlainSerializer(str, return_type=str)]
"""A `FicoError` held as data, which serializes to its text."""


def _dump(model: BaseModel) -> bytes:
    """Write `model` as JSON bytes for the bridge, with its wire names and without its `None` fields."""
    return model.model_dump_json(by_alias=True, exclude_none=True).encode()


def _parse_with_error(type_: type[_ModelT], data: bytes, error: BaseException | None, key: str) -> _ModelT:
    """
    Read the JSON bytes `data` into `type_`, with `error` as the `error` of its `UnusedSession` under `key`.

    The bridge returns the `UnusedSession`'s error, if deleting the tokens failed, as an exception next to the JSON.
    """
    if error is None:
        return _parse(type_, data)
    fields = _parse_any(data)
    fields[key]["error"] = error
    return type_.model_validate(fields)


class EndpointOidc(FicoModel):
    """
    The OIDC settings of an endpoint, which a PKCE login on it needs.

    You can import `EndpointOidc` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import EndpointOidc
    ```

    Attributes
    ----------
    oidc_discovery_url : str
        URL of the identity provider's OIDC discovery document, ending in `/.well-known/openid-configuration`.
    client_id : str
        The OAuth2 client ID at that identity provider.
    callback_port : int, optional
        The port of the login's loopback callback, `http://127.0.0.1:<port>`. An identity provider accepts only the
        redirect URIs registered for its client, so it is the registered port. `None` means 56734; `0` means any free
        port, for a provider that accepts any loopback port (RFC 8252, section 7.3).

    Examples
    --------
    >>> from fico_sdk.config import EndpointOidc
    >>> oidc = EndpointOidc(oidc_discovery_url="https://id.example.com", client_id="client-123")
    """

    oidc_discovery_url: str
    """URL of the identity provider's OIDC discovery document, ending in `/.well-known/openid-configuration`."""
    client_id: str
    """The OAuth2 client ID at that identity provider."""
    callback_port: Annotated[int, Field(ge=0, le=65535)] | None = None
    """The port of the login's loopback callback: `None` means 56734, and `0` any free port."""


class ApiKeyProfile(FicoModel):
    """
    A profile that authenticates with an API key, sent as `Authorization: Bearer <key>`.

    In `config.yaml`, its `auth_type` is `api_key`. Its `repr()` and validation error messages never show the API key.

    You can import `ApiKeyProfile` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import ApiKeyProfile
    ```

    Attributes
    ----------
    auth_type : str, default="api_key"
        The profile's type, `api_key`.
    endpoint : str, optional
        The platform endpoint, e.g. `https://api.example.com`. `None` means `DEFAULT_ENDPOINT`.
    api_key : pydantic.SecretStr
        The API key. `get_secret_value()` returns it.

    Examples
    --------
    >>> from fico_sdk.config import ApiKeyProfile
    >>> ApiKeyProfile(api_key="key-1234", endpoint="api.example.com")
    ApiKeyProfile(auth_type='api_key', endpoint='api.example.com', api_key=SecretStr('**********'))
    """

    model_config = ConfigDict(hide_input_in_errors=True, validate_assignment=True)

    auth_type: Literal["api_key"] = "api_key"
    """The profile's type, `api_key`."""
    endpoint: str | None = None
    """The platform endpoint, e.g. `https://api.example.com`. `None` means `DEFAULT_ENDPOINT`."""
    api_key: _Secret
    """The API key."""


class PkceProfile(FicoModel):
    """
    A profile that authenticates with a PKCE login, whose tokens belong to its session.

    In `config.yaml`, its `auth_type` is `pkce`.

    You can import `PkceProfile` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import PkceProfile
    ```

    Attributes
    ----------
    auth_type : str, default="pkce"
        The profile's type, `pkce`.
    endpoint : str, optional
        The platform endpoint, e.g. `https://api.example.com`. `None` means `DEFAULT_ENDPOINT`.
    auth_session : str, optional
        The session whose tokens the profile uses: profiles that share a session share one login. `None` means
        `DEFAULT_SESSION`. `Config.set_profile` stores it in lowercase.
    team_id : str, optional
        The team (organization) the profile acts for, sent in the `ACCOUNT_HEADER` header.
    sso_domain : str, optional
        The email domain whose SSO provider the login goes through.

    Examples
    --------
    >>> from fico_sdk.config import PkceProfile
    >>> profile = PkceProfile(endpoint="api.example.com", auth_session="work", team_id="team-123")
    """

    auth_type: Literal["pkce"] = "pkce"
    """The profile's type, `pkce`."""
    endpoint: str | None = None
    """The platform endpoint, e.g. `https://api.example.com`. `None` means `DEFAULT_ENDPOINT`."""
    auth_session: str | None = None
    """The session whose tokens the profile uses. `None` means `DEFAULT_SESSION`."""
    team_id: str | None = None
    """The team (organization) the profile acts for, sent in the `ACCOUNT_HEADER` header."""
    sso_domain: str | None = None
    """The email domain whose SSO provider the login goes through."""


Profile: TypeAlias = Annotated[ApiKeyProfile | PkceProfile, Field(discriminator="auth_type")]
"""A profile: the endpoint to reach and how to authenticate there. Its `auth_type` says which kind it is."""


class ProfileSet(FicoModel):
    """
    What `Config.set_profile` did.

    You can import `ProfileSet` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import ProfileSet
    ```

    Attributes
    ----------
    name : str
        Name of the profile, trimmed.
    stale_session : str, optional
        The profile's previous PKCE session, in lowercase, when no PKCE profile uses it with its previous endpoint
        anymore: after a switch to an API key, to another session, or to another endpoint. Its tokens came from that
        endpoint, so they should be deleted. `None` too when the session's name, edited by hand into the file, is not
        a valid session name.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    """Name of the profile, trimmed."""
    stale_session: str | None = None
    """The profile's previous PKCE session, in lowercase, when no PKCE profile uses it with its previous endpoint."""


class ProfileDeleted(FicoModel):
    """
    What `Config.delete_profile` did.

    You can import `ProfileDeleted` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import ProfileDeleted
    ```

    Attributes
    ----------
    new_default : str, optional
        The default profile after the deletion: unchanged, the `new_default` that was given, or `None` once no profile
        is left.
    unused_session : str, optional
        The session of the deleted PKCE profile, in lowercase, when no other profile uses it, so that its tokens can be
        deleted too. `None` too when the session's name, edited by hand into the file, is not a valid session name.
    """

    model_config = ConfigDict(frozen=True)

    new_default: str | None = None
    """The default profile after the deletion, or `None` once no profile is left."""
    unused_session: str | None = None
    """The session of the deleted PKCE profile, in lowercase, when no other profile uses it."""


class Env(FicoModel):
    """
    The environment variables that `Config.resolve` and `Platform.from_profile` read.

    A plain model, so that callers and tests can set them without the process environment: `Env.from_process()` reads
    them from it. Its `repr()` and validation error messages never show the API key.

    You can import `Env` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import Env
    ```

    Attributes
    ----------
    profile : str, optional
        The profile name (`FICO_PROFILE`), which replaces the profile given.
    endpoint : str, optional
        The endpoint (`FICO_ENDPOINT`), which replaces the profile's.
    api_key : pydantic.SecretStr, optional
        An API key (`FICO_API_KEY`), which replaces the profile's API key or PKCE session.

    Examples
    --------
    >>> from fico_sdk.config import Env
    >>> env = Env(profile="ci", endpoint="api.example.com")
    """

    model_config = ConfigDict(hide_input_in_errors=True, validate_assignment=True)

    profile: str | None = None
    """The profile name (`FICO_PROFILE`), which replaces the profile given."""
    endpoint: str | None = None
    """The endpoint (`FICO_ENDPOINT`), which replaces the profile's."""
    api_key: _Secret | None = None
    """An API key (`FICO_API_KEY`), which replaces the profile's API key or PKCE session."""

    @classmethod
    def from_process(cls) -> Self:
        """
        Read `FICO_PROFILE`, `FICO_ENDPOINT` and `FICO_API_KEY` from the process environment.

        A variable that is empty, blank or not Unicode counts as unset.

        Returns
        -------
        Env
            The environment variables.

        Examples
        --------
        >>> from fico_sdk.config import Env
        >>> env = Env.from_process()
        """
        profile, endpoint, api_key = _core.config_env_from_process()
        return cls.model_validate({"profile": profile, "endpoint": endpoint, "api_key": api_key})


class CredentialKind(StrEnum):
    """
    How a `Credential` authenticates.

    Attributes
    ----------
    API_KEY : str
        An API key, sent as `Authorization: Bearer <key>`.
    SESSION : str
        A PKCE session, by name.
    UNKNOWN : str
        A credential that this version of the SDK doesn't know.
    """

    API_KEY = "api_key"
    """An API key, sent as `Authorization: Bearer <key>`."""
    SESSION = "session"
    """A PKCE session, by name."""
    UNKNOWN = "unknown"
    """A credential that this version of the SDK doesn't know."""


class Credential(FicoModel):
    """
    How a resolved profile authenticates.

    `kind` says which credential it is, and its field is set. Its `repr()` and validation error messages never show the
    API key.

    You can import `Credential` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import Credential
    ```

    Attributes
    ----------
    kind : CredentialKind
        Which credential it is.
    api_key : pydantic.SecretStr, optional
        For `API_KEY`: the API key, sent as `Authorization: Bearer <key>`.
    session : str, optional
        For `SESSION`: the PKCE session's name. Its tokens are in `<home>/auth/<session>/tokens.json`.
    """

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    kind: CredentialKind
    """Which credential it is."""
    api_key: _Secret | None = None
    """For `API_KEY`: the API key."""
    session: str | None = None
    """For `SESSION`: the PKCE session's name."""


class EnvOverrideKind(StrEnum):
    """
    Which environment variable an `EnvOverride` is.

    Attributes
    ----------
    PROFILE : str
        `FICO_PROFILE` replaced a different profile that the caller gave.
    ENDPOINT : str
        `FICO_ENDPOINT` replaced the profile's endpoint.
    API_KEY : str
        `FICO_API_KEY` replaced the profile's API key or its PKCE session.
    UNKNOWN : str
        An override that this version of the SDK doesn't know.
    """

    PROFILE = "profile"
    """`FICO_PROFILE` replaced a different profile that the caller gave."""
    ENDPOINT = "endpoint"
    """`FICO_ENDPOINT` replaced the profile's endpoint."""
    API_KEY = "api_key"
    """`FICO_API_KEY` replaced the profile's API key or its PKCE session."""
    UNKNOWN = "unknown"
    """An override that this version of the SDK doesn't know."""


class EnvOverride(FicoModel):
    """
    An environment variable that replaced a value of the resolved profile.

    `kind` says which variable it is. It names the profile, never a value.

    You can import `EnvOverride` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import EnvOverride
    ```

    Attributes
    ----------
    kind : EnvOverrideKind
        Which environment variable it is.
    profile : str, optional
        Name of the profile: for `PROFILE`, the one that `FICO_PROFILE` selected.
    given : str, optional
        For `PROFILE`: name of the profile that the caller gave.
    """

    model_config = ConfigDict(frozen=True)

    kind: EnvOverrideKind
    """Which environment variable it is."""
    profile: str | None = None
    """Name of the profile: for `PROFILE`, the one that `FICO_PROFILE` selected."""
    given: str | None = None
    """For `PROFILE`: name of the profile that the caller gave."""


class Resolved(FicoModel):
    """
    A resolved profile: the endpoint and the credential to reach the platform with.

    `Config.resolve` returns it. `Platform.from_profile` builds its client from it.

    You can import `Resolved` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import Resolved
    ```

    Attributes
    ----------
    profile : str, optional
        Name of the profile, or `None` when only the environment was used.
    endpoint : str
        The endpoint, normalized, e.g. `https://api.example.com`.
    credential : Credential
        How to authenticate.
    team_id : str, optional
        The team of a PKCE profile, when its session is the credential.
    oidc : EndpointOidc, optional
        The OIDC settings of the endpoint (`Config.endpoint_oidc`), when a PKCE session is the credential: its tokens
        are refreshed there.
    overrides : list of EnvOverride, default=[]
        The environment variables that replaced a value of the profile, so that the caller can warn about them.
    """

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    profile: str | None = None
    """Name of the profile, or `None` when only the environment was used."""
    endpoint: str
    """The endpoint, normalized, e.g. `https://api.example.com`."""
    credential: Credential
    """How to authenticate."""
    team_id: str | None = None
    """The team of a PKCE profile, when its session is the credential."""
    oidc: EndpointOidc | None = None
    """The OIDC settings of the endpoint, when a PKCE session is the credential."""
    overrides: list[EnvOverride] = []
    """The environment variables that replaced a value of the profile, so that the caller can warn about them."""


class Config(FicoModel):
    """
    The contents of `config.yaml`: the profiles, which one is the default, and the OIDC settings of endpoints.

    Read it with `Config.load`, change it with `set_profile`, `delete_profile` and `set_endpoint_oidc`, which change
    it in place, and write it with `save`. Serialized, it is also the JSON that lists the profiles: `masked` hides
    their API keys first. Only the fields below are read and written; others are dropped when the file is saved.

    You can import `Config` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import Config
    ```

    Attributes
    ----------
    default_profile : str, optional
        Name of the default profile. `set_profile` and `delete_profile` keep it naming a profile, and `None` when
        there are none.
    profiles : dict of str to ApiKeyProfile or PkceProfile, default={}
        The profiles, by name. `default` is an ordinary name.
    endpoints : dict of str to EndpointOidc, default={}
        The OIDC settings of endpoints, by endpoint without its scheme, e.g. `api.staging.example.com`. The default
        endpoint's are built in.

    Examples
    --------
    >>> from fico_sdk.config import ApiKeyProfile, Config
    >>> config = Config()
    >>> config.set_profile(name="dev", profile=ApiKeyProfile(api_key="key-1234", endpoint="api.example.com"))
    ProfileSet(name='dev', stale_session=None)
    >>> config.default_profile
    'dev'
    >>> config.profiles["dev"].endpoint
    'https://api.example.com'
    """

    model_config = ConfigDict(hide_input_in_errors=True, validate_assignment=True)

    default_profile: str | None = None
    """Name of the default profile, or `None` when there are no profiles."""
    profiles: dict[str, Profile] = {}
    """The profiles, by name. `default` is an ordinary name."""
    endpoints: dict[str, EndpointOidc] = {}
    """The OIDC settings of endpoints, by endpoint without its scheme, e.g. `api.staging.example.com`."""

    def _assign(self, other: "Config") -> None:
        """Set every field of this configuration to `other`'s, as a Rust `&mut self` method changes it."""
        for name in type(self).model_fields:
            setattr(self, name, getattr(other, name))

    @staticmethod
    def path(home: str | os.PathLike[str] | None = None) -> Path:
        """
        Return the path of `config.yaml` in the FICO home `home`.

        Parameters
        ----------
        home : str or os.PathLike, optional
            The FICO home. When `None`, `home_dir()`.

        Returns
        -------
        pathlib.Path
            The path of `config.yaml`.

        Raises
        ------
        InvalidError
            If `home` is `None`, `FICO_HOME` is unset and the user's home directory cannot be found.

        Examples
        --------
        >>> from fico_sdk.config import Config
        >>> Config.path(home="/srv/fico").name
        'config.yaml'
        """
        return _core.config_config_path(home)

    @classmethod
    def load(cls, home: str | os.PathLike[str] | None = None) -> Self:
        """
        Read `config.yaml` from the FICO home `home`.

        A missing or empty file is an empty configuration. Keys this version does not know are ignored, and so are the
        `endpoints` entries without both values.

        Parameters
        ----------
        home : str or os.PathLike, optional
            The FICO home. When `None`, `home_dir()`.

        Returns
        -------
        Config
            The configuration.

        Raises
        ------
        IoError
            If the file cannot be read.
        InvalidError
            If it is not a valid configuration: the message names the file, but quotes none of its values. Also if
            `home` is `None`, `FICO_HOME` is unset and the user's home directory cannot be found.

        Examples
        --------
        >>> from fico_sdk.config import Config
        >>> config = Config.load()  # doctest: +SKIP
        """
        return _parse(cls, _core.config_config_load(home))

    def save(self, home: str | os.PathLike[str] | None = None) -> None:
        """
        Write `config.yaml` to the FICO home `home`, creating the directory when it is missing.

        The write is atomic: a temporary file in the same directory, renamed over the old file, so a reader sees the
        old file or the new one. On Unix the file is created with mode 0600. It takes no lock, so of two changes saved
        at the same time, the last one wins.

        Parameters
        ----------
        home : str or os.PathLike, optional
            The FICO home. When `None`, `home_dir()`.

        Raises
        ------
        IoError
            If the directory or the file cannot be written.
        InvalidError
            If `home` is `None`, `FICO_HOME` is unset and the user's home directory cannot be found.

        Examples
        --------
        >>> from fico_sdk.config import ApiKeyProfile, Config
        >>> config = Config.load()  # doctest: +SKIP
        >>> config.set_profile(name="dev", profile=ApiKeyProfile(api_key="key-1234"))  # doctest: +SKIP
        >>> config.save()  # doctest: +SKIP
        """
        _core.config_config_save(_dump(self), home)

    def set_profile(self, name: str, profile: Profile, make_default: bool = False) -> ProfileSet:
        """
        Create or replace the profile `name`, in this configuration.

        It becomes the default profile if `make_default` is set, or if there is no default profile yet, so the first
        profile always is. The profile is stored normalized:

        - The endpoint is trimmed and has no trailing `/`. A bare host means `https://<host>`; `https://` and `http://`
          are kept. `None` means `DEFAULT_ENDPOINT`, so a profile needs an endpoint while there is none.
        - An API key is trimmed.
        - A PKCE session is trimmed and stored in lowercase, so that each session has one directory of tokens, also
          where file names ignore case (macOS, Windows). `default` is stored as `None`, `DEFAULT_SESSION`. A session
          belongs to one endpoint, so the default session is only for the default endpoint, and a session that another
          profile uses with another endpoint is rejected.
        - `sso_domain` takes an email or a domain and keeps the domain (see `email_domain`), and `team_id` is trimmed.

        A session name is one or more ASCII letters, digits, `.`, `_` and `-`, starts with a letter or a digit, does
        not end with `.`, and is not a name Windows reserves for a device, such as `con`, because it names the
        directory of its tokens.

        Parameters
        ----------
        name : str
            Name of the profile.
        profile : ApiKeyProfile or PkceProfile
            The profile.
        make_default : bool, default=False
            Whether the profile becomes the default one.

        Returns
        -------
        ProfileSet
            The trimmed name, and the session whose tokens the change leaves stale.

        Raises
        ------
        InvalidError
            Before any change, if the name or the API key is empty, the API key has control characters, the endpoint
            is not an `https` or `http` URL, or the session breaks the rules above.
        ProfileError
            With `NO_ENDPOINT` if there is no endpoint, or `NO_SESSION` if the session is the default one on another
            endpoint than the default.

        Examples
        --------
        >>> from fico_sdk.config import ApiKeyProfile, Config
        >>> config = Config()
        >>> config.set_profile(name=" dev ", profile=ApiKeyProfile(api_key="key-1234"), make_default=True)
        ProfileSet(name='dev', stale_session=None)
        """
        data, result = _core.config_config_set_profile(_dump(self), name, _dump(profile), make_default)
        self._assign(_parse(Config, data))
        return _parse(ProfileSet, result)

    def delete_profile(self, name: str, new_default: str | None = None) -> ProfileDeleted:
        """
        Delete the profile `name` from this configuration.

        With `new_default`, that other profile becomes the default. Deleting the default profile while other profiles
        exist needs `new_default`. Deleting the last profile leaves no default. Nothing changes on an error.

        Parameters
        ----------
        name : str
            Name of the profile.
        new_default : str, optional
            Name of the profile that becomes the default one.

        Returns
        -------
        ProfileDeleted
            The default profile after the deletion, and the session that no profile uses anymore.

        Raises
        ------
        NotFoundError
            If `name` or `new_default` is not a profile.
        InvalidError
            If `new_default` is `name`.
        ProfileError
            With `NEW_DEFAULT_NEEDED` if `name` is the default profile, others exist and `new_default` is `None`.

        Examples
        --------
        >>> from fico_sdk.config import ApiKeyProfile, Config
        >>> config = Config()
        >>> _ = config.set_profile(name="dev", profile=ApiKeyProfile(api_key="key-1234"))
        >>> config.delete_profile(name="dev")
        ProfileDeleted(new_default=None, unused_session=None)
        """
        data, result = _core.config_config_delete_profile(_dump(self), name, new_default)
        self._assign(_parse(Config, data))
        return _parse(ProfileDeleted, result)

    def set_endpoint_oidc(self, endpoint: str, oidc: EndpointOidc) -> bool:
        """
        Set the OIDC settings of `endpoint`, in this configuration.

        The discovery URL gets `/.well-known/openid-configuration` appended when it does not end with it, and the
        client ID is trimmed. The settings are stored under the endpoint without its scheme, replacing those stored
        under another spelling of it.

        Parameters
        ----------
        endpoint : str
            The platform endpoint, e.g. `api.example.com`.
        oidc : EndpointOidc
            Its OIDC settings.

        Returns
        -------
        bool
            Whether they replaced different ones, stored or built in.

        Raises
        ------
        InvalidError
            Before any change, if the endpoint or the discovery URL is not an `https` or `http` URL, or the client ID
            is empty.

        Examples
        --------
        >>> from fico_sdk.config import Config, EndpointOidc
        >>> config = Config()
        >>> config.set_endpoint_oidc(
        ...     endpoint="api.example.com",
        ...     oidc=EndpointOidc(oidc_discovery_url="https://id.example.com", client_id="client-123"),
        ... )
        False
        >>> config.endpoints["api.example.com"].oidc_discovery_url
        'https://id.example.com/.well-known/openid-configuration'
        """
        data, replaced = _core.config_config_set_endpoint_oidc(_dump(self), endpoint, _dump(oidc))
        self._assign(_parse(Config, data))
        return replaced

    def endpoint_oidc(self, endpoint: str) -> EndpointOidc | None:
        """
        Return the OIDC settings of `endpoint`: the stored ones, else the default endpoint's built-in ones.

        Parameters
        ----------
        endpoint : str
            The platform endpoint, e.g. `api.example.com`.

        Returns
        -------
        EndpointOidc or None
            The OIDC settings, or `None` when there are none, or `endpoint` is not a valid endpoint.

        Examples
        --------
        >>> from fico_sdk.config import Config, EndpointOidc
        >>> oidc = EndpointOidc(oidc_discovery_url="https://id.example.com", client_id="client-123")
        >>> config = Config(endpoints={"api.example.com": oidc})
        >>> config.endpoint_oidc(endpoint="https://api.example.com").client_id
        'client-123'
        """
        data = _core.config_config_endpoint_oidc(_dump(self), endpoint)
        return None if data is None else _parse(EndpointOidc, data)

    def masked(self) -> Self:
        """
        Return a copy whose API keys are masked as `ab****yz` (see `mask_api_key`), to list the profiles.

        Returns
        -------
        Config
            The copy, with the API keys masked.

        Examples
        --------
        >>> from fico_sdk.config import ApiKeyProfile, Config
        >>> config = Config(profiles={"dev": ApiKeyProfile(api_key="abcd1234wxyz")})
        >>> config.masked().profiles["dev"].api_key.get_secret_value()
        'ab****yz'
        """
        return _parse(type(self), _core.config_config_masked(_dump(self)))

    def resolve(self, profile: str | None = None, env: Env | None = None) -> Resolved | None:
        """
        Resolve the profile to use, and the endpoint and the credential, with the environment's overrides.

        1. **Profile:** `env.profile`, else `profile`, else the default profile. The environment variable beats the
           argument, as the FICO CLI's environment variables beat its options.
        2. **Endpoint:** `env.endpoint`, else the profile's, else `DEFAULT_ENDPOINT`, normalized as `set_profile`
           stores endpoints. A scheme in `env.endpoint` is accepted.
        3. **Credential:** `env.api_key`, which also replaces a PKCE session, else the profile's API key or its PKCE
           session.

        When a profile resolved, `Resolved.overrides` says whether `env.profile` replaced a different `profile`, and
        whether `env.endpoint` and `env.api_key` replaced a different value of it. Without any profile, `env.api_key`
        is enough, with `env.endpoint` while there is no default endpoint, so no file is needed. Empty and blank values
        count as unset. The profile is checked with the rules of `set_profile`, since the file may have been edited by
        hand.

        Parameters
        ----------
        profile : str, optional
            Name of the profile to use, instead of the default one.
        env : Env, optional
            The environment variables. When `None`, `Env.from_process()`.

        Returns
        -------
        Resolved or None
            The resolved profile, or `None` when nothing is configured: no profile resolves and `env.api_key` is unset.

        Raises
        ------
        NotFoundError
            If the profile it names does not exist.
        ProfileError
            With `NO_ENDPOINT` if the profile has no endpoint.
        InvalidError
            If `env.api_key` is set without a profile or an endpoint, an endpoint is not valid, or the profile breaks
            the other rules of `set_profile`.

        Examples
        --------
        >>> from fico_sdk.config import ApiKeyProfile, Config, Env
        >>> config = Config()
        >>> _ = config.set_profile(name="dev", profile=ApiKeyProfile(api_key="key-1234", endpoint="api.example.com"))
        >>> resolved = config.resolve(env=Env(endpoint="api.staging.example.com"))
        >>> resolved.endpoint
        'https://api.staging.example.com'
        >>> resolved.overrides[0].kind
        <EnvOverrideKind.ENDPOINT: 'endpoint'>
        """
        env = Env.from_process() if env is None else env
        api_key = None if env.api_key is None else env.api_key.get_secret_value()
        data = _core.config_config_resolve(_dump(self), profile, env.profile, env.endpoint, api_key)
        return None if data is None else _parse(Resolved, data)


class NamedProfile(FicoModel):
    """
    A profile and its place in the configuration, as `get_profile` and `list_profiles` return it.

    In JSON, as the Rust SDK writes it, the profile's fields sit next to `name` and `default`.

    You can import `NamedProfile` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import NamedProfile
    ```

    Attributes
    ----------
    name : str
        Name of the profile.
    profile : ApiKeyProfile or PkceProfile
        The profile. An API key is masked (see `mask_api_key`).
    default : bool
        Whether it is the default profile.

    Examples
    --------
    >>> from fico_sdk.config import NamedProfile
    >>> named = NamedProfile.from_dict({"name": "dev", "auth_type": "api_key", "api_key": "ab****yz", "default": True})
    >>> named.profile.auth_type
    'api_key'
    """

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    name: str
    """Name of the profile."""
    profile: Profile
    """The profile. An API key is masked (see `mask_api_key`)."""
    default: bool
    """Whether it is the default profile."""

    @model_validator(mode="before")
    @classmethod
    def _nest(cls, data: Any) -> Any:  # noqa: ANN401
        """Read the Rust SDK's JSON, whose profile's fields sit next to `name` and `default`."""
        if isinstance(data, Mapping) and "profile" not in data:
            outer = {key: value for key, value in data.items() if key in ("name", "default")}
            profile = {key: value for key, value in data.items() if key not in ("name", "default")}
            return {**outer, "profile": profile}
        return data

    @model_serializer(mode="wrap")
    def _flatten(self, handler: SerializerFunctionWrapHandler) -> dict[str, Any]:
        """Write the Rust SDK's JSON, with the profile's fields next to `name` and `default`."""
        data: dict[str, Any] = handler(self)
        profile = data.pop("profile", {})
        return {"name": data.get("name"), **profile, "default": data.get("default")}


class UnusedSession(FicoModel):
    """
    A session that no profile uses anymore, and the result of deleting its tokens.

    Deleting them can fail after `config.yaml` is saved, so the failure is data, in `error`, and not an error of the
    call.

    You can import `UnusedSession` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import UnusedSession
    ```

    Attributes
    ----------
    session : str
        The session's name, in lowercase.
    deleted : bool, default=False
        Whether it had tokens, which are deleted. `False` too when deleting them failed.
    error : FicoError, optional
        Why its tokens could not be deleted, if they could not.
    """

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    session: str
    """The session's name, in lowercase."""
    deleted: bool = False
    """Whether it had tokens, which are deleted. `False` too when deleting them failed."""
    error: _Error | None = None
    """Why its tokens could not be deleted, if they could not."""


class SessionUsed(FicoModel):
    """
    The PKCE session that `create_profile` used.

    You can import `SessionUsed` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import SessionUsed
    ```

    Attributes
    ----------
    session : str
        The session's name, in lowercase.
    endpoint : str
        The endpoint its tokens are for.
    logged_in : bool
        Whether the call logged in. `False` means that the session had valid tokens, refreshed if need be.
    """

    model_config = ConfigDict(frozen=True)

    session: str
    """The session's name, in lowercase."""
    endpoint: str
    """The endpoint its tokens are for."""
    logged_in: bool
    """Whether the call logged in. `False` means that the session had valid tokens, refreshed if need be."""


# `fico_sdk.auth` imports `Config`, `EndpointOidc`, `_Error` and `_dump` from this module, and this module needs its
# `Team`, `PendingLogin` and `_login_callback`: it is imported once those are defined, so that either module can be
# imported first.
from fico_sdk.auth import PendingLogin, Team, _login_callback  # noqa: E402


class ProfileCreated(FicoModel):
    """
    What `create_profile` did.

    You can import `ProfileCreated` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import ProfileCreated
    ```

    Attributes
    ----------
    profile : NamedProfile
        The profile as saved, with its API key masked.
    oidc_overridden : bool
        Whether the OIDC settings of the endpoint replaced different ones, stored or built in, so that the caller can
        warn about it.
    session : SessionUsed, optional
        The session of a PKCE profile.
    team : fico_sdk.auth.Team, optional
        The team of a PKCE profile.
    stale_session : UnusedSession, optional
        The profile's previous session, if no profile uses it anymore, and what happened to its tokens.
    """

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    profile: NamedProfile
    """The profile as saved, with its API key masked."""
    oidc_overridden: bool
    """Whether the OIDC settings of the endpoint replaced different ones, stored or built in."""
    session: SessionUsed | None = None
    """The session of a PKCE profile."""
    team: Team | None = None
    """The team of a PKCE profile."""
    stale_session: UnusedSession | None = None
    """The profile's previous session, if no profile uses it anymore, and what happened to its tokens."""


class ProfileRemoved(FicoModel):
    """
    What `delete_profile` did.

    You can import `ProfileRemoved` directly from `fico_sdk.config`:

    ```python
    from fico_sdk.config import ProfileRemoved
    ```

    Attributes
    ----------
    name : str
        Name of the deleted profile, trimmed.
    new_default : str, optional
        The default profile after the deletion: unchanged, the `new_default` that was given, or `None` once no profile
        is left.
    unused_session : UnusedSession, optional
        The PKCE session whose tokens no other profile used, if the deleted profile had one, and what happened to its
        tokens.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    """Name of the deleted profile, trimmed."""
    new_default: str | None = None
    """The default profile after the deletion, or `None` once no profile is left."""
    unused_session: UnusedSession | None = None
    """The PKCE session whose tokens no other profile used, and what happened to its tokens."""


def home_dir() -> Path:
    r"""
    Return the FICO home.

    It is `FICO_HOME` when it is set and not blank, else `.fico` in the user's home directory (`$HOME/.fico`,
    `%USERPROFILE%\.fico` on Windows). Does no I/O.

    Returns
    -------
    pathlib.Path
        The FICO home.

    Raises
    ------
    InvalidError
        If `FICO_HOME` is unset and the user's home directory cannot be found.

    Examples
    --------
    >>> from fico_sdk import config
    >>> config.home_dir()  # doctest: +SKIP
    PosixPath('/home/ada/.fico')
    """
    return _core.config_home_dir()


def create_profile(
    name: str,
    api_key: str | None = None,
    endpoint: str | None = None,
    auth_session: str | None = None,
    sso_email: str | None = None,
    oidc_discovery_url: str | None = None,
    client_id: str | None = None,
    team: str | None = None,
    make_default: bool = False,
    home: str | os.PathLike[str] | None = None,
    on_login: Callable[[PendingLogin], object] | None = None,
) -> ProfileCreated:
    """
    Create the profile `name`, or replace the profile `name`, whatever its type, in the FICO home, and save it.

    With `api_key`, the profile is an API-key profile: it is checked and normalized as `Config.set_profile` does, then
    saved.

    Without `api_key`, it is a PKCE profile, which goes through these steps, all before `config.yaml` is written, so a
    failure leaves it as it was:

    1. The profile, with the session and the endpoint, is checked.
    2. The endpoint's OIDC settings are `oidc_discovery_url` and `client_id` over the stored ones (the stored
       `callback_port` stays), or the given ones when none are stored.
    3. The session's tokens are used, refreshed if need be; without usable ones, the session logs in: `on_login` gets
       the `fico_sdk.auth.PendingLogin` to show or open its authorization URL, on the calling thread, and the call
       waits for the browser. An exception that `on_login` raises stops the call, and is raised from it.
    4. The user's teams are listed, and `team` is looked up.

    Then the OIDC settings and the profile are saved in one write. When the profile replaces one whose session no
    profile uses anymore, the session's tokens are deleted.

    A caller without a team asks the user and calls again with the team, from the `ProfileError`'s
    `problem.teams`: the tokens are kept, so the second call does not log in.

    Parameters
    ----------
    name : str
        Name of the profile.
    api_key : str, optional
        The API key of an API-key profile. When `None`, the profile is a PKCE profile.
    endpoint : str, optional
        The platform endpoint, e.g. `api.example.com`. When `None`, `DEFAULT_ENDPOINT`.
    auth_session : str, optional
        The session whose login a PKCE profile shares; see `Config.set_profile`. When `None`, `DEFAULT_SESSION`.
    sso_email : str, optional
        The user's email, or just its domain, to find the SSO provider that a PKCE profile's login goes through. Only
        the domain is stored.
    oidc_discovery_url : str, optional
        The URL of the identity provider's OIDC discovery document, for a PKCE profile. Replaces the stored one of the
        endpoint, and is required when the endpoint has none.
    client_id : str, optional
        The OAuth2 client ID at the identity provider, for a PKCE profile. Replaces the stored one of the endpoint,
        and is required when the endpoint has none.
    team : str, optional
        The name of the team a PKCE profile acts for, in any case. When `None`, the call raises a `ProfileError` with
        `TEAM` after the login, which lists the teams to choose from.
    make_default : bool, default=False
        Whether the profile becomes the default one. The first profile always does.
    home : str or os.PathLike, optional
        The FICO home. When `None`, `home_dir()`.
    on_login : callable, optional
        Called with the `fico_sdk.auth.PendingLogin` of a PKCE profile's login, if it needs one, to show or open its
        `authorization_url`. When `None`, the login waits for a browser that nobody showed the URL to, until
        `fico_sdk.auth.BROWSER_TIMEOUT`.

    Returns
    -------
    ProfileCreated
        The profile as saved, with its API key masked, the session and the team of a PKCE profile, and the previous
        session whose tokens were deleted, if any.

    Raises
    ------
    ValueError
        Before any call, if `api_key` is given with a PKCE profile's parameter: `auth_session`, `sso_email`,
        `oidc_discovery_url`, `client_id` or `team`.
    InvalidError
        If the name, the endpoint, the API key or the session break the rules of `Config.set_profile`, and as
        `Config.load` raises it.
    ProfileError
        With `NO_ENDPOINT` if there is no endpoint, `NO_SESSION` if a PKCE profile on another endpoint than the default
        one has the default session, `NO_OIDC` if the endpoint has no OIDC settings and `oidc_discovery_url` or
        `client_id` is missing, and `TEAM` if the user has no team, `team` is `None`, or no team has that name.
    LoginError
        If the login fails, as `fico_sdk.auth.PendingLogin.complete` raises it.
    WaitError
        If the browser never calls back.
    IoError
        If `config.yaml` or the tokens cannot be read or written.
    StatusError
        If the identity provider or the platform answers with an error status, as for the other errors of the
        transport (see `fico_sdk.Client`).

    Examples
    --------
    An API-key profile:

    >>> from fico_sdk import config
    >>> created = config.create_profile(name="dev", api_key="key-1234", endpoint="api.example.com")  # doctest: +SKIP
    >>> created.profile.profile.api_key.get_secret_value()  # doctest: +SKIP
    'ke****34'

    A PKCE profile, whose login opens the browser:

    >>> import webbrowser
    >>> created = config.create_profile(
    ...     name="work",
    ...     endpoint="api.example.com",
    ...     auth_session="work",
    ...     team="Routing",
    ...     on_login=lambda login: webbrowser.open(login.authorization_url),
    ... )  # doctest: +SKIP
    >>> created.team.name  # doctest: +SKIP
    'Routing'
    """
    if api_key is not None:
        pkce = {
            "auth_session": auth_session,
            "sso_email": sso_email,
            "oidc_discovery_url": oidc_discovery_url,
            "client_id": client_id,
            "team": team,
        }
        given = [parameter for parameter, value in pkce.items() if value is not None]
        if given:
            raise ValueError(f"`api_key` makes an API-key profile, which takes no {', '.join(f'`{p}`' for p in given)}")
    data, error = _core.config_create_profile(
        home,
        name,
        api_key,
        endpoint,
        auth_session,
        sso_email,
        oidc_discovery_url,
        client_id,
        team,
        make_default,
        _login_callback(on_login),
    )
    return _parse_with_error(ProfileCreated, data, error, "stale_session")


def get_profile(name: str, home: str | os.PathLike[str] | None = None) -> NamedProfile:
    """
    Return the profile `name` of the FICO home, with its API key masked.

    Parameters
    ----------
    name : str
        Name of the profile.
    home : str or os.PathLike, optional
        The FICO home. When `None`, `home_dir()`.

    Returns
    -------
    NamedProfile
        The profile, and whether it is the default one.

    Raises
    ------
    NotFoundError
        If there is no such profile. A missing `config.yaml` is an empty configuration, so every name is not found.
    IoError
        If `config.yaml` cannot be read.
    InvalidError
        If `config.yaml` is not a valid configuration, or as `home_dir` raises it.

    Examples
    --------
    >>> from fico_sdk import config
    >>> profile = config.get_profile(name="dev")  # doctest: +SKIP
    """
    return _parse(NamedProfile, _core.config_get_profile(home, name))


def list_profiles(home: str | os.PathLike[str] | None = None) -> list[NamedProfile]:
    """
    Return the profiles of the FICO home, with their API keys masked.

    The default profile comes first, then the others by name. Empty when there is no `config.yaml` or no profile.

    Parameters
    ----------
    home : str or os.PathLike, optional
        The FICO home. When `None`, `home_dir()`.

    Returns
    -------
    list of NamedProfile
        The profiles.

    Raises
    ------
    IoError
        If `config.yaml` cannot be read.
    InvalidError
        If `config.yaml` is not a valid configuration, or as `home_dir` raises it.

    Examples
    --------
    >>> from fico_sdk import config
    >>> names = [profile.name for profile in config.list_profiles()]  # doctest: +SKIP
    """
    return _parse(list[NamedProfile], _core.config_list_profiles(home))


def delete_profile(
    name: str,
    new_default: str | None = None,
    home: str | os.PathLike[str] | None = None,
) -> ProfileRemoved:
    """
    Delete the profile `name` from the FICO home, and the tokens of its PKCE session when no other profile uses it.

    With `new_default`, that other profile becomes the default. The checks and the save are those of
    `Config.delete_profile` and `Config.save`. The tokens are deleted once the file is saved, so a failure to delete
    them does not undo the deletion: it is in `ProfileRemoved.unused_session`.

    Parameters
    ----------
    name : str
        Name of the profile.
    new_default : str, optional
        Name of the profile that becomes the default one.
    home : str or os.PathLike, optional
        The FICO home. When `None`, `home_dir()`.

    Returns
    -------
    ProfileRemoved
        The deleted profile's name, the default profile after the deletion, and the unused session, if any.

    Raises
    ------
    NotFoundError
        If `name` or `new_default` is not a profile.
    InvalidError
        If `new_default` is `name`, and as `Config.load` raises it.
    ProfileError
        With `NEW_DEFAULT_NEEDED` if `name` is the default profile and others exist but `new_default` is `None`.
    IoError
        If `config.yaml` cannot be read or written.

    Examples
    --------
    >>> from fico_sdk import config
    >>> removed = config.delete_profile(name="dev")  # doctest: +SKIP
    """
    data, error = _core.config_delete_profile(home, name, new_default)
    return _parse_with_error(ProfileRemoved, data, error, "unused_session")


def mask_api_key(api_key: str) -> str:
    """
    Return `api_key` masked for display: its first and last 2 characters around `****`.

    A key of 4 characters or fewer is all `*`.

    Parameters
    ----------
    api_key : str
        The API key.

    Returns
    -------
    str
        The masked key, e.g. `ab****yz`.

    Examples
    --------
    >>> from fico_sdk import config
    >>> config.mask_api_key(api_key="abcd1234wxyz")
    'ab****yz'
    """
    return _core.config_mask_api_key(api_key)


def email_domain(email: str) -> str | None:
    """
    Return the domain of `email`, which may also be just a domain: `user@x`, `@x` and `x` all give `x`.

    Parameters
    ----------
    email : str
        The email, or its domain.

    Returns
    -------
    str or None
        The domain, or `None` when nothing is left.

    Examples
    --------
    >>> from fico_sdk import config
    >>> config.email_domain(email="ada@example.com")
    'example.com'
    """
    return _core.config_email_domain(email)
