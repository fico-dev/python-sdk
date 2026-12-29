"""
The shadow test models of `fico_sdk.decision`, from the Rust SDK's `decision/types/shadow.rs`.

- `ShadowTest` and `ShadowTestMetadata`: a shadow test, with and without its runs.
- `TestComparison`, `StartEvents` and `TerminationEvents`: what a shadow test compares, and when it starts and ends.
- `StopIntent`: how to stop a shadow or switchback test.
"""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Any, TypeAlias

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk._models import FicoModel
from fico_sdk.decision._types.experiment import ExperimentStatus
from fico_sdk.decision._types.run import Run

__all__ = [
    "ShadowTest",
    "ShadowTestMetadata",
    "StartEvents",
    "StopIntent",
    "TerminationEvents",
    "TestComparison",
]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.

_UnsignedInt: TypeAlias = Annotated[int, Field(ge=0)]
"""An unsigned Rust integer (`u32`)."""


class StopIntent(StrEnum):
    """
    How to stop a shadow or switchback test.

    You can import `StopIntent` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import StopIntent
    ```

    Attributes
    ----------
    COMPLETE : str
        Mark the test as completed.
    CANCEL : str
        Mark the test as canceled.
    """

    COMPLETE = "complete"
    """Mark the test as completed."""
    CANCEL = "cancel"
    """Mark the test as canceled."""


class TestComparison(FicoModel):
    """
    A baseline instance and the candidate instances a shadow test compares with it.

    The candidate instances run next to the baseline instance, on the same
    inputs. `Platform.create_shadow` takes a list of them as `comparisons`.

    You can import `TestComparison` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import TestComparison
    ```

    Attributes
    ----------
    baseline_instance_id : str
        ID of the baseline instance.
    candidate_instance_ids : list of str
        IDs of the candidate instances that run next to the baseline
        instance.

    Examples
    --------
    >>> from fico_sdk.decision import TestComparison
    >>> comparison = TestComparison(baseline_instance_id="production", candidate_instance_ids=["staging"])
    >>> comparison.to_dict()
    {'baseline_instance_id': 'production', 'candidate_instance_ids': ['staging']}
    """

    baseline_instance_id: str
    """ID of the baseline instance."""
    candidate_instance_ids: list[str]
    """IDs of the candidate instances that run next to the baseline instance."""


class StartEvents(FicoModel):
    """
    When a shadow test starts.

    You can import `StartEvents` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import StartEvents
    ```

    Attributes
    ----------
    time : datetime.datetime, optional
        When the shadow test starts. It needs a time zone: the Rust SDK
        checks that it is an RFC 3339 timestamp, such as
        `2026-10-13T14:00:00Z`.

    Examples
    --------
    >>> from datetime import UTC, datetime
    >>> from fico_sdk.decision import StartEvents
    >>> StartEvents(time=datetime(2026, 10, 13, 14, tzinfo=UTC)).to_dict()
    {'time': '2026-10-13T14:00:00Z'}
    """

    time: datetime | None = None
    """When the shadow test starts.

    It needs a time zone: the Rust SDK checks that it is an RFC 3339 timestamp, such as `2026-10-13T14:00:00Z`.
    """


class TerminationEvents(FicoModel):
    """
    When a shadow test ends: after a number of runs, or at a time.

    It ends at whichever comes first.

    You can import `TerminationEvents` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import TerminationEvents
    ```

    Attributes
    ----------
    maximum_runs : int
        Most runs of the baseline instances before the shadow test ends,
        from 1 to 300.
    time : datetime.datetime, optional
        When the shadow test ends. It needs a time zone: the Rust SDK checks
        that it is an RFC 3339 timestamp, such as `2026-10-20T14:00:00Z`.

    Examples
    --------
    >>> from datetime import UTC, datetime
    >>> from fico_sdk.decision import TerminationEvents
    >>> TerminationEvents(maximum_runs=100, time=datetime(2026, 10, 20, 14, tzinfo=UTC)).to_dict()
    {'maximum_runs': 100, 'time': '2026-10-20T14:00:00Z'}
    """

    maximum_runs: _UnsignedInt
    """Most runs of the baseline instances before the shadow test ends, from 1 to 300."""
    time: datetime | None = None
    """When the shadow test ends.

    It needs a time zone: the Rust SDK checks that it is an RFC 3339 timestamp, such as `2026-10-20T14:00:00Z`.
    """


