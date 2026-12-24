"""
Conversions between Python values and the bridge's (plan D4).

Models and other data cross the bridge as JSON bytes: `_json` writes them,
with Pydantic, and `_parse` reads a result into its model with a cached
`TypeAdapter`, in Pydantic's Rust core. Free JSON, such as a run's input, is
read with `pydantic_core.from_json`.
"""

from collections.abc import Sequence
from typing import Any, TypeVar, cast, overload

import pydantic_core
from pydantic import BaseModel, TypeAdapter

__all__: list[str] = []

T = TypeVar("T")


_ADAPTERS: dict[object, TypeAdapter[Any]] = {}
"""The `TypeAdapter` of each type that `_parse` has read, built once."""


def _adapter(type_: object) -> TypeAdapter[Any]:
    """Return the cached `TypeAdapter` of `type_`."""
    adapter = _ADAPTERS.get(type_)
    if adapter is None:
        adapter = _ADAPTERS.setdefault(type_, TypeAdapter(cast(Any, type_)))
    return adapter


def _parse(type_: type[T], data: bytes) -> T:
    """Read the JSON bytes `data`, a result of the bridge, into `type_`."""
    value: T = _adapter(type_).validate_json(data)
    return value


def _parse_any(data: bytes) -> Any:  # noqa: ANN401
    """Read the JSON bytes `data`, a free JSON result of the bridge."""
    return pydantic_core.from_json(data)


@overload
def _json(value: None) -> None: ...
@overload
def _json(value: BaseModel | Sequence[BaseModel]) -> bytes: ...
@overload
def _json(value: object) -> bytes | None: ...
def _json(value: object) -> bytes | None:
    """
    Write `value` as JSON bytes for the bridge, or `None` for `None`.

    A model, or a sequence of models, is written with its wire names and
    without its `None` fields. Free JSON is written as it is.
    """
    if value is None:
        return None
    if isinstance(value, BaseModel):
        return value.model_dump_json(by_alias=True, exclude_none=True).encode()
    if (
        isinstance(value, Sequence)
        and not isinstance(value, str | bytes)
        and all(isinstance(item, BaseModel) for item in value)
    ):
        items = (item.model_dump_json(by_alias=True, exclude_none=True).encode() for item in value)
        return b"[" + b",".join(items) + b"]"
    return pydantic_core.to_json(value)
