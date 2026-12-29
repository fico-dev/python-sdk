"""The shadow test methods of `Platform`, from the Rust SDK's `decision/platform/shadow.rs`."""

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.polling import PollingOptions
from fico_sdk.decision._types.shadow import (
    ShadowTest,
    ShadowTestMetadata,
    StartEvents,
    StopIntent,
    TerminationEvents,
    TestComparison,
)

__all__ = ["ShadowMixin"]


class ShadowMixin(_PlatformBase):
    """The shadow test methods of `Platform`."""

    def create_shadow(
        self,
        workspace_id: str,
        comparisons: list[TestComparison],
        termination_events: TerminationEvents,
        shadow_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        start_events: StartEvents | None = None,
    ) -> ShadowTest:
        """
        Create a shadow test, as a draft.

        Start it with `start_shadow`. An unset or empty `shadow_id` is
        generated, and an unset or empty `name` defaults to the ID.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        comparisons : list of TestComparison
            The instances to compare: each baseline instance, with the
            candidate instances that run next to it on the same inputs. A
            baseline instance can be in only one comparison.
        termination_events : TerminationEvents
            When the shadow test ends: after a number of runs of its
            baseline instances, or at a time, whichever comes first.
        shadow_id : str, optional
            ID of the shadow test. Generated when not set.
        name : str, optional
            Name of the shadow test. Defaults to its ID.
        description : str, optional
            Description of the shadow test.
        start_events : StartEvents, optional
            When the shadow test begins comparing runs, once it is started.
            When `None`, it begins as soon as it is started.

        Returns
        -------
        ShadowTest
            The new shadow test, as a draft.

        Raises
        ------
        InvalidError
            Before any request, if `termination_events.maximum_runs` is not
            between 1 and 300, if a time is not an RFC 3339 timestamp (a
            `datetime` without a time zone), or if a baseline instance is in
            more than one comparison.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        See Also
        --------
        start_shadow : Start a shadow test.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, TerminationEvents, TestComparison
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> shadow = platform.create_shadow(
        ...     workspace_id="routing",
        ...     comparisons=[TestComparison(baseline_instance_id="production", candidate_instance_ids=["staging"])],
        ...     termination_events=TerminationEvents(maximum_runs=100),
        ...     shadow_id="faster-routes",
        ... )  # doctest: +SKIP
        >>> shadow.status  # doctest: +SKIP
        <ExperimentStatus.DRAFT: 'draft'>
        """
        return _parse(
            ShadowTest,
            _core.platform_create_shadow(
                self._inner,
                workspace_id,
                shadow_id,
                name,
                description,
                _json(comparisons),
                _json(termination_events),
                _json(start_events),
            ),
        )

    def get_shadow(self, workspace_id: str, shadow_id: str) -> ShadowTest:
        """
        Get a shadow test, including its runs.

        The runs come from a second request, which reads every page of
        them.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        shadow_id : str
            ID of the shadow test.

        Returns
        -------
        ShadowTest
            The shadow test, with its runs.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            shadow test does not exist. See `Platform` for the errors that
            every method raises.

        See Also
        --------
        get_shadow_metadata : Get the metadata of a shadow test, without its runs.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> shadow = platform.get_shadow(workspace_id="routing", shadow_id="faster-routes")  # doctest: +SKIP
        >>> [run.instance_id for run in shadow.runs]  # doctest: +SKIP
        ['production', 'staging']
        """
        return _parse(ShadowTest, _core.platform_get_shadow(self._inner, workspace_id, shadow_id))

    def list_shadows(self, workspace_id: str) -> list[ShadowTest]:
        """
        List the shadow tests of a workspace.

        Reads every page of the list. The shadow tests have no runs: get
        them with `get_shadow`.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        list of ShadowTest
            Every shadow test of the workspace.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> [shadow.shadow_id for shadow in platform.list_shadows(workspace_id="routing")]  # doctest: +SKIP
        ['faster-routes']
        """
        return _parse(list[ShadowTest], _core.platform_list_shadows(self._inner, workspace_id))

    def get_shadow_metadata(self, workspace_id: str, shadow_id: str) -> ShadowTestMetadata:
        """
        Get the metadata of a shadow test, without its runs.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        shadow_id : str
            ID of the shadow test.

        Returns
        -------
        ShadowTestMetadata
            The shadow test's metadata, such as its status.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            shadow test does not exist. See `Platform` for the errors that
            every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> metadata = platform.get_shadow_metadata(workspace_id="routing", shadow_id="faster-routes")  # doctest: +SKIP
        >>> metadata.status  # doctest: +SKIP
        <ExperimentStatus.STARTED: 'started'>
        """
        return _parse(ShadowTestMetadata, _core.platform_get_shadow_metadata(self._inner, workspace_id, shadow_id))

    def start_shadow(self, workspace_id: str, shadow_id: str) -> None:
        """
        Start a shadow test.

        The shadow test must be a draft, see `create_shadow`. Starting one
        that already started does nothing.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        shadow_id : str
            ID of the shadow test.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        See Also
        --------
        stop_shadow : Stop a shadow test.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.start_shadow(workspace_id="routing", shadow_id="faster-routes")  # doctest: +SKIP
        """
        _core.platform_start_shadow(self._inner, workspace_id, shadow_id)

    def stop_shadow(
        self,
        workspace_id: str,
        shadow_id: str,
        intent: StopIntent,
        polling: PollingOptions | None = None,
    ) -> None:
        """
        Stop a shadow test.

        The shadow test must have started. `intent` says whether it is
        marked as completed or canceled. The platform stops it in the
        background: with `polling`, this waits until its status is
        terminal. Its metadata then has the status it ended with.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        shadow_id : str
            ID of the shadow test.
        intent : StopIntent
            Whether the stopped shadow test is marked as completed or
            canceled.
        polling : PollingOptions, optional
            How to poll until the shadow test has stopped. When `None`,
            returns once the platform accepts the stop, which it finishes
            later. With the defaults of `PollingOptions`, polling has no
            time or try limit.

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
        >>> platform.stop_shadow(
        ...     workspace_id="routing",
        ...     shadow_id="faster-routes",
        ...     intent=StopIntent.COMPLETE,
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        """
        _core.platform_stop_shadow(self._inner, workspace_id, shadow_id, intent, _json(polling))

    def update_shadow(
        self,
        workspace_id: str,
        shadow_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> ShadowTest:
        """
        Update a shadow test.

        Fields left unset keep their values. The platform answers with the
        shadow test's ID, name, description and timestamps only, so the
        result's other fields are `None`.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        shadow_id : str
            ID of the shadow test.
        name : str, optional
            New name of the shadow test.
        description : str, optional
            New description of the shadow test.

        Returns
        -------
        ShadowTest
            The updated shadow test, with its ID, name, description and
            timestamps only.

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
        >>> shadow = platform.update_shadow(
        ...     workspace_id="routing",
        ...     shadow_id="faster-routes",
        ...     description="Staging and canary against production.",
        ... )  # doctest: +SKIP
        >>> shadow.description  # doctest: +SKIP
        'Staging and canary against production.'
        """
        return _parse(
            ShadowTest,
            _core.platform_update_shadow(self._inner, workspace_id, shadow_id, name, description),
        )

    def delete_shadow(self, workspace_id: str, shadow_id: str, polling: PollingOptions | None = None) -> None:
        """
        Delete a shadow test.

        The platform deletes it in the background: with `polling`, this
        waits until a GET of it is a 404.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        shadow_id : str
            ID of the shadow test.
        polling : PollingOptions, optional
            How to poll until the shadow test is gone. When `None`, returns
            once the platform accepts the delete, which it finishes later.
            With the defaults of `PollingOptions`, polling has no time or try
            limit.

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
        >>> platform.delete_shadow(
        ...     workspace_id="routing",
        ...     shadow_id="faster-routes",
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        """
        _core.platform_delete_shadow(self._inner, workspace_id, shadow_id, _json(polling))
