"""The instance methods of `Platform`, from the Rust SDK's `decision/platform/instance.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["InstanceMixin"]


class InstanceMixin(_PlatformBase):
    """The instance methods of `Platform`."""

    # TODO(instances): add the instance methods: `create_instance`, `get_instance`, `instance_exists`,
    # `list_instances`, `update_instance` and `delete_instance`.
