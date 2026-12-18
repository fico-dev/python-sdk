"""The build methods of `Platform`, from the Rust SDK's `decision/platform/build.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["BuildMixin"]


class BuildMixin(_PlatformBase):
    """The build methods of `Platform`."""

    # TODO(reference-slice-workspaces-and-builds): add the build methods: `create_build`, `get_build`, `build_exists`,
    # `list_builds`, `update_build` and `delete_build`.
