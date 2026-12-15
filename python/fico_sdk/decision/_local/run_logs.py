"""The local run log methods of `Local`, from the Rust SDK's `decision/local/run_logs.rs`."""

from fico_sdk.decision._local._base import _LocalBase

__all__ = ["RunLogsMixin"]


class RunLogsMixin(_LocalBase):
    """The local run log methods of `Local`."""

    # TODO(following-run-logs): add the local run log methods: `follow_run_logs`.
