"""The ensemble models of `fico_sdk.decision`, from the Rust SDK's `decision/types/ensemble.rs`."""

from datetime import datetime
from typing import Annotated

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk._models import FicoModel, OrUnknown

__all__ = [
    "EnsembleDefinition",
    "EvaluationRule",
    "RuleObjective",
    "RuleTolerance",
    "RuleToleranceType",
    "RunGroup",
]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.


class RuleObjective(OrUnknown):
    """
    Whether an evaluation rule prefers higher or lower values.

    You can import `RuleObjective` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RuleObjective
    ```

    Attributes
    ----------
    MAXIMIZE : str
        Prefer higher values.
    MINIMIZE : str
        Prefer lower values.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    MAXIMIZE = "maximize"
    """Prefer higher values."""
    MINIMIZE = "minimize"
    """Prefer lower values."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


class RuleToleranceType(OrUnknown):
    """
    How an evaluation rule's tolerance is measured.

    You can import `RuleToleranceType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RuleToleranceType
    ```

    Attributes
    ----------
    ABSOLUTE : str
        An absolute difference from the best value.
    RELATIVE : str
        A difference relative to the best value, where `1` is 100%.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    ABSOLUTE = "absolute"
    """An absolute difference from the best value."""
    RELATIVE = "relative"
    """A difference relative to the best value, where `1` is 100%."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


class RuleTolerance(FicoModel):
    """
    How close to the best value a run must be to count as tied.

    You can import `RuleTolerance` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RuleTolerance
    ```

    Attributes
    ----------
    value : float
        Largest difference from the best value that still counts as tied.
    tolerance_type : RuleToleranceType
        How the difference is measured (API: `type`).

    Examples
    --------
    >>> from fico_sdk.decision import RuleTolerance, RuleToleranceType
    >>> tolerance = RuleTolerance(value=0.05, tolerance_type=RuleToleranceType.RELATIVE)
    >>> tolerance.to_dict()
    {'value': 0.05, 'type': 'relative'}
    """

    value: float
    """Largest difference from the best value that still counts as tied."""
    tolerance_type: RuleToleranceType = Field(
        validation_alias=AliasChoices("type", "tolerance_type"),
        serialization_alias="type",
    )
    """How the difference is measured (API: `type`)."""


class EvaluationRule(FicoModel):
    """
    A rule that an ensemble uses to pick the best run.

    Rules apply in `index` order: the runs tied with the best run under one
    rule compete under the next. If several are still tied after the last
    rule, the platform picks one at random.

    You can import `EvaluationRule` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import EvaluationRule
    ```

    Attributes
    ----------
    rule_id : str
        ID of the rule (API: `id`).
    metrics_path : str
        Path to the value that the rule compares, as a JSONPath into each
        run's metrics, such as `$.result.value` (API: `statistics_path`).
    objective : RuleObjective
        Whether the rule prefers higher or lower values.
    tolerance : RuleTolerance
        How close to the best value a run must be to count as tied.
    index : int
        Position of the rule, from 0. Lower indices apply first.

    Examples
    --------
    >>> from fico_sdk.decision import EvaluationRule, RuleObjective, RuleTolerance, RuleToleranceType
    >>> rule = EvaluationRule(
    ...     rule_id="cost",
    ...     metrics_path="$.result.value",
    ...     objective=RuleObjective.MINIMIZE,
    ...     tolerance=RuleTolerance(value=0.05, tolerance_type=RuleToleranceType.RELATIVE),
    ...     index=0,
    ... )
    >>> rule.to_dict()["statistics_path"]
    '$.result.value'
    """

    rule_id: str = Field(validation_alias=AliasChoices("id", "rule_id"), serialization_alias="id")
    """ID of the rule (API: `id`)."""
    metrics_path: str = Field(
        validation_alias=AliasChoices("statistics_path", "metrics_path"),
        serialization_alias="statistics_path",
    )
    """Path to the value that the rule compares, as a JSONPath into each run's metrics, such as `$.result.value`
    (API: `statistics_path`)."""
    objective: RuleObjective
    """Whether the rule prefers higher or lower values."""
    tolerance: RuleTolerance
    """How close to the best value a run must be to count as tied."""
    index: Annotated[int, Field(ge=0)]
    """Position of the rule, from 0. Lower indices apply first."""


