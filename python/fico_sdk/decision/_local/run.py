"""The local run methods of `Local`, from the Rust SDK's `decision/local/run.rs`."""

from fico_sdk.decision._local._base import _LocalBase

__all__ = ["RunMixin"]


class RunMixin(_LocalBase):
    """The local run methods of `Local`."""

    # TODO(local-runs-and-the-executor): add the local run methods: `create_run`, `get_run`, `get_run_information`,
    # `get_run_input`, `get_run_logs`, `list_runs`, `clone_run`, `compare_runs` and `get_run_visuals`.
