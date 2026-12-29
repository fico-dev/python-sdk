"""The base of every model of the FICO SDK, `FicoModel`."""

from collections.abc import Mapping
from enum import StrEnum
from typing import Annotated, Any, Self, TypeAlias

from pydantic import BaseModel, ConfigDict, PlainSerializer, SecretStr

__all__ = ["FicoModel", "OrUnknown"]


class FicoModel(BaseModel):
    """
    The base of every model of the FICO SDK.

    A model's attributes are the Rust SDK's field names, and its aliases are
    the API's wire names, e.g. `workspace_id` for `application_id`. A model
    reads both, and writes the wire names, so `to_dict()` and `to_json()`
    return the JSON that the Rust SDK emits. A model holds data only: the
    behavior is `Platform`'s and `Local`'s.

    You can import `FicoModel` directly from `fico_sdk`:

    ```python
    from fico_sdk import FicoModel
    ```
    """

    model_config = ConfigDict(
        validate_by_name=True,
        validate_by_alias=True,
        serialize_by_alias=True,
        extra="ignore",
        use_enum_values=False,
    )

    def to_dict(self) -> dict[str, Any]:
        """
        Return the model as the JSON object that the Rust SDK emits.

        It has the wire names, and no `None` fields.

        Returns
        -------
        dict
            The model as a JSON object.
        """
        return self.model_dump(mode="json", by_alias=True, exclude_none=True)

    def to_json(self) -> str:
        """
        Return the model as the JSON text that the Rust SDK emits.

        It has the wire names, and no `None` fields.

        Returns
        -------
        str
            The model as JSON text.
        """
        return self.model_dump_json(by_alias=True, exclude_none=True)

    @classmethod
    def from_dict(cls, data: Mapping[str, Any]) -> Self:
        """
        Build the model from a JSON object, with wire or attribute names.

        Parameters
        ----------
        data : Mapping
            The model's fields.

        Returns
        -------
        Self
            The model.

        Raises
        ------
        pydantic.ValidationError
            If `data` is not a valid model.
        """
        return cls.model_validate(data)


class OrUnknown(StrEnum):
    """
    The base of every enum that has an `UNKNOWN` member.

    It reads a string that the enum doesn't know as `UNKNOWN`, as the Rust SDK's
    `OrUnknown` does. Anything that is not a string is still refused.
    """

    @classmethod
    def _missing_(cls, value: object) -> Self | None:
        """Read a string this version of the SDK does not know as `UNKNOWN`."""
        return cls("unknown") if isinstance(value, str) else None


def _reveal(secret: SecretStr) -> str:
    """Return the value of `secret`, which the bridge and `to_dict` write as it is."""
    return secret.get_secret_value()


_Secret: TypeAlias = Annotated[SecretStr, PlainSerializer(_reveal, return_type=str)]
"""A `SecretStr` that `repr()` hides, and that serializes to its real value.

A model with a field of this type, or with a model that has one, also sets `hide_input_in_errors`: Pydantic takes it
from the model being validated, not from the nested one, and a `ValidationError` message would show the input otherwise.
A mutable one also sets `validate_assignment`, so that assigning a plain string makes a `SecretStr`. The setting hides
the input in the message only: `ValidationError.errors()` and `json()` still include it, unless `include_input=False`.
"""
