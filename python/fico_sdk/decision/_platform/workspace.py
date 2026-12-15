"""The workspace methods of `Platform`, from the Rust SDK's `decision/platform/workspace.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["WorkspaceMixin"]


class WorkspaceMixin(_PlatformBase):
    """The workspace methods of `Platform`."""

    # TODO(reference-slice-workspaces-and-builds): add the workspace methods: `create_workspace`, `get_workspace`,
    # `workspace_exists`, `list_workspaces`, `update_workspace` and `delete_workspace`.
    # TODO(workspace-push): add `push_workspace`.
