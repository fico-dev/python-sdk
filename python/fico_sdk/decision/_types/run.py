"""
The run models of `fico_sdk.decision`, from the Rust SDK's `decision/types/run.rs`.

They are shared by platform and local runs.

- `RunStatus`, `ContentFormat`, `RunType` and `TrackedRunStatus`: the run enums.
- `Format`, `FormatInput` and `FormatOutput`: the format of a run's input and output.
- `RunConfiguration`, `RunTypeConfiguration` and `RunQueuing`: how to run a run.
- `TrackedRun` and `ExternalRunResult`: a run that ran outside the platform.
- `Run`, `SwitchbackExperimentRef`, `RunInfoMetrics`, `MetricsIndicator` and `OptionsSummaryItem`: a run, as run
  lists return it.
- `RunInformation`, `Metadata`, `RunOptions`, `OptionSummary`, `RunIntegration`, `RunTrackingMetadata` and
  `SyncedRun`: a run's information and metadata.
- `RunResult` and `ErrorLog`: a run's information, metadata and output.
- `RunAsset`, `RunAssetVisual`, `RunAssetError` and `RunAssetContent`: the assets of a platform run.
- `RunLog` and `TimestampedRunLog`: a run's logs.
- `RunComparison` and `ComparisonValues`: a comparison of runs.
- `RunCreated`: a run that was just started.
- `WorkspaceSynced`, `RunSyncResult`, `RunSynced`, `RunAlreadySynced` and `RunSkipped`: what a sync of a local
  workspace to the platform did.
"""

import operator
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, Literal, TypeAlias

from pydantic import (
    AliasChoices,
    BeforeValidator,
    ConfigDict,
    Field,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    model_serializer,
)

from fico_sdk import _core
from fico_sdk._models import FicoModel

__all__ = [
    "ComparisonValues",
    "ContentFormat",
    "ErrorLog",
    "ExternalRunResult",
    "Format",
    "FormatInput",
    "FormatOutput",
    "Metadata",
    "MetricsIndicator",
    "OptionSummary",
    "OptionsSummaryItem",
    "Run",
    "RunAlreadySynced",
    "RunAsset",
    "RunAssetContent",
    "RunAssetError",
    "RunAssetVisual",
    "RunComparison",
    "RunConfiguration",
    "RunCreated",
    "RunInfoMetrics",
    "RunInformation",
    "RunIntegration",
    "RunLog",
    "RunOptions",
    "RunQueuing",
    "RunResult",
    "RunSkipped",
    "RunStatus",
    "RunSyncResult",
    "RunSynced",
    "RunTrackingMetadata",
    "RunType",
    "RunTypeConfiguration",
    "SwitchbackExperimentRef",
    "SyncedRun",
    "TimestampedRunLog",
    "TrackedRun",
    "TrackedRunStatus",
    "WorkspaceSynced",
]

_UnsignedInt: TypeAlias = Annotated[int, Field(ge=0)]
"""An unsigned Rust integer (`u32`, `u64`)."""


def _empty_as_none(value: object) -> object:
    """Read the empty string as `None`, as the Rust SDK reads a run's type."""
    return None if value == "" else value


class _WithValue(FicoModel):
    """A model whose `value` is free JSON that the Rust SDK always writes, `null` included."""

    @model_serializer(mode="wrap")
    def _write_null_value(self, handler: SerializerFunctionWrapHandler, info: SerializationInfo) -> Any:  # noqa: ANN401
        """Write `value` when it is `None` too, which `exclude_none` drops: the Rust type requires it."""
        data = handler(self)
        excluded = info.exclude is not None and "value" in info.exclude
        if isinstance(data, dict) and "value" not in data and not excluded:
            data["value"] = None
        return data


class RunStatus(StrEnum):
    """
    Status of a run.

    You can import `RunStatus` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunStatus
    ```

    Attributes
    ----------
    CANCELED : str
        The run was canceled.
    FAILED : str
        The run failed.
    NONE : str
        The run has no status.
    QUEUED : str
        The run is waiting to start.
    RUNNING : str
        The run is running.
    SUCCEEDED : str
        The run succeeded.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    CANCELED = "canceled"
    """The run was canceled."""
    FAILED = "failed"
    """The run failed."""
    NONE = "none"
    """The run has no status."""
    QUEUED = "queued"
    """The run is waiting to start."""
    RUNNING = "running"
    """The run is running."""
    SUCCEEDED = "succeeded"
    """The run succeeded."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""

    @classmethod
    def _missing_(cls, value: object) -> "RunStatus":
        """Read a value this version of the SDK does not know as `UNKNOWN`."""
        return cls.UNKNOWN

    def is_terminal(self) -> bool:
        """
        Return whether a run with this status is done.

        A run is done when it succeeded, failed or was canceled. A status
        this version of the SDK does not know is not terminal.

        Returns
        -------
        bool
            Whether the run is done.

        Examples
        --------
        >>> from fico_sdk.decision import RunStatus
        >>> RunStatus.SUCCEEDED.is_terminal()
        True
        >>> RunStatus.RUNNING.is_terminal()
        False
        """
        return _core.run_status_is_terminal(self.value)


class ContentFormat(StrEnum):
    """
    Format of a run's input or output content.

    You can import `ContentFormat` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ContentFormat
    ```

    Attributes
    ----------
    JSON : str
        A single JSON document.
    MULTI_FILE : str
        A directory of files.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    JSON = "json"
    """A single JSON document."""
    MULTI_FILE = "multi-file"
    """A directory of files."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""

    @classmethod
    def _missing_(cls, value: object) -> "ContentFormat":
        """Read a value this version of the SDK does not know as `UNKNOWN`."""
        return cls.UNKNOWN


