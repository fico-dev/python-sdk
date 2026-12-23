"""`Platform.from_profile`, which builds a `Platform` from a profile, with its binding in the bridge's `config.rs`."""

import os
from typing import Self

from fico_sdk import _core
from fico_sdk.config import Env
from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["ProfileMixin"]


class ProfileMixin(_PlatformBase):
    """`Platform.from_profile`, which builds a `Platform` from a profile."""

    @classmethod
    def from_profile(
        cls,
        profile: str | None = None,
        home: str | os.PathLike[str] | None = None,
        env: Env | None = None,
    ) -> Self:
        """
        Build a `Platform` from a profile of `config.yaml` and the environment, as the FICO CLI does.

        Reads `config.yaml` in the FICO home and resolves the profile with the environment (`Config.resolve`): the
        profile is `FICO_PROFILE`, else `profile`, else the default one, and `FICO_ENDPOINT` and `FICO_API_KEY` replace
        its endpoint and its credential. Without any profile, `FICO_API_KEY` is enough. The client sends the API key as
        its bearer token, or the tokens of the profile's PKCE session, which it reads from the FICO home before each
        request and refreshes when they expire, and the profile's team in the `fico_sdk.config.ACCOUNT_HEADER` header.
        Its user agent is `fico-sdk-python/<version> fico-sdk/<Rust SDK version>`. The `Platform`'s pushes use the same
        FICO home. Makes no request.

        The environment variables that replace a value of the profile are not reported: `Config.resolve` returns them.

        Parameters
        ----------
        profile : str, optional
            Name of the profile to use, instead of the default one. `FICO_PROFILE` replaces it.
        home : str or os.PathLike, optional
            The FICO home whose `config.yaml`, PKCE tokens, dependency cache and `uv` the `Platform` uses. When
            `None`, `FICO_HOME`, else `$HOME/.fico`.
        env : fico_sdk.config.Env, optional
            The environment variables that replace the profile's values. When `None`, `Env.from_process()`: the
            process's `FICO_PROFILE`, `FICO_ENDPOINT` and `FICO_API_KEY`.

        Returns
        -------
        Platform
            The `Platform` of the profile.

        Raises
        ------
        InvalidError
            If nothing is configured: no profile resolves and `FICO_API_KEY` is unset. Then create a profile, with
            `fico_sdk.config.create_profile` or `fico configuration create`, or set `FICO_API_KEY`. Also if
            `config.yaml` is not a valid configuration, an endpoint is not valid, the profile breaks the rules of
            `Config.set_profile`, or `home` is `None` and the user's home directory cannot be found.
        NotFoundError
            If the profile it names does not exist.
        ProfileError
            With `NO_ENDPOINT` if the profile has no endpoint.
        IoError
            If `config.yaml` cannot be read.
        InvalidHeaderError
            If the profile's team ID can't be sent in a header.
        InitError
            If the HTTP client cannot be initialized.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile(profile="dev")  # doctest: +SKIP
        """
        env = Env.from_process() if env is None else env
        api_key = None if env.api_key is None else env.api_key.get_secret_value()
        platform = cls.__new__(cls)
        platform._inner = _core.platform_from_profile(profile, home, env.profile, env.endpoint, api_key)
        return platform
