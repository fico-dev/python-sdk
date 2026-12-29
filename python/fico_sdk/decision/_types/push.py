"""
The push events of `fico_sdk.decision`, from the Rust SDK's `decision/platform/workspace.rs`.

`Platform.push_workspace` reports each step of a push to its `progress`
callback as a `PushEvent`: one model per kind of event, by its `event`.

- `PushEvent`: any event of a push.
- `PushStarted`, `CopyingFiles`, `Compressing`, `Packaged`, `Uploading` and `Pushed`: the steps of every push.
- `BuildCommand`, `PrePushCommand` and `CommandOutput`: the manifest's commands, and what they print.
- `InstallingUv`, `BundlingStarted`, `DependenciesCached`, `DependenciesDownloading` and
  `DirectRequirementsBuilding`: the bundling of a Python workspace's dependencies.
- `UnknownPushEvent`: an event that this version of the SDK does not know.
"""

from collections.abc import Mapping
from typing import Annotated, Literal, TypeAlias

from pydantic import ConfigDict, Discriminator, Field, Tag

from fico_sdk._models import FicoModel

__all__ = [
    "BuildCommand",
    "BundlingStarted",
    "CommandOutput",
    "Compressing",
    "CopyingFiles",
    "DependenciesCached",
    "DependenciesDownloading",
    "DirectRequirementsBuilding",
    "InstallingUv",
    "Packaged",
    "PrePushCommand",
    "PushEvent",
    "PushStarted",
    "Pushed",
    "UnknownPushEvent",
    "Uploading",
]

_UnsignedInt: TypeAlias = Annotated[int, Field(ge=0)]
"""An unsigned Rust integer (`u64`)."""


class PushStarted(FicoModel):
    """
    A push of a local workspace to the platform started.

    It is the first event of every push, with `event` set to
    `"push_started"`.

    You can import `PushStarted` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import PushStarted
    ```

    Attributes
    ----------
    event : {"push_started"}, default="push_started"
        Kind of event.
    workspace_id : str
        The workspace pushed to.

    Examples
    --------
    >>> from fico_sdk.decision import PushStarted
    >>> PushStarted(workspace_id="routing").to_dict()
    {'event': 'push_started', 'workspace_id': 'routing'}
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["push_started"] = "push_started"
    """Kind of event."""
    workspace_id: str
    """The workspace pushed to."""


class BuildCommand(FicoModel):
    """
    Push is running the manifest's build command.

    Each line that the command writes to stdout follows as a
    `CommandOutput`. The event has `event` set to `"build_command"`.

    You can import `BuildCommand` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BuildCommand
    ```

    Attributes
    ----------
    event : {"build_command"}, default="build_command"
        Kind of event.
    command : str
        The command, as the manifest writes it.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["build_command"] = "build_command"
    """Kind of event."""
    command: str
    """The command, as the manifest writes it."""


class PrePushCommand(FicoModel):
    """
    Push is running the manifest's pre-push command.

    Each line that the command writes to stdout follows as a
    `CommandOutput`. The event has `event` set to `"pre_push_command"`.

    You can import `PrePushCommand` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import PrePushCommand
    ```

    Attributes
    ----------
    event : {"pre_push_command"}, default="pre_push_command"
        Kind of event.
    command : str
        The command, as the manifest writes it.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["pre_push_command"] = "pre_push_command"
    """Kind of event."""
    command: str
    """The command, as the manifest writes it."""


class CommandOutput(FicoModel):
    """
    A line that the build or pre-push command wrote to stdout.

    The line comes without its line break. Push captures that output: it
    never reaches this process's stdout. The event has `event` set to
    `"command_output"`.

    You can import `CommandOutput` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import CommandOutput
    ```

    Attributes
    ----------
    event : {"command_output"}, default="command_output"
        Kind of event.
    text : str
        The line, with invalid UTF-8 replaced.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["command_output"] = "command_output"
    """Kind of event."""
    text: str
    """The line, with invalid UTF-8 replaced."""


class CopyingFiles(FicoModel):
    """
    Push is collecting the files that the manifest lists.

    The event has `event` set to `"copying_files"`, and no other field.

    You can import `CopyingFiles` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import CopyingFiles
    ```

    Attributes
    ----------
    event : {"copying_files"}, default="copying_files"
        Kind of event.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["copying_files"] = "copying_files"
    """Kind of event."""


class Compressing(FicoModel):
    """
    Push is compressing the files into a tar.gz bundle.

    The event has `event` set to `"compressing"`, and no other field.

    You can import `Compressing` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Compressing
    ```

    Attributes
    ----------
    event : {"compressing"}, default="compressing"
        Kind of event.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["compressing"] = "compressing"
    """Kind of event."""