class ShadowTestMetadata(FicoModel):
    """
    Metadata of a shadow test, without its runs.

    You can import `ShadowTestMetadata` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ShadowTestMetadata
    ```

    Attributes
    ----------
    shadow_id : str, optional
        ID of the shadow test (API: `id`).
    name : str, optional
        Name of the shadow test.
    description : str, optional
        Description of the shadow test.
    workspace_id : str, optional
        ID of the workspace the shadow test belongs to (API: `app_id`).
    created_at : datetime.datetime, optional
        When the shadow test was created.
    updated_at : datetime.datetime, optional
        When the shadow test was last updated.
    status : ExperimentStatus, optional
        Status of the shadow test.

    Examples
    --------
    >>> from fico_sdk.decision import ExperimentStatus, ShadowTestMetadata
    >>> metadata = ShadowTestMetadata.from_dict({"id": "shadow-1", "app_id": "routing", "status": "started"})
    >>> metadata.shadow_id, metadata.workspace_id
    ('shadow-1', 'routing')
    >>> metadata.status is ExperimentStatus.STARTED
    True
    """

    model_config = ConfigDict(frozen=True)

    shadow_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("id", "shadow_id"),
        serialization_alias="id",
    )
    """ID of the shadow test (API: `id`)."""
    name: str | None = None
    """Name of the shadow test."""
    description: str | None = None
    """Description of the shadow test."""
    workspace_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("app_id", "workspace_id"),
        serialization_alias="app_id",
    )
    """ID of the workspace the shadow test belongs to (API: `app_id`)."""
    created_at: datetime | None = None
    """When the shadow test was created."""
    updated_at: datetime | None = None
    """When the shadow test was last updated."""
    status: ExperimentStatus | None = None
    """Status of the shadow test."""


class ShadowTest(FicoModel):
    """
    A shadow test, including its runs.

    A shadow test runs candidate instances next to baseline instances, on
    the same inputs, to compare their results. `Platform.create_shadow`
    makes one, as a draft, and `Platform.start_shadow` starts it.

    You can import `ShadowTest` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ShadowTest
    ```

    Attributes
    ----------
    shadow_id : str, optional
        ID of the shadow test (API: `id`).
    name : str, optional
        Name of the shadow test.
    description : str, optional
        Description of the shadow test.
    workspace_id : str, optional
        ID of the workspace the shadow test belongs to (API: `app_id`).
    created_at : datetime.datetime, optional
        When the shadow test was created.
    updated_at : datetime.datetime, optional
        When the shadow test was last updated.
    status : ExperimentStatus, optional
        Status of the shadow test.
    completed_at : datetime.datetime, optional
        When the shadow test completed.
    comparisons : list of TestComparison, optional
        The baseline instances of the shadow test, each with the candidate
        instances compared with it.
    start_events : StartEvents, optional
        When the shadow test starts.
    termination_events : TerminationEvents, optional
        When the shadow test ends.
    grouped_distributional_summaries : list of dict, optional
        Distributions of the runs' metrics, grouped by instance and build.
    runs : list of Run, optional
        Runs of the shadow test. Only `Platform.get_shadow` fills them.

    Examples
    --------
    >>> from fico_sdk.decision import ShadowTest
    >>> shadow = ShadowTest.from_dict(
    ...     {
    ...         "id": "shadow-1",
    ...         "app_id": "routing",
    ...         "status": "draft",
    ...         "comparisons": [{"baseline_instance_id": "production", "candidate_instance_ids": ["staging"]}],
    ...         "termination_events": {"maximum_runs": 100},
    ...     }
    ... )
    >>> shadow.comparisons[0].candidate_instance_ids
    ['staging']
    >>> shadow.termination_events.maximum_runs
    100
    """

    model_config = ConfigDict(frozen=True)

    shadow_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("id", "shadow_id"),
        serialization_alias="id",
    )
    """ID of the shadow test (API: `id`)."""
    name: str | None = None
    """Name of the shadow test."""
    description: str | None = None
    """Description of the shadow test."""
    workspace_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("app_id", "workspace_id"),
        serialization_alias="app_id",
    )
    """ID of the workspace the shadow test belongs to (API: `app_id`)."""
    created_at: datetime | None = None
    """When the shadow test was created."""
    updated_at: datetime | None = None
    """When the shadow test was last updated."""
    status: ExperimentStatus | None = None
    """Status of the shadow test."""
    completed_at: datetime | None = None
    """When the shadow test completed."""
    comparisons: list[TestComparison] | None = None
    """The baseline instances of the shadow test, each with the candidate instances compared with it."""
    start_events: StartEvents | None = None
    """When the shadow test starts."""
    termination_events: TerminationEvents | None = None
    """When the shadow test ends."""
    grouped_distributional_summaries: list[dict[str, Any]] | None = None
    """Distributions of the runs' metrics, grouped by instance and build."""
    runs: list[Run] | None = None
    """Runs of the shadow test. Only `Platform.get_shadow` fills them."""
