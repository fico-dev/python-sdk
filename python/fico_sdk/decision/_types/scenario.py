"""
The scenario test models of `fico_sdk.decision`, from the Rust SDK's `decision/types/scenario.rs`.

On the wire a scenario test is a batch experiment of type `scenario`; the SDK only exposes it as a scenario test.

- `Scenario`, `ScenarioInput`, `ScenarioInputType` and `ScenarioConfiguration`: the scenarios that
  `Platform.create_scenario` runs.
- `ScenarioTest`: a scenario test, including its runs.
- `ScenarioTestMetadata`: the metadata of a scenario test, without its runs.
- `ScenarioTestInformation`: a scenario test, as an update returns it.
- `ScenarioTestCreated`: the ID of a scenario test that was just created.
"""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, TypeAlias

from pydantic import AliasChoices, ConfigDict, Field, SerializationInfo, SerializerFunctionWrapHandler, model_serializer

from fico_sdk._models import FicoModel
from fico_sdk.decision._types.experiment import ExperimentStatus
from fico_sdk.decision._types.run import Run

__all__ = [
    "Scenario",
    "ScenarioConfiguration",
    "ScenarioInput",
    "ScenarioInputType",
    "ScenarioTest",
    "ScenarioTestCreated",
    "ScenarioTestInformation",
    "ScenarioTestMetadata",
]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.

_UnsignedInt: TypeAlias = Annotated[int, Field(ge=0)]
"""An unsigned Rust integer (`u64`)."""


class ScenarioConfiguration(FicoModel):
    """
    An option of a scenario, and the values to try for it.

    A scenario runs every combination of its options' values: options `x`
    with values `1` and `2` and `y` with `3` and `4` give four runs per
    input.

    You can import `ScenarioConfiguration` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ScenarioConfiguration
    ```

    Attributes
    ----------
    name : str
        Name of the option.
    values : list of str
        Values to try for the option. Needs at least one.

    Examples
    --------
    >>> from fico_sdk.decision import ScenarioConfiguration
    >>> option = ScenarioConfiguration(name="solve.duration", values=["5s", "10s"])
    >>> option.to_dict()
    {'name': 'solve.duration', 'values': ['5s', '10s']}
    """

    name: str
    """Name of the option."""
    values: list[str]
    """Values to try for the option. Needs at least one."""


class ScenarioInputType(StrEnum):
    """
    Where a scenario's input comes from.

    You can import `ScenarioInputType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ScenarioInputType
    ```

    Attributes
    ----------
    INPUT_SET : str
        An existing input set.
    INPUT : str
        Existing managed inputs.
    NEW : str
        New input data, uploaded when the test is created.
    """

    INPUT_SET = "input_set"
    """An existing input set."""
    INPUT = "input"
    """Existing managed inputs."""
    NEW = "new"
    """New input data, uploaded when the test is created."""


class ScenarioInput(FicoModel):
    """
    Input of a scenario.

    You can import `ScenarioInput` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ScenarioInput
    ```

    Attributes
    ----------
    scenario_input_type : ScenarioInputType
        Where the input comes from.
    scenario_input_data : Any
        The input, whose shape depends on `scenario_input_type`: for
        `INPUT_SET`, the ID of an input set, a string; for `INPUT`, the IDs
        of managed inputs, a list of strings; for `NEW`, the input data to
        upload, a list of JSON objects. For `INPUT` and `NEW`, creating the
        test creates an input set of them. Written even when it is `None`,
        as the Rust SDK requires it.

    Examples
    --------
    >>> from fico_sdk.decision import ScenarioInput, ScenarioInputType
    >>> scenario_input = ScenarioInput(
    ...     scenario_input_type=ScenarioInputType.INPUT,
    ...     scenario_input_data=["monday", "tuesday"],
    ... )
    >>> scenario_input.to_dict()
    {'scenario_input_type': 'input', 'scenario_input_data': ['monday', 'tuesday']}
    """

    scenario_input_type: ScenarioInputType
    """Where the input comes from."""
    scenario_input_data: Any
    """The input, whose shape depends on `scenario_input_type`: for `INPUT_SET`, the ID of an input set, a string; for
    `INPUT`, the IDs of managed inputs, a list of strings; for `NEW`, the input data to upload, a list of JSON objects.
    For `INPUT` and `NEW`, creating the test creates an input set of them. Written even when it is `None`, as the Rust
    SDK requires it."""

    @model_serializer(mode="wrap")
    def _write_null_data(self, handler: SerializerFunctionWrapHandler, info: SerializationInfo) -> Any:  # noqa: ANN401
        """Write `scenario_input_data` when it is `None` too, which `exclude_none` drops: the Rust type requires it."""
        data = handler(self)
        name = "scenario_input_data"
        selected = (info.include is None or name in info.include) and (info.exclude is None or name not in info.exclude)
        if isinstance(data, dict) and self.scenario_input_data is None and name not in data and selected:
            data[name] = None
        return data


