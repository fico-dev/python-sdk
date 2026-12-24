"""The account methods of `Platform`, from the Rust SDK's `decision/platform/account.rs`."""

import pydantic_core

from fico_sdk import _core
from fico_sdk._convert import _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.account import Account

__all__ = ["AccountMixin"]


class AccountMixin(_PlatformBase):
    """The account methods of `Platform`."""

    def create_account(self, name: str, admins: list[str]) -> Account:
        """
        Create an account.

        The account is created under the current one, which needs an enabled
        SSO configuration.

        Parameters
        ----------
        name : str
            Name of the account.
        admins : list of str
            Emails of the account's administrators. Needs at least one.

        Returns
        -------
        Account
            The new account, with its members.

        Raises
        ------
        InvalidError
            Before any request, if `admins` is empty or has a blank email.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.
        """
        # Free JSON, as `_json` writes it, but typed `bytes`, since `admins` is never `None`.
        return _parse(Account, _core.platform_create_account(self._inner, name, pydantic_core.to_json(admins)))

    def get_account(self, account_id: str) -> Account:
        """
        Get an account, including its members.

        Parameters
        ----------
        account_id : str
            ID of the account.

        Returns
        -------
        Account
            The account, with its members.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            account does not exist. See `Platform` for the errors that every
            method raises.
        """
        return _parse(Account, _core.platform_get_account(self._inner, account_id))

    def update_account(self, account_id: str, name: str | None = None) -> Account:
        """
        Update an account.

        Every field but the name keeps its value, members included, and the
        whole account is returned.

        Parameters
        ----------
        account_id : str
            ID of the account.
        name : str, optional
            New name of the account. Must be set, since it is the only field
            an update changes.

        Returns
        -------
        Account
            The updated account, with its members.

        Raises
        ------
        InvalidError
            Before any request, if `name` is not set or is empty, since there
            is nothing to update.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.
        """
        return _parse(Account, _core.platform_update_account(self._inner, account_id, name))

    def delete_account(self, account_id: str) -> None:
        """
        Delete an account.

        Parameters
        ----------
        account_id : str
            ID of the account.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.
        """
        _core.platform_delete_account(self._inner, account_id)
