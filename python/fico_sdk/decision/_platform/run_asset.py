"""The run asset methods of `Platform`, from the Rust SDK's `decision/platform/run_asset.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["RunAssetMixin"]


class RunAssetMixin(_PlatformBase):
    """The run asset methods of `Platform`."""

    # TODO(platform-runs): add the run asset methods: `list_run_assets`, `get_run_asset` and `delete_run_asset`.
