"""The managed input methods of `Platform`, from the Rust SDK's `decision/platform/managed_input.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["ManagedInputMixin"]


class ManagedInputMixin(_PlatformBase):
    """The managed input methods of `Platform`."""

    # TODO(input-sets-and-managed-inputs): add the managed input methods: `create_managed_input`, `get_managed_input`,
    # `list_managed_inputs`, `update_managed_input` and `delete_managed_input`.
