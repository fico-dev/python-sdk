"""The acceptance test methods of `Platform`, from the Rust SDK's `decision/platform/acceptance.rs`."""

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.acceptance import AcceptanceTest, Metric
from fico_sdk.decision._types.polling import PollingOptions

__all__ = ["AcceptanceMixin"]


class AcceptanceMixin(_PlatformBase):
    """The acceptance test methods of `Platform`."""

    def create_acceptance(
        self,
        workspace_id: str,
        baseline_instance_id: str,
        candidate_instance_id: str,
        input_set_id: str,
        metrics: list[Metric],
        acceptance_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
    ) -> AcceptanceTest:
        """
        Create an acceptance test that compares a candidate instance with a baseline.

        It reads the input set, then creates the batch experiment that runs
        every input of it on both instances, with the acceptance test's ID,
        then the acceptance test on it. An unset or empty `acceptance_id` is
        generated, and an unset or empty `name` defaults to the ID. Follow
        the test with `get_acceptance` and `polling`.

        If creating the acceptance test fails, its batch experiment stays,
        with the test's ID, so creating the test again with the same
        `acceptance_id` fails. Retry without `acceptance_id`, or with a new
        one.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        baseline_instance_id : str
            ID of the instance to compare the candidate with.
        candidate_instance_id : str
            ID of the instance to test.
        input_set_id : str
            ID of the input set to test on. Both instances run every input
            in it.
        metrics : list of Metric
            The metrics that decide whether the candidate passes. Needs at
            least one.
        acceptance_id : str, optional
            ID of the acceptance test. Generated when not set.
        name : str, optional
            Name of the acceptance test. Defaults to its ID.
        description : str, optional
            Description of the acceptance test.

        Returns
        -------
        AcceptanceTest
            The new acceptance test, as the platform's create returns it,
            with no status or results yet.

        Raises
        ------
        InvalidError
            Before any request, if `input_set_id`, `baseline_instance_id`,
            `candidate_instance_id` or `metrics` is empty, or a metric has
            an empty `field` or an `UNKNOWN` value; and after the batch
            experiment is created, if the platform gives it another ID than
            the acceptance test's.
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            input set does not exist. See `Platform` for the errors that
            every method raises.

        See Also
        --------
        get_acceptance : Get an acceptance test, and wait for its results.

        Examples
        --------
        >>> from fico_sdk.decision import (
        ...     Comparison,
        ...     Metric,
        ...     MetricParams,
        ...     MetricTolerance,
        ...     MetricToleranceType,
        ...     MetricType,
        ...     Platform,
        ...     StatisticType,
        ... )
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> test = platform.create_acceptance(
        ...     workspace_id="routing",
        ...     baseline_instance_id="production",
        ...     candidate_instance_id="candidate",
        ...     input_set_id="last-week",
        ...     metrics=[
        ...         Metric(
        ...             field="result.value",
        ...             metric_type=MetricType.DIRECT_COMPARISON,
        ...             params=MetricParams(
        ...                 operator=Comparison.LESS_THAN_OR_EQUAL_TO,
        ...                 tolerance=MetricTolerance(tolerance_type=MetricToleranceType.RELATIVE, value=5),
        ...             ),
        ...             statistic=StatisticType.MEAN,
        ...         )
        ...     ],
        ...     acceptance_id="version-2",
        ... )  # doctest: +SKIP
        >>> test.acceptance_id  # doctest: +SKIP
        'version-2'
        """
        return _parse(
            AcceptanceTest,
            _core.platform_create_acceptance(
                self._inner,
                workspace_id,
                acceptance_id,
                name,
                description,
                baseline_instance_id,
                candidate_instance_id,
                input_set_id,
                _json(metrics),
            ),
        )

    def get_acceptance(
        self,
        workspace_id: str,
        acceptance_id: str,
        polling: PollingOptions | None = None,
    ) -> AcceptanceTest:
        """
        Get an acceptance test, including its results and its runs.

        The runs come from a second request, to the batch experiment that ran
        them, which pages through all of them. With `polling`, waits until
        the acceptance test reaches a terminal status, and returns the state
        that ended polling, with its runs. A status this version of the SDK
        does not know is not terminal, so if the platform adds a final
        status, polling waits until a limit or the caller's own timeout
        stops it.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        acceptance_id : str
            ID of the acceptance test.
        polling : PollingOptions, optional
            How to poll until the acceptance test reaches a terminal status.
            When `None`, makes one request and returns the acceptance test
            as it is now. With the defaults of `PollingOptions`, polling has
            no time or try limit.

        Returns
        -------
        AcceptanceTest
            The acceptance test, with its status, its results once it has
            completed, and its runs.

        Raises
        ------
        WaitError
            If `polling` runs out of time or tries.
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            acceptance test does not exist. See `Platform` for the errors
            that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> test = platform.get_acceptance(
        ...     workspace_id="routing",
        ...     acceptance_id="version-2",
        ...     polling=PollingOptions(max_duration=1800),
        ... )  # doctest: +SKIP
        >>> test.results.passed  # doctest: +SKIP
        True
        """
        return _parse(
            AcceptanceTest,
            _core.platform_get_acceptance(self._inner, workspace_id, acceptance_id, _json(polling)),
        )

    def list_acceptances(self, workspace_id: str) -> list[AcceptanceTest]:
        """
        List the acceptance tests of a workspace, without their runs.

        Reads every page of the list.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        list of AcceptanceTest
            Every acceptance test of the workspace.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> [test.acceptance_id for test in platform.list_acceptances(workspace_id="routing")]  # doctest: +SKIP
        ['version-2', 'version-3']
        """
        return _parse(list[AcceptanceTest], _core.platform_list_acceptances(self._inner, workspace_id))

    def update_acceptance(
        self,
        workspace_id: str,
        acceptance_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> AcceptanceTest:
        """
        Update an acceptance test.

        Only the fields that are set change. The platform returns the test's
        ID, name, description and timestamps.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        acceptance_id : str
            ID of the acceptance test.
        name : str, optional
            New name of the acceptance test.
        description : str, optional
            New description of the acceptance test.

        Returns
        -------
        AcceptanceTest
            The updated acceptance test: its ID, name, description and
            timestamps.

        Raises
        ------
        InvalidError
            Before any request, if neither `name` nor `description` is set,
            or both are empty strings.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> test = platform.update_acceptance(
        ...     workspace_id="routing",
        ...     acceptance_id="version-2",
        ...     description="Version 2 against production.",
        ... )  # doctest: +SKIP
        >>> test.description  # doctest: +SKIP
        'Version 2 against production.'
        """
        return _parse(
            AcceptanceTest,
            _core.platform_update_acceptance(self._inner, workspace_id, acceptance_id, name, description),
        )

    def delete_acceptance(
        self,
        workspace_id: str,
        acceptance_id: str,
        polling: PollingOptions | None = None,
    ) -> None:
        """
        Delete an acceptance test, and the batch experiment that ran its runs, with them.

        The test goes first, since the platform refuses to delete a batch
        experiment that a test points at. A batch experiment that another
        acceptance test also uses stays. The platform deletes the batch
        experiment in the background: with `polling`, this waits until a
        GET of it is a 404.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        acceptance_id : str
            ID of the acceptance test.
        polling : PollingOptions, optional
            How to poll until the acceptance test's batch experiment is gone.
            When `None`, returns once the platform accepts its delete, which
            it finishes later. With the defaults of `PollingOptions`, polling
            has no time or try limit.

        Raises
        ------
        WaitError
            If `polling` runs out of time or tries, or if the platform
            reports that the batch experiment's delete failed.
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            acceptance test does not exist. If the test is deleted but the
            request that deletes its batch experiment fails, raises that
            request's error, whose URL names the batch experiment: a second
            call can't retry it, since the test is gone. See `Platform` for
            the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_acceptance(
        ...     workspace_id="routing",
        ...     acceptance_id="version-2",
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        """
        _core.platform_delete_acceptance(self._inner, workspace_id, acceptance_id, _json(polling))
