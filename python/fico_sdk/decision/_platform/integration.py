"""The integration methods of `Platform`, from the Rust SDK's `decision/platform/integration.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["IntegrationMixin"]


class IntegrationMixin(_PlatformBase):
    """The integration methods of `Platform`."""

    # TODO(integrations): add the integration methods: `create_integration`, `get_integration`, `integration_exists`,
    # `list_integrations`, `update_integration`, `delete_integration` and `get_integration_health`.
