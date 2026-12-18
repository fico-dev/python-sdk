"""The manifest models of `fico_sdk.decision`, from the Rust SDK's `decision/types/manifest.rs`."""

from enum import StrEnum

__all__ = ["ControlType", "ManifestOptionType"]

# TODO(manifest): add the other manifest models and enums.


class ControlType(StrEnum):
    """Console control that edits an option."""

    # TODO(manifest): complete `ControlType`.

    INPUT = "input"
    """A text input."""
    SELECT = "select"
    """A drop-down list."""
    MULTISELECT = "multiselect"
    """A list that allows several values."""
    SLIDER = "slider"
    """A slider."""
    TOGGLE = "toggle"
    """A toggle."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a build's options. A manifest can't use it."""


class ManifestOptionType(StrEnum):
    """Type of an option's value."""

    # TODO(manifest): complete `ManifestOptionType`.

    STRING = "string"
    """A string."""
    BOOL = "bool"
    """A boolean."""
    INT = "int"
    """An integer."""
    FLOAT = "float"
    """A floating-point number."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a build's options. A manifest can't use it."""
