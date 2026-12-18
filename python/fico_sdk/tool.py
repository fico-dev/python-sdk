"""
The operation catalog of the FICO SDK, as tools that an agent can call.

Every operation that the MCP server serves is a `Tool`: a name, a
description, the JSON Schema of its arguments, the hints that say what it
may change, and the SDK call itself. A host that runs its own agent loop
gives the tools to its model and calls the one the model picks with
`Tool.call`, as the MCP server does (`fico_sdk.mcp`).

- `tools`: every operation of the catalog, as a `Tool`.
- `Tool`: one operation, with `call`.
- `ToolError` and `ToolErrorKind`: a call whose arguments don't match the
  tool's schema, or that panicked.

Examples
--------
>>> from fico_sdk.tool import tools
>>> tool = next(tool for tool in tools() if tool.name == "decision_platform_run_get")
>>> tool.is_read_only_in_remote_mode
True
"""

from collections.abc import Mapping
from enum import StrEnum
from typing import Any

from fico_sdk import _core
from fico_sdk._convert import _json, _parse_any
from fico_sdk.decision import Local, Platform
from fico_sdk.errors import FicoError

__all__ = ["Tool", "ToolError", "ToolErrorKind", "tools"]


class ToolErrorKind(StrEnum):
    """
    Why a `Tool.call` failed, in a `ToolError`.

    Attributes
    ----------
    INVALID_ARGUMENTS : str
        The arguments don't match the tool's input schema.
    PANICKED : str
        The SDK call panicked.
    """

    INVALID_ARGUMENTS = "invalid_arguments"
    """The arguments don't match the tool's input schema."""
    PANICKED = "panicked"
    """The SDK call panicked."""


class ToolError(FicoError):
    """
    A `Tool.call` whose arguments don't match the tool's schema, or that panicked.

    `kind` says which. A call that fails in the SDK raises that error's own
    class instead, such as `StatusError` or `InvalidError`.

    You can import `ToolError` directly from `fico_sdk.tool`:

    ```python
    from fico_sdk.tool import ToolError
    ```

    Parameters
    ----------
    message : str
        What went wrong, as the Rust SDK words it, e.g. `invalid arguments:
        unknown field `name``.
    kind : ToolErrorKind
        Why the call failed.
    reason : str
        The message that the error holds: for `INVALID_ARGUMENTS`, the one
        that names the offending field; for `PANICKED`, the panic's.

    Examples
    --------
    >>> from fico_sdk.tool import ToolError, ToolErrorKind
    >>> error = ToolError(
    ...     message="invalid arguments: unknown field `name`",
    ...     kind=ToolErrorKind.INVALID_ARGUMENTS,
    ...     reason="unknown field `name`",
    ... )
    >>> error.kind
    <ToolErrorKind.INVALID_ARGUMENTS: 'invalid_arguments'>
    """

    kind: ToolErrorKind
    """Why the call failed."""
    reason: str
    """The message that the error holds: the offending field's, or the panic's."""

    def __init__(self, message: str, kind: ToolErrorKind, reason: str) -> None:
        super().__init__(message)
        self.kind = ToolErrorKind(kind)
        self.reason = reason


