"""
The local workspace models of `fico_sdk.decision`, from the Rust SDK's `decision/types/local_workspace.rs`.

- `LocalWorkspace`: a workspace in the local registry.
- `LocalWorkspaceRef`: what identifies a workspace in the local registry.
"""

from datetime import datetime
from pathlib import Path

from pydantic import ConfigDict

from fico_sdk._models import FicoModel
from fico_sdk.decision._types.run import ContentFormat

__all__ = ["LocalWorkspace", "LocalWorkspaceRef"]


class LocalWorkspace(FicoModel):
    r"""
    A workspace in the local registry: its directory, with an ID.

    The local registry is `decision/registry.json` in the FICO home.
    `Local.register_workspace` adds a workspace to it, and
    `Local.get_workspace` and `Local.list_workspaces` read them.

    You can import `LocalWorkspace` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import LocalWorkspace
    ```

    Attributes
    ----------
    workspace_id : str
        ID of the workspace in the local registry.
    src : pathlib.Path
        Directory of the workspace, the one that holds its
        `workspace.yaml`: an absolute path, with symlinks resolved. On
        Windows, it has the `\\?\` prefix that resolving symlinks gives, as
        in `\\?\C:\workspaces\routing`.
    content_format : ContentFormat
        Format of the workspace's input and output, from its manifest.
    created_at : datetime.datetime
        When the workspace was registered, in UTC.
    updated_at : datetime.datetime
        When the workspace's entry last changed, in UTC.
    description : str, optional
        Description of the workspace.

    Examples
    --------
    >>> from fico_sdk.decision import LocalWorkspace
    >>> workspace = LocalWorkspace.from_dict(
    ...     {
    ...         "workspace_id": "routing",
    ...         "src": "/workspaces/routing",
    ...         "content_format": "json",
    ...         "created_at": "2026-10-13T15:00:00.123456Z",
    ...         "updated_at": "2026-10-13T15:00:00.123456Z",
    ...     }
    ... )
    >>> workspace.content_format
    <ContentFormat.JSON: 'json'>
    """

    model_config = ConfigDict(frozen=True)

    workspace_id: str
    """ID of the workspace in the local registry."""
    src: Path
    r"""
    Directory of the workspace, the one that holds its `workspace.yaml`: an absolute path, with symlinks resolved. On
    Windows, it has the `\\?\` prefix that resolving symlinks gives, as in `\\?\C:\workspaces\routing`.
    """
    content_format: ContentFormat
    """Format of the workspace's input and output, from its manifest."""
    created_at: datetime
    """When the workspace was registered, in UTC."""
    updated_at: datetime
    """When the workspace's entry last changed, in UTC."""
    description: str | None = None
    """Description of the workspace."""


class LocalWorkspaceRef(FicoModel):
    """
    What identifies a workspace in the local registry: its ID, its source directory, or both.

    The methods of `Local` take its two fields as their own `workspace_id`
    and `src` parameters, so calling them needs no `LocalWorkspaceRef`.
    With both fields, a workspace must match both.

    You can import `LocalWorkspaceRef` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import LocalWorkspaceRef
    ```

    Attributes
    ----------
    workspace_id : str, optional
        ID of the workspace in the local registry.
    src : pathlib.Path, optional
        Source directory of the workspace: the directory that holds its
        `workspace.yaml`. A relative path is resolved against the current
        directory.

    Examples
    --------
    >>> from fico_sdk.decision import LocalWorkspaceRef
    >>> LocalWorkspaceRef(workspace_id="routing").to_dict()
    {'workspace_id': 'routing'}
    """

    workspace_id: str | None = None
    """ID of the workspace in the local registry."""
    src: Path | None = None
    """
    Source directory of the workspace: the directory that holds its `workspace.yaml`. A relative path is resolved
    against the current directory.
    """
