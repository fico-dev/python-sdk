"""The account methods of `Platform`, from the Rust SDK's `decision/platform/account.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["AccountMixin"]


class AccountMixin(_PlatformBase):
    """The account methods of `Platform`."""

    # TODO(account-and-sso): add the account methods: `create_account`, `get_account`, `update_account` and
    # `delete_account`.
