"""The input set and managed input models of `fico_sdk.decision`, from the Rust SDK's `decision/types/input_set.rs`."""

from datetime import datetime

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk._models import FicoModel
from fico_sdk.decision._types.run import Format

__all__ = ["InputSet", "ManagedInput"]


class ManagedInput(FicoModel):
    """A managed input: an input stored on the platform for reuse."""

    # TODO(input-sets-and-managed-inputs): complete `ManagedInput`.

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
    """An input set: a named group of inputs for experiments."""

    # TODO(input-sets-and-managed-inputs): complete `InputSet`.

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
