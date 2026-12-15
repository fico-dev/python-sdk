"""The run models of `fico_sdk.decision`, from the Rust SDK's `decision/types/run.rs`."""

from enum import StrEnum

from pydantic import AliasChoices, Field

from fico_sdk._models import FicoModel

__all__ = ["ContentFormat", "Format", "FormatInput", "FormatOutput"]

# TODO(shared-run-types-and-polling): add the other run models and enums.


class ContentFormat(StrEnum):
    """Format of a run's input or output content."""

    # TODO(shared-run-types-and-polling): complete `ContentFormat`.

    JSON = "json"
    """A single JSON document."""
    MULTI_FILE = "multi-file"
    """A directory of files."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


class FormatInput(FicoModel):
    """Format of a run's input."""

    # TODO(shared-run-types-and-polling): complete `FormatInput`.

    input_type: ContentFormat = Field(
        default=ContentFormat.JSON,
        validation_alias=AliasChoices("type", "input_type"),
        serialization_alias="type",
    )
    """Content format of the input (API: `type`). Defaults to JSON."""


class FormatOutput(FicoModel):
    """Format of a run's output."""

    # TODO(shared-run-types-and-polling): complete `FormatOutput`.

    output_type: ContentFormat = Field(
        default=ContentFormat.JSON,
        validation_alias=AliasChoices("type", "output_type"),
        serialization_alias="type",
    )
    """Content format of the output (API: `type`). Defaults to JSON."""


class Format(FicoModel):
    """Format of a run's input and output."""

    # TODO(shared-run-types-and-polling): complete `Format`.

    format_input: FormatInput = Field(
        validation_alias=AliasChoices("input", "format_input"),
        serialization_alias="input",
    )
    """Format of the run's input (API: `input`)."""
    format_output: FormatOutput | None = Field(
        default=None,
        validation_alias=AliasChoices("output", "format_output"),
        serialization_alias="output",
    )
    """Format of the run's output (API: `output`)."""
