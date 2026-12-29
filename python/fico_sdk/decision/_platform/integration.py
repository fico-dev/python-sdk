"""The integration methods of `Platform`, from the Rust SDK's `decision/platform/integration.rs`."""

from collections.abc import Sequence
from typing import Any

import pydantic_core

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.integration import (
    ExecutableType,
    Integration,
    IntegrationHealth,
    IntegrationProvider,
    IntegrationType,
)

__all__ = ["IntegrationMixin"]


class IntegrationMixin(_PlatformBase):
    """The integration methods of `Platform`."""

    def create_integration(
        self,
        integration_type: IntegrationType,
        executable_types: Sequence[ExecutableType],
        provider: IntegrationProvider,
        provider_config: Any,  # noqa: ANN401
        integration_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        is_global: bool = False,
        workspace_ids: Sequence[str] = (),
        exist_ok: bool = False,
    ) -> Integration:
        """
        Create an integration of the account.

        An unset or empty `integration_id` is generated, and an unset or
        empty `name` defaults to the ID. With `exist_ok`, an existing
        integration with the same ID is returned instead.

        Parameters
        ----------
        integration_type : IntegrationType
            Kind of integration.
        executable_types : sequence of ExecutableType
            Types of binary the integration runs. At least one.
        provider : IntegrationProvider
            The provider of the integration.
        provider_config : Any
            The provider's configuration, such as a Databricks job and its
            credentials. The platform checks it for the provider.
        integration_id : str, optional
            ID of the integration. Generated when not set.
        name : str, optional
            Name of the integration. Defaults to its ID.
        description : str, optional
            Description of the integration.
        is_global : bool, default=False
            Whether every workspace of the account may use the integration.
            Not with `workspace_ids`.
        workspace_ids : sequence of str, default=()
            IDs of the workspaces that may use the integration. Needs at
            least one when the integration is not global.
        exist_ok : bool, default=False
            Whether to return the integration with this ID if it exists,
            instead of creating one. Needs `integration_id`.

        Returns
        -------
        Integration
            The new integration, or the existing one with `exist_ok`, with
            its `provider_config`.

        Raises
        ------
        InvalidError
            Before any request, if `exist_ok` is set without an
            `integration_id`, if the integration is global and has
            `workspace_ids`, or is not global and has none, or if
            `executable_types` is empty.
        ValueError
            Before any request, if `integration_type`, `provider` or one of
            `executable_types` is `UNKNOWN`, which no request can use.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import ExecutableType, IntegrationProvider, IntegrationType, Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> integration = platform.create_integration(
        ...     integration_type=IntegrationType.COMPUTE,
        ...     executable_types=[ExecutableType.PYTHON],
        ...     provider=IntegrationProvider.DBX,
        ...     provider_config={"job_id": 123, "workspace_url": "https://dbc.example.com"},
        ...     integration_id="dbx-1",
        ...     name="Databricks",
        ...     workspace_ids=["routing"],
        ... )  # doctest: +SKIP
        >>> integration.integration_id  # doctest: +SKIP
        'dbx-1'
        """
        return _parse(
            Integration,
            _core.platform_create_integration(
                self._inner,
                integration_id,
                name,
                description,
                is_global,
                pydantic_core.to_json(workspace_ids),
                integration_type,
                pydantic_core.to_json(executable_types),
                provider,
                pydantic_core.to_json(provider_config),
                exist_ok,
            ),
        )

    def get_integration(self, integration_id: str) -> Integration:
        """
        Get an integration, with its `provider_config`.

        The configuration holds the provider's credentials, in clear text.
        `Integration.without_provider_config` removes it.

        Parameters
        ----------
        integration_id : str
            ID of the integration.

        Returns
        -------
        Integration
            The integration, with its `provider_config`.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            integration does not exist. See `Platform` for the errors that
            every method raises.

        See Also
        --------
        integration_exists : Check whether an integration exists.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> integration = platform.get_integration(integration_id="dbx-1")  # doctest: +SKIP
        >>> integration.name  # doctest: +SKIP
        'Databricks'
        """
        return _parse(Integration, _core.platform_get_integration(self._inner, integration_id))

    def integration_exists(self, integration_id: str) -> bool:
        """
        Check whether an integration exists.

        Returns `False` when the platform answers `404 Not Found`.

        Parameters
        ----------
        integration_id : str
            ID of the integration.

        Returns
        -------
        bool
            Whether the integration exists.

        Raises
        ------
        StatusError
            If the platform answers with an error status other than 404,
            which is `False`. See `Platform` for the errors that every
            method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.integration_exists(integration_id="dbx-1")  # doctest: +SKIP
        True
        """
        return _core.platform_integration_exists(self._inner, integration_id)

    def list_integrations(self) -> list[Integration]:
        """
        List the integrations of the account, without their `provider_config`.

        Reads every page of the list.

        Returns
        -------
        list of Integration
            Every integration of the account, each without its
            `provider_config`.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> [integration.integration_id for integration in platform.list_integrations()]  # doctest: +SKIP
        ['dbx-1', 'batch-1']
        """
        return _parse(list[Integration], _core.platform_list_integrations(self._inner))

    def update_integration(
        self,
        integration_id: str,
        name: str | None = None,
        description: str | None = None,
        is_global: bool | None = None,
        workspace_ids: Sequence[str] | None = None,
        executable_types: Sequence[ExecutableType] | None = None,
        provider_config: Any = None,  # noqa: ANN401
    ) -> Integration:
        """
        Update an integration.

        Fields left unset keep their values. An empty string counts as set.
        The whole integration goes back, `provider_config` included, as the
        platform needs it. Its type and provider can't change.

        Parameters
        ----------
        integration_id : str
            ID of the integration.
        name : str, optional
            New name of the integration.
        description : str, optional
            New description of the integration.
        is_global : bool, optional
            Whether every workspace of the account may use the integration.
        workspace_ids : sequence of str, optional
            IDs of the workspaces that may use the integration. They replace
            the current ones.
        executable_types : sequence of ExecutableType, optional
            Types of binary the integration runs. They replace the current
            ones.
        provider_config : Any, optional
            The provider's new configuration. It replaces the current one.

        Returns
        -------
        Integration
            The updated integration, with its `provider_config`.

        Raises
        ------
        InvalidError
            Before any request, if no field is set, or if `executable_types`
            is empty; or, after the integration is read, if the result would
            be global with `workspace_ids`, or not global without any.
        ValueError
            Before any request, if one of `executable_types` is `UNKNOWN`,
            which no request can use.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> integration = platform.update_integration(
        ...     integration_id="dbx-1",
        ...     name="Databricks prod",
        ...     workspace_ids=["routing", "scheduling"],
        ... )  # doctest: +SKIP
        >>> integration.workspace_ids  # doctest: +SKIP
        ['routing', 'scheduling']
        """
        return _parse(
            Integration,
            _core.platform_update_integration(
                self._inner,
                integration_id,
                name,
                description,
                is_global,
                _json(workspace_ids),
                _json(executable_types),
                _json(provider_config),
            ),
        )

    def delete_integration(self, integration_id: str) -> None:
        """
        Delete an integration.

        Parameters
        ----------
        integration_id : str
            ID of the integration.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_integration(integration_id="dbx-1")  # doctest: +SKIP
        """
        _core.platform_delete_integration(self._inner, integration_id)

    def get_integration_health(self, integration_id: str) -> IntegrationHealth:
        """
        Get the health of an integration, as its provider last reported it.

        Parameters
        ----------
        integration_id : str
            ID of the integration.

        Returns
        -------
        IntegrationHealth
            The integration's health, what the provider said about it, and
            when it was last checked.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> health = platform.get_integration_health(integration_id="dbx-1")  # doctest: +SKIP
        >>> health.status  # doctest: +SKIP
        <IntegrationHealthStatus.HEALTHY: 'healthy'>
        """
        return _parse(IntegrationHealth, _core.platform_get_integration_health(self._inner, integration_id))