class RunType(StrEnum):
    """
    Kind of run.

    You can import `RunType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunType
    ```

    Attributes
    ----------
    STANDARD : str
        A run of the workspace on the platform.
    EXTERNAL : str
        A run that ran outside the platform and was tracked.
    ENSEMBLE : str
        A run of an ensemble definition.
    ENSEMBLE_CHILD : str
        A run started by an ensemble run.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    STANDARD = "standard"
    """A run of the workspace on the platform."""
    EXTERNAL = "external"
    """A run that ran outside the platform and was tracked."""
    ENSEMBLE = "ensemble"
    """A run of an ensemble definition."""
    ENSEMBLE_CHILD = "ensemble-child"
    """A run started by an ensemble run."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""

    @classmethod
    def _missing_(cls, value: object) -> "RunType":
        """Read a value this version of the SDK does not know as `UNKNOWN`."""
        return cls.UNKNOWN


class TrackedRunStatus(StrEnum):
    """
    Outcome of a tracked run.

    You can import `TrackedRunStatus` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import TrackedRunStatus
    ```

    Attributes
    ----------
    SUCCEEDED : str
        The run succeeded.
    FAILED : str
        The run failed.
    """

    SUCCEEDED = "succeeded"
    """The run succeeded."""
    FAILED = "failed"
    """The run failed."""


class FormatInput(FicoModel):
    """
    Format of a run's input.

    You can import `FormatInput` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import FormatInput
    ```

    Attributes
    ----------
    input_type : ContentFormat, default=ContentFormat.JSON
        Content format of the input (API: `type`).
    """

    input_type: ContentFormat = Field(
        default=ContentFormat.JSON,
        validation_alias=AliasChoices("type", "input_type"),
        serialization_alias="type",
    )
    """Content format of the input (API: `type`). Defaults to JSON."""


class FormatOutput(FicoModel):
    """
    Format of a run's output.

    You can import `FormatOutput` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import FormatOutput
    ```

    Attributes
    ----------
    output_type : ContentFormat, default=ContentFormat.JSON
        Content format of the output (API: `type`).
    """

    output_type: ContentFormat = Field(
        default=ContentFormat.JSON,
        validation_alias=AliasChoices("type", "output_type"),
        serialization_alias="type",
    )
    """Content format of the output (API: `type`). Defaults to JSON."""


class Format(FicoModel):
    """
    Format of a run's input and output.

    You can import `Format` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Format
    ```

    Attributes
    ----------
    format_input : FormatInput
        Format of the run's input (API: `input`).
    format_output : FormatOutput, optional
        Format of the run's output (API: `output`).

    Examples
    --------
    >>> from fico_sdk.decision import ContentFormat, Format, FormatInput
    >>> run_format = Format(format_input=FormatInput(input_type=ContentFormat.MULTI_FILE))
    >>> run_format.to_dict()
    {'input': {'type': 'multi-file'}}
    """

    format_input: FormatInput = Field(
        validation_alias=AliasChoices("input", "format_input"),
        serialization_alias="input",
    )
    """Format of the run's input (API: `input`)."""
    format_output: FormatOutput | None = Field(
        default=None,
        validation_alias=AliasChoices("output", "format_output"),
        serialization_alias="output",
    )
    """Format of the run's output (API: `output`)."""


class RunTypeConfiguration(FicoModel):
    """
    Kind of a run, and what it refers to, such as an ensemble definition.

    You can import `RunTypeConfiguration` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunTypeConfiguration
    ```

    Attributes
    ----------
    run_type : RunType, optional
        Kind of run (API: `type`). An empty value reads as unset.
    definition_id : str, optional
        ID of the definition the run runs, e.g. the ensemble definition of an
        ensemble run.
    reference_id : str, optional
        ID of what the run refers to, e.g. the parent run of an ensemble
        child run.
    """

    run_type: Annotated[RunType | None, BeforeValidator(_empty_as_none)] = Field(
        default=None,
        validation_alias=AliasChoices("type", "run_type"),
        serialization_alias="type",
    )
    """Kind of run (API: `type`). An empty value reads as unset."""
    definition_id: str | None = None
    """ID of the definition the run runs, e.g. the ensemble definition of an ensemble run."""
    reference_id: str | None = None
    """ID of what the run refers to, e.g. the parent run of an ensemble child run."""


class RunQueuing(FicoModel):
    """
    Queuing settings of a run: its priority, and whether it is queued.

    You can import `RunQueuing` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunQueuing
    ```

    Attributes
    ----------
    priority : int, optional
        Priority of the run in the queue, from 1 (the highest) to 9 (the
        lowest).
    disabled : bool, optional
        Whether the run skips the queue: true runs it without queuing.
    """

    priority: _UnsignedInt | None = None
    """Priority of the run in the queue, from 1 (the highest) to 9 (the lowest)."""
    disabled: bool | None = None
    """Whether the run skips the queue: true runs it without queuing."""


