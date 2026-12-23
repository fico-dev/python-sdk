"""The polling options: their defaults and their JSON."""

import json

import pytest
from pydantic import ValidationError

from fico_sdk._convert import _json
from fico_sdk.decision import PollingOptions


def test_the_defaults_are_the_rust_sdks() -> None:
    # The Rust SDK's `PollingOptions::default()`, as it writes it; the drift samples check it against Rust.
    defaults = {"backoff": 0.9, "delay": 0.1, "initial_delay": 1.0, "max_delay": 20.0, "jitter": 1.0}
    assert PollingOptions().to_dict() == defaults
    assert PollingOptions.model_validate({}) == PollingOptions()


def test_limits_are_written_only_when_set() -> None:
    polling = PollingOptions(max_duration=300, max_tries=50)
    assert json.loads(_json(polling) or b"") == {**PollingOptions().to_dict(), "max_duration": 300.0, "max_tries": 50}


def test_the_options_can_be_changed() -> None:
    polling = PollingOptions()
    polling.initial_delay = 0
    assert polling.initial_delay == 0


def test_max_tries_refuses_negative_numbers() -> None:
    with pytest.raises(ValidationError):
        PollingOptions(max_tries=-1)
