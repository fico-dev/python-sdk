"""The switchback test models of `fico_sdk.decision`, from the Rust SDK's `decision/types/switchback.rs`."""

from datetime import datetime
from typing import Annotated

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk._models import FicoModel
from fico_sdk.decision._types.experiment import ExperimentStatus
from fico_sdk.decision._types.run import Run

__all__ = [
    "SwitchbackPlan",
    "SwitchbackPlanUnit",
    "SwitchbackTest",
    "SwitchbackTestMetadata",
    "TestComparisonSingle",
]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.


class TestComparisonSingle(FicoModel):
    """
    A baseline instance and the candidate instance a switchback test alternates with it.

    `Platform.create_switchback` takes one, and a switchback test reads one
    back.

    You can import `TestComparisonSingle` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import TestComparisonSingle
    ```

    Attributes
    ----------
    baseline_instance_id : str
        ID of the baseline instance.
    candidate_instance_id : str
        ID of the candidate instance.

    Examples
    --------
    >>> from fico_sdk.decision import TestComparisonSingle
    >>> comparison = TestComparisonSingle(baseline_instance_id="production", candidate_instance_id="candidate")
    >>> comparison.to_dict()
    {'baseline_instance_id': 'production', 'candidate_instance_id': 'candidate'}
    """

    baseline_instance_id: str
    """ID of the baseline instance."""
    candidate_instance_id: str
    """ID of the candidate instance."""


class SwitchbackPlanUnit(FicoModel):
    """
    A time unit of a switchback plan, and the instance it runs.

    You can import `SwitchbackPlanUnit` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import SwitchbackPlanUnit
    ```

    Attributes
    ----------
    duration_minutes : float
        How long the unit lasts, in minutes.
    instance_id : str
        ID of the instance that runs during the unit.
    index : int
        Position of the unit in the plan, from 0.
    """

    model_config = ConfigDict(frozen=True)

    duration_minutes: float
    """How long the unit lasts, in minutes."""
    instance_id: str
    """ID of the instance that runs during the unit."""
    index: Annotated[int, Field(ge=0)]
    """Position of the unit in the plan, from 0."""


class SwitchbackPlan(FicoModel):
    """
    Schedule of a switchback test.

    You can import `SwitchbackPlan` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import SwitchbackPlan
    ```

    Attributes
    ----------
    start : datetime, optional
        When the plan's first unit begins. Starting a test without one sets
        it to when the test starts.
    units : list of SwitchbackPlanUnit, optional
        The units of the plan, in order.
    """

    model_config = ConfigDict(frozen=True)

    start: datetime | None = None
    """When the plan's first unit begins. Starting a test without one sets it to when the test starts."""
    units: list[SwitchbackPlanUnit] | None = None
    """The units of the plan, in order."""


class SwitchbackTestMetadata(FicoModel):
    """
    Metadata of a switchback test, without its runs.

    `Platform.get_switchback_metadata` returns it.

    You can import `SwitchbackTestMetadata` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import SwitchbackTestMetadata
    ```

    Attributes
    ----------
    switchback_id : str, optional
        ID of the switchback test (API: `id`).
    name : str, optional
        Name of the switchback test.
    description : str, optional
        Description of the switchback test.
    workspace_id : str, optional
        ID of the workspace the switchback test belongs to (API: `app_id`).
    created_at : datetime, optional
        When the switchback test was created.
    updated_at : datetime, optional
        When the switchback test was last updated.
    status : ExperimentStatus, optional
        Status of the switchback test.

    Examples
    --------
    >>> from fico_sdk.decision import ExperimentStatus, SwitchbackTestMetadata
    >>> metadata = SwitchbackTestMetadata.from_dict({"id": "switchback-1", "app_id": "routing", "status": "draft"})
    >>> metadata.switchback_id, metadata.workspace_id
    ('switchback-1', 'routing')
    >>> metadata.status is ExperimentStatus.DRAFT
    True
    """

    model_config = ConfigDict(frozen=True)

    switchback_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("id", "switchback_id"),
        serialization_alias="id",
    )
    """ID of the switchback test (API: `id`)."""
    name: str | None = None
    """Name of the switchback test."""
    description: str | None = None
    """Description of the switchback test."""
    workspace_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("app_id", "workspace_id"),
        serialization_alias="app_id",
    )
    """ID of the workspace the switchback test belongs to (API: `app_id`)."""
    created_at: datetime | None = None
    """When the switchback test was created."""
    updated_at: datetime | None = None
    """When the switchback test was last updated."""
    status: ExperimentStatus | None = None
    """Status of the switchback test."""


class SwitchbackTest(FicoModel):
    """
    A switchback test, including its runs.

    A switchback test alternates a baseline instance and a candidate instance
    over the units of its plan, and compares their runs.

    Every field is optional, because responses leave some out: only the
    metadata carries `app_id`, an update returns just the ID, name,
    description and timestamps, and only `Platform.get_switchback` fills
    `runs`.

    You can import `SwitchbackTest` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import SwitchbackTest
    ```

    Attributes
    ----------
    switchback_id : str, optional
        ID of the switchback test (API: `id`).
    name : str, optional
        Name of the switchback test.
    description : str, optional
        Description of the switchback test.
    workspace_id : str, optional
        ID of the workspace the switchback test belongs to (API: `app_id`).
    created_at : datetime, optional
        When the switchback test was created.
    updated_at : datetime, optional
        When the switchback test was last updated.
    status : ExperimentStatus, optional
        Status of the switchback test.
    started_at : datetime, optional
        When the switchback test started.
    completed_at : datetime, optional
        When the switchback test completed.
    comparison : TestComparisonSingle, optional
        The instances the switchback test alternates between.
    plan : SwitchbackPlan, optional
        Schedule of the switchback test: which instance runs in each unit.
    runs : list of Run, optional
        Runs of the switchback test.

    Examples
    --------
    >>> from fico_sdk.decision import SwitchbackTest
    >>> test = SwitchbackTest.from_dict(
    ...     {
    ...         "id": "switchback-1",
    ...         "name": "Rainy days",
    ...         "status": "draft",
    ...         "comparison": {"baseline_instance_id": "production", "candidate_instance_id": "candidate"},
    ...         "plan": {"units": [{"duration_minutes": 60.0, "instance_id": "candidate", "index": 0}]},
    ...     }
    ... )
    >>> test.comparison.candidate_instance_id
    'candidate'
    >>> [unit.instance_id for unit in test.plan.units]
    ['candidate']
    """

    model_config = ConfigDict(frozen=True)

    switchback_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("id", "switchback_id"),
        serialization_alias="id",
    )
    """ID of the switchback test (API: `id`)."""
    name: str | None = None
    """Name of the switchback test."""
    description: str | None = None
    """Description of the switchback test."""
    workspace_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("app_id", "workspace_id"),
        serialization_alias="app_id",
    )
    """ID of the workspace the switchback test belongs to (API: `app_id`)."""
    created_at: datetime | None = None
    """When the switchback test was created."""
    updated_at: datetime | None = None
    """When the switchback test was last updated."""
    status: ExperimentStatus | None = None
    """Status of the switchback test."""
    started_at: datetime | None = None
    """When the switchback test started."""
    completed_at: datetime | None = None
    """When the switchback test completed."""
    comparison: TestComparisonSingle | None = None
    """The instances the switchback test alternates between."""
    plan: SwitchbackPlan | None = None
    """Schedule of the switchback test: which instance runs in each unit."""
    runs: list[Run] | None = None
    """Runs of the switchback test."""
