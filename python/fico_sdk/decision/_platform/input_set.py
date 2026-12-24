"""The input set methods of `Platform`, from the Rust SDK's `decision/platform/input_set.rs`."""

from datetime import datetime

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.input_set import InputSet, ManagedInput
from fico_sdk.decision._types.polling import PollingOptions

__all__ = ["InputSetMixin"]


def _timestamp(value: datetime | str | None) -> str | None:
    """Return `value` as the text that the Rust SDK reads: a `datetime` in ISO 8601, a string as it is."""
    return value.isoformat() if isinstance(value, datetime) else value


class InputSetMixin(_PlatformBase):
    """The input set methods of `Platform`."""

    def create_input_set(
        self,
        workspace_id: str,
        input_set_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        instance_id: str | None = None,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        maximum_runs: int | None = None,
        run_ids: list[str] | None = None,
        inputs: list[ManagedInput] | None = None,
    ) -> InputSet:
        """
        Create an input set: a named group of inputs for experiments.

        The inputs come from one source: the runs of `instance_id` between
        `start_time` and `end_time`, the runs in `run_ids`, or the managed
        inputs in `inputs`. An unset or empty `input_set_id` is generated,
        an unset or empty `name` defaults to the ID, and an empty
        `start_time` or `end_time` counts as unset.

        An input set holds at most 20 `run_ids`. Managed inputs and the runs
        of a time range are limited by `maximum_runs`, and by the platform's
        maximum, which is 1,000 in the cloud's deployments.

        For the instance `default` (`DEFAULT_INSTANCE_ID`), the workspace is
        read first, for its default instance.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        input_set_id : str, optional
            ID of the input set. Generated when not set.
        name : str, optional
            Name of the input set. Defaults to its ID.
        description : str, optional
            Description of the input set.
        instance_id : str, optional
            ID of the instance whose runs between `start_time` and
            `end_time` make up the input set. `default` names the
            workspace's default instance, or `latest` when the workspace has
            none. Not with `run_ids` or `inputs`.
        start_time : datetime or str, optional
            Start of the time range of the instance's runs: a `datetime`
            with a time zone, or an RFC 3339 timestamp. Defaults to a day
            before `end_time`.
        end_time : datetime or str, optional
            End of the time range of the instance's runs: a `datetime` with
            a time zone, or an RFC 3339 timestamp. Defaults to now.
        maximum_runs : int, optional
            Most runs or inputs the input set can hold. Unset or 0 means the
            platform's maximum.
        run_ids : list of str, optional
            IDs of the runs whose inputs make up the input set. Not with
            `inputs`.
        inputs : list of ManagedInput, optional
            Managed inputs that make up the input set. Each needs its ID.

        Returns
        -------
        InputSet
            The new input set.

        Raises
        ------
        InvalidError
            Before any request, if `start_time` or `end_time` is not an RFC
            3339 timestamp (a `datetime` without a time zone included), if
            no source is set or more than one (a time range or
            `instance_id`, `run_ids`, and `inputs`), if `run_ids` has more
            than 20 items, or if `inputs` or `maximum_runs` is over 1,000.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from datetime import UTC, datetime
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> input_set = platform.create_input_set(
        ...     workspace_id="routing",
        ...     input_set_id="last-week",
        ...     instance_id="production",
        ...     start_time=datetime(2026, 9, 24, tzinfo=UTC),
        ...     end_time=datetime(2026, 10, 1, tzinfo=UTC),
        ... )  # doctest: +SKIP
        >>> input_set.input_ids  # doctest: +SKIP
        ['run-1', 'run-2']
        """
        return _parse(
            InputSet,
            _core.platform_create_input_set(
                self._inner,
                workspace_id,
                input_set_id,
                name,
                description,
                instance_id,
                _timestamp(start_time),
                _timestamp(end_time),
                maximum_runs,
                _json(run_ids),
                _json(inputs),
            ),
        )

    def get_input_set(self, workspace_id: str, input_set_id: str) -> InputSet:
        """
        Get an input set.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        input_set_id : str
            ID of the input set.

        Returns
        -------
        InputSet
            The input set.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            input set does not exist. See `Platform` for the errors that
            every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> input_set = platform.get_input_set(workspace_id="routing", input_set_id="weekdays")  # doctest: +SKIP
        >>> [managed_input.managed_input_id for managed_input in input_set.inputs]  # doctest: +SKIP
        ['monday', 'tuesday']
        """
        return _parse(InputSet, _core.platform_get_input_set(self._inner, workspace_id, input_set_id))

    def list_input_sets(self, workspace_id: str) -> list[InputSet]:
        """
        List the input sets of a workspace.

        Reads every page of the list.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        list of InputSet
            Every input set of the workspace.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> [input_set.input_set_id for input_set in platform.list_input_sets(workspace_id="routing")]  # doctest: +SKIP
        ['last-week', 'weekdays']
        """
        return _parse(list[InputSet], _core.platform_list_input_sets(self._inner, workspace_id))

    def update_input_set(
        self,
        workspace_id: str,
        input_set_id: str,
        name: str | None = None,
        description: str | None = None,
        inputs: list[ManagedInput] | None = None,
    ) -> InputSet:
        """
        Update an input set.

        Fields left unset keep their values. An empty string counts as set.
        `inputs` replaces the managed inputs, so an empty list removes them.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        input_set_id : str
            ID of the input set.
        name : str, optional
            New name of the input set.
        description : str, optional
            New description of the input set.
        inputs : list of ManagedInput, optional
            Managed inputs that replace the input set's current ones. An
            empty list removes them all.

        Returns
        -------
        InputSet
            The updated input set.

        Raises
        ------
        InvalidError
            Before any request, if no field is set.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import ManagedInput, Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> input_set = platform.update_input_set(
        ...     workspace_id="routing",
        ...     input_set_id="weekdays",
        ...     inputs=[ManagedInput(managed_input_id="monday"), ManagedInput(managed_input_id="friday")],
        ... )  # doctest: +SKIP
        >>> [managed_input.managed_input_id for managed_input in input_set.inputs]  # doctest: +SKIP
        ['monday', 'friday']
        """
        return _parse(
            InputSet,
            _core.platform_update_input_set(self._inner, workspace_id, input_set_id, name, description, _json(inputs)),
        )

    def delete_input_set(self, workspace_id: str, input_set_id: str, polling: PollingOptions | None = None) -> None:
        """
        Delete an input set.

        The platform deletes it in the background, and not at all while an
        experiment uses it, without saying so: with `polling`, this waits
        until a GET of it is a 404, so set a limit.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        input_set_id : str
            ID of the input set.
        polling : PollingOptions, optional
            How to poll until the input set is gone. When `None`, returns
            once the platform accepts the delete, which it finishes later.
            With the defaults of `PollingOptions`, polling has no time or try
            limit.

        Raises
        ------
        WaitError
            If `polling` runs out of time or tries.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_input_set(
        ...     workspace_id="routing",
        ...     input_set_id="last-week",
        ...     polling=PollingOptions(max_duration=60),
        ... )  # doctest: +SKIP
        """
        _core.platform_delete_input_set(self._inner, workspace_id, input_set_id, _json(polling))
