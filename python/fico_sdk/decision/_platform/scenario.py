"""The scenario test methods of `Platform`, from the Rust SDK's `decision/platform/scenario.rs`."""

from typing import cast

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.polling import PollingOptions
from fico_sdk.decision._types.scenario import (
    Scenario,
    ScenarioTest,
    ScenarioTestCreated,
    ScenarioTestInformation,
    ScenarioTestMetadata,
)

__all__ = ["ScenarioMixin"]


class ScenarioMixin(_PlatformBase):
    """The scenario test methods of `Platform`."""

    def create_scenario(
        self,
        workspace_id: str,
        scenarios: list[Scenario],
        scenario_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        repetitions: int | None = None,
    ) -> ScenarioTestCreated:
        """
        Create a scenario test from a list of scenarios.

        Each scenario runs its instance on each of its inputs with every
        combination of its option values, `repetitions + 1` times. For each
        scenario, in order, it gets the instance, then the input set: the
        existing one, or a new one of the scenario's managed inputs, or, for
        new data, a new one of managed inputs it creates by uploading each
        item. Then it creates the test, whose option sets are named
        `<scenario>_<n>`, with `<n>` from 0, and whose runs are numbered
        from 1.

        An unset or empty `scenario_id` is generated, an unset or empty
        `name` defaults to the ID, and a scenario with an unset or empty ID
        is `scenario-<n>`, with its position in the list from 1. The input
        sets and managed inputs it creates are named after the scenario, and
        stay if a later step fails.

        Returns the new test's ID. To wait for it, call `get_scenario` with
        `polling`.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        scenarios : list of Scenario
            The scenarios to run, each an instance with an input and options
            to try. Needs at least one.
        scenario_id : str, optional
            ID of the scenario test. Generated when not set.
        name : str, optional
            Name of the scenario test. Defaults to its ID.
        description : str, optional
            Description of the scenario test.
        repetitions : int, optional
            How many more times to run each run: 0, the default, runs each
            once, and 2 runs each three times. At most 999.

        Returns
        -------
        ScenarioTestCreated
            The ID of the new scenario test.

        Raises
        ------
        InvalidError
            Before any request, if the platform would reject the test only
            after the input sets exist: `scenarios` is empty, or two
            scenarios have the same ID; a scenario has no instance ID, or its
            `scenario_input_data` does not have the shape its
            `scenario_input_type` needs, is empty, or has more than 20
            inputs; an ID (the test's, a scenario's, or a scenario's instance
            or input set) is not 2 to 128 letters, digits, `.`, `-` and `_`,
            with a letter or digit at both ends; the name, which defaults to
            the ID, is not 3 to 128 printable ASCII characters, or it or the
            description (at most 256) starts with `-` or `'`, has `+`, `@`,
            `=` or `"`, or looks like an HTML tag; an option of a scenario's
            `configuration` has no values, or its name does not start with a
            letter or digit followed by letters, digits, `-`, `_`, `:` and
            `.`; a scenario has more than 100 options, or a combination of
            its option values is over 4 KiB; the scenarios need more than
            1,000 option sets, or `repetitions` is over 999. Also after the
            input sets exist, and before the test is created, if it would
            have more than 1,000 runs, the most any platform allows.
        StatusError
            If the platform answers with an error status, e.g. 404 for an
            instance or input set that does not exist. See `Platform` for
            the errors that every method raises.

        See Also
        --------
        get_scenario : Get a scenario test, and wait for it with `polling`.

        Examples
        --------
        >>> from fico_sdk.decision import (
        ...     Platform,
        ...     Scenario,
        ...     ScenarioConfiguration,
        ...     ScenarioInput,
        ...     ScenarioInputType,
        ... )
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> created = platform.create_scenario(
        ...     workspace_id="routing",
        ...     scenarios=[
        ...         Scenario(
        ...             scenario_id="rainy",
        ...             instance_id="production",
        ...             scenario_input=ScenarioInput(
        ...                 scenario_input_type=ScenarioInputType.INPUT_SET,
        ...                 scenario_input_data="last-week",
        ...             ),
        ...             configuration=[ScenarioConfiguration(name="solve.duration", values=["5s", "10s"])],
        ...         ),
        ...     ],
        ...     scenario_id="weather",
        ...     name="Weather",
        ... )  # doctest: +SKIP
        >>> created.scenario_id  # doctest: +SKIP
        'weather'
        """
        return _parse(
            ScenarioTestCreated,
            _core.platform_create_scenario(
                self._inner,
                workspace_id,
                scenario_id,
                name,
                description,
                # A list of models is always written, as `[]` when it is empty.
                cast(bytes, _json(scenarios)),
                repetitions,
            ),
        )

    def get_scenario(
        self,
        workspace_id: str,
        scenario_id: str,
        polling: PollingOptions | None = None,
    ) -> ScenarioTest:
        """
        Get a scenario test, including its runs.

        The runs come from a second request, which pages through all of
        them. With `polling`, it first polls the test's metadata, which
        reports every status, until the test reaches a terminal state. A
        status this SDK does not know is not terminal, so if the platform
        adds a final status, polling waits until a limit or the caller's own
        timeout stops it.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        scenario_id : str
            ID of the scenario test.
        polling : PollingOptions, optional
            How to poll until the scenario test reaches a terminal state,
            before returning it. When `None`, returns the test as it is now.
            With the defaults of `PollingOptions`, polling has no time or try
            limit.

        Returns
        -------
        ScenarioTest
            The scenario test, with its runs.

        Raises
        ------
        WaitError
            If `polling` runs out of time or tries.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        See Also
        --------
        get_scenario_metadata : Get a scenario test without its runs.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> test = platform.get_scenario(
        ...     workspace_id="routing",
        ...     scenario_id="weather",
        ...     polling=PollingOptions(max_duration=600),
        ... )  # doctest: +SKIP
        >>> test.status  # doctest: +SKIP
        <ExperimentStatus.COMPLETED: 'completed'>
        """
        return _parse(
            ScenarioTest,
            _core.platform_get_scenario(self._inner, workspace_id, scenario_id, _json(polling)),
        )

    def list_scenarios(self, workspace_id: str) -> list[ScenarioTestMetadata]:
        """
        List the scenario tests of a workspace.

        Reads every page of the list. The list reports a test's status only
        as `STARTED` or `COMPLETED`, and every other status as `UNKNOWN`;
        get a test's metadata for its status.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        list of ScenarioTestMetadata
            Every scenario test of the workspace.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> [test.scenario_id for test in platform.list_scenarios(workspace_id="routing")]  # doctest: +SKIP
        ['weather']
        """
        return _parse(list[ScenarioTestMetadata], _core.platform_list_scenarios(self._inner, workspace_id))

    def get_scenario_metadata(self, workspace_id: str, scenario_id: str) -> ScenarioTestMetadata:
        """
        Get the metadata of a scenario test, without its runs.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        scenario_id : str
            ID of the scenario test.

        Returns
        -------
        ScenarioTestMetadata
            The scenario test's metadata, with its exact status.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            scenario test does not exist. See `Platform` for the errors that
            every method raises.

        See Also
        --------
        get_scenario : Get a scenario test, including its runs.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> metadata = platform.get_scenario_metadata(workspace_id="routing", scenario_id="weather")  # doctest: +SKIP
        >>> metadata.number_of_runs  # doctest: +SKIP
        4
        """
        return _parse(
            ScenarioTestMetadata,
            _core.platform_get_scenario_metadata(self._inner, workspace_id, scenario_id),
        )

    def update_scenario(
        self,
        workspace_id: str,
        scenario_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> ScenarioTestInformation:
        """
        Update a scenario test.

        Only the fields that are set change. The platform answers with the
        test's ID, name, description and timestamps only.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        scenario_id : str
            ID of the scenario test.
        name : str, optional
            New name of the scenario test.
        description : str, optional
            New description of the scenario test.

        Returns
        -------
        ScenarioTestInformation
            The updated scenario test's ID, name, description and
            timestamps.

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
        >>> updated = platform.update_scenario(
        ...     workspace_id="routing",
        ...     scenario_id="weather",
        ...     description="Rain against sun, with the new solver.",
        ... )  # doctest: +SKIP
        >>> updated.description  # doctest: +SKIP
        'Rain against sun, with the new solver.'
        """
        return _parse(
            ScenarioTestInformation,
            _core.platform_update_scenario(self._inner, workspace_id, scenario_id, name, description),
        )

    def delete_scenario(self, workspace_id: str, scenario_id: str, polling: PollingOptions | None = None) -> None:
        """
        Delete a scenario test, and its runs.

        The platform deletes them in the background: with `polling`, this
        waits until a GET of the test is a 404.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        scenario_id : str
            ID of the scenario test.
        polling : PollingOptions, optional
            How to poll until the scenario test is gone. When `None`, returns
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
        >>> platform.delete_scenario(
        ...     workspace_id="routing",
        ...     scenario_id="weather",
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        """
        _core.platform_delete_scenario(self._inner, workspace_id, scenario_id, _json(polling))
