"""
The detached executor of local runs: `python -P -m fico_sdk.decision._executor`.

`Local(detached=True)` registers it with the Rust SDK, which starts it in a
new process group, in the workspace's directory, with the run on its stdin
and no stdout. It passes the run to the Rust SDK's `Local::execute_run`,
which runs the workspace, waits for it and finalizes the run, then exits
with 0, or with 1 after writing the error to stderr, which the Rust SDK
sends to the run's logs. `-P` keeps the workspace's directory off
`sys.path`, so a workspace file named like a module is never imported here.

Its root is `Local::new()`, over `FICO_HOME` or `$HOME/.fico`, as the CLI's
executor's is: the host resolves the `uv` of a Python workspace and sends it
with the run, so the executor doesn't look for one in a home.
"""

import sys

from fico_sdk import _core

__all__: list[str] = []


def _main() -> int:
    """Execute the local run on stdin, and return the exit code."""
    try:
        # The Rust SDK writes the run as UTF-8 JSON, whatever the locale.
        payload = sys.stdin.buffer.read().decode("utf-8")
        _core.local_execute_run(_core.Local(None, None, None), payload)
    except Exception as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_main())
