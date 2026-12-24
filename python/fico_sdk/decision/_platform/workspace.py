"""The workspace methods of `Platform`, from the Rust SDK's `decision/platform/workspace.rs`."""

import os
from collections.abc import Callable

from fico_sdk import _core
from fico_sdk._convert import _adapter, _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.polling import PollingOptions
from fico_sdk.decision._types.push import PushEvent
from fico_sdk.decision._types.workspace import Workspace, WorkspaceSettings

__all__ = ["WorkspaceMixin"]


class WorkspaceMixin(_PlatformBase):
    """The workspace methods of `Platform`."""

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

    def push_workspace(
        self,
        workspace_id: str,
        src: str | os.PathLike[str] | None = None,
        manifest: str | os.PathLike[str] | None = None,
        no_cache: bool = False,
        progress: Callable[[PushEvent], object] | None = None,
    ) -> None:
        """
        Push a local workspace to the platform: build it and upload its binary.

        Reads the manifest and runs its build and pre-push commands in `src`.
        Then it bundles the files the manifest lists, with the manifest as
        `workspace.yaml`, into a tar.gz, uploads it, and sets the
        workspace's requirements (type, runtime, content format, options and
        entry point) from the manifest. Making a build of it is a separate
        step, see `create_build`.

        The commands start in a new process group, so a terminal's Ctrl-C
        does not reach them. A Ctrl-C that reaches Python, on the main
        thread, cancels the push, which kills them and every process they
        started. They never read stdin, and their output is captured, so
        nothing reaches this process's stdout or stderr: each line of their
        stdout is reported to `progress` as a `CommandOutput`, and a failed
        command's stderr is in its `CommandError`.

        **Python dependencies.** For a Python workspace whose manifest sets
        `python.pip-requirements`, push also bundles the packages it lists,
        with `uv`: the one that `Platform` was built with (`uv`), else
        `FICO_UV`, else the SDK's own, which the first such push downloads
        into the FICO home, so no `uv` needs to be installed.
        `python.pip-requirements` is a list of packages, or a
        `requirements.txt` or `pyproject.toml` (its `[project].dependencies`)
        in `src`. `uv pip compile` pins them for `python.version` (3.10 or
        later, 3.11 when unset) and the Linux platform of `python.arch`
        (`arm64` when unset), and `uv pip install` installs each pinned
        package from a wheel. Requirements that `uv` can't pin, such as
        local paths, URLs and VCS references, are built from source on every
        push. Pinned packages are kept in the dependency cache of the
        platform's FICO home (`home`, else `fico_sdk.config.home_dir()`),
        which `fico_sdk.cache.info` and `fico_sdk.cache.clear` read and
        empty. `uv` runs in `src` like the commands, with its output
        captured, and with `UV_SYSTEM_CERTS=true` unless it is set.

        Uploading the bundle, and the platform's check of it, wait at least
        10 minutes for an answer, whatever the client's read limit, and
        longer for a bundle that takes more than that to send at 128 KiB/s.
        The upload URL expires 10 minutes after the platform issues it, so a
        retry of the upload after that fails with a 403 `StatusError`.

        **Progress.** Each step is reported to `progress`, in this order:
        `PushStarted`, `InstallingUv` (only when it downloads the SDK's
        `uv`), `BuildCommand` and the command's output, `PrePushCommand` and
        its output, `BundlingStarted`, `DependenciesCached`,
        `DependenciesDownloading` and `DirectRequirementsBuilding` for Python
        dependencies, `CopyingFiles`, `Compressing`, `Packaged`, `Uploading`
        and `Pushed`. The SDK's `uv` is installed before the commands run, so
        that a failed download stops the push before anything else.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace to push to.
        src : str or os.PathLike, optional
            Directory of the workspace to push. Its build and pre-push
            commands run in it, and the manifest's `files` are relative to
            it. A leading `~` stands for the home directory. Defaults to the
            current directory, also when empty.
        manifest : str or os.PathLike, optional
            Manifest file to push the workspace with, bundled as
            `workspace.yaml`. A leading `~` stands for the home directory.
            Defaults to the `workspace.yaml` in `src`, also when empty.
        no_cache : bool, default=False
            Whether to bundle a Python workspace's dependencies without the
            dependency cache, which stays unchanged: every package is
            downloaded again.
        progress : callable, optional
            Called with each `PushEvent` of the push, on this thread and in
            order, so it may use anything the caller can, the SDK included.
            An exception it raises cancels the push, and this method raises
            it. When `None`, nothing is reported.

        Raises
        ------
        InvalidError
            Before anything runs, if `workspace_id` is not a valid ID. Also
            if a `pyproject.toml` has no list of dependencies, the FICO home
            is needed but cannot be found, or the SDK's `uv` can't be
            installed for this platform or doesn't match its pinned SHA-256.
        IoError
            If `src` is not a directory, the manifest or a file can't be
            read, the dependency cache or `uv` can't be written, or a command
            or `uv` can't be started.
        ManifestError
            If the manifest is invalid, e.g. its Python version is too old to
            bundle dependencies, or the files it lists are missing.
        CommandError
            If a build or pre-push command, or `uv`, fails.
        StatusError
            If the platform answers with an error status. The transport's
            errors also come from downloading `uv`. See `Platform` for the
            errors that every method raises.

        See Also
        --------
        create_build : Make a build of the workspace's last push.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.push_workspace(
        ...     workspace_id="routing",
        ...     src="routing",
        ...     progress=print,
        ... )  # doctest: +SKIP
        event='push_started' workspace_id='routing'
        event='copying_files'
        event='compressing'
        event='packaged' files=3 bytes=1024 with_dependencies=False
        event='uploading' workspace_id='routing'
        event='pushed' workspace_id='routing'
        >>> build = platform.create_build(workspace_id="routing")  # doctest: +SKIP
        """
        on_event = None if progress is None else _reader(progress)
        _core.platform_push_workspace(self._inner, workspace_id, src, manifest, no_cache, on_event)


def _reader(progress: Callable[[PushEvent], object]) -> Callable[[bytes], None]:
    """Return the bridge's callback for `progress`, which reads each event's JSON into its model and hands it over."""
    events = _adapter(PushEvent)

    def _on_event(data: bytes) -> None:
        """Hand the event of the JSON bytes `data` to `progress`."""
        progress(events.validate_json(data))

    return _on_event
