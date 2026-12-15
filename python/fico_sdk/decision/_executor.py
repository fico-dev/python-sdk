"""
The detached executor of local runs: `python -P -m fico_sdk.decision._executor`.

`Local(detached=True)` registers it with the Rust SDK, which starts it in a
new process group, with the run on its stdin and no stdout. It passes the
run to the Rust SDK's `Local::execute_run`, then exits with 0, or with 1
after writing the error to stderr, which the Rust SDK sends to the run's
logs.
"""

import sys

from fico_sdk import _core

__all__: list[str] = []


def _main() -> int:
    """Execute the local run on stdin, and return the exit code."""
    # TODO(local-runs-and-the-executor): complete the executor, with its end-to-end tests.
    payload = sys.stdin.read()
    try:
        _core.local_execute_run(_core.Local(None, None, None), payload)
    except Exception as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_main())
