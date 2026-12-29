"""The local workspace methods of `Local`, from the Rust SDK's `decision/local/workspace.rs`."""

import os

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._local._base import _LocalBase
from fico_sdk.decision._types.local_workspace import LocalWorkspace
from fico_sdk.decision._types.run import WorkspaceSynced
from fico_sdk.decision.platform import Platform

__all__ = ["WorkspaceMixin"]


class WorkspaceMixin(_LocalBase):
    """The local workspace methods of `Local`."""

    def delete_workspace(
        self,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
    ) -> None:
        """
        Remove a workspace from the local registry.

        Its files stay where they are. Set `workspace_id`, `src` or both to
        identify the workspace; with both, it must match both.

        Parameters
        ----------
        workspace_id : str, optional
            ID of the workspace in the local registry.
        src : str or os.PathLike, optional
            Directory of the workspace, the one that holds its
            `workspace.yaml`. A relative path is resolved against the
            current directory.

        Raises
        ------
        InvalidError
            If neither `workspace_id` nor `src` is set.
        NotFoundError
            If no registered workspace matches.
        IoError
            If the registry can't be read or written.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> local.delete_workspace(workspace_id="routing")  # doctest: +SKIP
        """
        _core.local_delete_workspace(self._inner, workspace_id, src)

    def get_workspace(
        self,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
    ) -> LocalWorkspace:
        """
        Get a workspace from the local registry.

        It reads the workspace's manifest too, so the content format is the
        one its `workspace.yaml` has now. Set `workspace_id`, `src` or both
        to identify the workspace; with both, it must match both.

        Parameters
        ----------
        workspace_id : str, optional
            ID of the workspace in the local registry.
        src : str or os.PathLike, optional
            Directory of the workspace, the one that holds its
            `workspace.yaml`. A relative path is resolved against the
            current directory.

        Returns
        -------
        LocalWorkspace
            The workspace.

        Raises
        ------
        InvalidError
            If neither `workspace_id` nor `src` is set.
        NotFoundError
            If no registered workspace matches.
        IoError
            If the registry or the workspace's `workspace.yaml` can't be
            read, e.g. because its directory is gone.
        ManifestError
            If the workspace's manifest is invalid.

        See Also
        --------
        workspace_registered : Check whether a workspace is in the local registry.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> workspace = local.get_workspace(src="routing")  # doctest: +SKIP
        >>> workspace.workspace_id  # doctest: +SKIP
        'routing'
        """
        return _parse(LocalWorkspace, _core.local_get_workspace(self._inner, workspace_id, src))

    def list_workspaces(self) -> list[LocalWorkspace]:
        """
        List the workspaces in the local registry.

        They come as the registry holds them, in the order they were
        registered, without reading their manifests. Without a registry,
        the list is empty.

        Returns
        -------
        list of LocalWorkspace
            Every registered workspace.

        Raises
        ------
        IoError
            If the registry can't be read.

        Examples
        --------
        >>> import tempfile
        >>> from fico_sdk.decision import Local
        >>> with tempfile.TemporaryDirectory() as home:
        ...     Local(home=home).list_workspaces()
        []
        """
        return _parse(list[LocalWorkspace], _core.local_list_workspaces(self._inner))

    def register_workspace(
        self,
        src: str | os.PathLike[str],
        workspace_id: str | None = None,
        description: str | None = None,
    ) -> LocalWorkspace:
        """
        Register a workspace directory in the local registry.

        It reads the workspace's manifest, `workspace.yaml`, for its content
        format. An unset or empty `workspace_id` is generated. A directory
        that is already registered keeps its entry, which is returned
        unchanged.

        Parameters
        ----------
        src : str or os.PathLike
            Directory of the workspace, the one that holds its
            `workspace.yaml`. A relative path is resolved against the
            current directory.
        workspace_id : str, optional
            ID to register the workspace under, which no other workspace
            may have. Generated when not set or empty.
        description : str, optional
            Description of the workspace.

        Returns
        -------
        LocalWorkspace
            The registered workspace, or its existing entry.

        Raises
        ------
        IoError
            If `src`, its `workspace.yaml` or the registry can't be read,
            or the registry can't be written.
        ManifestError
            If the workspace's manifest is invalid.
        InvalidError
            If `src` is empty or not UTF-8, if it is registered under
            another ID than `workspace_id`, or if another directory is
            registered under `workspace_id`.

        See Also
        --------
        update_workspace : Update a workspace in the local registry.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> workspace = local.register_workspace(
        ...     src="routing",
        ...     workspace_id="routing",
        ...     description="Plans delivery routes.",
        ... )  # doctest: +SKIP
        >>> workspace.content_format  # doctest: +SKIP
        <ContentFormat.JSON: 'json'>
        """
        return _parse(
            LocalWorkspace,
            _core.local_register_workspace(self._inner, src, workspace_id, description),
        )

    def workspace_registered(
        self,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
    ) -> bool:
        """
        Check whether a workspace is in the local registry.

        Set `workspace_id`, `src` or both to identify the workspace; with
        both, it must match both.

        Parameters
        ----------
        workspace_id : str, optional
            ID of the workspace in the local registry.
        src : str or os.PathLike, optional
            Directory of the workspace, the one that holds its
            `workspace.yaml`. A relative path is resolved against the
            current directory.

        Returns
        -------
        bool
            Whether a registered workspace matches.

        Raises
        ------
        InvalidError
            If neither `workspace_id` nor `src` is set.
        IoError
            If the registry can't be read.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> local.workspace_registered(workspace_id="routing")  # doctest: +SKIP
        True
        """
        return _core.local_workspace_registered(self._inner, workspace_id, src)

    def update_workspace(
        self,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
        description: str | None = None,
        new_workspace_id: str | None = None,
    ) -> LocalWorkspace:
        """
        Update a workspace in the local registry.

        Fields left unset keep their values. A `src` that is not registered
        yet is registered first, in the same change of the registry, so an
        update that fails registers nothing. The content format is read
        from the workspace's manifest again. Set `workspace_id`, `src` or
        both to identify the workspace; with both, it must match both.

        Parameters
        ----------
        workspace_id : str, optional
            ID of the workspace in the local registry.
        src : str or os.PathLike, optional
            Directory of the workspace, the one that holds its
            `workspace.yaml`. A relative path is resolved against the
            current directory.
        description : str, optional
            New description of the workspace.
        new_workspace_id : str, optional
            New ID of the workspace, which no other workspace may have. Runs
            made before keep the ID they were made with.

        Returns
        -------
        LocalWorkspace
            The updated workspace.

        Raises
        ------
        InvalidError
            If neither `description` nor `new_workspace_id` is set, if
            `new_workspace_id` is empty or another workspace has it, or if
            neither `workspace_id` nor `src` is set; and as
            `register_workspace` raises it, when this registers `src`.
        NotFoundError
            If no registered workspace matches and `src` is not set.
        IoError
            If `src`, its `workspace.yaml` or the registry can't be read,
            or the registry can't be written.
        ManifestError
            If the workspace's manifest is invalid.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> workspace = local.update_workspace(
        ...     workspace_id="routing",
        ...     description="Plans delivery routes with time windows.",
        ...     new_workspace_id="routing-tw",
        ... )  # doctest: +SKIP
        >>> workspace.workspace_id  # doctest: +SKIP
        'routing-tw'
        """
        return _parse(
            LocalWorkspace,
            _core.local_update_workspace(self._inner, workspace_id, src, description, new_workspace_id),
        )

    def sync_workspace(
        self,
        platform: Platform,
        platform_workspace_id: str,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
        run_ids: list[str] | None = None,
        instance_id: str | None = None,
    ) -> WorkspaceSynced:
        """
        Upload the local runs of a workspace to a platform workspace.

        Each run is recorded in the platform workspace
        `platform_workspace_id` as a tracked run, as `Platform.track_run`
        records one: its status (succeeded, or failed for any other end),
        duration, error, logs, name and description, its input, its output,
        and, for multi-file output, its metrics and assets. Then its
        information file records the platform run in `synced_runs`, and
        nothing else in the file changes, so a second sync sends no
        requests.

        It syncs the runs of `run_ids`, in their order, or else every run
        of the workspace, oldest first. A workspace that is not registered
        is registered once those runs are found, and the result's
        `workspace_registered` says so; a sync that fails before registers
        nothing. The result has one outcome per run:

        - `RunSynced`, with the record the sync added;
        - `RunAlreadySynced`, with the record of an earlier sync to this
          platform workspace, or, if `instance_id` is set, to this instance
          of it;
        - `RunSkipped`, with the reason, for a run that has not ended,
          whose input is gone, whose files can't be read, or that
          `Platform.track_run` rejects before any request, such as a run
          with neither output nor logs.

        Without an instance, or with `default`, the platform workspace is
        read once, before the first run to sync, for its default instance,
        so a platform workspace that does not exist fails that read with a
        404. With another instance, nothing checks that the platform
        workspace exists: the first run's request fails with a 404. The
        records keep the instance as given.

        Parameters
        ----------
        platform : Platform
            The platform to sync the runs to.
        platform_workspace_id : str
            ID of the platform workspace to sync the runs to.
        workspace_id : str, optional
            ID of the local workspace in the local registry.
        src : str or os.PathLike, optional
            Directory of the local workspace, the one that holds its
            `workspace.yaml`. A relative path is resolved against the
            current directory. A `src` that is not registered yet is
            registered.
        run_ids : list of str, optional
            IDs of the local runs to sync, in the order to sync them. When
            `None`, every run of the workspace, oldest first.
        instance_id : str, optional
            ID of the platform instance to record the runs in. Defaults to
            the platform workspace's default instance, which `default` also
            names; for a workspace without one, the platform's fallback.
            Without it, a run synced to the platform workspace before, in
            any instance, is not synced again; with it, only one synced to
            this instance.

        Returns
        -------
        WorkspaceSynced
            What the sync did with each run, and whether it registered the
            workspace.

        Raises
        ------
        InvalidError
            Before any request, if `platform_workspace_id` can't be an ID,
            if a run ID of `run_ids` can't be a local run ID, or if neither
            `workspace_id` nor `src` is set.
        NotFoundError
            If a run of `run_ids` does not exist, or if no registered
            workspace matches and `src` is not set.
        IoError
            If the workspace's files or the registry can't be read, or a
            run's information file can't be written back. The runs synced
            before keep their records, so the next sync skips them.
        ManifestError
            If the workspace's manifest is invalid.
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            platform workspace does not exist. It stops the sync, and the
            runs synced before keep their records. See `Platform` for the
            errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Local, Platform
        >>> local = Local()
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> synced = local.sync_workspace(
        ...     platform=platform,
        ...     platform_workspace_id="routing",
        ...     src="routing",
        ... )  # doctest: +SKIP
        >>> [run.outcome for run in synced.runs]  # doctest: +SKIP
        ['synced', 'already_synced']
        """
        return _parse(
            WorkspaceSynced,
            _core.local_sync_workspace(
                self._inner,
                workspace_id,
                src,
                platform._inner,
                platform_workspace_id,
                _json(run_ids) or b"[]",
                instance_id,
            ),
        )