class RunConfiguration(FicoModel):
    """
    Configuration of a run: execution class, format, secrets, queuing and more.

    You can import `RunConfiguration` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunConfiguration
    ```

    Attributes
    ----------
    execution_class : str, optional
        Execution class to run on, i.e. the machine size.
    format : Format, optional
        Format of the run's input and output.
    run_type : RunTypeConfiguration, optional
        Kind of run, e.g. an ensemble run and its definition.
    secrets_collection_id : str, optional
        ID of the secrets collection to give the run.
    queuing : RunQueuing, optional
        Queuing settings of the run.
    integration_id : str, optional
        ID of the integration to run through. Needs the `integration`
        execution class, or none.

    Examples
    --------
    >>> from fico_sdk.decision import RunConfiguration, RunQueuing
    >>> configuration = RunConfiguration(execution_class="small", queuing=RunQueuing(priority=1))
    >>> configuration.to_dict()
    {'execution_class': 'small', 'queuing': {'priority': 1}}
    """

    execution_class: str | None = None
    """Execution class to run on, i.e. the machine size."""
    format: Format | None = None
    """Format of the run's input and output."""
    run_type: RunTypeConfiguration | None = None
    """Kind of run, e.g. an ensemble run and its definition."""
    secrets_collection_id: str | None = None
    """ID of the secrets collection to give the run."""
    queuing: RunQueuing | None = None
    """Queuing settings of the run."""
    integration_id: str | None = None
    """ID of the integration to run through. Needs the `integration` execution class, or none."""


class ExternalRunResult(FicoModel):
    """
    Result of a run that ran outside the platform, as uploaded artifacts.

    You can import `ExternalRunResult` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ExternalRunResult
    ```

    Attributes
    ----------
    output_upload_id : str, optional
        Upload ID of the run's output.
    error_upload_id : str, optional
        Upload ID of the run's error output, i.e. its logs.
    status : TrackedRunStatus, optional
        Whether the run succeeded or failed.
    error_message : str, optional
        Error message of the run.
    execution_duration : int, optional
        How long the run took, in milliseconds.
    metrics_upload_id : str, optional
        Upload ID of the run's metrics, for multi-file output.
    assets_upload_id : str, optional
        Upload ID of the run's assets, for multi-file output.
    """

    output_upload_id: str | None = None
    """Upload ID of the run's output."""
    error_upload_id: str | None = None
    """Upload ID of the run's error output, i.e. its logs."""
    status: TrackedRunStatus | None = None
    """Whether the run succeeded or failed."""
    error_message: str | None = None
    """Error message of the run."""
    execution_duration: _UnsignedInt | None = None
    """How long the run took, in milliseconds."""
    metrics_upload_id: str | None = None
    """Upload ID of the run's metrics, for multi-file output."""
    assets_upload_id: str | None = None
    """Upload ID of the run's assets, for multi-file output."""


class TrackedRun(FicoModel):
    """
    A run that ran outside the platform, to record with `Platform.track_run`.

    Its input is exactly one of `input`, `input_file` and `input_dir_path`.
    Its output is at most one of `output`, `output_file` and
    `output_dir_path`, and its logs at most one of `logs` and `logs_file`; it
    needs an output or logs. The Rust SDK checks these rules.

    You can import `TrackedRun` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import TrackedRun
    ```

    Attributes
    ----------
    status : TrackedRunStatus
        Whether the run succeeded or failed.
    input : Any, optional
        Input of the run, as a JSON object, for JSON input.
    output : Any, optional
        Output of the run, as JSON, for JSON output.
    duration : int, optional
        How long the run took, in milliseconds.
    error : str, optional
        Error message of the run. Only for runs that failed.
    logs : str, optional
        Logs of the run.
    name : str, optional
        Name of the run.
    description : str, optional
        Description of the run.
    input_file : pathlib.Path, optional
        JSON file whose contents are the run's input, a JSON object, for JSON
        input. Not available in remote mode.
    output_file : pathlib.Path, optional
        JSON file whose contents are the run's output, for JSON output. Not
        available in remote mode.
    logs_file : pathlib.Path, optional
        UTF-8 text file whose contents are the run's logs. Not available in
        remote mode.
    input_dir_path : pathlib.Path, optional
        Directory whose files are the run's input, uploaded as an archive,
        for multi-file input. Not available in remote mode.
    output_dir_path : pathlib.Path, optional
        Directory whose files are the run's output, uploaded as an archive,
        for multi-file output. Not available in remote mode.
    metrics : dict[str, Any], optional
        Metrics of the run, for any output format. When they are set, the
        platform keeps them, and not the `metrics` of a JSON `output`. When
        they are not, it reads a JSON output's own `metrics`.
    assets : list[Any], optional
        Assets of the run, for multi-file output. The platform reads a JSON
        output's assets from its `assets`, and ignores these.

    Examples
    --------
    >>> from fico_sdk.decision import TrackedRun, TrackedRunStatus
    >>> run = TrackedRun(status=TrackedRunStatus.SUCCEEDED, input={"items": 3}, output={"value": 42})
    >>> run.to_dict()
    {'status': 'succeeded', 'input': {'items': 3}, 'output': {'value': 42}}
    """

    status: TrackedRunStatus
    """Whether the run succeeded or failed."""
    input: Any = None
    """Input of the run, as a JSON object, for JSON input."""
    output: Any = None
    """Output of the run, as JSON, for JSON output."""
    duration: _UnsignedInt | None = None
    """How long the run took, in milliseconds."""
    error: str | None = None
    """Error message of the run. Only for runs that failed."""
    logs: str | None = None
    """Logs of the run."""
    name: str | None = None
    """Name of the run."""
    description: str | None = None
    """Description of the run."""
    input_file: Path | None = None
    """JSON file whose contents are the run's input, a JSON object, for JSON input. Not available in remote mode."""
    output_file: Path | None = None
    """JSON file whose contents are the run's output, for JSON output. Not available in remote mode."""
    logs_file: Path | None = None
    """UTF-8 text file whose contents are the run's logs. Not available in remote mode."""
    input_dir_path: Path | None = None
    """Directory whose files are the run's input, uploaded as an archive, for multi-file input.

    Not available in remote mode.
    """
    output_dir_path: Path | None = None
    """Directory whose files are the run's output, uploaded as an archive, for multi-file output.

    Not available in remote mode.
    """
    metrics: dict[str, Any] | None = None
    """Metrics of the run, for any output format.

    When they are set, the platform keeps them, and not the `metrics` of a JSON `output`. When they are not, it reads
    a JSON output's own `metrics`.
    """
    assets: list[Any] | None = None
    """Assets of the run, for multi-file output.

    The platform reads a JSON output's assets from its `assets`, and ignores these.
    """