class Packaged(FicoModel):
    """
    Push packaged the workspace.

    The event has `event` set to `"packaged"`.

    You can import `Packaged` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Packaged
    ```

    Attributes
    ----------
    event : {"packaged"}, default="packaged"
        Kind of event.
    files : int
        The number of the workspace's files in the bundle, the manifest
        included, without the files of its Python dependencies.
    bytes : int
        The size of the compressed bundle, in bytes.
    with_dependencies : bool
        Whether the bundle holds the workspace's Python dependencies.

    Examples
    --------
    >>> from fico_sdk.decision import Packaged
    >>> Packaged(files=3, bytes=1024, with_dependencies=False).to_dict()
    {'event': 'packaged', 'files': 3, 'bytes': 1024, 'with_dependencies': False}
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["packaged"] = "packaged"
    """Kind of event."""
    files: _UnsignedInt
    """The number of the workspace's files in the bundle, the manifest included, without the files of its Python
    dependencies."""
    bytes: _UnsignedInt
    """The size of the compressed bundle, in bytes."""
    with_dependencies: bool
    """Whether the bundle holds the workspace's Python dependencies."""


class Uploading(FicoModel):
    """
    Push is uploading the bundle to the platform.

    The event has `event` set to `"uploading"`.

    You can import `Uploading` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Uploading
    ```

    Attributes
    ----------
    event : {"uploading"}, default="uploading"
        Kind of event.
    workspace_id : str
        The workspace uploaded to.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["uploading"] = "uploading"
    """Kind of event."""
    workspace_id: str
    """The workspace uploaded to."""


class Pushed(FicoModel):
    """
    Push uploaded the bundle and set the workspace's requirements.

    It is the last event of a push that succeeds, with `event` set to
    `"pushed"`.

    You can import `Pushed` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Pushed
    ```

    Attributes
    ----------
    event : {"pushed"}, default="pushed"
        Kind of event.
    workspace_id : str
        The workspace pushed to.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["pushed"] = "pushed"
    """Kind of event."""
    workspace_id: str
    """The workspace pushed to."""


class InstallingUv(FicoModel):
    """
    Push is downloading the SDK's `uv`, which bundles Python dependencies.

    It comes only when `uv` is not installed yet (`fico_sdk.uv.install`):
    only the first push that needs it downloads it, in each FICO home. The
    event has `event` set to `"installing_uv"`.

    You can import `InstallingUv` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import InstallingUv
    ```

    Attributes
    ----------
    event : {"installing_uv"}, default="installing_uv"
        Kind of event.
    version : str
        The version of `uv` installed.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["installing_uv"] = "installing_uv"
    """Kind of event."""
    version: str
    """The version of `uv` installed."""


