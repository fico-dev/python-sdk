"""The drift tests: every model of the SDK against its Rust type (plan §7.1).

`test_models.py` compares each model's JSON Schema with the Rust type's, and `test_round_trip.py` sends samples
through both. They find the models here, by name, in the public modules that hold them, so a model is checked as soon
as its task adds it.
"""

import importlib
import importlib.util
import inspect
import typing
from dataclasses import dataclass
from enum import Enum
from functools import cache, cached_property
from typing import Annotated, Any

from pydantic import BaseModel, TypeAdapter

from fico_sdk import _core

__all__ = ["MODULES", "Model", "models"]

MODULES = (
    "fico_sdk.decision",
    "fico_sdk.decision.runtime",
    "fico_sdk.config",
    "fico_sdk.auth",
    "fico_sdk.cache",
    "fico_sdk.uv",
)
"""The public modules whose models have Rust types, if their task added them yet.

Every model of `fico_sdk.decision` is a Rust type of the same name; the other modules may also hold models of their
own, which the drift tests leave alone.
"""

STRICT = "fico_sdk.decision"
"""The module whose every model must be a Rust type."""


@dataclass(frozen=True)
class Model:
    """A model, enum or union of models, by its name in `module`."""

    name: str
    """Name of the model, and of its Rust type."""
    module: str
    """The public module that exports it."""
    value: Any
    """The model's class, or its union's annotated alias."""
    rust: bool
    """Whether the bridge knows a Rust type of the same name."""
    rust_schema: bool
    """Whether that Rust type has a JSON Schema."""
    variant: bool
    """Whether it is one model of an exported union, which the union's checks cover."""
    stub: bool
    """Whether it is a stub of the scaffold, still marked `TODO(`, which its task checks when it finishes it."""

    @property
    def is_enum(self) -> bool:
        """Whether it is an enum."""
        return isinstance(self.value, type) and issubclass(self.value, Enum)

    @cached_property
    def adapter(self) -> TypeAdapter[Any]:
        """The model's `TypeAdapter`, which reads and writes it as the bridge does."""
        return TypeAdapter(self.value)


def _is_union(value: object) -> bool:
    """Whether `value` is an annotated union of models, as `RunSyncResult` is."""
    return typing.get_origin(value) is Annotated


def _union_models(value: object) -> tuple[type, ...]:
    """The models of the annotated union `value`."""
    return tuple(member for member in typing.get_args(typing.get_args(value)[0]) if isinstance(member, type))


def _is_stub(value: object) -> bool:
    """Whether `value` is a class that a scaffold stub's `TODO(` still marks."""
    return isinstance(value, type) and "TODO(" in inspect.getsource(value)


def _rust(name: str) -> tuple[bool, bool]:
    """Whether the bridge knows the Rust type `name`, and whether it has a JSON Schema."""
    try:
        return True, _core._testing.schema(name) is not None
    except KeyError:
        return False, False


@cache
def models() -> tuple[Model, ...]:
    """Return every model, enum and union of models of `MODULES` that the drift tests check, in name order."""
    found: list[Model] = []
    for module_name in MODULES:
        if importlib.util.find_spec(module_name) is None:
            continue
        module = importlib.import_module(module_name)
        values = {name: getattr(module, name) for name in module.__all__}
        variants = {member for value in values.values() if _is_union(value) for member in _union_models(value)}
        for name, value in values.items():
            is_model = isinstance(value, type) and issubclass(value, BaseModel | Enum)
            if not is_model and not _is_union(value):
                continue
            rust, rust_schema = _rust(name)
            if not rust and module_name != STRICT:
                continue
            found.append(
                Model(
                    name=name,
                    module=module_name,
                    value=value,
                    rust=rust,
                    rust_schema=rust_schema,
                    variant=value in variants,
                    stub=_is_stub(value),
                )
            )
    return tuple(sorted(found, key=lambda model: model.name))