class Scenario(FicoModel):
    """
    A scenario of a scenario test: an instance, an input and option values.

    `Platform.create_scenario` takes a list of them as `scenarios`.

    You can import `Scenario` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Scenario
    ```

    Attributes
    ----------
    scenario_id : str, optional
        ID of the scenario, unique in the test. Defaults to `scenario-<n>`,
        where `<n>` is its position in the list, from 1.
    instance_id : str
        ID of the instance the scenario runs.
    scenario_input : ScenarioInput
        Input of the scenario.
    configuration : list of ScenarioConfiguration, optional
        Options to try, each with its values. The scenario runs every
        combination of them. Without it, the scenario runs once per input,
        with no options.

    Examples
    --------
    >>> from fico_sdk.decision import Scenario, ScenarioConfiguration, ScenarioInput, ScenarioInputType
    >>> scenario = Scenario(
    ...     scenario_id="rainy",
    ...     instance_id="production",
    ...     scenario_input=ScenarioInput(
    ...         scenario_input_type=ScenarioInputType.INPUT_SET,
    ...         scenario_input_data="last-week",
    ...     ),
    ...     configuration=[ScenarioConfiguration(name="solve.duration", values=["5s", "10s"])],
    ... )
    >>> scenario.to_dict()["scenario_input"]
    {'scenario_input_type': 'input_set', 'scenario_input_data': 'last-week'}
    """

    scenario_id: str | None = None
    """ID of the scenario, unique in the test. Defaults to `scenario-<n>`, where `<n>` is its position in the list,
    from 1."""
    instance_id: str
    """ID of the instance the scenario runs."""
    scenario_input: ScenarioInput
    """Input of the scenario."""
    configuration: list[ScenarioConfiguration] | None = None
    """Options to try, each with its values. The scenario runs every combination of them. Without it, the scenario
    runs once per input, with no options."""


