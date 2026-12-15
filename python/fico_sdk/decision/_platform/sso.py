"""The SSO methods of `Platform`, from the Rust SDK's `decision/platform/sso.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["SsoMixin"]


class SsoMixin(_PlatformBase):
    """The SSO methods of `Platform`."""

    # TODO(account-and-sso): add the SSO methods: `create_sso`, `get_sso`, `enable_sso`, `disable_sso`, `update_sso`,
    # `delete_sso` and `delete_sso_domain`.
