"""The polling models of `fico_sdk.decision`, from the Rust SDK's `decision/types/polling.rs`."""

from typing import Annotated

from pydantic import Field

from fico_sdk._models import FicoModel

__all__ = ["PollingOptions"]


class PollingOptions(FicoModel):
    """How to poll a resource until it reaches a terminal state."""

    # TODO(shared-run-types-and-polling): complete `PollingOptions`.

    backoff: float = 0.9
    """Exponential backoff factor, in seconds: after the n-th check, the wait grows by `backoff * 2^n`."""
    delay: float = 0.1
    """Base wait between checks, in seconds."""
    initial_delay: float = 1.0
    """Wait before the first check, in seconds."""
    max_delay: float = 20.0
    """Longest wait between checks, in seconds, before jitter."""
    max_duration: float | None = None
    """How long to keep checking, in seconds, counted from the first check. No limit if unset."""
    max_tries: Annotated[int, Field(ge=0)] | None = None
    """Most checks to make. No limit if unset."""
    jitter: float = 1.0
    """Upper bound, in seconds, of the random amount added to every wait between checks."""
