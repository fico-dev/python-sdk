"""The build methods of `Platform`, from the Rust SDK's `decision/platform/build.rs`."""

from fico_sdk import _core
from fico_sdk._convert import _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.build import Build

__all__ = ["BuildMixin"]


class BuildMixin(_PlatformBase):
    """The build methods of `Platform`."""

    def create_build(
        self,
        workspace_id: str,
        build_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        exist_ok: bool = False,
    ) -> Build:
        """
        Create a build from the workspace's latest pushed binary.

        An unset or empty `build_id` is generated, and an unset or empty
        `name` defaults to the ID. With `exist_ok`, an existing build with
        the same ID is returned instead.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        build_id : str, optional
            ID of the build. Generated when not set.
        name : str, optional
            Name of the build. Defaults to its ID.
        description : str, optional
            Description of the build.
        exist_ok : bool, default=False
            Whether to return the build with this ID if it exists, instead
            of creating one. Needs `build_id`.

        Returns
        -------
        Build
            The new build, or the existing one with `exist_ok`.

        Raises
        ------
        InvalidError
            Before any request, if `exist_ok` is set without a `build_id`.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> build = platform.create_build(
        ...     workspace_id="routing",
        ...     build_id="v1",
        ...     description="First build.",
        ... )  # doctest: +SKIP
        >>> build.name  # doctest: +SKIP
        'v1'
        """
        return _parse(
            Build,
            _core.platform_create_build(self._inner, workspace_id, build_id, name, description, exist_ok),
        )

    def get_build(self, workspace_id: str, build_id: str) -> Build:
        """
        Get a build.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        build_id : str
            ID of the build.

        Returns
        -------
        Build
            The build.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            build does not exist. See `Platform` for the errors that every
            method raises.

        See Also
        --------
        build_exists : Check whether a build exists.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> build = platform.get_build(workspace_id="routing", build_id="v1")  # doctest: +SKIP
        >>> build.executable.requirements.executable_type  # doctest: +SKIP
        'python'
        """
        return _parse(Build, _core.platform_get_build(self._inner, workspace_id, build_id))

    def build_exists(self, workspace_id: str, build_id: str) -> bool:
        """
        Check whether a build exists.

        Returns `False` when the platform answers `404 Not Found`.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        build_id : str
            ID of the build.

        Returns
        -------
        bool
            Whether the build exists.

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
        >>> platform.build_exists(workspace_id="routing", build_id="v1")  # doctest: +SKIP
        True
        """
        return _core.platform_build_exists(self._inner, workspace_id, build_id)

    def list_builds(self, workspace_id: str) -> list[Build]:
        """
        List the builds of a workspace.

        Reads every page of the list.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        list of Build
            Every build of the workspace.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> [build.build_id for build in platform.list_builds(workspace_id="routing")]  # doctest: +SKIP
        ['v1', 'v2']
        """
        return _parse(list[Build], _core.platform_list_builds(self._inner, workspace_id))

    def update_build(
        self,
        workspace_id: str,
        build_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> Build:
        """
        Update a build.

        Fields left unset keep their values. An empty string counts as set.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        build_id : str
            ID of the build.
        name : str, optional
            New name of the build.
        description : str, optional
            New description of the build.

        Returns
        -------
        Build
            The updated build.

        Raises
        ------
        InvalidError
            Before any request, if neither `name` nor `description` is set.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> build = platform.update_build(
        ...     workspace_id="routing",
        ...     build_id="v1",
        ...     description="The first build, with the new solver.",
        ... )  # doctest: +SKIP
        >>> build.description  # doctest: +SKIP
        'The first build, with the new solver.'
        """
        return _parse(Build, _core.platform_update_build(self._inner, workspace_id, build_id, name, description))

    def delete_build(self, workspace_id: str, build_id: str) -> None:
        """
        Delete a build.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        build_id : str
            ID of the build.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_build(workspace_id="routing", build_id="v1")  # doctest: +SKIP
        """
        _core.platform_delete_build(self._inner, workspace_id, build_id)
