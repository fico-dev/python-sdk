"""The run methods of `Platform`, from the Rust SDK's `decision/platform/run.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["RunMixin"]


class RunMixin(_PlatformBase):
    """The run methods of `Platform`."""

    # TODO(platform-runs): add the run methods: `get_run`, `get_run_information`, `get_run_input`, `get_run_logs`,
    # `list_runs`, `update_run`, `cancel_run`, `delete_run`, `create_run`, `clone_run`, `compare_runs` and `track_run`.
