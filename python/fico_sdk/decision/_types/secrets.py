"""
The secrets models of `fico_sdk.decision`, from the Rust SDK's `decision/types/secrets.rs`.

- `SecretType`: how a run receives a secret.
- `Secret`: a secret, and where a run finds it.
- `SecretsCollectionSummary`: a secrets collection, without its secrets, as lists return it.
- `SecretsCollection`: a secrets collection, including its secrets.
"""

from datetime import datetime
from typing import Any, Self

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk import _core
from fico_sdk._convert import _parse
from fico_sdk._models import FicoModel, OrUnknown, _Secret

__all__ = ["Secret", "SecretType", "SecretsCollection", "SecretsCollectionSummary"]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.


class SecretType(OrUnknown):
    """
    How a run receives a secret.

    You can import `SecretType` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import SecretType
    ```

    Attributes
    ----------
    ENV : str
        As an environment variable.
    FILE : str
        As a file.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

    ENV = "env"
    """As an environment variable."""
    FILE = "file"
    """As a file."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""


def _value_as_in_rust(schema: dict[str, Any]) -> None:
    """
    Make `value` a required string in `Secret`'s JSON Schema, as the Rust type's `#[schemars(required)]` does.

    The schema is what a request needs. The model, as serde, still reads a missing or `null` value as `None`.
    """
    schema["properties"]["value"] = {"type": "string", "format": "password", "writeOnly": True}
    schema["required"] = [*schema.get("required", []), "value"]


class Secret(FicoModel):
    """
    A secret, and where a run finds it.

    Its `repr()`, `str()` and validation error messages never show the value
    (`ValidationError.errors()` and `json()` still include the input: pass
    `include_input=False`). `value.get_secret_value()` returns it, and
    `to_dict()`, `to_json()` and the methods that take a secret send it.
    Assigning a string to `value` stores a `SecretStr`.

    You can import `Secret` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Secret
    ```

    Attributes
    ----------
    secret_type : SecretType
        How a run receives the secret (API: `type`).
    location : str
        Where a run finds the secret: the name of the environment variable,
        or the path of the file.
    value : pydantic.SecretStr, optional
        Value of the secret. Creating or updating secrets needs it. The
        platform returns it masked, e.g. `***************`, and a collection
        whose values were removed leaves it out.

    Examples
    --------
    >>> from fico_sdk.decision import Secret, SecretType
    >>> secret = Secret(secret_type=SecretType.ENV, location="MAP_API_KEY", value="key-123")
    >>> secret
    Secret(secret_type=<SecretType.ENV: 'env'>, location='MAP_API_KEY', value=SecretStr('**********'))
    >>> secret.to_dict()
    {'type': 'env', 'location': 'MAP_API_KEY', 'value': 'key-123'}
    """

    model_config = ConfigDict(hide_input_in_errors=True, validate_assignment=True, json_schema_extra=_value_as_in_rust)

    secret_type: SecretType = Field(validation_alias=AliasChoices("type", "secret_type"), serialization_alias="type")
    """How a run receives the secret (API: `type`)."""
    location: str
    """Where a run finds the secret: the name of the environment variable, or the path of the file."""
    value: _Secret | None = None
    """Value of the secret. Creating or updating secrets needs it. The platform returns it masked, e.g.
    `***************`, and a collection whose values were removed leaves it out."""


class SecretsCollectionSummary(FicoModel):
    """
    A secrets collection, without its secrets.

    `Platform.list_secrets` returns them, and `Platform.create_secrets` and
    `Platform.update_secrets` return the collection they wrote.

    You can import `SecretsCollectionSummary` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import SecretsCollectionSummary
    ```

    Attributes
    ----------
    collection_id : str
        ID of the secrets collection (API: `id`).
    workspace_id : str
        ID of the workspace the secrets collection belongs to (API:
        `application_id`).
    name : str
        Name of the secrets collection.
    description : str
        Description of the secrets collection.
    created_at : datetime
        When the secrets collection was created.
    updated_at : datetime
        When the secrets collection was last updated.

    Examples
    --------
    >>> from fico_sdk.decision import SecretsCollectionSummary
    >>> summary = SecretsCollectionSummary.from_dict(
    ...     {
    ...         "id": "keys",
    ...         "application_id": "routing",
    ...         "name": "Keys",
    ...         "description": "",
    ...         "created_at": "2026-10-01T12:00:00Z",
    ...         "updated_at": "2026-10-01T12:00:00Z",
    ...     }
    ... )
    >>> summary.collection_id
    'keys'
    """

    model_config = ConfigDict(frozen=True)

    collection_id: str = Field(validation_alias=AliasChoices("id", "collection_id"), serialization_alias="id")
    """ID of the secrets collection (API: `id`)."""
    workspace_id: str = Field(
        validation_alias=AliasChoices("application_id", "workspace_id"),
        serialization_alias="application_id",
    )
    """ID of the workspace the secrets collection belongs to (API: `application_id`)."""
    name: str
    """Name of the secrets collection."""
    description: str
    """Description of the secrets collection."""
    created_at: datetime
    """When the secrets collection was created."""
    updated_at: datetime
    """When the secrets collection was last updated."""


class SecretsCollection(SecretsCollectionSummary):
    """
    A secrets collection, including its secrets.

    On the wire it is one object: the fields of `SecretsCollectionSummary`
    plus `secrets`, so `collection.collection_id` reads the collection's ID.
    `Platform.get_secrets` returns it, with each value masked by the
    platform. Its `repr()`, `str()` and validation error messages never show
    the values.

    You can import `SecretsCollection` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import SecretsCollection
    ```

    Attributes
    ----------
    collection_id : str
        ID of the secrets collection (API: `id`).
    workspace_id : str
        ID of the workspace the secrets collection belongs to (API:
        `application_id`).
    name : str
        Name of the secrets collection.
    description : str
        Description of the secrets collection.
    created_at : datetime
        When the secrets collection was created.
    updated_at : datetime
        When the secrets collection was last updated.
    secrets : list of Secret
        The secrets of the collection.
    """

    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    secrets: list[Secret]
    """The secrets of the collection."""

    def without_values(self) -> Self:
        """
        Return the collection with the value of each secret removed.

        It is a copy: the collection itself keeps its values.
        `Platform.create_secrets` and `Platform.update_secrets` reject a
        secret without a value, so its secrets can't be written back by
        mistake.

        Returns
        -------
        SecretsCollection
            The collection, with every secret's `value` set to `None`.

        Examples
        --------
        >>> from fico_sdk.decision import SecretsCollection
        >>> collection = SecretsCollection.from_dict(
        ...     {
        ...         "id": "keys",
        ...         "application_id": "routing",
        ...         "name": "Keys",
        ...         "description": "",
        ...         "created_at": "2026-10-01T12:00:00Z",
        ...         "updated_at": "2026-10-01T12:00:00Z",
        ...         "secrets": [{"type": "env", "location": "MAP_API_KEY", "value": "***************"}],
        ...     }
        ... )
        >>> collection.without_values().to_dict()["secrets"]
        [{'type': 'env', 'location': 'MAP_API_KEY'}]
        """
        return _parse(type(self), _core.secrets_collection_without_values(self.to_json().encode()))
