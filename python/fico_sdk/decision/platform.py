"""The root of the `decision platform` capability, `Platform`: operations on the FICO® platform."""

import os

from fico_sdk import _core
from fico_sdk.decision._platform.acceptance import AcceptanceMixin
from fico_sdk.decision._platform.account import AccountMixin
from fico_sdk.decision._platform.build import BuildMixin
from fico_sdk.decision._platform.console import ConsoleMixin
from fico_sdk.decision._platform.data import DataMixin
from fico_sdk.decision._platform.ensemble import EnsembleMixin
from fico_sdk.decision._platform.environment import EnvironmentMixin
from fico_sdk.decision._platform.input_set import InputSetMixin
from fico_sdk.decision._platform.integration import IntegrationMixin
from fico_sdk.decision._platform.managed_input import ManagedInputMixin
from fico_sdk.decision._platform.profile import ProfileMixin
from fico_sdk.decision._platform.run import RunMixin
from fico_sdk.decision._platform.run_asset import RunAssetMixin
from fico_sdk.decision._platform.run_logs import RunLogsMixin
from fico_sdk.decision._platform.scenario import ScenarioMixin
from fico_sdk.decision._platform.secrets import SecretsMixin
from fico_sdk.decision._platform.shadow import ShadowMixin
from fico_sdk.decision._platform.sso import SsoMixin
from fico_sdk.decision._platform.switchback import SwitchbackMixin
from fico_sdk.decision._platform.upload import UploadMixin
from fico_sdk.decision._platform.workspace import WorkspaceMixin
from fico_sdk.http import Client

__all__ = ["Platform"]


class Platform(
    WorkspaceMixin,
    BuildMixin,
    EnvironmentMixin,
    RunMixin,
    RunAssetMixin,
    RunLogsMixin,
    UploadMixin,
    DataMixin,
    ConsoleMixin,
    AcceptanceMixin,
    ScenarioMixin,
    ShadowMixin,
    SwitchbackMixin,
    EnsembleMixin,
    InputSetMixin,
    ManagedInputMixin,
    SecretsMixin,
    IntegrationMixin,
    AccountMixin,
    SsoMixin,
    ProfileMixin,
):
    r"""
    Entry point for the `decision platform` capability: operations on the FICO® platform.

    Every operation is a method, named `<verb>_<noun>` as in the Rust SDK,
    e.g. `get_run`, and returns plain data. Building a `Platform` makes no
    request. It is cheap, and safe to share between threads: every method
    blocks until its call ends, with the interpreter released.

    Every method that sends requests raises the transport's errors:
    `StatusError` when the platform answers 4xx or 5xx, such as 404 when a
    resource does not exist; `ConnectError`, `RequestTimeoutError` or
    `RequestError` when a request fails after all retries; and
    `RedirectError`. An answer that is not what the method expects is a
    `DecodeError`, and a malformed page of a list a `PaginationError`. An ID
    that is empty, `.` or `..`, or that contains `/` or `\`, is an
    `InvalidError`, before any request. A client whose token comes from a
    PKCE session also raises `NotLoggedInError` when the session has no
    usable tokens. Each method's Raises section adds its own errors.

    You can import `Platform` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Platform
    ```

    Parameters
    ----------
    client : Client
        The client that sends every request.
    home : str or os.PathLike, optional
        The FICO home whose dependency cache, in `<home>/cache/deps`, and
        `uv` the pushes use. Give it the home of `Local` and
        `fico_sdk.cache`, so that they share them. When `None`, pushes use
        the default home: `FICO_HOME`, else `$HOME/.fico`.
    uv : str or os.PathLike, optional
        The `uv` binary that pushes bundle Python dependencies with, instead
        of `FICO_UV` or the SDK's own, which they install in the FICO home.
    console_url : str, optional
        The console to link runs and workspaces to, e.g.
        `https://console.example.com`, instead of the default one: the base
        of the console links of runs and workspaces. Trailing `/`s are
        dropped, and an empty `console_url` means no links.

    Examples
    --------
    >>> from fico_sdk import Client
    >>> from fico_sdk.decision import Platform
    >>> platform = Platform(client=Client(base_url="https://api.example.com", bearer_token="TOKEN"))
    """

    def __init__(
        self,
        client: Client,
        home: str | os.PathLike[str] | None = None,
        uv: str | os.PathLike[str] | None = None,
        console_url: str | None = None,
    ) -> None:
        self._inner = _core.Platform(client._inner, home, uv, console_url)
