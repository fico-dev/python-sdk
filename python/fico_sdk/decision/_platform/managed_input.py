"""The managed input methods of `Platform`, from the Rust SDK's `decision/platform/managed_input.rs`."""

from fico_sdk import _core
from fico_sdk._convert import _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.input_set import ManagedInput
from fico_sdk.decision._types.run import ContentFormat

__all__ = ["ManagedInputMixin"]


class ManagedInputMixin(_PlatformBase):
    """The managed input methods of `Platform`."""

    def create_managed_input(
        self,
        workspace_id: str,
        managed_input_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        upload_id: str | None = None,
        run_id: str | None = None,
        content_format: ContentFormat | None = None,
    ) -> ManagedInput:
        """
        Create a managed input from an upload or from a run's input.

        Exactly one of `upload_id` and `run_id` must be set; an empty one
        counts as unset. An unset or empty `managed_input_id` is generated,
        an unset or empty `name` defaults to the ID, and `content_format`,
        JSON by default, is the format of both the input and the output.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        managed_input_id : str, optional
            ID of the managed input. Generated when not set.
        name : str, optional
            Name of the managed input. Defaults to its ID.
        description : str, optional
            Description of the managed input.
        upload_id : str, optional
            ID of the upload whose data becomes the managed input. Not with
            `run_id`.
        run_id : str, optional
            ID of the run whose input becomes the managed input. Not with
            `upload_id`.
        content_format : ContentFormat, optional
            Content format of the managed input. Defaults to JSON. With
            `run_id`, it must match the run's input.

        Returns
        -------
        ManagedInput
            The new managed input.

        Raises
        ------
        InvalidError
            Before any request, unless exactly one of `upload_id` and
            `run_id` is set.
        ValueError
            If `content_format` is not a value the Rust SDK reads, such as
            `ContentFormat.UNKNOWN`.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import ContentFormat, Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> managed_input = platform.create_managed_input(
        ...     workspace_id="routing",
        ...     managed_input_id="tuesday",
        ...     run_id="run-1",
        ...     content_format=ContentFormat.MULTI_FILE,
        ... )  # doctest: +SKIP
        >>> managed_input.run_id  # doctest: +SKIP
        'run-1'
        """
        return _parse(
            ManagedInput,
            _core.platform_create_managed_input(
                self._inner, workspace_id, managed_input_id, name, description, upload_id, run_id, content_format
            ),
        )

    def get_managed_input(self, workspace_id: str, managed_input_id: str) -> ManagedInput:
        """
        Get a managed input.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        managed_input_id : str
            ID of the managed input.

        Returns
        -------
        ManagedInput
            The managed input.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            managed input does not exist. See `Platform` for the errors that
            every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> managed_input = platform.get_managed_input(
        ...     workspace_id="routing",
        ...     managed_input_id="monday",
        ... )  # doctest: +SKIP
        >>> managed_input.name  # doctest: +SKIP
        'Monday'
        """
        return _parse(ManagedInput, _core.platform_get_managed_input(self._inner, workspace_id, managed_input_id))

    def list_managed_inputs(self, workspace_id: str) -> list[ManagedInput]:
        """
        List the managed inputs of a workspace.

        Reads every page of the list.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        list of ManagedInput
            Every managed input of the workspace.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> managed_inputs = platform.list_managed_inputs(workspace_id="routing")  # doctest: +SKIP
        >>> [managed_input.managed_input_id for managed_input in managed_inputs]  # doctest: +SKIP
        ['monday', 'tuesday']
        """
        return _parse(list[ManagedInput], _core.platform_list_managed_inputs(self._inner, workspace_id))

    def update_managed_input(
        self,
        workspace_id: str,
        managed_input_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> ManagedInput:
        """
        Update a managed input.

        Fields left unset keep their values. An empty string counts as set.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        managed_input_id : str
            ID of the managed input.
        name : str, optional
            New name of the managed input.
        description : str, optional
            New description of the managed input.

        Returns
        -------
        ManagedInput
            The updated managed input.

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
        >>> managed_input = platform.update_managed_input(
        ...     workspace_id="routing",
        ...     managed_input_id="monday",
        ...     description="Orders of a busy Monday.",
        ... )  # doctest: +SKIP
        >>> managed_input.description  # doctest: +SKIP
        'Orders of a busy Monday.'
        """
        return _parse(
            ManagedInput,
            _core.platform_update_managed_input(self._inner, workspace_id, managed_input_id, name, description),
        )

    def delete_managed_input(self, workspace_id: str, managed_input_id: str) -> None:
        """
        Delete a managed input.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        managed_input_id : str
            ID of the managed input.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_managed_input(workspace_id="routing", managed_input_id="monday")  # doctest: +SKIP
        """
        _core.platform_delete_managed_input(self._inner, workspace_id, managed_input_id)
