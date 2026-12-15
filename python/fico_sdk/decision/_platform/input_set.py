"""The input set methods of `Platform`, from the Rust SDK's `decision/platform/input_set.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["InputSetMixin"]


class InputSetMixin(_PlatformBase):
    """The input set methods of `Platform`."""

    # TODO(input-sets-and-managed-inputs): add the input set methods: `create_input_set`, `get_input_set`,
    # `list_input_sets`, `update_input_set` and `delete_input_set`.
