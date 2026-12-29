"""The console link methods of `Platform`, from the Rust SDK's `decision/platform/console.rs`."""

from fico_sdk import _core
from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["ConsoleMixin"]


class ConsoleMixin(_PlatformBase):
    """The console link methods of `Platform`."""

    def run_console_url(self, workspace_id: str, run_id: str) -> str | None:
        r"""
        Return the console link of a run.

        The link is `<base>/app/<workspace_id>/run/<run_id>?view=details`,
        with each ID percent-encoded, as in request paths, and `<base>` the
        `console_url` of `Platform`, `DEFAULT_CONSOLE_URL` by default. Makes
        no request.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.

        Returns
        -------
        str or None
            The run's console link, or `None` without a console base URL
            (an empty `console_url`), or if an ID is empty, `.` or `..`, or
            contains `/` or `\`.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform(
        ...     client=Client(base_url="https://api.example.com", bearer_token="TOKEN"),
        ...     console_url="https://console.example.com",
        ... )
        >>> platform.run_console_url(workspace_id="routing", run_id="run-123")
        'https://console.example.com/app/routing/run/run-123?view=details'
        """
        return _core.platform_run_console_url(self._inner, workspace_id, run_id)

    def workspace_console_url(self, workspace_id: str) -> str | None:
        r"""
        Return the console link of a workspace's runs.

        The link is `<base>/app/<workspace_id>/runs`, with the ID
        percent-encoded, as in request paths, and `<base>` the `console_url`
        of `Platform`, `DEFAULT_CONSOLE_URL` by default. Makes no request.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        str or None
            The console link of the workspace's runs, or `None` without a
            console base URL (an empty `console_url`), or if the ID is
            empty, `.` or `..`, or contains `/` or `\`.

        Examples
        --------
        >>> from fico_sdk import Client
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform(
        ...     client=Client(base_url="https://api.example.com", bearer_token="TOKEN"),
        ...     console_url="https://console.example.com",
        ... )
        >>> platform.workspace_console_url(workspace_id="routing")
        'https://console.example.com/app/routing/runs'
        """
        return _core.platform_workspace_console_url(self._inner, workspace_id)
