"""
The acceptance test models of `fico_sdk.decision`, from the Rust SDK's `decision/types/acceptance.rs`.

- `MetricType`, `StatisticType`, `Comparison` and `MetricToleranceType`: how an acceptance test evaluates a metric.
- `Metric`, `MetricParams` and `MetricTolerance`: a metric that an acceptance test checks.
- `AcceptanceTest`, `ComparisonInstance` and `AcceptanceResultsStatus`: an acceptance test.
- `AcceptanceTestResults`, `MetricResult`, `MetricStatistics`, `ResultStatistics`, `DistributionSummaryStatistics` and
  `DistributionPercentiles`: the results of an acceptance test.
"""

import math
from datetime import datetime
from typing import Annotated, TypeAlias

from pydantic import AliasChoices, BeforeValidator, ConfigDict, Field, PlainSerializer, WithJsonSchema

from fico_sdk._models import FicoModel, OrUnknown
from fico_sdk.decision._types.experiment import ExperimentStatus
from fico_sdk.decision._types.run import Run, _empty_as_none, _UnsignedInt

__all__ = [
    "AcceptanceResultsStatus",
    "AcceptanceTest",
    "AcceptanceTestResults",
    "Comparison",
    "ComparisonInstance",
    "DistributionPercentiles",
    "DistributionSummaryStatistics",
    "Metric",
    "MetricParams",
    "MetricResult",
    "MetricStatistics",
    "MetricTolerance",
    "MetricToleranceType",
    "MetricType",
    "ResultStatistics",
    "StatisticType",
]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.


def _write_statistic(value: float) -> float | str:
    """Write a statistic as the Rust SDK does: a number, or `"nan"`, `"+inf"` or `"-inf"` when it is not finite."""
    if math.isnan(value):
        return "nan"
    if math.isinf(value):
        return "+inf" if value > 0 else "-inf"
    return value


_Statistic: TypeAlias = Annotated[
    float,
    PlainSerializer(_write_statistic, return_type=float | str, when_used="json"),
    WithJsonSchema({"anyOf": [{"type": "number"}, {"type": "string"}]}, mode="validation"),
]
"""A statistic that may not be finite: a JSON number, or the string `"nan"`, `"+inf"` or `"-inf"`, as the platform
sends it and the Rust SDK writes it. Pydantic reads those strings as `float`, and would write `null` for them."""

_MetricPair: TypeAlias = Annotated[
    tuple[float | None, float | None],
    WithJsonSchema(
        {"type": "array", "items": {"anyOf": [{"type": "number"}, {"type": "null"}]}, "minItems": 2, "maxItems": 2},
        mode="validation",
    ),
]
"""The baseline's value of a metric, then the candidate's: a JSON array of two. Its schema is written as the Rust
SDK's is, an array of two items, so the drift test can compare them; Pydantic writes a tuple's items one by one."""


class MetricType(OrUnknown):
    """
    How an acceptance test evaluates a metric.

    You can import `MetricType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import MetricType
    ```

    Attributes
    ----------
    DIRECT_COMPARISON : str
        Compare the candidate's value with the baseline's.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    DIRECT_COMPARISON = "direct-comparison"
    """Compare the candidate's value with the baseline's."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


class StatisticType(OrUnknown):
    """
    Statistic of a metric's distribution that an acceptance test compares.

    You can import `StatisticType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import StatisticType
    ```

    Attributes
    ----------
    MIN : str
        Minimum.
    MAX : str
        Maximum.
    MEAN : str
        Mean.
    STD : str
        Standard deviation.
    SHIFTED_GEOMETRIC_MEAN : str
        Shifted geometric mean.
    P01 : str
        1st percentile.
    P05 : str
        5th percentile.
    P10 : str
        10th percentile.
    P25 : str
        25th percentile.
    P50 : str
        50th percentile (the median).
    P75 : str
        75th percentile.
    P90 : str
        90th percentile.
    P95 : str
        95th percentile.
    P99 : str
        99th percentile.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    MIN = "min"
    """Minimum."""
    MAX = "max"
    """Maximum."""
    MEAN = "mean"
    """Mean."""
    STD = "std"
    """Standard deviation."""
    SHIFTED_GEOMETRIC_MEAN = "shifted_geometric_mean"
    """Shifted geometric mean."""
    P01 = "p01"
    """1st percentile."""
    P05 = "p05"
    """5th percentile."""
    P10 = "p10"
    """10th percentile."""
    P25 = "p25"
    """25th percentile."""
    P50 = "p50"
    """50th percentile (the median)."""
    P75 = "p75"
    """75th percentile."""
    P90 = "p90"
    """90th percentile."""
    P95 = "p95"
    """95th percentile."""
    P99 = "p99"
    """99th percentile."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