class Tool:
    """
    An operation of the SDK, as a tool that an agent can call.

    Its name, description and input schema are what an MCP server
    advertises, and `call` runs the operation with JSON arguments. The hints
    say what the operation may change, as an MCP server's annotations do. A
    tool is safe to share between threads.

    `tools` returns every tool: a `Tool` can't be built directly.

    You can import `Tool` directly from `fico_sdk.tool`:

    ```python
    from fico_sdk.tool import Tool
    ```

    Raises
    ------
    TypeError
        If the class is called directly.

    See Also
    --------
    tools : Every operation of the catalog, as a `Tool`.

    Examples
    --------
    >>> from fico_sdk.tool import tools
    >>> tool = next(tool for tool in tools() if tool.name == "decision_platform_workspace_get")
    >>> tool.input_schema["required"]
    ['workspace_id']
    """

    __slots__ = ("_inner",)

    _inner: _core.Tool
    """The bridge's tool."""

    def __init__(self) -> None:
        raise TypeError("`Tool` can't be built directly: `fico_sdk.tool.tools()` returns every tool")

    @classmethod
    def _from_core(cls, inner: _core.Tool) -> "Tool":
        """Return the tool of the bridge's tool `inner`."""
        tool = object.__new__(cls)
        tool._inner = inner
        return tool

    @property
    def name(self) -> str:
        """
        Name of the tool, e.g. `decision_platform_run_get`.

        Returns
        -------
        str
            The name, `decision_<root>_<noun>_<verb>`.
        """
        return self._inner.name

    @property
    def title(self) -> str | None:
        """
        Human-readable title of the tool, e.g. `Get a run`, if it sets one.

        MCP clients show it instead of the name.

        Returns
        -------
        str or None
            The title, or `None` if the tool sets none.
        """
        return self._inner.title

    @property
    def description(self) -> str:
        """
        One-sentence description of the tool.

        Returns
        -------
        str
            The description, from the rustdoc of the method that the tool
            calls.
        """
        return self._inner.description

    @property
    def input_schema(self) -> dict[str, Any]:
        """
        JSON Schema of the tool's arguments.

        It is always an object schema that sets `additionalProperties:
        false`, and so does every object schema in it that lists
        `properties`, unless its type takes other fields too, e.g. with a
        flattened map.

        Returns
        -------
        dict
            The schema, a new `dict` on each access.
        """
        schema: dict[str, Any] = _parse_any(self._inner.input_schema)
        return schema

    @property
    def is_local_only(self) -> bool:
        """
        Whether remote (HTTP) mode leaves the tool out.

        A local-only tool reads or writes files, or runs commands, on the
        machine that serves it.

        Returns
        -------
        bool
            Whether the tool is local-only.
        """
        return self._inner.is_local_only

    @property
    def is_read_only(self) -> bool:
        """
        Whether the tool only reads.

        A read-only tool does not modify its environment (MCP's
        `readOnlyHint`).

        Returns
        -------
        bool
            Whether the tool only reads.
        """
        return self._inner.is_read_only

    @property
    def is_read_only_in_remote_mode(self) -> bool:
        """
        Whether the tool only reads in remote (HTTP) mode.

        It is read-only, or it only writes files through `Local`, e.g. into
        an `output_dir`, which remote mode doesn't have.

        Returns
        -------
        bool
            Whether the tool only reads in remote mode.
        """
        return self._inner.is_read_only_in_remote_mode

    @property
    def is_destructive(self) -> bool:
        """
        Whether the tool may delete or overwrite data.

        This is MCP's `destructiveHint`. A tool that is neither read-only
        nor destructive only adds data.

        Returns
        -------
        bool
            Whether the tool may destroy data.
        """
        return self._inner.is_destructive

    def call(
        self,
        arguments: Mapping[str, Any] | None,
        platform: Platform | None = None,
        local: Local | None = None,
    ) -> Any:  # noqa: ANN401
        """
        Call the tool with JSON arguments, and return its JSON result.

        The arguments must match `input_schema`; `None` is read as `{}`. The
        call blocks until the operation ends, as every call of the SDK does.

        Parameters
        ----------
        arguments : Mapping or None
            The tool's arguments, as JSON values. `None` is read as `{}`.
        platform : Platform, optional
            The platform that the tool calls. A tool that needs it fails
            with `InvalidError` without it.
        local : Local, optional
            The local machine: the local registry, local runs and the
            filesystem. A tool that reads or writes local files fails with
            `InvalidError` without it.

        Returns
        -------
        Any
            The tool's result, as JSON values: the operation's result, as
            the Rust SDK serializes it.

        Raises
        ------
        ToolError
            If `arguments`, at any depth, has a field that the schema
            doesn't list or that doesn't match its type
            (`INVALID_ARGUMENTS`), or if the SDK call panics (`PANICKED`).
        InvalidError
            If the tool needs `platform` or `local` and it is not given.
        FicoError
            If the SDK call fails: the error's own class, such as
            `StatusError` for a 404, and the errors that every `Platform`
            method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> from fico_sdk.tool import tools
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> tool = next(tool for tool in tools() if tool.name == "decision_platform_workspace_get")
        >>> workspace = tool.call(
        ...     arguments={"workspace_id": "routing"},
        ...     platform=platform,
        ... )  # doctest: +SKIP
        >>> workspace["id"]  # doctest: +SKIP
        'routing'
        """
        data = _core.tool_call(
            self._inner,
            None if arguments is None else _json(dict(arguments)),
            None if platform is None else platform._inner,
            None if local is None else local._inner,
        )
        return _parse_any(data)

    def __repr__(self) -> str:
        """Return the tool's name."""
        return f"Tool(name={self.name!r})"


def tools() -> list[Tool]:
    """
    Return every operation of the catalog, as a `Tool`.

    These are the `decision_*` tools, one per operation, named
    `decision_<root>_<noun>_<verb>`, e.g. `decision_platform_run_get`. The
    MCP server's granular mode advertises them, and its other modes call
    them through their own tools.

    Returns
    -------
    list of Tool
        Every tool, in the Rust SDK's order.

    Examples
    --------
    >>> from fico_sdk.tool import tools
    >>> "decision_platform_run_get" in [tool.name for tool in tools()]
    True
    """
    return [Tool._from_core(tool) for tool in _core.tool_tools()]
