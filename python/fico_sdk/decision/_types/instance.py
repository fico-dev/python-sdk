"""The instance models of `fico_sdk.decision`, from the Rust SDK's `decision/types/instance.rs`."""

from datetime import datetime

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk._models import FicoModel
from fico_sdk.decision._types.run import Format, RunQueuing

__all__ = ["Instance", "InstanceConfiguration"]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.


class InstanceConfiguration(FicoModel):
    """
    Configuration an instance runs its build with.

    `Platform.create_instance` and `Platform.update_instance` take it as
    `configuration`. Every field is optional: on create, the platform's
    defaults apply to the fields that are not set, and on update, only the
    fields that are set change.

    You can import `InstanceConfiguration` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import InstanceConfiguration
    ```

    Attributes
    ----------
    execution_class : str, optional
        Execution class to run on, i.e. the machine size.
    format : Format, optional
        Format of the runs' input. Only its input format is used.
    options : dict of str to str, optional
        Options that every run of the instance uses, by name.
    secrets_collection_id : str, optional
        ID of the secrets collection to give the instance's runs.
    queuing : RunQueuing, optional
        Queuing settings of the instance's runs.
    integration_id : str, optional
        ID of the integration to run through. Needs the `integration`
        execution class, or none, which then becomes `integration`.

    Examples
    --------
    >>> from fico_sdk.decision import InstanceConfiguration, RunQueuing
    >>> configuration = InstanceConfiguration(
    ...     execution_class="small",
    ...     options={"solve.duration": "10s"},
    ...     queuing=RunQueuing(priority=2),
    ... )
    >>> configuration.to_dict()
    {'execution_class': 'small', 'options': {'solve.duration': '10s'}, 'queuing': {'priority': 2}}
    """

    execution_class: str | None = None
    """Execution class to run on, i.e. the machine size."""
    format: Format | None = None
    """Format of the runs' input. Only its input format is used."""
    options: dict[str, str] | None = None
    """Options that every run of the instance uses, by name."""
    secrets_collection_id: str | None = None
    """ID of the secrets collection to give the instance's runs."""
    queuing: RunQueuing | None = None
    """Queuing settings of the instance's runs."""
    integration_id: str | None = None
    """ID of the integration to run through. Needs the `integration` execution class, or none, which then becomes
    `integration`."""


class Instance(FicoModel):
    """
    An instance: a build and the configuration to run it with.

    You can import `Instance` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Instance
    ```

    Attributes
    ----------
    instance_id : str
        ID of the instance (API: `id`).
    workspace_id : str
        ID of the workspace the instance belongs to (API: `application_id`).
    build_id : str
        ID of the build the instance runs (API: `version_id`).
    name : str
        Name of the instance.
    description : str
        Description of the instance.
    configuration : InstanceConfiguration
        Configuration the instance runs its build with.
    locked : bool
        Whether the instance is locked. The platform refuses to update or
        delete a locked instance until it is unlocked.
    created_at : datetime.datetime
        When the instance was created.
    updated_at : datetime.datetime
        When the instance was last updated.

    Examples
    --------
    >>> from fico_sdk.decision import Instance
    >>> instance = Instance.from_dict(
    ...     {
    ...         "id": "prod",
    ...         "application_id": "routing",
    ...         "version_id": "v1",
    ...         "name": "Production",
    ...         "description": "",
    ...         "configuration": {"execution_class": "small"},
    ...         "locked": False,
    ...         "created_at": "2026-10-01T12:00:00Z",
    ...         "updated_at": "2026-10-01T12:00:00Z",
    ...     }
    ... )
    >>> instance.build_id
    'v1'
    >>> instance.configuration.execution_class
    'small'
    """

    model_config = ConfigDict(frozen=True)

    instance_id: str = Field(validation_alias=AliasChoices("id", "instance_id"), serialization_alias="id")
    """ID of the instance (API: `id`)."""
    workspace_id: str = Field(
        validation_alias=AliasChoices("application_id", "workspace_id"),
        serialization_alias="application_id",
    )
    """ID of the workspace the instance belongs to (API: `application_id`)."""
    build_id: str = Field(validation_alias=AliasChoices("version_id", "build_id"), serialization_alias="version_id")
    """ID of the build the instance runs (API: `version_id`)."""
    name: str
    """Name of the instance."""
    description: str
    """Description of the instance."""
    configuration: InstanceConfiguration
    """Configuration the instance runs its build with."""
    locked: bool
    """Whether the instance is locked. The platform refuses to update or delete a locked instance until it is
    unlocked."""
    created_at: datetime
    """When the instance was created."""
    updated_at: datetime
    """When the instance was last updated."""
