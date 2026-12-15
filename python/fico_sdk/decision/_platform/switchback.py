"""The switchback test methods of `Platform`, from the Rust SDK's `decision/platform/switchback.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["SwitchbackMixin"]


class SwitchbackMixin(_PlatformBase):
    """The switchback test methods of `Platform`."""

    # TODO(switchback-tests): add the switchback test methods: `create_switchback`, `get_switchback`,
    # `list_switchbacks`, `get_switchback_metadata`, `start_switchback`, `stop_switchback`, `update_switchback` and
    # `delete_switchback`.