class SwitchbackExperimentRef(FicoModel):
    """
    The switchback test that routed a run.

    You can import `SwitchbackExperimentRef` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import SwitchbackExperimentRef
    ```

    Attributes
    ----------
    experiment_id : str
        ID of the switchback test.
    plan_unit_index : int
        Index of the unit of the test's plan that the run fell in.
    """

    model_config = ConfigDict(frozen=True)

    experiment_id: str
    """ID of the switchback test."""
    plan_unit_index: _UnsignedInt
    """Index of the unit of the test's plan that the run fell in."""


class MetricsIndicator(_WithValue):
    """
    A named value among a run's metrics.

    You can import `MetricsIndicator` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import MetricsIndicator
    ```

    Attributes
    ----------
    name : str
        Name of the metric.
    value : Any
        Value of the metric.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    """Name of the metric."""
    value: Any
    """Value of the metric."""


class RunInfoMetrics(FicoModel):
    """
    Summary of a run's metrics.

    You can import `RunInfoMetrics` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunInfoMetrics
    ```

    Attributes
    ----------
    status : str
        Status of the metrics, e.g. whether they could be read.
    error : str, optional
        Why the metrics could not be read.
    indicators : list[MetricsIndicator], optional
        The metrics.
    """

    model_config = ConfigDict(frozen=True)

    status: str
    """Status of the metrics, e.g. whether they could be read."""
    error: str | None = None
    """Why the metrics could not be read."""
    indicators: list[MetricsIndicator] | None = None
    """The metrics."""


class OptionsSummaryItem(_WithValue):
    """
    An option of a run, its value and where the value came from.

    You can import `OptionsSummaryItem` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import OptionsSummaryItem
    ```

    Attributes
    ----------
    name : str
        Name of the option.
    value : Any
        Value of the option.
    source : str
        Where the value came from: the run, its environment or its build.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    """Name of the option."""
    value: Any
    """Value of the option."""
    source: str
    """Where the value came from: the run, its environment or its build."""


class Run(FicoModel):
    """
    A run, as run lists return it.

    You can import `Run` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Run
    ```

    Attributes
    ----------
    id : str
        ID of the run.
    user_email : str
        Email of the user who started the run.
    name : str
        Name of the run.
    description : str
        Description of the run.
    created_at : datetime.datetime
        When the run was created.
    workspace_id : str
        ID of the workspace of the run (API: `application_id`).
    environment_id : str
        ID of the environment the run ran in (API:
        `application_instance_id`).
    build_id : str
        ID of the build the run ran (API: `application_version_id`).
    run_type : RunTypeConfiguration
        Kind of run.
    execution_class : str
        Execution class the run ran on.
    runtime : str
        Runtime the run ran in.
    status : RunStatus
        Status of the run (API: `status_v2`).
    queuing_priority : int, optional
        Priority of the run in the queue, from 1 (the highest) to 9 (the
        lowest).
    queuing_disabled : bool, optional
        Whether the run skipped the queue.
    experiment_id : str, optional
        ID of the experiment the run belongs to.
    metrics : RunInfoMetrics, optional
        Metrics of the run.
    input_id : str, optional
        ID of the managed input the run used.
    option_set : str, optional
        Option set of the run, in an experiment.
    options : dict[str, str], optional
        Options the run ran with.
    request_options : dict[str, str], optional
        Options the run was requested with.
    options_summary : list[OptionsSummaryItem], optional
        Options the run ran with, and where each value came from.
    switchback_experiment : SwitchbackExperimentRef, optional
        The switchback test that routed the run, and the unit of its plan the
        run fell in.
    scenario_id : str, optional
        ID of the scenario the run belongs to, in a scenario test.
    repetition : int, optional
        Repetition number of the run, in a scenario test.
    input_set_id : str, optional
        ID of the input set the run's input came from.
    """

    model_config = ConfigDict(frozen=True)

    id: str
    """ID of the run."""
    user_email: str
    """Email of the user who started the run."""
    name: str
    """Name of the run."""
    description: str
    """Description of the run."""
    created_at: datetime
    """When the run was created."""
    workspace_id: str = Field(
        validation_alias=AliasChoices("application_id", "workspace_id"),
        serialization_alias="application_id",
    )
    """ID of the workspace of the run (API: `application_id`)."""
    environment_id: str = Field(
        validation_alias=AliasChoices("application_instance_id", "environment_id"),
        serialization_alias="application_instance_id",
    )
    """ID of the environment the run ran in (API: `application_instance_id`)."""
    build_id: str = Field(
        validation_alias=AliasChoices("application_version_id", "build_id"),
        serialization_alias="application_version_id",
    )
    """ID of the build the run ran (API: `application_version_id`)."""
    run_type: RunTypeConfiguration
    """Kind of run."""
    execution_class: str
    """Execution class the run ran on."""
    runtime: str
    """Runtime the run ran in."""
    status: RunStatus = Field(
        validation_alias=AliasChoices("status_v2", "status"),
        serialization_alias="status_v2",
    )
    """Status of the run (API: `status_v2`)."""
    queuing_priority: _UnsignedInt | None = None
    """Priority of the run in the queue, from 1 (the highest) to 9 (the lowest)."""
    queuing_disabled: bool | None = None
    """Whether the run skipped the queue."""
    experiment_id: str | None = None
    """ID of the experiment the run belongs to."""
    metrics: RunInfoMetrics | None = None
    """Metrics of the run."""
    input_id: str | None = None
    """ID of the managed input the run used."""
    option_set: str | None = None
    """Option set of the run, in an experiment."""
    options: dict[str, str] | None = None
    """Options the run ran with."""
    request_options: dict[str, str] | None = None
    """Options the run was requested with."""
    options_summary: list[OptionsSummaryItem] | None = None
    """Options the run ran with, and where each value came from."""
    switchback_experiment: SwitchbackExperimentRef | None = None
    """The switchback test that routed the run, and the unit of its plan the run fell in."""
    scenario_id: str | None = None
    """ID of the scenario the run belongs to, in a scenario test."""
    repetition: _UnsignedInt | None = None
    """Repetition number of the run, in a scenario test."""
    input_set_id: str | None = None
    """ID of the input set the run's input came from."""


