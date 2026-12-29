"""The local run log methods of `Local`, from the Rust SDK's `decision/local/run_logs.rs`."""

import os
from collections.abc import Callable

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._local._base import _LocalBase
from fico_sdk.decision._types.polling import PollingOptions

__all__ = ["RunLogsMixin"]


class RunLogsMixin(_LocalBase):
    """The local run log methods of `Local`."""

    def follow_run_logs(
        self,
        run_id: str,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
        polling: PollingOptions | None = None,
        on_line: Callable[[str], object] | None = None,
    ) -> list[str]:
        """
        Follow the logs of a local run until it is final.

        Hands each new line to `on_line` as it arrives, in order, on the
        calling thread, so `on_line` may call the SDK too. Returns every
        line.

        Each check reads the run's status, then what the run added to its
        logs since the last check. Only whole lines go out, without their
        line ending; a last line with no newline goes out once the run is
        final. The check after the run is final is the last one: by then,
        the run's logs are complete. A run that has written no logs yet has
        no lines. Workspaces may write anything to stderr, so bytes that are
        not UTF-8 are replaced.

        Following has no limit unless `max_duration` or `max_tries` is set,
        and a status this SDK does not know is not final, so following waits
        on it until a limit stops it. An exception in `on_line`, or a Ctrl-C
        on the main thread, stops following, and the method raises it.

        Parameters
        ----------
        run_id : str
            ID of the local run, e.g. `local-3k9x0q2a`.
        workspace_id : str, optional
            ID of the workspace in the local registry. Set it, `src` or both.
        src : str or os.PathLike, optional
            Directory of the workspace, the one that holds its
            `workspace.yaml`; a relative path is resolved against the
            current directory. Unlike `workspace_id`, it needs no
            registration.
        polling : PollingOptions, optional
            The waits between checks of the run, and the limits of the whole
            follow. When `None`, the defaults of `PollingOptions`, with no
            time or try limit.
        on_line : callable, optional
            Called with each new line, a `str`, as it arrives. When `None`,
            the lines are only returned.

        Returns
        -------
        list of str
            Every line of the run's logs, without its line ending.

        Raises
        ------
        InvalidError
            If neither `workspace_id` nor `src` is set, if `run_id` can't be
            a local run ID, or if a duration in `polling` is not valid.
        NotFoundError
            If the run does not exist, or, without `src`, no registered
            workspace matches `workspace_id`.
        WaitError
            If following runs out of time or tries.
        IoError
            If the workspace's `workspace.yaml` or the run's files can't be
            read.
        ManifestError
            If the workspace's `workspace.yaml` is not valid.
        Exception
            Whatever `on_line` raises, which stops following.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> lines = local.follow_run_logs(
        ...     run_id="local-3k9x0q2a",
        ...     src="routing",
        ...     on_line=print,
        ... )  # doctest: +SKIP
        Solving...
        Done.
        >>> lines  # doctest: +SKIP
        ['Solving...', 'Done.']
        """
        data = _core.local_follow_run_logs(self._inner, workspace_id, src, run_id, _json(polling) or b"{}", on_line)
        return _parse(list[str], data)