class ScenarioTest(FicoModel):
    """
    A scenario test, including its runs.

    A scenario test runs every scenario, an instance with an input and
    option values, so their results can be compared.

    You can import `ScenarioTest` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ScenarioTest
    ```

    Attributes
    ----------
    scenario_id : str
        ID of the scenario test (API: `id`).
    name : str
        Name of the scenario test.
    description : str, optional
        Description of the scenario test.
    created_at : datetime.datetime
        When the scenario test was created.
    updated_at : datetime.datetime
        When the scenario test was last updated.
    status : ExperimentStatus, optional
        Status of the scenario test. The platform reports a test that is
        stopping, being deleted or failed to delete as `STARTED`; its
        metadata has the exact status.
    number_of_requested_runs : int, optional
        Number of runs the scenario test requested.
    number_of_runs : int, optional
        Number of runs of the scenario test.
    number_of_completed_runs : int, optional
        Number of runs of the scenario test that completed.
    option_sets : dict of str to dict of str to str, optional
        The option sets of the scenario test, by key (`<scenario>_<n>`):
        each maps option names to values.
    experiment_type : str, optional
        Kind of experiment (API: `type`): `scenario`.
    input_set_id : str
        ID of the scenario test's input set. Empty when each run names its
        own, as in the scenario tests this SDK creates.
    instance_ids : list of str, optional
        IDs of the instances the scenario test runs.
    grouped_distributional_summaries : list of dict of str to Any, optional
        Distributions of the runs' metrics, grouped by scenario, option set
        and instance. The platform leaves them out of a failed test.
    runs : list of Run, optional
        Runs of the scenario test. Only `Platform.get_scenario` fills them.
    """

    model_config = ConfigDict(frozen=True)

    scenario_id: str = Field(validation_alias=AliasChoices("id", "scenario_id"), serialization_alias="id")
    """ID of the scenario test (API: `id`)."""
    name: str
    """Name of the scenario test."""
    description: str | None = None
    """Description of the scenario test."""
    created_at: datetime
    """When the scenario test was created."""
    updated_at: datetime
    """When the scenario test was last updated."""
    status: ExperimentStatus | None = None
    """Status of the scenario test. The platform reports a test that is stopping, being deleted or failed to delete as
    `STARTED`; its metadata has the exact status."""
    number_of_requested_runs: _UnsignedInt | None = None
    """Number of runs the scenario test requested."""
    number_of_runs: _UnsignedInt | None = None
    """Number of runs of the scenario test."""
    number_of_completed_runs: _UnsignedInt | None = None
    """Number of runs of the scenario test that completed."""
    option_sets: dict[str, dict[str, str]] | None = None
    """The option sets of the scenario test, by key (`<scenario>_<n>`): each maps option names to values."""
    experiment_type: str | None = Field(
        default=None,
        validation_alias=AliasChoices("type", "experiment_type"),
        serialization_alias="type",
    )
    """Kind of experiment (API: `type`): `scenario`."""
    input_set_id: str
    """ID of the scenario test's input set. Empty when each run names its own, as in the scenario tests this SDK
    creates."""
    instance_ids: list[str] | None = None
    """IDs of the instances the scenario test runs."""
    grouped_distributional_summaries: list[dict[str, Any]] | None = None
    """Distributions of the runs' metrics, grouped by scenario, option set and instance. The platform leaves them out
    of a failed test."""
    runs: list[Run] | None = None
    """Runs of the scenario test. Only `Platform.get_scenario` fills them."""


class ScenarioTestMetadata(FicoModel):
    """
    Metadata of a scenario test, without its runs.

    You can import `ScenarioTestMetadata` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ScenarioTestMetadata
    ```

    Attributes
    ----------
    scenario_id : str
        ID of the scenario test (API: `id`).
    name : str
        Name of the scenario test.
    description : str, optional
        Description of the scenario test.
    workspace_id : str, optional
        ID of the workspace the scenario test belongs to (API: `app_id`).
        Only the metadata of a single test has it, not a list.
    created_at : datetime.datetime
        When the scenario test was created.
    updated_at : datetime.datetime
        When the scenario test was last updated.
    status : ExperimentStatus, optional
        Status of the scenario test. A list reports only `STARTED` and
        `COMPLETED`, and every other status as `UNKNOWN`.
    number_of_requested_runs : int, optional
        Number of runs the scenario test requested.
    number_of_runs : int, optional
        Number of runs of the scenario test.
    number_of_completed_runs : int, optional
        Number of runs of the scenario test that completed.
    option_sets : dict of str to dict of str to str, optional
        The option sets of the scenario test, by key (`<scenario>_<n>`):
        each maps option names to values. Only a list has them.
    experiment_type : str, optional
        Kind of experiment (API: `type`): `scenario`.
    input_set_id : str, optional
        ID of the scenario test's input set. Only a list has it, and it is
        empty when each run names its own, as in the scenario tests this
        SDK creates.
    instance_ids : list of str, optional
        IDs of the instances the scenario test runs. Only a list has them.
    """

    model_config = ConfigDict(frozen=True)

    scenario_id: str = Field(validation_alias=AliasChoices("id", "scenario_id"), serialization_alias="id")
    """ID of the scenario test (API: `id`)."""
    name: str
    """Name of the scenario test."""
    description: str | None = None
    """Description of the scenario test."""
    workspace_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("app_id", "workspace_id"),
        serialization_alias="app_id",
    )
    """ID of the workspace the scenario test belongs to (API: `app_id`). Only the metadata of a single test has it,
    not a list."""
    created_at: datetime
    """When the scenario test was created."""
    updated_at: datetime
    """When the scenario test was last updated."""
    status: ExperimentStatus | None = None
    """Status of the scenario test. A list reports only `STARTED` and `COMPLETED`, and every other status as
    `UNKNOWN`."""
    number_of_requested_runs: _UnsignedInt | None = None
    """Number of runs the scenario test requested."""
    number_of_runs: _UnsignedInt | None = None
    """Number of runs of the scenario test."""
    number_of_completed_runs: _UnsignedInt | None = None
    """Number of runs of the scenario test that completed."""
    option_sets: dict[str, dict[str, str]] | None = None
    """The option sets of the scenario test, by key (`<scenario>_<n>`): each maps option names to values. Only a list
    has them."""
    experiment_type: str | None = Field(
        default=None,
        validation_alias=AliasChoices("type", "experiment_type"),
        serialization_alias="type",
    )
    """Kind of experiment (API: `type`): `scenario`."""
    input_set_id: str | None = None
    """ID of the scenario test's input set. Only a list has it, and it is empty when each run names its own, as in the
    scenario tests this SDK creates."""
    instance_ids: list[str] | None = None
    """IDs of the instances the scenario test runs. Only a list has them."""


