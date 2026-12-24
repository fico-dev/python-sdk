"""Each model's JSON Schema against its Rust type's, from `_core._testing.schema` (plan §7.1).

Both schemas are reduced to the shape of the data they accept, which drops what the two generators write differently
(titles, docs, defaults, formats, `$ref`s, the forms of a nullable type), and the shapes must match: the same
properties, the same required ones, the same enum values and compatible types. The `unknown` enum value is left out of
both, since the Rust SDK hides it from its schemas and the Python enums read it.
"""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal, cast

import pytest

from drift import Model, models
from fico_sdk import _core

Kind = Literal[
    "any", "null", "boolean", "integer", "number", "string", "enum", "array", "map", "object", "union", "ref"
]

UNKNOWN = "unknown"
"""The value that stands for one the SDK doesn't know, which the Rust schemas leave out."""


@dataclass(frozen=True)
class Shape:
    """The shape of the data that a JSON Schema accepts."""

    kind: Kind
    nullable: bool = False
    """Whether `null` is accepted too."""
    unsigned: bool = False
    """For an integer: whether it is at least 0."""
    values: frozenset[str] = frozenset()
    """For an enum: its values, without `unknown`."""
    items: "Shape | None" = None
    """For an array, its items; for a map, its values."""
    properties: Mapping[str, "Shape"] = field(default_factory=dict)
    """For an object: the shape of each property."""
    required: frozenset[str] = frozenset()
    """For an object: its required properties."""
    options: tuple["Shape", ...] = ()
    """For a union: the shapes it accepts, none of them a union or `null`."""
    name: str = ""
    """For a reference to a definition that is being read already."""


ANY = Shape("any")
NULL = Shape("null")


def shape(schema: object, defs: Mapping[str, Any], seen: tuple[str, ...] = ()) -> Shape:
    """Return the shape of `schema`, whose `$ref`s point into `defs`."""
    if schema is True:
        return ANY
    if not isinstance(schema, Mapping):
        raise TypeError(f"not a schema: {schema!r}")
    if "$ref" in schema:
        name = str(schema["$ref"]).rsplit("/", 1)[-1]
        return Shape("ref", name=name) if name in seen else shape(defs[name], defs, (*seen, name))
    if "allOf" in schema or "oneOf" in schema or "anyOf" in schema:
        return _combined(schema, defs, seen)
    types = schema.get("type")
    if isinstance(types, list):
        return _union([shape({**schema, "type": type_}, defs, seen) for type_ in types])
    if "const" in schema:
        return _enum([schema["const"]])
    if "enum" in schema:
        return _enum(schema["enum"])
    if types is None:
        return shape({**schema, "type": "object"}, defs, seen) if _is_object(schema) else ANY
    return _typed(schema, str(types), defs, seen)


def _combined(schema: Mapping[str, Any], defs: Mapping[str, Any], seen: tuple[str, ...]) -> Shape:
    """Return the shape of a schema with `allOf`, `oneOf` or `anyOf`."""
    rest = {key: value for key, value in schema.items() if key not in ("allOf", "oneOf", "anyOf")}
    base = [shape(rest, defs, seen)] if _is_object(rest) else []
    if "allOf" in schema:
        return _merge([*base, *(shape(part, defs, seen) for part in schema["allOf"])])
    options = [shape(choice, defs, seen) for choice in schema.get("oneOf", schema.get("anyOf", ()))]
    # A struct that flattens an enum: the struct's fields go with every variant.
    return _union([_merge([*base, option]) for option in options] if base else options)


def _typed(schema: Mapping[str, Any], type_: str, defs: Mapping[str, Any], seen: tuple[str, ...]) -> Shape:
    """Return the shape of a schema of the one JSON type `type_`."""
    if type_ in ("null", "boolean", "number", "string"):
        return Shape(cast(Kind, type_))
    if type_ == "integer":
        return Shape("integer", unsigned=schema.get("minimum", -1) >= 0)
    if type_ == "array":
        return Shape("array", items=shape(schema.get("items", True), defs, seen))
    if type_ == "object" and not _is_object(schema):
        return Shape("map", items=shape(schema.get("additionalProperties", True), defs, seen))
    if type_ == "object":
        properties = {name: shape(value, defs, seen) for name, value in schema["properties"].items()}
        return Shape("object", properties=properties, required=frozenset(schema.get("required", ())))
    raise ValueError(f"unexpected schema type: {type_!r}")