class RunGroup(FicoModel):
    """
    A group of runs of one instance in an ensemble.

    You can import `RunGroup` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import RunGroup
    ```

    Attributes
    ----------
    group_id : str
        ID of the run group (API: `id`).
    instance_id : str
        ID of the instance that the run group's runs use.
    options : dict of str to str, optional
        Options that the run group's runs use, as string key-value pairs.
    repetitions : int, optional
        How many times the run group's run is repeated after the first one,
        with the same instance and options.

    Examples
    --------
    >>> from fico_sdk.decision import RunGroup
    >>> group = RunGroup(group_id="quick", instance_id="production", options={"solve.duration": "5s"})
    >>> group.to_dict()
    {'id': 'quick', 'instance_id': 'production', 'options': {'solve.duration': '5s'}}
    """

    group_id: str = Field(validation_alias=AliasChoices("id", "group_id"), serialization_alias="id")
    """ID of the run group (API: `id`)."""
    instance_id: str
    """ID of the instance that the run group's runs use."""
    options: dict[str, str] | None = None
    """Options that the run group's runs use, as string key-value pairs."""
    repetitions: Annotated[int, Field(ge=0)] | None = None
    """How many times the run group's run is repeated after the first one, with the same instance and options."""


class EnsembleDefinition(FicoModel):
    """
    An ensemble definition: groups of runs, and the rules that pick the best run.

    You can import `EnsembleDefinition` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import EnsembleDefinition
    ```

    Attributes
    ----------
    ensemble_id : str
        ID of the ensemble definition (API: `id`).
    workspace_id : str
        ID of the workspace the ensemble definition belongs to (API:
        `application_id`).
    name : str, default=""
        Name of the ensemble definition.
    description : str, default=""
        Description of the ensemble definition.
    run_groups : list of RunGroup
        Groups of child runs that each ensemble run starts.
    rules : list of EvaluationRule
        Rules that pick the result of an ensemble run from its child runs.
    created_at : datetime
        When the ensemble definition was created.
    updated_at : datetime
        When the ensemble definition was last updated.

    Examples
    --------
    >>> from fico_sdk.decision import EnsembleDefinition
    >>> ensemble = EnsembleDefinition.from_dict(
    ...     {
    ...         "id": "fast-or-cheap",
    ...         "application_id": "routing",
    ...         "run_groups": [{"id": "quick", "instance_id": "production"}],
    ...         "rules": [],
    ...         "created_at": "2026-10-01T12:00:00Z",
    ...         "updated_at": "2026-10-01T12:00:00Z",
    ...     }
    ... )
    >>> ensemble.ensemble_id
    'fast-or-cheap'
    >>> ensemble.run_groups[0].instance_id
    'production'
    """

    model_config = ConfigDict(frozen=True)

    ensemble_id: str = Field(validation_alias=AliasChoices("id", "ensemble_id"), serialization_alias="id")
    """ID of the ensemble definition (API: `id`)."""
    workspace_id: str = Field(
        validation_alias=AliasChoices("application_id", "workspace_id"),
        serialization_alias="application_id",
    )
    """ID of the workspace the ensemble definition belongs to (API: `application_id`)."""
    name: str = ""
    """Name of the ensemble definition."""
    description: str = ""
    """Description of the ensemble definition."""
    run_groups: list[RunGroup]
    """Groups of child runs that each ensemble run starts."""
    rules: list[EvaluationRule]
    """Rules that pick the result of an ensemble run from its child runs."""
    created_at: datetime
    """When the ensemble definition was created."""
    updated_at: datetime
    """When the ensemble definition was last updated."""
