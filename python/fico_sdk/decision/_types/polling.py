"""
The polling models of `fico_sdk.decision`, from the Rust SDK's `decision/types/polling.rs`.

- `PollingOptions`: how to poll a resource until it reaches a terminal state.
"""

from typing import Annotated

from pydantic import Field

from fico_sdk._models import FicoModel

__all__ = ["PollingOptions"]


class PollingOptions(FicoModel):
    """
    How to poll a resource until it reaches a terminal state.

    Polling waits `initial_delay`, then checks the resource. After the n-th
    check that finds it still changing, it waits
    `min(delay + backoff * 2^n, max_delay)` seconds plus a random amount up to
    `jitter` seconds, then checks again. It gives up when `max_duration` or
    `max_tries` runs out. The Rust SDK does the polling; these are its
    settings.

    Durations are in seconds, and a `None` limit means no limit. A check that
    fails ends polling with its error, so a request that gets no response
    ends it once the client's retries ran out. The change keeps going on the
    platform: wait again to pick it up.

    You can import `PollingOptions` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import PollingOptions
    ```

    Attributes
    ----------
    backoff : float, default=0.9
        Exponential backoff factor, in seconds: after the n-th check, the
        wait grows by `backoff * 2^n`.
    delay : float, default=0.1
        Base wait between checks, in seconds.
    initial_delay : float, default=1.0
        Wait before the first check, in seconds.
    max_delay : float, default=20.0
        Longest wait between checks, in seconds, before jitter.
    max_duration : float, optional
        How long to keep checking, in seconds, counted from the first check.
        Polling gives up after the first check past it. No limit if unset.
    max_tries : int, optional
        Most checks to make. No limit if unset.
    jitter : float, default=1.0
        Upper bound, in seconds, of the random amount added to every wait
        between checks. 0 adds none.

    Examples
    --------
    >>> from fico_sdk.decision import PollingOptions
    >>> polling = PollingOptions(max_duration=300, max_tries=50)
    >>> polling.max_duration, polling.initial_delay
    (300.0, 1.0)
    """

    backoff: float = 0.9
    """Exponential backoff factor, in seconds: after the n-th check, the wait grows by `backoff * 2^n`."""
    delay: float = 0.1
    """Base wait between checks, in seconds."""
    initial_delay: float = 1.0
    """Wait before the first check, in seconds."""
    max_delay: float = 20.0
    """Longest wait between checks, in seconds, before jitter."""
    max_duration: float | None = None
    """How long to keep checking, in seconds, counted from the first check.

    Polling gives up after the first check past it. No limit if unset.
    """
    max_tries: Annotated[int, Field(ge=0)] | None = None
    """Most checks to make. No limit if unset."""
    jitter: float = 1.0
    """Upper bound, in seconds, of the random amount added to every wait between checks. 0 adds none."""
