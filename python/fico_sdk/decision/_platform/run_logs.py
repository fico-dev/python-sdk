"""The run log methods of `Platform`, from the Rust SDK's `decision/platform/run_logs.rs`."""

from collections.abc import Callable

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.polling import PollingOptions
from fico_sdk.decision._types.run import TimestampedRunLog

__all__ = ["RunLogsMixin"]


class RunLogsMixin(_PlatformBase):
    """The run log methods of `Platform`."""

    def follow_run_logs(
        self,
        workspace_id: str,
        run_id: str,
        polling: PollingOptions | None = None,
        on_entry: Callable[[TimestampedRunLog], object] | None = None,
    ) -> list[TimestampedRunLog]:
        """
        Follow the logs of a run until it reaches a terminal state.

        Hands each new entry to `on_entry` as it arrives, in order, on the
        calling thread, so `on_entry` may call the SDK too. Returns every
        entry, sorted by timestamp.

        Between requests it waits as long as the platform asks, and with the
        backoff of `polling` when the platform does not say. Once the run is
        done, it fetches the entries that the platform still has right away,
        without waiting. Each entry goes out once: the platform can send an
        entry again in the next response, which this skips.

        Following has no limit unless `max_duration` or `max_tries` is set,
        and a status this SDK does not know is not terminal, so if the
        platform adds a final status, following goes on until a limit stops
        it. An exception in `on_entry`, or a Ctrl-C on the main thread,
        stops following, and the method raises it.

        The platform only has the logs of runs created in the last 24 hours.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.
        polling : PollingOptions, optional
            The waits between requests when the platform does not say how
            long to wait, and the limits of the whole follow. When `None`,
            the defaults of `PollingOptions`, with no time or try limit.
        on_entry : callable, optional
            Called with each new `TimestampedRunLog`, as it arrives. When
            `None`, the entries are only returned.

        Returns
        -------
        list of TimestampedRunLog
            Every entry of the run's logs, sorted by timestamp.

        Raises
        ------
        InvalidError
            Before any request, if a duration in `polling` is not valid.
        WaitError
            If following runs out of time or tries, also while it fetches
            the entries left once the run is done (the reason says so then).
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.
        Exception
            Whatever `on_entry` raises, which stops following.

        See Also
        --------
        get_run_logs : Get the logs of a run once it has ended.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> entries = platform.follow_run_logs(
        ...     workspace_id="routing",
        ...     run_id="run-123",
        ...     on_entry=lambda entry: print(entry.log),
        ... )  # doctest: +SKIP
        Solving...
        Done.
        >>> len(entries)  # doctest: +SKIP
        2
        """
        forward: Callable[[bytes], object] | None = None
        if on_entry is not None:
            callback = on_entry

            def forward(data: bytes) -> None:
                callback(_parse(TimestampedRunLog, data))

        data = _core.platform_follow_run_logs(self._inner, workspace_id, run_id, _json(polling) or b"{}", forward)
        return _parse(list[TimestampedRunLog], data)