class Comparison(OrUnknown):
    """
    Operator that compares the candidate's statistic with the baseline's.

    You can import `Comparison` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Comparison
    ```

    Attributes
    ----------
    EQUAL_TO : str
        Equal to.
    GREATER_THAN : str
        Greater than.
    GREATER_THAN_OR_EQUAL_TO : str
        Greater than or equal to.
    LESS_THAN : str
        Less than.
    LESS_THAN_OR_EQUAL_TO : str
        Less than or equal to.
    NOT_EQUAL_TO : str
        Not equal to.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    EQUAL_TO = "eq"
    """Equal to."""
    GREATER_THAN = "gt"
    """Greater than."""
    GREATER_THAN_OR_EQUAL_TO = "ge"
    """Greater than or equal to."""
    LESS_THAN = "lt"
    """Less than."""
    LESS_THAN_OR_EQUAL_TO = "le"
    """Less than or equal to."""
    NOT_EQUAL_TO = "ne"
    """Not equal to."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


class MetricToleranceType(OrUnknown):
    """
    How a metric's tolerance is measured.

    You can import `MetricToleranceType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import MetricToleranceType
    ```

    Attributes
    ----------
    UNDEFINED : str
        No tolerance type: the empty string.
    ABSOLUTE : str
        An absolute difference.
    RELATIVE : str
        A relative difference.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    UNDEFINED = ""
    """No tolerance type: the empty string."""
    ABSOLUTE = "absolute"
    """An absolute difference."""
    RELATIVE = "relative"
    """A relative difference."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


class MetricTolerance(FicoModel):
    """
    How far the candidate may be from the baseline and still pass.

    You can import `MetricTolerance` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import MetricTolerance
    ```

    Attributes
    ----------
    tolerance_type : MetricToleranceType
        How the tolerance is measured (API: `type`).
    value : float
        Size of the tolerance, at least 0: an absolute difference, or for
        `relative`, a percentage of the baseline's value, where `5` is 5%.

    Examples
    --------
    >>> from fico_sdk.decision import MetricTolerance, MetricToleranceType
    >>> tolerance = MetricTolerance(tolerance_type=MetricToleranceType.RELATIVE, value=5)
    >>> tolerance.to_dict()
    {'type': 'relative', 'value': 5.0}
    """

    tolerance_type: MetricToleranceType = Field(
        validation_alias=AliasChoices("type", "tolerance_type"),
        serialization_alias="type",
    )
    """How the tolerance is measured (API: `type`)."""
    value: float
    """Size of the tolerance, at least 0: an absolute difference, or for `relative`, a percentage of the baseline's
    value, where `5` is 5%."""


class MetricParams(FicoModel):
    """
    Comparison operator and tolerance of an acceptance test metric.

    You can import `MetricParams` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import MetricParams
    ```

    Attributes
    ----------
    operator : Comparison
        Operator that compares the candidate's statistic with the baseline's.
    tolerance : MetricTolerance
        How far the candidate may be from the baseline and still pass. The
        platform takes no tolerance for `ne`, so set its value to 0.
    """

    operator: Comparison
    """Operator that compares the candidate's statistic with the baseline's."""
    tolerance: MetricTolerance
    """How far the candidate may be from the baseline and still pass. The platform takes no tolerance for `ne`, so set
    its value to 0."""