class RunAssetVisual(FicoModel):
    """
    How the console shows a visual asset of a run.

    You can import `RunAssetVisual` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunAssetVisual
    ```

    Attributes
    ----------
    visual_schema : str
        Format of the visual's content: `plotly`, `geojson`, `chartjs` or
        `json` (API: `schema`). The Rust SDK names it `schema`, which
        Pydantic's `BaseModel` already has.
    visual_type : str
        Where the console shows the visual, e.g. `custom-tab` (API: `type`).
    label : str
        Label of the visual in the console.
    view_override : str, optional
        The view the console shows the visual in, if not its default.
    tab_order : int, optional
        Position of the visual's tab.
    slot : int, optional
        Position of the visual in a grid layout, from 1.
    """

    model_config = ConfigDict(frozen=True)

    visual_schema: str = Field(
        validation_alias=AliasChoices("schema", "visual_schema"),
        serialization_alias="schema",
    )
    """Format of the visual's content: `plotly`, `geojson`, `chartjs` or `json` (API: `schema`)."""
    visual_type: str = Field(
        validation_alias=AliasChoices("type", "visual_type"),
        serialization_alias="type",
    )
    """Where the console shows the visual, e.g. `custom-tab` (API: `type`)."""
    label: str
    """Label of the visual in the console."""
    view_override: str | None = None
    """The view the console shows the visual in, if not its default."""
    tab_order: int | None = None
    """Position of the visual's tab."""
    slot: int | None = None
    """Position of the visual in a grid layout, from 1."""


class RunAssetError(FicoModel):
    """
    Why the platform could not store an asset of a run.

    You can import `RunAssetError` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunAssetError
    ```

    Attributes
    ----------
    code : str
        The platform's code for the error.
    """

    model_config = ConfigDict(frozen=True)

    code: str
    """The platform's code for the error."""


class RunAsset(FicoModel):
    """
    An asset of a platform run, as its list and get return it: its metadata, not its content.

    You can import `RunAsset` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunAsset
    ```

    Attributes
    ----------
    asset_id : str
        ID of the asset, a UUID (API: `id`).
    name : str, optional
        Name of the asset.
    description : str, optional
        Description of the asset.
    content_type : str, optional
        Content type of the asset, e.g. `json`.
    visual : RunAssetVisual, optional
        How the console shows the asset, for a visual.
    error : RunAssetError, optional
        Why the platform could not store the asset.
    created_at : datetime.datetime
        When the asset was created.
    size : int, optional
        Size of the asset's content, in bytes.
    download_url : str, optional
        Presigned URL of the asset's content. Only a get has it.
    """

    model_config = ConfigDict(frozen=True)

    asset_id: str = Field(
        validation_alias=AliasChoices("id", "asset_id"),
        serialization_alias="id",
    )
    """ID of the asset, a UUID (API: `id`)."""
    name: str | None = None
    """Name of the asset."""
    description: str | None = None
    """Description of the asset."""
    content_type: str | None = None
    """Content type of the asset, e.g. `json`."""
    visual: RunAssetVisual | None = None
    """How the console shows the asset, for a visual."""
    error: RunAssetError | None = None
    """Why the platform could not store the asset."""
    created_at: datetime
    """When the asset was created."""
    size: _UnsignedInt | None = None
    """Size of the asset's content, in bytes."""
    download_url: str | None = None
    """Presigned URL of the asset's content. Only a get has it."""


class RunAssetContent(FicoModel):
    """
    An asset of a platform run with its content, as `Platform.get_run_asset` returns it.

    You can import `RunAssetContent` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunAssetContent
    ```

    Attributes
    ----------
    asset : RunAsset
        The asset.
    content : Any, optional
        The asset's content, for a JSON asset that was not written to a file.
    """

    model_config = ConfigDict(frozen=True)

    asset: RunAsset
    """The asset."""
    content: Any = None
    """The asset's content, for a JSON asset that was not written to a file."""


class RunTrackingMetadata(FicoModel):
    """
    Where a run came from, such as the run it was cloned from.

    You can import `RunTrackingMetadata` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunTrackingMetadata
    ```

    Attributes
    ----------
    cloned_run_id : str, optional
        ID of the run this run was cloned from.
    input_id : str, optional
        ID of the managed input the run used.
    """

    model_config = ConfigDict(frozen=True)

    cloned_run_id: str | None = None
    """ID of the run this run was cloned from."""
    input_id: str | None = None
    """ID of the managed input the run used."""


