"""The console link methods of `Platform`, from the Rust SDK's `decision/platform/console.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["ConsoleMixin"]


class ConsoleMixin(_PlatformBase):
    """The console link methods of `Platform`."""

    # TODO(platform-runs): add the console link methods: `run_console_url` and `workspace_console_url`.