class Metric(FicoModel):
    """
    A metric that an acceptance test checks.

    `Platform.create_acceptance` takes a list of them.

    You can import `Metric` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Metric
    ```

    Attributes
    ----------
    field : str
        Key of the metric in the runs' metrics, such as `result.value`.
    metric_type : MetricType
        How the metric is evaluated.
    params : MetricParams
        Comparison operator and tolerance of the metric.
    statistic : StatisticType
        Statistic that sums up the metric's values over the runs of each
        instance, for the comparison.

    Examples
    --------
    >>> from fico_sdk.decision import (
    ...     Comparison,
    ...     Metric,
    ...     MetricParams,
    ...     MetricTolerance,
    ...     MetricToleranceType,
    ...     MetricType,
    ...     StatisticType,
    ... )
    >>> metric = Metric(
    ...     field="result.value",
    ...     metric_type=MetricType.DIRECT_COMPARISON,
    ...     params=MetricParams(
    ...         operator=Comparison.LESS_THAN_OR_EQUAL_TO,
    ...         tolerance=MetricTolerance(tolerance_type=MetricToleranceType.RELATIVE, value=5),
    ...     ),
    ...     statistic=StatisticType.MEAN,
    ... )
    >>> metric.to_dict()["params"]
    {'operator': 'le', 'tolerance': {'type': 'relative', 'value': 5.0}}
    """

    field: str
    """Key of the metric in the runs' metrics, such as `result.value`."""
    metric_type: MetricType
    """How the metric is evaluated."""
    params: MetricParams
    """Comparison operator and tolerance of the metric."""
    statistic: StatisticType
    """Statistic that sums up the metric's values over the runs of each instance, for the comparison."""


class ComparisonInstance(FicoModel):
    """
    An instance of an acceptance test, and the build it ran.

    You can import `ComparisonInstance` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ComparisonInstance
    ```

    Attributes
    ----------
    instance_id : str
        ID of the instance.
    build_id : str, optional
        ID of the build the instance ran (API: `version_id`). The platform
        leaves it out when it has none.
    """

    model_config = ConfigDict(frozen=True)

    instance_id: str
    """ID of the instance."""
    build_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("version_id", "build_id"),
        serialization_alias="version_id",
    )
    """ID of the build the instance ran (API: `version_id`). The platform leaves it out when it has none."""


class DistributionSummaryStatistics(FicoModel):
    """
    Summary statistics of a metric's distribution.

    A statistic that is not a finite number, such as the mean of no values,
    is `nan` or an infinity. In JSON it is the string `"nan"`, `"+inf"` or
    `"-inf"`, as the platform sends it.

    You can import `DistributionSummaryStatistics` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import DistributionSummaryStatistics
    ```

    Attributes
    ----------
    min : float
        Smallest value.
    max : float
        Largest value.
    count : int
        Number of values.
    mean : float
        Mean.
    std : float
        Standard deviation.
    shifted_geometric_mean : float
        Shifted geometric mean.
    shift_parameter : float
        Shift of the shifted geometric mean.

    Examples
    --------
    >>> from fico_sdk.decision import DistributionSummaryStatistics
    >>> statistics = DistributionSummaryStatistics.from_dict(
    ...     {
    ...         "min": 10.0,
    ...         "max": "+inf",
    ...         "count": 2,
    ...         "mean": "+inf",
    ...         "std": "nan",
    ...         "shifted_geometric_mean": 10.9,
    ...         "shift_parameter": 1.0,
    ...     }
    ... )
    >>> statistics.max, statistics.std
    (inf, nan)
    >>> statistics.to_dict()["std"]
    'nan'
    """

    model_config = ConfigDict(frozen=True)

    min: _Statistic
    """Smallest value."""
    max: _Statistic
    """Largest value."""
    count: _UnsignedInt
    """Number of values."""
    mean: _Statistic
    """Mean."""
    std: _Statistic
    """Standard deviation."""
    shifted_geometric_mean: _Statistic
    """Shifted geometric mean."""
    shift_parameter: _Statistic
    """Shift of the shifted geometric mean."""