def _is_object(schema: Mapping[str, Any]) -> bool:
    """Whether `schema` describes an object's properties."""
    return "properties" in schema


def _enum(values: Sequence[object]) -> Shape:
    """Return the shape of an enum of `values`; a `null` among them makes it nullable."""
    strings = frozenset(str(value) for value in values if value is not None) - {UNKNOWN}
    return Shape("enum", nullable=None in values, values=strings)


def _merge(parts: Sequence[Shape]) -> Shape:
    """Return the object that has the properties of every object of `parts`."""
    properties: dict[str, Shape] = {}
    required: set[str] = set()
    for part in parts:
        if part.kind != "object":
            raise ValueError(f"can't merge a {part.kind} into an object")
        properties.update(part.properties)
        required |= part.required
    return Shape("object", properties=properties, required=frozenset(required))


def _union(options: Sequence[Shape]) -> Shape:
    """Return the shape that accepts any of `options`, flattened, with `null` and enums folded in."""
    flat: list[Shape] = []
    nullable = False
    for option in options:
        nullable |= option.nullable or option.kind == "null"
        if option.kind == "union":
            flat.extend(option.options)
        elif option.kind != "null":
            flat.append(replace(option, nullable=False))
    if any(option.kind == "any" for option in flat):
        return ANY
    enums = [option for option in flat if option.kind == "enum"]
    if len(enums) > 1:
        values = frozenset().union(*(option.values for option in enums))
        flat = [option for option in flat if option.kind != "enum"] + [Shape("enum", values=values)]
    if not flat:
        return NULL
    if len(flat) == 1:
        return replace(flat[0], nullable=nullable)
    return Shape("union", nullable=nullable, options=tuple(flat))


def _key(option: Shape) -> tuple[object, ...]:
    """Return what tells a union's option from the others: its kind, and for an object, its one-value enums."""
    if option.kind != "object":
        return (option.kind,)
    tags = sorted(
        (name, *sorted(value.values))
        for name, value in option.properties.items()
        if value.kind == "enum" and len(value.values) == 1
    )
    return ("object", *tags)


def differences(rust: Shape, python: Shape, path: str = "") -> list[str]:
    """Return how the Python shape differs from the Rust one, one line per difference, by JSON path."""
    where = path or "(root)"
    if rust.kind != python.kind:
        return [f"{where}: Rust accepts {_describe(rust)}, Python {_describe(python)}"]
    if rust.kind == "any":
        return []
    found: list[str] = []
    if rust.nullable != python.nullable:
        found.append(f"{where}: null is {_accepted(rust.nullable)} in Rust, but {_accepted(python.nullable)} in Python")
    if rust.kind == "integer" and rust.unsigned != python.unsigned:
        found.append(f"{where}: the integer is {'' if rust.unsigned else 'not '}unsigned in Rust")
    if rust.kind == "enum" and rust.values != python.values:
        found.append(f"{where}: enum values {_only(rust.values, python.values)}")
    if rust.kind == "ref" and rust.name != python.name:
        found.append(f"{where}: refers to {rust.name} in Rust, {python.name} in Python")
    if rust.items is not None and python.items is not None:
        found += differences(rust.items, python.items, f"{path}[]")
    if rust.kind == "object":
        found += _object_differences(rust, python, path)
    if rust.kind == "union":
        found += _union_differences(rust, python, path)
    return found


def _object_differences(rust: Shape, python: Shape, path: str) -> list[str]:
    """Return how two objects' properties differ."""
    found = [f"{path}.{name}: only in Rust" for name in sorted(rust.properties.keys() - python.properties.keys())]
    found += [f"{path}.{name}: only in Python" for name in sorted(python.properties.keys() - rust.properties.keys())]
    if rust.required != python.required:
        found.append(f"{path or '(root)'}: required {_only(rust.required, python.required)}")
    for name in sorted(rust.properties.keys() & python.properties.keys()):
        found += differences(rust.properties[name], python.properties[name], f"{path}.{name}")
    return found


def _union_differences(rust: Shape, python: Shape, path: str) -> list[str]:
    """Return how two unions' options differ, each option paired with its match by `_key`."""
    rust_options = {_key(option): option for option in rust.options}
    python_options = {_key(option): option for option in python.options}
    found = [f"{path or '(root)'}: option {key} only in Rust" for key in rust_options.keys() - python_options.keys()]
    found += [f"{path or '(root)'}: option {key} only in Python" for key in python_options.keys() - rust_options.keys()]
    for key in rust_options.keys() & python_options.keys():
        found += differences(rust_options[key], python_options[key], f"{path}<{'='.join(map(str, key[1:]))}>")
    return found