class OptionSummary(FicoModel):
    """
    An option of a run, its value and where the value came from, in the run's metadata.

    You can import `OptionSummary` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import OptionSummary
    ```

    Attributes
    ----------
    name : str
        Name of the option.
    source : str
        Where the value came from: the run, its environment or its build.
    value : str
        Value the option had when the run ran.
    """

    model_config = ConfigDict(frozen=True)

    name: str
    """Name of the option."""
    source: str
    """Where the value came from: the run, its environment or its build."""
    value: str
    """Value the option had when the run ran."""


class RunOptions(FicoModel):
    """
    Options of a run: the ones it was requested with and the ones it ran with.

    You can import `RunOptions` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunOptions
    ```

    Attributes
    ----------
    active_options : dict[str, Any], optional
        Options the run ran with.
    options_summary : list[OptionSummary], optional
        Options the run ran with, and where each value came from.
    request_options : dict[str, Any], optional
        Options the run was requested with.
    """

    model_config = ConfigDict(frozen=True)

    active_options: dict[str, Any] | None = None
    """Options the run ran with."""
    options_summary: list[OptionSummary] | None = None
    """Options the run ran with, and where each value came from."""
    request_options: dict[str, Any] | None = None
    """Options the run was requested with."""


class RunIntegration(FicoModel):
    """
    The integration a run ran through.

    You can import `RunIntegration` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunIntegration
    ```

    Attributes
    ----------
    integration_id : str
        ID of the integration (API: `id`).
    provider : str
        Provider of the integration.
    run_id : str
        ID of the run in the integration's system.
    details : Any, optional
        More about the run in the integration's system.
    """

    model_config = ConfigDict(frozen=True)

    integration_id: str = Field(
        validation_alias=AliasChoices("id", "integration_id"),
        serialization_alias="id",
    )
    """ID of the integration (API: `id`)."""
    provider: str
    """Provider of the integration."""
    run_id: str
    """ID of the run in the integration's system."""
    details: Any = None
    """More about the run in the integration's system."""


class Metadata(FicoModel):
    """
    Metadata of a run: status, timing, format, sizes and options.

    You can import `Metadata` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Metadata
    ```

    Attributes
    ----------
    workspace_id : str
        ID of the workspace of the run (API: `application_id`).
    environment_id : str
        ID of the environment the run ran in (API:
        `application_instance_id`).
    build_id : str
        ID of the build the run ran (API: `application_version_id`).
    created_at : datetime.datetime
        When the run was created.
    duration : float
        How long the run took, in milliseconds.
    error : str
        Error message of the run, empty if it did not fail.
    execution_class : str, optional
        Execution class the run ran on.
    execution_duration : float, optional
        How long the run's execution took, in milliseconds.
    experiment_id : str, optional
        ID of the experiment the run belongs to.
    experiment_type : str, optional
        Kind of the experiment the run belongs to.
    format : Format
        Format of the run's input and output.
    initiated_at : datetime.datetime, optional
        When the run started.
    input_size : float
        Size of the run's input, in bytes.
    integration : RunIntegration, optional
        The integration the run ran through.
    metrics : dict[str, Any], optional
        Metrics of the run.
    options : RunOptions, optional
        Options of the run.
    output_size : float
        Size of the run's output, in bytes.
    queuing_disabled : bool, optional
        Whether the run skipped the queue.
    queuing_priority : int, optional
        Priority of the run in the queue, from 1 (the highest) to 9 (the
        lowest).
    run_type : RunTypeConfiguration, optional
        Kind of run.
    runtime : str, optional
        Runtime the run ran in.
    secrets_collection_id : str, optional
        ID of the secrets collection the run got.
    status : RunStatus
        Status of the run (API: `status_v2`).
    tracking : RunTrackingMetadata, optional
        Where the run came from, such as the run it was cloned from.
    """

    model_config = ConfigDict(frozen=True)

    workspace_id: str = Field(
        validation_alias=AliasChoices("application_id", "workspace_id"),
        serialization_alias="application_id",
    )
    """ID of the workspace of the run (API: `application_id`)."""
    environment_id: str = Field(
        validation_alias=AliasChoices("application_instance_id", "environment_id"),
        serialization_alias="application_instance_id",
    )
    """ID of the environment the run ran in (API: `application_instance_id`)."""
    build_id: str = Field(
        validation_alias=AliasChoices("application_version_id", "build_id"),
        serialization_alias="application_version_id",
    )
    """ID of the build the run ran (API: `application_version_id`)."""
    created_at: datetime
    """When the run was created."""
    duration: float
    """How long the run took, in milliseconds."""
    error: str
    """Error message of the run, empty if it did not fail."""
    execution_class: str | None = None
    """Execution class the run ran on."""
    execution_duration: float | None = None
    """How long the run's execution took, in milliseconds."""
    experiment_id: str | None = None
    """ID of the experiment the run belongs to."""
    experiment_type: str | None = None
    """Kind of the experiment the run belongs to."""
    format: Format
    """Format of the run's input and output."""
    initiated_at: datetime | None = None
    """When the run started."""
    input_size: float
    """Size of the run's input, in bytes."""
    integration: RunIntegration | None = None
    """The integration the run ran through."""
    metrics: dict[str, Any] | None = None
    """Metrics of the run."""
    options: RunOptions | None = None
    """Options of the run."""
    output_size: float
    """Size of the run's output, in bytes."""
    queuing_disabled: bool | None = None
    """Whether the run skipped the queue."""
    queuing_priority: _UnsignedInt | None = None
    """Priority of the run in the queue, from 1 (the highest) to 9 (the lowest)."""
    run_type: RunTypeConfiguration | None = None
    """Kind of run."""
    runtime: str | None = None
    """Runtime the run ran in."""
    secrets_collection_id: str | None = None
    """ID of the secrets collection the run got."""
    status: RunStatus = Field(
        validation_alias=AliasChoices("status_v2", "status"),
        serialization_alias="status_v2",
    )
    """Status of the run (API: `status_v2`)."""
    tracking: RunTrackingMetadata | None = None
    """Where the run came from, such as the run it was cloned from."""


