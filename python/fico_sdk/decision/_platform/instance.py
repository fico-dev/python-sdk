"""The instance methods of `Platform`, from the Rust SDK's `decision/platform/instance.rs`."""

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.instance import Instance, InstanceConfiguration

__all__ = ["InstanceMixin"]


class InstanceMixin(_PlatformBase):
    """The instance methods of `Platform`."""

    def create_instance(
        self,
        workspace_id: str,
        build_id: str,
        instance_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        configuration: InstanceConfiguration | None = None,
        exist_ok: bool = False,
    ) -> Instance:
        """
        Create an instance that runs a build.

        An unset or empty `instance_id` is generated, and an unset or empty
        `name` defaults to the ID. With `exist_ok`, an existing instance
        with the same ID is returned instead.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        build_id : str
            ID of the build the instance runs.
        instance_id : str, optional
            ID of the instance. Generated when not set. Can't be `default`,
            which names the workspace's default instance.
        name : str, optional
            Name of the instance. Defaults to its ID.
        description : str, optional
            Description of the instance.
        configuration : InstanceConfiguration, optional
            Configuration to run the build with. The platform's defaults
            apply to the fields that are not set.
        exist_ok : bool, default=False
            Whether to return the instance with this ID if it exists,
            instead of creating one. Needs `instance_id`.

        Returns
        -------
        Instance
            The new instance, or the existing one with `exist_ok`.

        Raises
        ------
        InvalidError
            Before any request, if `instance_id` is `default`
            (`DEFAULT_INSTANCE_ID`), which is reserved, if `exist_ok` is set
            without an `instance_id`, or if the configuration is invalid: a
            queuing priority outside 1 to 9, an `integration_id` with an
            execution class other than `integration`, or an `UNKNOWN` input
            format.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import InstanceConfiguration, Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> instance = platform.create_instance(
        ...     workspace_id="routing",
        ...     build_id="v1",
        ...     instance_id="prod",
        ...     configuration=InstanceConfiguration(execution_class="small"),
        ... )  # doctest: +SKIP
        >>> instance.name  # doctest: +SKIP
        'prod'
        """
        return _parse(
            Instance,
            _core.platform_create_instance(
                self._inner,
                workspace_id,
                build_id,
                instance_id,
                name,
                description,
                _json(configuration),
                exist_ok,
            ),
        )

    def get_instance(self, workspace_id: str, instance_id: str) -> Instance:
        """
        Get an instance.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        instance_id : str
            ID of the instance.

        Returns
        -------
        Instance
            The instance.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            instance does not exist. See `Platform` for the errors that
            every method raises.

        See Also
        --------
        instance_exists : Check whether an instance exists.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> instance = platform.get_instance(workspace_id="routing", instance_id="prod")  # doctest: +SKIP
        >>> instance.build_id  # doctest: +SKIP
        'v1'
        """
        return _parse(Instance, _core.platform_get_instance(self._inner, workspace_id, instance_id))

    def instance_exists(self, workspace_id: str, instance_id: str) -> bool:
        """
        Check whether an instance exists.

        Returns `False` when the platform answers `404 Not Found`.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        instance_id : str
            ID of the instance.

        Returns
        -------
        bool
            Whether the instance exists.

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
        >>> platform.instance_exists(workspace_id="routing", instance_id="prod")  # doctest: +SKIP
        True
        """
        return _core.platform_instance_exists(self._inner, workspace_id, instance_id)

    def list_instances(self, workspace_id: str) -> list[Instance]:
        """
        List the instances of a workspace.

        Reads every page of the list.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        list of Instance
            Every instance of the workspace.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> [instance.instance_id for instance in platform.list_instances(workspace_id="routing")]  # doctest: +SKIP
        ['latest', 'prod']
        """
        return _parse(list[Instance], _core.platform_list_instances(self._inner, workspace_id))

    def update_instance(
        self,
        workspace_id: str,
        instance_id: str,
        name: str | None = None,
        description: str | None = None,
        build_id: str | None = None,
        configuration: InstanceConfiguration | None = None,
        locked: bool | None = None,
    ) -> Instance:
        """
        Update an instance.

        Fields left unset keep their values, inside the configuration and
        its queuing settings too. `locked` alone only locks or unlocks the
        instance.

        The platform refuses to update a locked instance, so `locked=False`
        unlocks it before the other changes, and `locked=True` locks it
        after them.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        instance_id : str
            ID of the instance.
        name : str, optional
            New name of the instance.
        description : str, optional
            New description of the instance.
        build_id : str, optional
            ID of the new build the instance runs.
        configuration : InstanceConfiguration, optional
            Changes to the instance's configuration. Only the fields that are
            set change, and in `queuing`, only its fields that are set.
            `options` replaces all the options. An execution class other
            than `integration`, or an empty `integration_id`, removes the
            integration.
        locked : bool, optional
            Whether to lock (`True`) or unlock (`False`) the instance. A
            locked instance can't be updated or deleted. When `None`, leaves
            it as it is.

        Returns
        -------
        Instance
            The updated instance.

        Raises
        ------
        InvalidError
            Before any request, if `instance_id` is `default`
            (`DEFAULT_INSTANCE_ID`), which is reserved, if no field is set,
            or if the configuration is invalid, as in `create_instance`.
            Also, instead of sending an update that the platform would
            refuse, if the instance is locked and `locked` is not `False`.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> instance = platform.update_instance(
        ...     workspace_id="routing",
        ...     instance_id="prod",
        ...     build_id="v2",
        ...     locked=True,
        ... )  # doctest: +SKIP
        >>> instance.locked  # doctest: +SKIP
        True
        """
        return _parse(
            Instance,
            _core.platform_update_instance(
                self._inner,
                workspace_id,
                instance_id,
                name,
                description,
                build_id,
                _json(configuration),
                locked,
            ),
        )

    def delete_instance(self, workspace_id: str, instance_id: str) -> None:
        """
        Delete an instance.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        instance_id : str
            ID of the instance.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_instance(workspace_id="routing", instance_id="prod")  # doctest: +SKIP
        """
        _core.platform_delete_instance(self._inner, workspace_id, instance_id)
