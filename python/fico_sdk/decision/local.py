"""The root of the `decision local` capability, `Local`: workspaces and runs on this machine."""

import os
import sys

from fico_sdk import _core
from fico_sdk.decision._local.run import RunMixin
from fico_sdk.decision._local.run_logs import RunLogsMixin
from fico_sdk.decision._local.workspace import WorkspaceMixin

__all__ = ["Local"]

_EXECUTOR_ARGS = ("-P", "-m", "fico_sdk.decision._executor")
"""The arguments that start the detached executor; `-P` keeps the run's directory off `sys.path`."""


class Local(WorkspaceMixin, RunMixin, RunLogsMixin):
    """
    Entry point for the `decision local` capability: workspaces and runs on this machine.

    It works in a FICO home directory, which holds the local registry. Local
    runs live in each workspace's own directory. Building a `Local` does no
    I/O beyond resolving the home. It is cheap, and safe to share between
    threads: every method blocks until its call ends, with the interpreter
    released.

    A detached local run, the default, goes on after the Python process that
    started it exits: this package's executor runs it, in a new process
    group. An attached run needs the process that started it to stay alive
    until it ends.

    You can import `Local` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Local
    ```

    Parameters
    ----------
    home : str or os.PathLike, optional
        The FICO home to work in. When `None`, the default one: `FICO_HOME`
        when it is set and not blank, else `$HOME/.fico`.
    uv : str or os.PathLike, optional
        The `uv` binary that runs Python workspaces, instead of `FICO_UV` or
        the SDK's own, which it installs in the FICO home.
    detached : bool, default=True
        Whether local runs go on after this process exits. When `False`,
        runs are attached to this process.

    Raises
    ------
    InvalidError
        If `home` is `None`, `FICO_HOME` is unset and the home directory
        can't be resolved.

    Examples
    --------
    >>> from fico_sdk.decision import Local
    >>> local = Local(home="fico-home", detached=False)
    """

    def __init__(
        self,
        home: str | os.PathLike[str] | None = None,
        uv: str | os.PathLike[str] | None = None,
        detached: bool = True,
    ) -> None:
        executor = (sys.executable, list(_EXECUTOR_ARGS)) if detached else None
        self._inner = _core.Local(home, uv, executor)
