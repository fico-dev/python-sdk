"""The data upload methods of `Platform`, from the Rust SDK's `decision/platform/data.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["DataMixin"]


class DataMixin(_PlatformBase):
    """The data upload methods of `Platform`."""

    # TODO(platform-runs): add the data upload methods: `upload_data`.
