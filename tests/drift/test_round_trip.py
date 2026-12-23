"""Samples through each Rust type and its model, from `_core._testing.round_trip` (plan §7.1).

Each sample is read and written back by the Rust type and by the model, as the bridge reads a result, and the two must
give the same JSON. The samples are in `samples/<rust file>.json`, one file per file of the Rust SDK's types, as
`{"<type name>": [<sample>, ...]}`; each enum gets one sample per value from its members.

Timestamps are written as Pydantic writes them back (`Z` for UTC, at most microseconds): a model reads them as
`datetime`, and the Rust SDK keeps them as text.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from drift import models
from fico_sdk import _core

SAMPLES = Path(__file__).parent / "samples"
"""The samples, one file per file of the Rust SDK's types."""


def _file_samples() -> list[tuple[str, str, Any]]:
    """Return every sample of `SAMPLES`, as its file, type name and JSON."""
    found: list[tuple[str, str, Any]] = []
    for path in sorted(SAMPLES.glob("*.json")):
        for name, samples in json.loads(path.read_text(encoding="utf-8")).items():
            found.extend((path.stem, name, sample) for sample in samples)
    return found


def _enum_samples() -> list[tuple[str, str, Any]]:
    """Return a sample of every value of every finished enum, but `unknown`, which no request carries."""
    return [
        ("enum", model.name, member.value)
        for model in models()
        if model.is_enum and not model.stub and model.rust
        for member in model.value
        if member.value != "unknown"
    ]


SAMPLE_CASES = _file_samples() + _enum_samples()
MODELS = {model.name: model for model in models()}


@pytest.mark.parametrize(
    ("name", "sample"),
    [(name, sample) for _, name, sample in SAMPLE_CASES],
    ids=[f"{source}-{name}-{index}" for index, (source, name, _) in enumerate(SAMPLE_CASES)],
)
def test_sample_round_trips_as_in_rust(name: str, sample: Any) -> None:  # noqa: ANN401
    model = MODELS.get(name)
    assert model is not None, f"{name}: no model of this name in the SDK's public modules"
    data = json.dumps(sample).encode()
    rust = json.loads(_core._testing.round_trip(name, data))
    value = model.adapter.validate_json(data)
    python = json.loads(model.adapter.dump_json(value, by_alias=True, exclude_none=True))
    assert python == rust


def test_every_model_has_a_sample() -> None:
    sampled = {name for _, name, _ in SAMPLE_CASES}
    missing = [
        model.name
        for model in models()
        if model.rust and not model.stub and not model.variant and model.name not in sampled
    ]
    assert not missing, f"add samples to tests/drift/samples/ for: {', '.join(missing)}"


def test_samples_are_of_known_rust_types() -> None:
    for _, name, _ in _file_samples():
        assert name in MODELS and MODELS[name].rust, f"{name}: a sample of a type that the bridge doesn't know"


def test_rust_rejects_a_sample_it_can_not_read() -> None:
    with pytest.raises(ValueError, match="invalid `RunLog`"):
        _core._testing.round_trip("RunLog", b"{}")
    with pytest.raises(KeyError):
        _core._testing.round_trip("NoSuchType", b"{}")
    with pytest.raises(KeyError):
        _core._testing.schema("NoSuchType")


def test_root_module_types_have_no_schema() -> None:
    assert _core._testing.schema("CacheInfo") is None
    assert _core._testing.round_trip("Team", b'{"id": "t-1", "name": "Ops"}')
