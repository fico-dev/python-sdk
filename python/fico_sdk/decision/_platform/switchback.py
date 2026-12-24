"""The switchback test methods of `Platform`, from the Rust SDK's `decision/platform/switchback.rs`."""

from datetime import datetime

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.polling import PollingOptions
from fico_sdk.decision._types.shadow import StopIntent
from fico_sdk.decision._types.switchback import SwitchbackTest, SwitchbackTestMetadata, TestComparisonSingle

__all__ = ["SwitchbackMixin"]


class SwitchbackMixin(_PlatformBase):
    """The switchback test methods of `Platform`."""

    def create_switchback(
        self,
        workspace_id: str,
        comparison: TestComparisonSingle,
        unit_duration_minutes: float,
        units: int,
        switchback_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        start: str | datetime | None = None,
    ) -> SwitchbackTest:
        """
        Create a switchback test, as a draft.

        Start it with `start_switchback`; `start` only delays when its plan
        begins. An unset or empty `switchback_id` is generated, an unset or
        empty `name` defaults to the ID, and an empty `start` counts as
        unset.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        comparison : TestComparisonSingle
            The baseline instance and the candidate instance to alternate
            between.
        unit_duration_minutes : float
            How long each unit of the plan lasts, in minutes, from 1 to 10080
            (a week).
        units : int
            Number of units in the plan, from 1 to 1000. Each unit runs the
            baseline or the candidate instance, picked at random.
        switchback_id : str, optional
            ID of the switchback test. Generated when not set.
        name : str, optional
            Name of the switchback test. Defaults to its ID.
        description : str, optional
            Description of the switchback test.
        start : str or datetime, optional
            When the plan's first unit begins, in the future: an RFC 3339
            timestamp, e.g. `2026-10-13T15:00:00Z`, or a `datetime` with a
            time zone, which is sent as its ISO 8601 text. It does not start
            the test: start the test before then. When `None`, the plan
            begins when the test starts.

        Returns
        -------
        SwitchbackTest
            The new switchback test, a draft.

        Raises
        ------
        InvalidError
            Before any request, if `unit_duration_minutes` is not between 1
            and 10080, `units` is not between 1 and 1000, or `start` is not
            an RFC 3339 timestamp, as a `datetime` without a time zone is
            not.
        ValueError
            Before any request, if `unit_duration_minutes` is not a finite
            number, or `units` is not a non-negative integer that fits in 32
            bits, as the bridge reads them.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        See Also
        --------
        start_switchback : Start a switchback test.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, TestComparisonSingle
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> test = platform.create_switchback(
        ...     workspace_id="routing",
        ...     comparison=TestComparisonSingle(
        ...         baseline_instance_id="production",
        ...         candidate_instance_id="candidate",
        ...     ),
        ...     unit_duration_minutes=60,
        ...     units=48,
        ...     name="Rainy days",
        ... )  # doctest: +SKIP
        >>> test.status  # doctest: +SKIP
        <ExperimentStatus.DRAFT: 'draft'>
        """
        return _parse(
            SwitchbackTest,
            _core.platform_create_switchback(
                self._inner,
                workspace_id,
                switchback_id,
                name,
                description,
                comparison.to_json().encode(),
                unit_duration_minutes,
                units,
                start.isoformat() if isinstance(start, datetime) else start,
            ),
        )

    def get_switchback(self, workspace_id: str, switchback_id: str) -> SwitchbackTest:
        """
        Get a switchback test, including its runs.

        Reads every page of its runs.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        switchback_id : str
            ID of the switchback test.

        Returns
        -------
        SwitchbackTest
            The switchback test, with its runs.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            switchback test does not exist. See `Platform` for the errors
            that every method raises.

        See Also
        --------
        get_switchback_metadata : Get the metadata of a switchback test, without its runs.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> test = platform.get_switchback(workspace_id="routing", switchback_id="switchback-1")  # doctest: +SKIP
        >>> [run.id for run in test.runs]  # doctest: +SKIP
        ['run-1', 'run-2']
        """
        return _parse(SwitchbackTest, _core.platform_get_switchback(self._inner, workspace_id, switchback_id))

    def list_switchbacks(self, workspace_id: str) -> list[SwitchbackTest]:
        """
        List the switchback tests of a workspace.

        Reads every page of the list.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        list of SwitchbackTest
            Every switchback test of the workspace, without their runs.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> [test.switchback_id for test in platform.list_switchbacks(workspace_id="routing")]  # doctest: +SKIP
        ['switchback-1', 'switchback-2']
        """
        return _parse(list[SwitchbackTest], _core.platform_list_switchbacks(self._inner, workspace_id))

    def get_switchback_metadata(self, workspace_id: str, switchback_id: str) -> SwitchbackTestMetadata:
        """
        Get the metadata of a switchback test, without its runs.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        switchback_id : str
            ID of the switchback test.

        Returns
        -------
        SwitchbackTestMetadata
            The metadata of the switchback test.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            switchback test does not exist. See `Platform` for the errors
            that every method raises.

        See Also
        --------
        get_switchback : Get a switchback test, including its runs.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> metadata = platform.get_switchback_metadata(
        ...     workspace_id="routing",
        ...     switchback_id="switchback-1",
        ... )  # doctest: +SKIP
        >>> metadata.status  # doctest: +SKIP
        <ExperimentStatus.STARTED: 'started'>
        """
        return _parse(
            SwitchbackTestMetadata,
            _core.platform_get_switchback_metadata(self._inner, workspace_id, switchback_id),
        )

    def start_switchback(self, workspace_id: str, switchback_id: str) -> None:
        """
        Start a switchback test.

        The test must be a draft. Starting a test that already started does
        nothing.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        switchback_id : str
            ID of the switchback test.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        See Also
        --------
        stop_switchback : Stop a switchback test.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.start_switchback(workspace_id="routing", switchback_id="switchback-1")  # doctest: +SKIP
        """
        _core.platform_start_switchback(self._inner, workspace_id, switchback_id)

    def stop_switchback(
        self,
        workspace_id: str,
        switchback_id: str,
        intent: StopIntent,
        polling: PollingOptions | None = None,
    ) -> None:
        """
        Stop a switchback test.

        The test must have started. The platform stops it in the background:
        with `polling`, this waits until its status is terminal. Its metadata
        then has the status it ended with.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        switchback_id : str
            ID of the switchback test.
        intent : StopIntent
            Whether to mark the switchback test as completed or as canceled.
        polling : PollingOptions, optional
            How to poll until the switchback test has stopped. When `None`,
            returns once the platform accepts the stop, which it finishes
            later. With the defaults of `PollingOptions`, polling has no time
            or try limit.

        Raises
        ------
        WaitError
            If `polling` runs out of time or tries.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions, StopIntent
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.stop_switchback(
        ...     workspace_id="routing",
        ...     switchback_id="switchback-1",
        ...     intent=StopIntent.COMPLETE,
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        """
        _core.platform_stop_switchback(self._inner, workspace_id, switchback_id, intent, _json(polling))

    def update_switchback(
        self,
        workspace_id: str,
        switchback_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> SwitchbackTest:
        """
        Update a switchback test.

        Only the fields that are set change. The platform returns the test's
        ID, name, description and timestamps.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        switchback_id : str
            ID of the switchback test.
        name : str, optional
            New name of the switchback test.
        description : str, optional
            New description of the switchback test.

        Returns
        -------
        SwitchbackTest
            The updated switchback test, with only its ID, name, description
            and timestamps.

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
        >>> test = platform.update_switchback(
        ...     workspace_id="routing",
        ...     switchback_id="switchback-1",
        ...     description="Version 2 against production.",
        ... )  # doctest: +SKIP
        >>> test.description  # doctest: +SKIP
        'Version 2 against production.'
        """
        return _parse(
            SwitchbackTest,
            _core.platform_update_switchback(self._inner, workspace_id, switchback_id, name, description),
        )

    def delete_switchback(
        self,
        workspace_id: str,
        switchback_id: str,
        polling: PollingOptions | None = None,
    ) -> None:
        """
        Delete a switchback test.

        Its runs stay, since they are production runs: the platform only
        removes their link to the test. The platform deletes the test in the
        background, canceling it first if it is running, so it can still be
        read for a short while: with `polling`, this waits until a GET of it
        is a 404.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        switchback_id : str
            ID of the switchback test.
        polling : PollingOptions, optional
            How to poll until the switchback test is gone. When `None`,
            returns once the platform accepts the delete, which it finishes
            later. With the defaults of `PollingOptions`, polling has no time
            or try limit.

        Raises
        ------
        WaitError
            If `polling` runs out of time or tries, or if the platform
            reports that the delete failed.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_switchback(
        ...     workspace_id="routing",
        ...     switchback_id="switchback-1",
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        """
        _core.platform_delete_switchback(self._inner, workspace_id, switchback_id, _json(polling))
