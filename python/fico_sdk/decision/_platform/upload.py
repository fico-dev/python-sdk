"""The upload methods of `Platform`, from the Rust SDK's `decision/platform/upload.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["UploadMixin"]


class UploadMixin(_PlatformBase):
    """The upload methods of `Platform`."""

    # TODO(platform-runs): add the upload methods: `create_upload`.
