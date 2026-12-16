"""The shadow test models of `fico_sdk.decision`, from the Rust SDK's `decision/types/shadow.rs`."""

from enum import StrEnum

__all__ = ["StopIntent"]

# TODO(shadow-tests): add the other shadow test models and enums.


class StopIntent(StrEnum):
    """How to stop a shadow or switchback test."""

    # TODO(shadow-tests): complete `StopIntent`.

    COMPLETE = "complete"
    """Mark the test as completed."""
    CANCEL = "cancel"
    """Mark the test as canceled."""
