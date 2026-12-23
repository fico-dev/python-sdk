"""The workspace methods of `Platform`, from the Rust SDK's `decision/platform/workspace.rs`."""

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.polling import PollingOptions
from fico_sdk.decision._types.workspace import Workspace, WorkspaceSettings

__all__ = ["WorkspaceMixin"]


class WorkspaceMixin(_PlatformBase):
    """The workspace methods of `Platform`."""

    # TODO(workspace-push): add `push_workspace`.

    def create_workspace(
        self,
        workspace_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        is_workflow: bool | None = None,
        default_environment_id: str | None = None,
        default_experiment_environment: str | None = None,
        exist_ok: bool = False,
    ) -> Workspace:
        """
        Create a workspace.

        An unset or empty `workspace_id` is generated, and an unset or empty
        `name` defaults to the ID. With `exist_ok`, an existing workspace
        with the same ID is returned instead.

        Parameters
        ----------
        workspace_id : str, optional
            ID of the workspace. Generated when not set.
        name : str, optional
            Name of the workspace. Defaults to its ID.
        description : str, optional
            Description of the workspace.
        is_workflow : bool, optional
            Whether the workspace is for a decision workflow.
        default_environment_id : str, optional
            ID of the environment that runs use by default. Can't be
            `default`, which names this environment.
        default_experiment_environment : str, optional
            ID of the environment that experiments use by default. Can't be
            `default`.
        exist_ok : bool, default=False
            Whether to return the workspace with this ID if it exists,
            instead of creating one. Needs `workspace_id`.

        Returns
        -------
        Workspace
            The new workspace, or the existing one with `exist_ok`.

        Raises
        ------
        InvalidError
            Before any request, if `exist_ok` is set without a
            `workspace_id`, or if a default environment is `default`
            (`DEFAULT_ENVIRONMENT_ID`), which is reserved.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> workspace = platform.create_workspace(
        ...     workspace_id="routing",
        ...     name="Routing",
        ...     exist_ok=True,
        ... )  # doctest: +SKIP
        >>> workspace.workspace_id  # doctest: +SKIP
        'routing'
        """
        return _parse(
            Workspace,
            _core.platform_create_workspace(
                self._inner,
                workspace_id,
                name,
                description,
                is_workflow,
                default_environment_id,
                default_experiment_environment,
                exist_ok,
            ),
        )

    def get_workspace(self, workspace_id: str) -> Workspace:
        """
        Get a workspace.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        Workspace
            The workspace.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            workspace does not exist. See `Platform` for the errors that
            every method raises.

        See Also
        --------
        workspace_exists : Check whether a workspace exists.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> workspace = platform.get_workspace(workspace_id="routing")  # doctest: +SKIP
        >>> workspace.default_environment_id  # doctest: +SKIP
        'prod'
        """
        return _parse(Workspace, _core.platform_get_workspace(self._inner, workspace_id))

    def workspace_exists(self, workspace_id: str) -> bool:
        """
        Check whether a workspace exists.

        Returns `False` when the platform answers `404 Not Found`.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        bool
            Whether the workspace exists.

        Raises
        ------
        StatusError
            If the platform answers with an error status other than 404,
            which is `False`. See `Platform` for the errors that every
            method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.workspace_exists(workspace_id="routing")  # doctest: +SKIP
        True
        """
        return _core.platform_workspace_exists(self._inner, workspace_id)

    def list_workspaces(self) -> list[Workspace]:
        """
        List the workspaces.

        Reads every page of the list.

        Returns
        -------
        list of Workspace
            Every workspace.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> [workspace.workspace_id for workspace in platform.list_workspaces()]  # doctest: +SKIP
        ['routing', 'scheduling']
        """
        return _parse(list[Workspace], _core.platform_list_workspaces(self._inner))

    def update_workspace(
        self,
        workspace_id: str,
        name: str | None = None,
        description: str | None = None,
        default_environment_id: str | None = None,
        default_experiment_environment: str | None = None,
        settings: WorkspaceSettings | None = None,
        locked: bool | None = None,
    ) -> Workspace:
        """
        Update a workspace.

        Fields left unset keep their values. An empty string counts as set.
        `locked` alone only locks or unlocks the workspace.

        The platform unlocks a locked workspace whenever it updates it, so a
        workspace that was locked is locked again after the other changes,
        unless `locked` is `False`.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        name : str, optional
            New name of the workspace.
        description : str, optional
            New description of the workspace.
        default_environment_id : str, optional
            ID of the new environment that runs use by default. Can't be
            `default`, which names this environment.
        default_experiment_environment : str, optional
            ID of the new environment that experiments use by default.
            Can't be `default`.
        settings : WorkspaceSettings, optional
            New settings of the workspace. They replace the current ones:
            an empty list of links removes them all.
        locked : bool, optional
            Whether to lock (`True`) or unlock (`False`) the workspace. When
            `None`, leaves it as it is.

        Returns
        -------
        Workspace
            The updated workspace.

        Raises
        ------
        InvalidError
            Before any request, if no field is set, or if a default
            environment is `default` (`DEFAULT_ENVIRONMENT_ID`), which is
            reserved.
        StatusError
            If the platform answers with an error status. If the update is
            applied but the request that locks the workspace again fails,
            raises that request's error, and the workspace stays unlocked.
            See `Platform` for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, WorkspaceLink, WorkspaceSettings
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> workspace = platform.update_workspace(
        ...     workspace_id="routing",
        ...     name="Fleet routing",
        ...     settings=WorkspaceSettings(links=[WorkspaceLink(label="Docs", url="https://example.com/docs")]),
        ... )  # doctest: +SKIP
        >>> workspace.name  # doctest: +SKIP
        'Fleet routing'
        """
        return _parse(
            Workspace,
            _core.platform_update_workspace(
                self._inner,
                workspace_id,
                name,
                description,
                default_environment_id,
                default_experiment_environment,
                _json(settings),
                locked,
            ),
        )

    def delete_workspace(self, workspace_id: str, polling: PollingOptions | None = None) -> None:
        """
        Delete a workspace, and everything in it.

        The platform deletes it in the background: with `polling`, this
        waits until a GET of it is a 404.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        polling : PollingOptions, optional
            How to poll until the workspace is gone. When `None`, returns
            once the platform accepts the delete, which it finishes later.
            With the defaults of `PollingOptions`, polling has no time or try
            limit.

        Raises
        ------
        WaitError
            If `polling` runs out of time or tries, or if the platform
            reports that the delete failed (its `deletion_status`).
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_workspace(
        ...     workspace_id="routing",
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        """
        _core.platform_delete_workspace(self._inner, workspace_id, _json(polling))
