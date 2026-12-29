"""
The `decision` capability: workspaces, builds, instances, runs and experiments.

`Platform` works on the FICO® platform and `Local` on this machine. They are
the only types with behavior: every operation is a method of one of them,
named `<verb>_<noun>` as in the Rust SDK, and returns plain data, the models
and enums of this module. `fico_sdk.decision.manifest` reads and writes a
workspace's manifest, and `fico_sdk.decision.runtime` is for a workspace's
own code, which runs inside a run: it reads the run's input and options and
writes its output.

Python names use the decision nouns, and JSON uses the platform API's names:
a workspace is an application and a build is a version.

Attributes
----------
DEFAULT_CONSOLE_URL : str or None
    The console's base URL that `Platform` links runs and workspaces to,
    unless its `console_url` sets another.
DEFAULT_INSTANCE_ID : str
    ID that stands for a workspace's default instance, `default`.
LATEST_INSTANCE_ID : str
    ID of the instance that runs the build of a workspace's last push,
    `latest`.

Examples
--------
>>> from fico_sdk import Client
>>> from fico_sdk.decision import Platform
>>> platform = Platform(client=Client(base_url="https://api.example.com", bearer_token="TOKEN"))
"""

from typing import Final

from fico_sdk import _core
from fico_sdk.decision._types import acceptance as _acceptance
from fico_sdk.decision._types import account as _account
from fico_sdk.decision._types import build as _build
from fico_sdk.decision._types import ensemble as _ensemble
from fico_sdk.decision._types import experiment as _experiment
from fico_sdk.decision._types import input_set as _input_set
from fico_sdk.decision._types import instance as _instance
from fico_sdk.decision._types import integration as _integration
from fico_sdk.decision._types import local_workspace as _local_workspace
from fico_sdk.decision._types import manifest as _manifest
from fico_sdk.decision._types import polling as _polling
from fico_sdk.decision._types import push as _push
from fico_sdk.decision._types import run as _run
from fico_sdk.decision._types import scenario as _scenario
from fico_sdk.decision._types import secrets as _secrets
from fico_sdk.decision._types import shadow as _shadow
from fico_sdk.decision._types import sso as _sso
from fico_sdk.decision._types import switchback as _switchback
from fico_sdk.decision._types import upload as _upload
from fico_sdk.decision._types import workspace as _workspace
from fico_sdk.decision._types.acceptance import *  # noqa: F403
from fico_sdk.decision._types.account import *  # noqa: F403
from fico_sdk.decision._types.build import *  # noqa: F403
from fico_sdk.decision._types.ensemble import *  # noqa: F403
from fico_sdk.decision._types.experiment import *  # noqa: F403
from fico_sdk.decision._types.input_set import *  # noqa: F403
from fico_sdk.decision._types.instance import *  # noqa: F403
from fico_sdk.decision._types.integration import *  # noqa: F403
from fico_sdk.decision._types.local_workspace import *  # noqa: F403
from fico_sdk.decision._types.manifest import *  # noqa: F403
from fico_sdk.decision._types.polling import *  # noqa: F403
from fico_sdk.decision._types.push import *  # noqa: F403
from fico_sdk.decision._types.run import *  # noqa: F403
from fico_sdk.decision._types.scenario import *  # noqa: F403
from fico_sdk.decision._types.secrets import *  # noqa: F403
from fico_sdk.decision._types.shadow import *  # noqa: F403
from fico_sdk.decision._types.sso import *  # noqa: F403
from fico_sdk.decision._types.switchback import *  # noqa: F403
from fico_sdk.decision._types.upload import *  # noqa: F403
from fico_sdk.decision._types.workspace import *  # noqa: F403
from fico_sdk.decision.local import Local
from fico_sdk.decision.platform import Platform

__all__ = ["DEFAULT_CONSOLE_URL", "DEFAULT_INSTANCE_ID", "LATEST_INSTANCE_ID", "Local", "Platform"]
__all__ += _acceptance.__all__
__all__ += _account.__all__
__all__ += _build.__all__
__all__ += _ensemble.__all__
__all__ += _experiment.__all__
__all__ += _input_set.__all__
__all__ += _instance.__all__
__all__ += _integration.__all__
__all__ += _local_workspace.__all__
__all__ += _manifest.__all__
__all__ += _polling.__all__
__all__ += _push.__all__
__all__ += _run.__all__
__all__ += _scenario.__all__
__all__ += _secrets.__all__
__all__ += _shadow.__all__
__all__ += _sso.__all__
__all__ += _switchback.__all__
__all__ += _upload.__all__
__all__ += _workspace.__all__

DEFAULT_CONSOLE_URL: Final[str | None] = _core.DEFAULT_CONSOLE_URL
"""The console's base URL that `Platform` links runs and workspaces to, unless its `console_url` sets another.

It has no trailing `/`. `None` would mean no console links.
"""

DEFAULT_INSTANCE_ID: Final[str] = _core.DEFAULT_INSTANCE_ID
"""ID that stands for a workspace's default instance, `default`: the one it sets, else `latest`."""

LATEST_INSTANCE_ID: Final[str] = _core.LATEST_INSTANCE_ID
"""ID of the instance that the platform makes for every workspace, which runs the build of its last push."""