class DistributionPercentiles(FicoModel):
    """
    Percentiles of a metric's distribution.

    A percentile that is not a finite number, such as one of no values, is
    `nan` or an infinity. In JSON it is the string `"nan"`, `"+inf"` or
    `"-inf"`, as the platform sends it.

    You can import `DistributionPercentiles` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import DistributionPercentiles
    ```

    Attributes
    ----------
    p01 : float
        1st percentile.
    p05 : float
        5th percentile.
    p10 : float
        10th percentile.
    p25 : float
        25th percentile.
    p50 : float
        50th percentile (the median).
    p75 : float
        75th percentile.
    p90 : float
        90th percentile.
    p95 : float
        95th percentile.
    p99 : float
        99th percentile.
    """

    model_config = ConfigDict(frozen=True)

    p01: _Statistic
    """1st percentile."""
    p05: _Statistic
    """5th percentile."""
    p10: _Statistic
    """10th percentile."""
    p25: _Statistic
    """25th percentile."""
    p50: _Statistic
    """50th percentile (the median)."""
    p75: _Statistic
    """75th percentile."""
    p90: _Statistic
    """90th percentile."""
    p95: _Statistic
    """95th percentile."""
    p99: _Statistic
    """99th percentile."""


class ResultStatistics(FicoModel):
    """
    Statistics of a metric for one instance of an acceptance test.

    You can import `ResultStatistics` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ResultStatistics
    ```

    Attributes
    ----------
    instance_id : str
        ID of the instance.
    build_id : str
        ID of the build the instance ran (API: `version_id`).
    number_of_runs_total : int
        Number of runs of the instance.
    distribution_summary_statistics : DistributionSummaryStatistics
        Summary statistics of the metric's values.
    distribution_percentiles : DistributionPercentiles
        Percentiles of the metric's values.
    """

    model_config = ConfigDict(frozen=True)

    instance_id: str
    """ID of the instance."""
    build_id: str = Field(validation_alias=AliasChoices("version_id", "build_id"), serialization_alias="version_id")
    """ID of the build the instance ran (API: `version_id`)."""
    number_of_runs_total: _UnsignedInt
    """Number of runs of the instance."""
    distribution_summary_statistics: DistributionSummaryStatistics
    """Summary statistics of the metric's values."""
    distribution_percentiles: DistributionPercentiles
    """Percentiles of the metric's values."""


class MetricStatistics(FicoModel):
    """
    Statistics of a metric for the baseline and the candidate.

    You can import `MetricStatistics` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import MetricStatistics
    ```

    Attributes
    ----------
    control : ResultStatistics
        Statistics of the baseline instance.
    candidate : ResultStatistics
        Statistics of the candidate instance.
    """

    model_config = ConfigDict(frozen=True)

    control: ResultStatistics
    """Statistics of the baseline instance."""
    candidate: ResultStatistics
    """Statistics of the candidate instance."""


class MetricResult(FicoModel):
    """
    Result of one metric of an acceptance test.

    You can import `MetricResult` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import MetricResult
    ```

    Attributes
    ----------
    metric : Metric
        The metric.
    statistics : MetricStatistics
        Statistics of the metric for the baseline and the candidate.
    metric_pairs : dict of str to tuple of (float or None, float or None), optional
        The metric's values that the test compared, by the ID of the input
        of the runs: the baseline's value, then the candidate's. A side
        whose run lacks the metric has no value.
    passed : bool
        Whether the candidate passed the metric.
    """

    model_config = ConfigDict(frozen=True)

    metric: Metric
    """The metric."""
    statistics: MetricStatistics
    """Statistics of the metric for the baseline and the candidate."""
    metric_pairs: dict[str, _MetricPair] | None = None
    """The metric's values that the test compared, by the ID of the input of the runs: the baseline's value, then the
    candidate's. A side whose run lacks the metric has no value."""
    passed: bool
    """Whether the candidate passed the metric."""


class AcceptanceTestResults(FicoModel):
    """
    Results of an acceptance test.

    You can import `AcceptanceTestResults` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import AcceptanceTestResults
    ```

    Attributes
    ----------
    passed : bool
        Whether the candidate passed every metric.
    metric_results : list of MetricResult, optional
        Result of each metric.
    error : str, optional
        Why the results could not be computed, such as runs that did not
        succeed.
    """

    model_config = ConfigDict(frozen=True)

    passed: bool
    """Whether the candidate passed every metric."""
    metric_results: list[MetricResult] | None = None
    """Result of each metric."""
    error: str | None = None
    """Why the results could not be computed, such as runs that did not succeed."""


