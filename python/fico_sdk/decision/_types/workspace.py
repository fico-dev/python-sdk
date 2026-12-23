"""The workspace models of `fico_sdk.decision`, from the Rust SDK's `decision/types/workspace.rs`."""

import operator
from datetime import datetime

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk._models import FicoModel, OrUnknown
from fico_sdk.decision._types.build import BuildExecutable

__all__ = ["Workspace", "WorkspaceLink", "WorkspaceSettings", "WorkspaceType"]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.


class WorkspaceType(OrUnknown):
    """
    Kind of workspace.

    You can import `WorkspaceType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import WorkspaceType
    ```

    Attributes
    ----------
    CUSTOM : str
        A custom workspace.
    SUBSCRIPTION : str
        A workspace subscribed to one in the marketplace.
    PIPELINE : str
        A pipeline workspace.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    CUSTOM = "custom"
    """A custom workspace."""
    SUBSCRIPTION = "subscription"
    """A workspace subscribed to one in the marketplace."""
    PIPELINE = "pipeline"
    """A pipeline workspace."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


class WorkspaceLink(FicoModel):
    """
    A link that the console shows on a workspace's page.

    You can import `WorkspaceLink` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import WorkspaceLink
    ```

    Attributes
    ----------
    label : str, default=""
        Text of the link, 1 to 64 characters.
    url : str, default=""
        Where the link goes: a URL of at most 2,048 characters.
    description : str, default=""
        Description of the link, at most 256 characters.
    tags : list of str, default=[]
        Tags of the link: at most 10, each 1 to 64 characters. Left out of
        the JSON when empty, as the Rust SDK does.

    Examples
    --------
    >>> from fico_sdk.decision import WorkspaceLink
    >>> link = WorkspaceLink(label="Docs", url="https://example.com/docs")
    >>> link.to_dict()
    {'label': 'Docs', 'url': 'https://example.com/docs', 'description': ''}
    """

    label: str = ""
    """Text of the link, 1 to 64 characters."""
    url: str = ""
    """Where the link goes: a URL of at most 2,048 characters."""
    description: str = ""
    """Description of the link, at most 256 characters."""
    tags: list[str] = Field(default=[], exclude_if=operator.not_)
    """Tags of the link: at most 10, each 1 to 64 characters. Left out of the JSON when empty, as the Rust SDK does."""


class WorkspaceSettings(FicoModel):
    """
    A workspace's settings.

    `Platform.update_workspace` takes them as `settings`, and they replace
    the current ones.

    You can import `WorkspaceSettings` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import WorkspaceSettings
    ```

    Attributes
    ----------
    links : list of WorkspaceLink, default=[]
        Links that the console shows on the workspace's page.

    Examples
    --------
    >>> from fico_sdk.decision import WorkspaceLink, WorkspaceSettings
    >>> settings = WorkspaceSettings(
    ...     links=[WorkspaceLink(label="Docs", url="https://example.com/docs", tags=["docs"])],
    ... )
    >>> settings.to_dict()
    {'links': [{'label': 'Docs', 'url': 'https://example.com/docs', 'description': '', 'tags': ['docs']}]}
    """

    links: list[WorkspaceLink] = []
    """Links that the console shows on the workspace's page."""


class Workspace(FicoModel):
    """
    A workspace on the platform (an application in the API).

    A workspace holds the binary that its pushes upload, and the builds,
    environments, runs and experiments made from it.

    You can import `Workspace` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Workspace
    ```

    Attributes
    ----------
    workspace_id : str
        ID of the workspace (API: `id`).
    name : str, optional
        Name of the workspace.
    description : str, optional
        Description of the workspace.
    workspace_type : WorkspaceType, optional
        Kind of workspace (API: `type`).
    default_environment_id : str, optional
        ID of the environment that runs use by default (API:
        `default_instance`).
    default_experiment_environment : str, optional
        ID of the environment that experiments use by default (API:
        `default_experiment_instance`).
    subscription_id : str, optional
        ID of the marketplace subscription, for a subscription workspace.
    locked : bool, default=False
        Whether the workspace is locked.
    active_executable : BuildExecutable, optional
        The binary that the workspace's last push uploaded, which `latest`
        runs. Only a push changes it.
    settings : WorkspaceSettings, optional
        The workspace's settings, such as the links the console shows.
    deletion_status : str, optional
        Where the deletion of the workspace is, while the platform deletes
        it: `App deletion in progress` or `App deletion failed`.
    created_at : datetime, optional
        When the workspace was created.
    updated_at : datetime, optional
        When the workspace was last updated.

    Examples
    --------
    >>> from fico_sdk.decision import Workspace, WorkspaceType
    >>> workspace = Workspace.from_dict({"id": "routing", "type": "custom"})
    >>> workspace.workspace_id
    'routing'
    >>> workspace.workspace_type is WorkspaceType.CUSTOM
    True
    >>> workspace.to_dict()
    {'id': 'routing', 'type': 'custom', 'locked': False}
    """

    model_config = ConfigDict(frozen=True)

    workspace_id: str = Field(validation_alias=AliasChoices("id", "workspace_id"), serialization_alias="id")
    """ID of the workspace (API: `id`)."""
    name: str | None = None
    """Name of the workspace."""
    description: str | None = None
    """Description of the workspace."""
    workspace_type: WorkspaceType | None = Field(
        default=None,
        validation_alias=AliasChoices("type", "workspace_type"),
        serialization_alias="type",
    )
    """Kind of workspace (API: `type`)."""
    default_environment_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("default_instance", "default_environment_id"),
        serialization_alias="default_instance",
    )
    """ID of the environment that runs use by default (API: `default_instance`)."""
    default_experiment_environment: str | None = Field(
        default=None,
        validation_alias=AliasChoices("default_experiment_instance", "default_experiment_environment"),
        serialization_alias="default_experiment_instance",
    )
    """ID of the environment that experiments use by default (API: `default_experiment_instance`)."""
    subscription_id: str | None = None
    """ID of the marketplace subscription, for a subscription workspace."""
    locked: bool = False
    """Whether the workspace is locked."""
    active_executable: BuildExecutable | None = None
    """The binary that the workspace's last push uploaded, which `latest` runs. Only a push changes it."""
    settings: WorkspaceSettings | None = None
    """The workspace's settings, such as the links the console shows."""
    deletion_status: str | None = None
    """Where the deletion of the workspace is, while the platform deletes it: `App deletion in progress` or
    `App deletion failed`."""
    created_at: datetime | None = None
    """When the workspace was created."""
    updated_at: datetime | None = None
    """When the workspace was last updated."""
