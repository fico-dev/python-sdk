"""The input set and managed input models of `fico_sdk.decision`, from the Rust SDK's `decision/types/input_set.rs`."""

from datetime import datetime

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk._models import FicoModel
from fico_sdk.decision._types.run import Format

__all__ = ["InputSet", "ManagedInput"]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.


class ManagedInput(FicoModel):
    """
    A managed input: an input stored on the platform for reuse.

    `Platform.create_input_set` and `Platform.update_input_set` take a list
    of them as `inputs`, each with its ID.

    You can import `ManagedInput` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ManagedInput
    ```

    Attributes
    ----------
    managed_input_id : str
        ID of the managed input (API: `id`).
    name : str, optional
        Name of the managed input.
    description : str, optional
        Description of the managed input.
    run_id : str, optional
        ID of the run whose input the managed input was created from.
    upload_id : str, optional
        ID of the upload the managed input was created from.
    format : Format, optional
        Format of the managed input.
    created_at : datetime, optional
        When the managed input was created.
    updated_at : datetime, optional
        When the managed input was last updated.

    Examples
    --------
    >>> from fico_sdk.decision import ManagedInput
    >>> managed_input = ManagedInput(managed_input_id="monday")
    >>> managed_input.to_dict()
    {'id': 'monday'}
    """

    managed_input_id: str = Field(
        validation_alias=AliasChoices("id", "managed_input_id"),
        serialization_alias="id",
    )
    """ID of the managed input (API: `id`)."""
    name: str | None = None
    """Name of the managed input."""
    description: str | None = None
    """Description of the managed input."""
    run_id: str | None = None
    """ID of the run whose input the managed input was created from."""
    upload_id: str | None = None
    """ID of the upload the managed input was created from."""
    format: Format | None = None
    """Format of the managed input."""
    created_at: datetime | None = None
    """When the managed input was created."""
    updated_at: datetime | None = None
    """When the managed input was last updated."""


class InputSet(FicoModel):
    """
    An input set: a named group of inputs for experiments.

    Its inputs are the inputs of runs, in `input_ids`, or managed inputs, in
    `inputs`.

    You can import `InputSet` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import InputSet
    ```

    Attributes
    ----------
    input_set_id : str
        ID of the input set (API: `id`).
    workspace_id : str
        ID of the workspace the input set belongs to (API: `app_id`).
    name : str
        Name of the input set.
    description : str
        Description of the input set.
    input_ids : list of str
        IDs of the runs whose inputs the input set holds. Empty for an input
        set of managed inputs.
    inputs : list of ManagedInput
        Managed inputs the input set holds.
    created_at : datetime
        When the input set was created.
    updated_at : datetime
        When the input set was last updated.

    Examples
    --------
    >>> from fico_sdk.decision import InputSet
    >>> input_set = InputSet.from_dict(
    ...     {
    ...         "id": "last-week",
    ...         "app_id": "routing",
    ...         "name": "Last week",
    ...         "description": "",
    ...         "input_ids": ["run-1", "run-2"],
    ...         "inputs": [],
    ...         "created_at": "2026-10-01T12:00:00Z",
    ...         "updated_at": "2026-10-01T12:00:00Z",
    ...     }
    ... )
    >>> input_set.workspace_id
    'routing'
    >>> input_set.input_ids
    ['run-1', 'run-2']
    """

    model_config = ConfigDict(frozen=True)

    input_set_id: str = Field(
        validation_alias=AliasChoices("id", "input_set_id"),
        serialization_alias="id",
    )
    """ID of the input set (API: `id`)."""
    workspace_id: str = Field(
        validation_alias=AliasChoices("app_id", "workspace_id"),
        serialization_alias="app_id",
    )
    """ID of the workspace the input set belongs to (API: `app_id`)."""
    name: str
    """Name of the input set."""
    description: str
    """Description of the input set."""
    input_ids: list[str]
    """IDs of the runs whose inputs the input set holds. Empty for an input set of managed inputs."""
    inputs: list[ManagedInput]
    """Managed inputs the input set holds."""
    created_at: datetime
    """When the input set was created."""
    updated_at: datetime
    """When the input set was last updated."""
