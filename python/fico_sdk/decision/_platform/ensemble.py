"""The ensemble methods of `Platform`, from the Rust SDK's `decision/platform/ensemble.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["EnsembleMixin"]


class EnsembleMixin(_PlatformBase):
    """The ensemble methods of `Platform`."""

    # TODO(ensembles): add the ensemble methods: `create_ensemble`, `get_ensemble`, `list_ensembles`, `update_ensemble`
    # and `delete_ensemble`.