class SyncedRun(FicoModel):
    """
    Record of a local run that was synced to the platform.

    You can import `SyncedRun` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import SyncedRun
    ```

    Attributes
    ----------
    run_id : str
        ID of the platform run the local run was synced to.
    synced_at : datetime.datetime
        When the run was synced.
    workspace_id : str
        ID of the platform workspace the run was synced to (API: `app_id`).
    environment_id : str, optional
        ID of the environment the run was synced to, if not the workspace's
        default (API: `instance_id`).
    """

    model_config = ConfigDict(frozen=True)

    run_id: str
    """ID of the platform run the local run was synced to."""
    synced_at: datetime
    """When the run was synced."""
    workspace_id: str = Field(
        validation_alias=AliasChoices("app_id", "workspace_id"),
        serialization_alias="app_id",
    )
    """ID of the platform workspace the run was synced to (API: `app_id`)."""
    environment_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("instance_id", "environment_id"),
        serialization_alias="instance_id",
    )
    """ID of the environment the run was synced to, if not the workspace's default (API: `instance_id`)."""


class RunInformation(FicoModel):
    """
    A run's information and metadata, without its output.

    You can import `RunInformation` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunInformation
    ```

    Attributes
    ----------
    description : str
        Description of the run.
    id : str
        ID of the run.
    metadata : Metadata
        Metadata of the run.
    name : str
        Name of the run.
    user_email : str
        Email of the user who started the run.
    console_url : str, default=""
        URL of the run in the console, empty if unknown.
    synced_runs : list[SyncedRun], optional
        The platform runs a local run was synced to, one per workspace and
        environment.
    """

    model_config = ConfigDict(frozen=True)

    description: str
    """Description of the run."""
    id: str
    """ID of the run."""
    metadata: Metadata
    """Metadata of the run."""
    name: str
    """Name of the run."""
    user_email: str
    """Email of the user who started the run."""
    console_url: str = ""
    """URL of the run in the console, empty if unknown."""
    synced_runs: list[SyncedRun] | None = None
    """The platform runs a local run was synced to, one per workspace and environment."""


class ErrorLog(FicoModel):
    """
    Error output of a failed run.

    You can import `ErrorLog` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ErrorLog
    ```

    Attributes
    ----------
    error : str, optional
        Error message.
    stdout : str, optional
        What the run wrote to stdout.
    stderr : str, optional
        What the run wrote to stderr.
    """

    model_config = ConfigDict(frozen=True)

    error: str | None = None
    """Error message."""
    stdout: str | None = None
    """What the run wrote to stdout."""
    stderr: str | None = None
    """What the run wrote to stderr."""


class RunResult(RunInformation):
    """
    A run's information, metadata and output.

    On the wire it is one object: the fields of `RunInformation` plus the
    output fields, so `result.metadata` reads the run's metadata.

    You can import `RunResult` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunResult
    ```

    Attributes
    ----------
    description : str
        Description of the run.
    id : str
        ID of the run.
    metadata : Metadata
        Metadata of the run.
    name : str
        Name of the run.
    user_email : str
        Email of the user who started the run.
    console_url : str, default=""
        URL of the run in the console, empty if unknown.
    synced_runs : list[SyncedRun], optional
        The platform runs a local run was synced to, one per workspace and
        environment.
    error_log : ErrorLog, optional
        Error output of the run, if it failed.
    output : dict[str, Any], optional
        Output of the run, if it succeeded and its output is returned inline.
    ensemble : dict[str, Any], optional
        Result of the ensemble, for an ensemble run.
    """

    error_log: ErrorLog | None = None
    """Error output of the run, if it failed."""
    output: dict[str, Any] | None = None
    """Output of the run, if it succeeded and its output is returned inline."""
    ensemble: dict[str, Any] | None = None
    """Result of the ensemble, for an ensemble run."""


class RunLog(FicoModel):
    """
    Logs of a run.

    You can import `RunLog` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunLog
    ```

    Attributes
    ----------
    log : str
        What the run wrote to stderr.
    """

    model_config = ConfigDict(frozen=True)

    log: str
    """What the run wrote to stderr."""


class TimestampedRunLog(FicoModel):
    """
    One timestamped line of a platform run's logs, as following them returns it.

    You can import `TimestampedRunLog` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import TimestampedRunLog
    ```

    Attributes
    ----------
    timestamp : datetime.datetime
        When the run wrote the line.
    log : str
        The line.
    """

    model_config = ConfigDict(frozen=True)

    timestamp: datetime
    """When the run wrote the line."""
    log: str
    """The line."""


class ComparisonValues(FicoModel):
    """
    Values of one field across compared runs, and whether they differ.

    You can import `ComparisonValues` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ComparisonValues
    ```

    Attributes
    ----------
    has_differences : bool, default=False
        Whether the runs have different values.
    values : dict[str, Any], default={}
        The value of each run, by run ID.
    """

    model_config = ConfigDict(frozen=True)

    has_differences: bool = False
    """Whether the runs have different values."""
    values: dict[str, Any] = {}
    """The value of each run, by run ID."""