class BundlingStarted(FicoModel):
    """
    Push started bundling the workspace's Python dependencies.

    The event has `event` set to `"bundling_started"`.

    You can import `BundlingStarted` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import BundlingStarted
    ```

    Attributes
    ----------
    event : {"bundling_started"}, default="bundling_started"
        Kind of event.
    cache : bool
        Whether the dependency cache is used.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["bundling_started"] = "bundling_started"
    """Kind of event."""
    cache: bool
    """Whether the dependency cache is used."""


class DependenciesCached(FicoModel):
    """
    Some of the Python dependencies were found in the cache.

    The event has `event` set to `"dependencies_cached"`.

    You can import `DependenciesCached` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import DependenciesCached
    ```

    Attributes
    ----------
    event : {"dependencies_cached"}, default="dependencies_cached"
        Kind of event.
    cached : int
        The number found in the cache.
    total : int
        The number of dependencies.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["dependencies_cached"] = "dependencies_cached"
    """Kind of event."""
    cached: _UnsignedInt
    """The number found in the cache."""
    total: _UnsignedInt
    """The number of dependencies."""


class DependenciesDownloading(FicoModel):
    """
    Push is downloading and compressing Python dependencies from the package index.

    The event has `event` set to `"dependencies_downloading"`.

    You can import `DependenciesDownloading` directly from
    `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import DependenciesDownloading
    ```

    Attributes
    ----------
    event : {"dependencies_downloading"}, default="dependencies_downloading"
        Kind of event.
    count : int
        The number of dependencies downloaded.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["dependencies_downloading"] = "dependencies_downloading"
    """Kind of event."""
    count: _UnsignedInt
    """The number of dependencies downloaded."""


class DirectRequirementsBuilding(FicoModel):
    """
    Push is building and compressing local or direct Python requirements from source.

    The event has `event` set to `"direct_requirements_building"`.

    You can import `DirectRequirementsBuilding` directly from
    `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import DirectRequirementsBuilding
    ```

    Attributes
    ----------
    event : {"direct_requirements_building"}, default="direct_requirements_building"
        Kind of event.
    count : int
        The number of requirements built.
    """

    model_config = ConfigDict(frozen=True)

    event: Literal["direct_requirements_building"] = "direct_requirements_building"
    """Kind of event."""
    count: _UnsignedInt
    """The number of requirements built."""


class UnknownPushEvent(FicoModel):
    """
    A push event that this version of the SDK does not know.

    A later version of the Rust SDK may report new kinds of events. Such an
    event is read into this model, instead of failing the push: `event`
    holds its kind, and its other fields are kept as they are, in
    `model_extra`, and in `to_dict()`.

    You can import `UnknownPushEvent` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import UnknownPushEvent
    ```

    Attributes
    ----------
    event : str
        Kind of event, as the Rust SDK names it.

    Examples
    --------
    >>> from fico_sdk.decision import UnknownPushEvent
    >>> event = UnknownPushEvent.from_dict({"event": "verifying", "files": 3})
    >>> event.event, event.model_extra
    ('verifying', {'files': 3})
    """

    model_config = ConfigDict(frozen=True, extra="allow")

    event: str
    """Kind of event, as the Rust SDK names it."""


_KNOWN_EVENTS = (
    PushStarted,
    BuildCommand,
    PrePushCommand,
    CommandOutput,
    CopyingFiles,
    Compressing,
    Packaged,
    Uploading,
    Pushed,
    InstallingUv,
    BundlingStarted,
    DependenciesCached,
    DependenciesDownloading,
    DirectRequirementsBuilding,
)
"""The model of every event that the Rust SDK reports, in the order of its `PushEvent` variants."""

_TAGS = frozenset(model.model_fields["event"].default for model in _KNOWN_EVENTS)
"""The `event` of each model of `_KNOWN_EVENTS`."""

_UNKNOWN = "unknown"
"""The tag of `UnknownPushEvent` in `PushEvent`."""


def _tag(value: object) -> str:
    """Return the tag of the model of `PushEvent` that reads `value`: its `event` if it is known, else `unknown`."""
    if isinstance(value, UnknownPushEvent):
        return _UNKNOWN
    event = value.get("event") if isinstance(value, Mapping) else getattr(value, "event", None)
    return event if isinstance(event, str) and event in _TAGS else _UNKNOWN


PushEvent: TypeAlias = Annotated[
    Annotated[PushStarted, Tag("push_started")]
    | Annotated[BuildCommand, Tag("build_command")]
    | Annotated[PrePushCommand, Tag("pre_push_command")]
    | Annotated[CommandOutput, Tag("command_output")]
    | Annotated[CopyingFiles, Tag("copying_files")]
    | Annotated[Compressing, Tag("compressing")]
    | Annotated[Packaged, Tag("packaged")]
    | Annotated[Uploading, Tag("uploading")]
    | Annotated[Pushed, Tag("pushed")]
    | Annotated[InstallingUv, Tag("installing_uv")]
    | Annotated[BundlingStarted, Tag("bundling_started")]
    | Annotated[DependenciesCached, Tag("dependencies_cached")]
    | Annotated[DependenciesDownloading, Tag("dependencies_downloading")]
    | Annotated[DirectRequirementsBuilding, Tag("direct_requirements_building")]
    | Annotated[UnknownPushEvent, Tag(_UNKNOWN)],
    Discriminator(_tag),
]
"""A step of `Platform.push_workspace`, which it reports to its `progress` callback: one model per kind, by `event`.

The Rust SDK writes an event as an object whose `event` is the kind's name in snake case, e.g. `{"event": "packaged",
"files": 3, "bytes": 1024, "with_dependencies": false}`, and each model reads and writes that JSON. An event of a kind
that this version of the SDK does not know is an `UnknownPushEvent`. Events never carry an API key, a token or an
environment variable's value; a `CommandOutput` is what the workspace's own build or pre-push command printed.
"""
