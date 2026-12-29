"""
The integration models of `fico_sdk.decision`, from the Rust SDK's `decision/types/integration.rs`.

An integration is one of the account's links to a compute or data provider, such as Databricks.

- `IntegrationType`, `IntegrationProvider` and `ExecutableType`: the integration enums.
- `Integration`: an integration.
- `IntegrationHealth` and `IntegrationHealthStatus`: the health of an integration.
"""

from datetime import datetime
from typing import Any

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk import _core
from fico_sdk._convert import _parse
from fico_sdk._models import FicoModel, OrUnknown

__all__ = [
    "ExecutableType",
    "Integration",
    "IntegrationHealth",
    "IntegrationHealthStatus",
    "IntegrationProvider",
    "IntegrationType",
]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.


class IntegrationType(OrUnknown):
    """
    Kind of integration.

    You can import `IntegrationType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import IntegrationType
    ```

    Attributes
    ----------
    COMPUTE : str
        A provider that runs the workspace's runs.
    DATA : str
        A provider of data.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    COMPUTE = "compute"
    """A provider that runs the workspace's runs."""
    DATA = "data"
    """A provider of data."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


class IntegrationProvider(OrUnknown):
    """
    The provider of an integration.

    You can import `IntegrationProvider` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import IntegrationProvider
    ```

    Attributes
    ----------
    DBX : str
        Databricks.
    AWS_BATCH : str
        AWS Batch.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    DBX = "dbx"
    """Databricks."""
    AWS_BATCH = "aws-batch"
    """AWS Batch."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


class ExecutableType(OrUnknown):
    """
    A type of binary that an integration runs.

    You can import `ExecutableType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ExecutableType
    ```

    Attributes
    ----------
    PYTHON : str
        A Python workspace.
    JAVA : str
        A Java workspace.
    GO : str
        A Go workspace.
    BINARY : str
        A compiled binary.
    SDK : str
        A workspace of a FICO SDK.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    PYTHON = "python"
    """A Python workspace."""
    JAVA = "java"
    """A Java workspace."""
    GO = "go"
    """A Go workspace."""
    BINARY = "binary"
    """A compiled binary."""
    SDK = "sdk"
    """A workspace of a FICO SDK."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


class Integration(FicoModel):
    """
    An integration: a provider, such as Databricks, that runs or feeds the account's workspaces.

    Integrations belong to the account, not to a workspace.

    `provider_config` can hold the provider's credentials in clear text, so
    `repr()` and validation errors never show it; `to_dict()` and `to_json()`
    still write it. `without_provider_config()` returns the integration
    without it.

    You can import `Integration` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Integration
    ```

    Attributes
    ----------
    integration_id : str
        ID of the integration (API: `id`).
    name : str
        Name of the integration.
    description : str, optional
        Description of the integration.
    is_global : bool, default=False
        Whether every workspace of the account may use the integration (API:
        `global`).
    workspace_ids : list of str, optional
        IDs of the workspaces that may use the integration, when it is not
        global (API: `application_ids`).
    integration_type : IntegrationType
        Kind of integration (API: `type`).
    executable_types : list of ExecutableType, default=[]
        Types of binary the integration runs (API: `exec_types`).
    provider : IntegrationProvider
        The provider of the integration.
    provider_config : Any, optional
        The provider's configuration, such as a Databricks job and its
        credentials, in clear text. Only a get has it, not a list.
        `repr()` leaves it out.
    created_at : datetime
        When the integration was created.
    updated_at : datetime
        When the integration was last updated.

    Examples
    --------
    >>> from fico_sdk.decision import Integration, IntegrationProvider
    >>> integration = Integration.from_dict(
    ...     {
    ...         "id": "dbx-1",
    ...         "name": "Databricks",
    ...         "global": True,
    ...         "type": "compute",
    ...         "exec_types": ["python"],
    ...         "provider": "dbx",
    ...         "provider_config": {"job_id": 123},
    ...         "created_at": "2026-10-30T10:00:00Z",
    ...         "updated_at": "2026-10-30T10:00:00Z",
    ...     }
    ... )
    >>> integration.provider is IntegrationProvider.DBX
    True
    >>> integration.provider_config
    {'job_id': 123}
    >>> "job_id" in repr(integration)
    False
    """

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    integration_id: str = Field(validation_alias=AliasChoices("id", "integration_id"), serialization_alias="id")
    """ID of the integration (API: `id`)."""
    name: str
    """Name of the integration."""
    description: str | None = None
    """Description of the integration."""
    is_global: bool = Field(
        default=False,
        validation_alias=AliasChoices("global", "is_global"),
        serialization_alias="global",
    )
    """Whether every workspace of the account may use the integration (API: `global`)."""
    workspace_ids: list[str] | None = Field(
        default=None,
        validation_alias=AliasChoices("application_ids", "workspace_ids"),
        serialization_alias="application_ids",
    )
    """IDs of the workspaces that may use the integration, when it is not global (API: `application_ids`)."""
    integration_type: IntegrationType = Field(
        validation_alias=AliasChoices("type", "integration_type"),
        serialization_alias="type",
    )
    """Kind of integration (API: `type`)."""
    executable_types: list[ExecutableType] = Field(
        default=[],
        validation_alias=AliasChoices("exec_types", "executable_types"),
        serialization_alias="exec_types",
    )
    """Types of binary the integration runs (API: `exec_types`)."""
    provider: IntegrationProvider
    """The provider of the integration."""
    provider_config: Any = Field(default=None, repr=False)
    """The provider's configuration, such as a Databricks job and its credentials, in clear text. Only a get has it,
    not a list. `repr()` leaves it out."""
    created_at: datetime
    """When the integration was created."""
    updated_at: datetime
    """When the integration was last updated."""

    def without_provider_config(self) -> "Integration":
        """
        Return the integration without its `provider_config`.

        The configuration holds the provider's credentials, so this is the
        integration to show or log.

        Returns
        -------
        Integration
            A copy of the integration, with `provider_config` set to `None`.

        Examples
        --------
        >>> from fico_sdk.decision import Integration
        >>> integration = Integration.from_dict(
        ...     {
        ...         "id": "dbx-1",
        ...         "name": "Databricks",
        ...         "global": True,
        ...         "type": "compute",
        ...         "exec_types": ["python"],
        ...         "provider": "dbx",
        ...         "provider_config": {"job_id": 123},
        ...         "created_at": "2026-10-30T10:00:00Z",
        ...         "updated_at": "2026-10-30T10:00:00Z",
        ...     }
        ... )
        >>> integration.without_provider_config().provider_config is None
        True
        """
        return _parse(Integration, _core.integration_without_provider_config(self.to_json().encode()))


class IntegrationHealthStatus(OrUnknown):
    """
    The health of an integration.

    You can import `IntegrationHealthStatus` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import IntegrationHealthStatus
    ```

    Attributes
    ----------
    HEALTHY : str
        The provider works.
    UNHEALTHY : str
        The provider does not work.
    UNAVAILABLE : str
        The provider has no health check.
    UNKNOWN : str
        A value this version of the SDK does not know.
    """

    HEALTHY = "healthy"
    """The provider works."""
    UNHEALTHY = "unhealthy"
    """The provider does not work."""
    UNAVAILABLE = "unavailable"
    """The provider has no health check."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know."""


class IntegrationHealth(FicoModel):
    """
    The health of an integration, as its provider last reported it.

    You can import `IntegrationHealth` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import IntegrationHealth
    ```

    Attributes
    ----------
    status : IntegrationHealthStatus
        The integration's health.
    message : str, optional
        What the provider said about it.
    last_updated : datetime
        When the health was last checked.

    Examples
    --------
    >>> from fico_sdk.decision import IntegrationHealth, IntegrationHealthStatus
    >>> health = IntegrationHealth.from_dict({"status": "healthy", "last_updated": "2026-10-30T10:00:00Z"})
    >>> health.status is IntegrationHealthStatus.HEALTHY
    True
    >>> health.to_dict()
    {'status': 'healthy', 'last_updated': '2026-10-30T10:00:00Z'}
    """

    model_config = ConfigDict(frozen=True)

    status: IntegrationHealthStatus
    """The integration's health."""
    message: str | None = None
    """What the provider said about it."""
    last_updated: datetime
    """When the health was last checked."""
