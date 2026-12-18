"""The run log methods of `Platform`, from the Rust SDK's `decision/platform/run_logs.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["RunLogsMixin"]


class RunLogsMixin(_PlatformBase):
    """The run log methods of `Platform`."""

    # TODO(following-run-logs): add the run log methods: `follow_run_logs`.
