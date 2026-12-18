"""The environment methods of `Platform`, from the Rust SDK's `decision/platform/environment.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["EnvironmentMixin"]


class EnvironmentMixin(_PlatformBase):
    """The environment methods of `Platform`."""

    # TODO(environments): add the environment methods: `create_environment`, `get_environment`, `environment_exists`,
    # `list_environments`, `update_environment` and `delete_environment`.