def _accepted(nullable: bool) -> str:
    """Say whether null is accepted, for a message."""
    return "accepted" if nullable else "not accepted"


def _only(rust: frozenset[str], python: frozenset[str]) -> str:
    """Say which values only Rust or only Python have, for a message."""
    return f"only in Rust: {sorted(rust - python)}, only in Python: {sorted(python - rust)}"


def _describe(value: Shape) -> str:
    """Name a shape's kind for a message."""
    return f"a{'n' if value.kind[0] in 'aeiou' else ''} {value.kind}"


def rust_shape(name: str) -> Shape:
    """Return the shape of the Rust type `name`'s JSON Schema."""
    schema = _core._testing.schema(name)
    assert schema is not None, f"{name} has no Rust JSON Schema"
    document = json.loads(schema)
    return shape(document, document.get("$defs", {}))


def python_shape(model: Model) -> Shape:
    """Return the shape of `model`'s JSON Schema, as Pydantic validates it."""
    document = model.adapter.json_schema(by_alias=True, mode="validation")
    return shape(document, document.get("$defs", {}))


CHECKED = [model for model in models() if not model.variant]
"""The models compared with their Rust types: the variants of a union are compared through it."""


@pytest.mark.parametrize("model", CHECKED, ids=[model.name for model in CHECKED])
def test_model_matches_its_rust_type(model: Model) -> None:
    if model.stub:
        pytest.skip(f"{model.name} is a stub: its task checks it against the Rust type")
    if model.emitted:
        pytest.skip(f"{model.name} is only emitted by the Rust SDK: the tests of its method check it")
    assert model.rust, f"{model.module}.{model.name}: the Rust SDK has no type of this name"
    if not model.rust_schema:
        pytest.skip(f"{model.name}'s Rust type has no JSON Schema: the round trip checks it")
    found = differences(rust_shape(model.name), python_shape(model))
    assert not found, f"{model.name} differs from its Rust type:\n" + "\n".join(found)


ENUMS = [model for model in models() if model.is_enum and not model.stub and "UNKNOWN" in model.value.__members__]


@pytest.mark.parametrize("model", ENUMS, ids=[model.name for model in ENUMS])
def test_enums_with_unknown_read_unknown_strings_as_it(model: Model) -> None:
    assert model.value("a value no version knows") is model.value.UNKNOWN
    for value in (None, 5):
        with pytest.raises(ValueError):
            model.value(value)


def test_variants_are_exported_unions_only() -> None:
    names = {model.name for model in models() if model.variant}
    push_events = {
        "PushStarted",
        "BuildCommand",
        "PrePushCommand",
        "CommandOutput",
        "CopyingFiles",
        "Compressing",
        "Packaged",
        "Uploading",
        "Pushed",
        "InstallingUv",
        "BundlingStarted",
        "DependenciesCached",
        "DependenciesDownloading",
        "DirectRequirementsBuilding",
        "UnknownPushEvent",
    }
    assert names == {"RunSynced", "RunAlreadySynced", "RunSkipped"} | push_events


def test_differences_are_found() -> None:
    rust = shape(
        {
            "type": "object",
            "properties": {
                "count": {"type": "integer", "minimum": 0},
                "status": {"oneOf": [{"const": "a"}, {"const": "b"}]},
                "name": {"type": ["string", "null"]},
                "gone": {"type": "string"},
            },
            "required": ["count"],
        },
        {},
    )
    python = shape(
        {
            "type": "object",
            "properties": {
                "count": {"type": "integer"},
                "status": {"enum": ["a", "c", "unknown"]},
                "name": {"type": "string"},
                "extra": {"type": "boolean"},
            },
            "required": ["count", "name"],
        },
        {},
    )
    assert differences(rust, python) == [
        ".gone: only in Rust",
        ".extra: only in Python",
        "(root): required only in Rust: [], only in Python: ['name']",
        ".count: the integer is unsigned in Rust",
        ".name: null is accepted in Rust, but not accepted in Python",
        ".status: enum values only in Rust: ['b'], only in Python: ['c']",
    ]