class AcceptanceResultsStatus(OrUnknown):
    """
    Status of an acceptance test's results.

    You can import `AcceptanceResultsStatus` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import AcceptanceResultsStatus
    ```

    Attributes
    ----------
    SUCCEEDED : str
        The results were computed.
    FAILED : str
        The results could not be computed.
    PENDING : str
        The results are being computed.
    UNKNOWN : str
        A value this version of the SDK does not know.
    """

    SUCCEEDED = "succeeded"
    """The results were computed."""
    FAILED = "failed"
    """The results could not be computed."""
    PENDING = "pending"
    """The results are being computed."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know."""


class AcceptanceTest(FicoModel):
    """
    An acceptance test: compares a candidate instance with a baseline on metrics.

    The baseline is `control`, as in the API. An update returns only the ID,
    name, description and timestamps, and only a get returns `status` and
    `results`, which come once the test has completed.

    You can import `AcceptanceTest` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import AcceptanceTest
    ```

    Attributes
    ----------
    acceptance_id : str
        ID of the acceptance test (API: `id`).
    name : str
        Name of the acceptance test.
    description : str
        Description of the acceptance test.
    created_at : datetime
        When the acceptance test was created.
    updated_at : datetime
        When the acceptance test was last updated.
    workspace_id : str, optional
        ID of the workspace the acceptance test belongs to (API: `app_id`).
    experiment_id : str, optional
        ID of the experiment that runs the acceptance test's runs. It is the
        acceptance test's ID.
    control : ComparisonInstance, optional
        The baseline instance, and the build it ran.
    candidate : ComparisonInstance, optional
        The candidate instance, and the build it ran.
    metrics : list of Metric, optional
        The metrics that the acceptance test checks.
    status : ExperimentStatus, optional
        Status of the acceptance test.
    results_status : AcceptanceResultsStatus, optional
        Status of the acceptance test's results. `None` until the platform
        computes them: an empty value reads as unset.
    results : AcceptanceTestResults, optional
        Results of the acceptance test, once it has completed.
    runs : list of Run, optional
        Runs of the acceptance test. Only `Platform.get_acceptance` fills
        them.

    Examples
    --------
    >>> from fico_sdk.decision import AcceptanceTest
    >>> test = AcceptanceTest.from_dict(
    ...     {
    ...         "id": "acceptance-1",
    ...         "name": "Version 2",
    ...         "description": "",
    ...         "app_id": "routing",
    ...         "control": {"instance_id": "production", "version_id": "v1"},
    ...         "candidate": {"instance_id": "candidate", "version_id": "v2"},
    ...         "results_status": "",
    ...         "created_at": "2026-10-20T14:00:00Z",
    ...         "updated_at": "2026-10-20T14:00:00Z",
    ...     }
    ... )
    >>> test.acceptance_id, test.workspace_id
    ('acceptance-1', 'routing')
    >>> test.control.instance_id, test.results_status
    ('production', None)
    """

    model_config = ConfigDict(frozen=True)

    acceptance_id: str = Field(validation_alias=AliasChoices("id", "acceptance_id"), serialization_alias="id")
    """ID of the acceptance test (API: `id`)."""
    name: str
    """Name of the acceptance test."""
    description: str
    """Description of the acceptance test."""
    created_at: datetime
    """When the acceptance test was created."""
    updated_at: datetime
    """When the acceptance test was last updated."""
    workspace_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("app_id", "workspace_id"),
        serialization_alias="app_id",
    )
    """ID of the workspace the acceptance test belongs to (API: `app_id`)."""
    experiment_id: str | None = None
    """ID of the experiment that runs the acceptance test's runs. It is the acceptance test's ID."""
    control: ComparisonInstance | None = None
    """The baseline instance, and the build it ran."""
    candidate: ComparisonInstance | None = None
    """The candidate instance, and the build it ran."""
    metrics: list[Metric] | None = None
    """The metrics that the acceptance test checks."""
    status: ExperimentStatus | None = None
    """Status of the acceptance test."""
    results_status: Annotated[AcceptanceResultsStatus | None, BeforeValidator(_empty_as_none)] = None
    """Status of the acceptance test's results. `None` until the platform computes them: an empty value reads as
    unset."""
    results: AcceptanceTestResults | None = None
    """Results of the acceptance test, once it has completed."""
    runs: list[Run] | None = None
    """Runs of the acceptance test. Only `Platform.get_acceptance` fills them."""