class RunComparison(FicoModel):
    """
    Field-by-field comparison of runs.

    You can import `RunComparison` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunComparison
    ```

    Attributes
    ----------
    run_ids : list[str]
        IDs of the compared runs.
    information : dict[str, ComparisonValues]
        Comparison of the runs' information fields, by field name.
    metadata : dict[str, ComparisonValues]
        Comparison of the runs' metadata fields, by field name.
    metrics : dict[str, ComparisonValues], optional
        Comparison of the runs' metrics, by metric name.
    options : dict[str, ComparisonValues], optional
        Comparison of the runs' options, by option name.
    """

    model_config = ConfigDict(frozen=True)

    run_ids: list[str]
    """IDs of the compared runs."""
    information: dict[str, ComparisonValues]
    """Comparison of the runs' information fields, by field name."""
    metadata: dict[str, ComparisonValues]
    """Comparison of the runs' metadata fields, by field name."""
    metrics: dict[str, ComparisonValues] | None = None
    """Comparison of the runs' metrics, by metric name."""
    options: dict[str, ComparisonValues] | None = None
    """Comparison of the runs' options, by option name."""


class RunCreated(FicoModel):
    """
    ID of a run that was just started.

    You can import `RunCreated` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunCreated
    ```

    Attributes
    ----------
    run_id : str
        ID of the run.
    workspace_registered : bool, default=False
        Whether starting the run registered its local workspace, which was
        not registered before. Always `False` for platform runs, and left out
        of the JSON when `False`.
    """

    model_config = ConfigDict(frozen=True)

    run_id: str
    """ID of the run."""
    workspace_registered: bool = Field(default=False, exclude_if=operator.not_)
    """Whether starting the run registered its local workspace, which was not registered before.

    Always `False` for platform runs, and left out of the JSON when `False`.
    """


class RunSynced(FicoModel):
    """
    A local run that a sync tracked on the platform now.

    It is one of the outcomes of `RunSyncResult`, with `outcome` set to
    `"synced"`.

    You can import `RunSynced` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunSynced
    ```

    Attributes
    ----------
    run_id : str
        ID of the local run.
    outcome : {"synced"}
        What the sync did with the run.
    synced_run : SyncedRun
        The record the sync added to the run's information.
    """

    model_config = ConfigDict(frozen=True)

    run_id: str
    """ID of the local run."""
    outcome: Literal["synced"]
    """What the sync did with the run: it tracked the run on the platform now."""
    synced_run: SyncedRun
    """The record the sync added to the run's information."""


class RunAlreadySynced(FicoModel):
    """
    A local run that a sync did not track again, since it was synced before.

    It is one of the outcomes of `RunSyncResult`, with `outcome` set to
    `"already_synced"`: the run was synced to this workspace, and
    environment, before.

    You can import `RunAlreadySynced` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunAlreadySynced
    ```

    Attributes
    ----------
    run_id : str
        ID of the local run.
    outcome : {"already_synced"}
        What the sync did with the run.
    synced_run : SyncedRun
        The record of the earlier sync.
    """

    model_config = ConfigDict(frozen=True)

    run_id: str
    """ID of the local run."""
    outcome: Literal["already_synced"]
    """What the sync did with the run: nothing, since it was synced to this workspace, and environment, before."""
    synced_run: SyncedRun
    """The record of the earlier sync."""


class RunSkipped(FicoModel):
    """
    A local run that a sync did not sync.

    It is one of the outcomes of `RunSyncResult`, with `outcome` set to
    `"skipped"`, for example because the run has not ended or its input is
    gone.

    You can import `RunSkipped` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunSkipped
    ```

    Attributes
    ----------
    run_id : str
        ID of the local run.
    outcome : {"skipped"}
        What the sync did with the run.
    reason : str
        Why the run was not synced.
    """

    model_config = ConfigDict(frozen=True)

    run_id: str
    """ID of the local run."""
    outcome: Literal["skipped"]
    """What the sync did with the run: it skipped the run."""
    reason: str
    """Why the run was not synced."""


RunSyncResult: TypeAlias = Annotated[RunSynced | RunAlreadySynced | RunSkipped, Field(discriminator="outcome")]
"""The outcome of syncing one local run: a `RunSynced`, `RunAlreadySynced` or `RunSkipped`, by its `outcome`.

The Rust SDK's `RunSyncResult` flattens its `RunSyncOutcome` into the result, so each outcome is a model of its own
here, with the run's ID.
"""


class WorkspaceSynced(FicoModel):
    """
    What a sync of a local workspace to the platform did, run by run.

    You can import `WorkspaceSynced` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import WorkspaceSynced
    ```

    Attributes
    ----------
    runs : list[RunSyncResult]
        The outcome of each local run the sync looked at, in the order it
        looked at them: a `RunSynced`, `RunAlreadySynced` or `RunSkipped`.
    workspace_registered : bool, default=False
        Whether the sync registered its local workspace, which was not
        registered before. Left out of the JSON when `False`.
    """

    model_config = ConfigDict(frozen=True)

    runs: list[RunSyncResult]
    """The outcome of each local run the sync looked at, in the order it looked at them."""
    workspace_registered: bool = Field(default=False, exclude_if=operator.not_)
    """Whether the sync registered its local workspace, which was not registered before.

    Left out of the JSON when `False`.
    """
