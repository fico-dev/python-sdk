"""The account models of `fico_sdk.decision`, from the Rust SDK's `decision/types/account.rs`."""

from enum import StrEnum

__all__ = ["AccountMemberRole"]

# TODO(account-and-sso): add the other account models and enums.


class AccountMemberRole(StrEnum):
    """Role of an account member."""

    # TODO(account-and-sso): complete `AccountMemberRole`.

    ROOT = "root"
    """The account's root user."""
    ADMIN = "admin"
    """An administrator."""
    DEVELOPER = "developer"
    """A developer."""
    OPERATOR = "operator"
    """An operator."""
    VIEWER = "viewer"
    """A viewer."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know, read from a response field. Requests can't use it."""
