"""The secrets collection methods of `Platform`, from the Rust SDK's `decision/platform/secrets.rs`."""

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.secrets import Secret, SecretsCollection, SecretsCollectionSummary

__all__ = ["SecretsMixin"]


class SecretsMixin(_PlatformBase):
    """The secrets collection methods of `Platform`."""

    def create_secrets(
        self,
        workspace_id: str,
        secrets: list[Secret],
        collection_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
    ) -> SecretsCollectionSummary:
        """
        Create a secrets collection.

        An unset or empty `collection_id` is generated, and an unset or empty
        `name` defaults to the ID.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        secrets : list of Secret
            The secrets of the collection, each with its value. At least one.
        collection_id : str, optional
            ID of the secrets collection. Generated when not set.
        name : str, optional
            Name of the secrets collection. Defaults to its ID.
        description : str, optional
            Description of the secrets collection.

        Returns
        -------
        SecretsCollectionSummary
            The new secrets collection, without its secrets.

        Raises
        ------
        InvalidError
            Before any request, if `secrets` is empty, or a secret has no
            value or an `UNKNOWN` type.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, Secret, SecretType
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> summary = platform.create_secrets(
        ...     workspace_id="routing",
        ...     secrets=[Secret(secret_type=SecretType.ENV, location="MAP_API_KEY", value="key-123")],
        ...     collection_id="keys",
        ...     description="Keys of the map service.",
        ... )  # doctest: +SKIP
        >>> summary.name  # doctest: +SKIP
        'keys'
        """
        return _parse(
            SecretsCollectionSummary,
            _core.platform_create_secrets(self._inner, workspace_id, collection_id, name, description, _json(secrets)),
        )

    def get_secrets(self, workspace_id: str, collection_id: str) -> SecretsCollection:
        """
        Get a secrets collection, including its secrets.

        The platform masks the value of each secret, e.g. `***************`,
        and never returns it. `SecretsCollection.without_values` removes the
        masked values.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        collection_id : str
            ID of the secrets collection.

        Returns
        -------
        SecretsCollection
            The secrets collection, with its secrets and their masked values.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            secrets collection does not exist. See `Platform` for the errors
            that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> collection = platform.get_secrets(workspace_id="routing", collection_id="keys")  # doctest: +SKIP
        >>> [secret.location for secret in collection.secrets]  # doctest: +SKIP
        ['MAP_API_KEY']
        """
        return _parse(SecretsCollection, _core.platform_get_secrets(self._inner, workspace_id, collection_id))

    def list_secrets(self, workspace_id: str) -> list[SecretsCollectionSummary]:
        """
        List the secrets collections of a workspace, without their secrets.

        Reads every page of the list.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        list of SecretsCollectionSummary
            The workspace's secrets collections.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> collections = platform.list_secrets(workspace_id="routing")  # doctest: +SKIP
        >>> [collection.collection_id for collection in collections]  # doctest: +SKIP
        ['keys']
        """
        return _parse(list[SecretsCollectionSummary], _core.platform_list_secrets(self._inner, workspace_id))

    def update_secrets(
        self,
        workspace_id: str,
        collection_id: str,
        name: str | None = None,
        description: str | None = None,
        secrets: list[Secret] | None = None,
        keep_existing: bool = False,
    ) -> SecretsCollectionSummary:
        """
        Update a secrets collection.

        Fields left unset keep their values. `secrets` replaces every secret
        of the collection.

        It sends only what changes, with `PATCH`, because the platform masks
        the values of the secrets it returns and rejects them when they are
        sent back. A name or description alone is one request. With
        `secrets`, it first gets the collection, for the type and location of
        each secret, never its value: a secret with the type and location of
        an existing one updates it, a new one is created, and the existing
        ones that `secrets` leaves out are deleted, or kept with
        `keep_existing`.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        collection_id : str
            ID of the secrets collection.
        name : str, optional
            New name of the secrets collection.
        description : str, optional
            New description of the secrets collection.
        secrets : list of Secret, optional
            New secrets of the collection, each with its value. They replace
            all of its secrets, so list every secret to keep, unless
            `keep_existing` is set. At least one.
        keep_existing : bool, default=False
            Whether to keep the collection's secrets that `secrets` leaves
            out. By default they are deleted.

        Returns
        -------
        SecretsCollectionSummary
            The updated secrets collection, without its secrets.

        Raises
        ------
        InvalidError
            Before any request, if no field is set, or if `secrets` is empty,
            a secret has no value or an `UNKNOWN` type, or two secrets have
            the same type and location.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, Secret, SecretType
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> summary = platform.update_secrets(
        ...     workspace_id="routing",
        ...     collection_id="keys",
        ...     secrets=[Secret(secret_type=SecretType.ENV, location="TRAFFIC_TOKEN", value="token-789")],
        ...     keep_existing=True,
        ... )  # doctest: +SKIP
        """
        return _parse(
            SecretsCollectionSummary,
            _core.platform_update_secrets(
                self._inner, workspace_id, collection_id, name, description, _json(secrets), keep_existing
            ),
        )

    def delete_secrets(self, workspace_id: str, collection_id: str) -> None:
        """
        Delete a secrets collection.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        collection_id : str
            ID of the secrets collection.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_secrets(workspace_id="routing", collection_id="keys")  # doctest: +SKIP
        """
        _core.platform_delete_secrets(self._inner, workspace_id, collection_id)
