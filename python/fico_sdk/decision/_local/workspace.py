"""The local workspace methods of `Local`, from the Rust SDK's `decision/local/workspace.rs`."""

from fico_sdk.decision._local._base import _LocalBase

__all__ = ["WorkspaceMixin"]


class WorkspaceMixin(_LocalBase):
    """The local workspace methods of `Local`."""

    # TODO(local-workspaces): add the local workspace methods: `delete_workspace`, `get_workspace`, `list_workspaces`,
    # `register_workspace`, `workspace_registered`, `update_workspace` and `sync_workspace`.