class ScenarioTestInformation(FicoModel):
    """
    Information of a scenario test, as an update returns it.

    The platform answers an update with the ID, name, description and
    timestamps only, so the other fields are `None`.

    You can import `ScenarioTestInformation` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ScenarioTestInformation
    ```

    Attributes
    ----------
    scenario_id : str
        ID of the scenario test (API: `id`).
    name : str
        Name of the scenario test.
    description : str, optional
        Description of the scenario test.
    created_at : datetime.datetime
        When the scenario test was created.
    updated_at : datetime.datetime
        When the scenario test was last updated.
    status : ExperimentStatus, optional
        Status of the scenario test.
    number_of_requested_runs : int, optional
        Number of runs the scenario test requested.
    number_of_runs : int, optional
        Number of runs of the scenario test.
    number_of_completed_runs : int, optional
        Number of runs of the scenario test that completed.
    option_sets : dict of str to dict of str to str, optional
        The option sets of the scenario test, by key (`<scenario>_<n>`):
        each maps option names to values.
    """

    model_config = ConfigDict(frozen=True)

    scenario_id: str = Field(validation_alias=AliasChoices("id", "scenario_id"), serialization_alias="id")
    """ID of the scenario test (API: `id`)."""
    name: str
    """Name of the scenario test."""
    description: str | None = None
    """Description of the scenario test."""
    created_at: datetime
    """When the scenario test was created."""
    updated_at: datetime
    """When the scenario test was last updated."""
    status: ExperimentStatus | None = None
    """Status of the scenario test."""
    number_of_requested_runs: _UnsignedInt | None = None
    """Number of runs the scenario test requested."""
    number_of_runs: _UnsignedInt | None = None
    """Number of runs of the scenario test."""
    number_of_completed_runs: _UnsignedInt | None = None
    """Number of runs of the scenario test that completed."""
    option_sets: dict[str, dict[str, str]] | None = None
    """The option sets of the scenario test, by key (`<scenario>_<n>`): each maps option names to values."""


class ScenarioTestCreated(FicoModel):
    """
    ID of a scenario test that was just created.

    You can import `ScenarioTestCreated` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ScenarioTestCreated
    ```

    Attributes
    ----------
    scenario_id : str
        ID of the scenario test.

    Examples
    --------
    >>> from fico_sdk.decision import ScenarioTestCreated
    >>> ScenarioTestCreated(scenario_id="weather").to_dict()
    {'scenario_id': 'weather'}
    """

    model_config = ConfigDict(frozen=True)

    scenario_id: str
    """ID of the scenario test."""
