"""The shadow test methods of `Platform`, from the Rust SDK's `decision/platform/shadow.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["ShadowMixin"]


class ShadowMixin(_PlatformBase):
    """The shadow test methods of `Platform`."""

    # TODO(shadow-tests): add the shadow test methods: `create_shadow`, `get_shadow`, `list_shadows`,
    # `get_shadow_metadata`, `start_shadow`, `stop_shadow`, `update_shadow` and `delete_shadow`.
