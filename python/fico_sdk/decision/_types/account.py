"""The account models of `fico_sdk.decision`, from the Rust SDK's `decision/types/account.rs`."""

from pydantic import AliasChoices, ConfigDict, Field

from fico_sdk._models import FicoModel, OrUnknown

__all__ = ["Account", "AccountMember", "AccountMemberRole"]

# A model comes after the models its fields use, so that Pydantic builds it, and its signature, when Python defines
# it: a forward reference leaves the signature empty until the model's first use.


class AccountMemberRole(OrUnknown):
    """
    Role of an account member.

    Builds and manifests also use it, to hide an option from the roles they
    list.

    You can import `AccountMemberRole` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import AccountMemberRole
    ```

    Attributes
    ----------
    ROOT : str
        The account's root user.
    ADMIN : str
        An administrator.
    DEVELOPER : str
        A developer.
    OPERATOR : str
        An operator.
    VIEWER : str
        A viewer.
    UNKNOWN : str
        A value this version of the SDK does not know, read from a response
        field. Requests can't use it.
    """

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


class AccountMember(FicoModel):
    """
    A member of an account.

    You can import `AccountMember` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import AccountMember
    ```

    Attributes
    ----------
    email : str, optional
        Email of the member.
    role : AccountMemberRole, optional
        Role of the member in the account.
    pending_invite : bool, optional
        Whether the member has yet to accept their invitation.

    Examples
    --------
    >>> from fico_sdk.decision import AccountMember, AccountMemberRole
    >>> member = AccountMember.from_dict({"email": "ada@example.com", "role": "admin"})
    >>> member.role is AccountMemberRole.ADMIN
    True
    >>> member.to_dict()
    {'email': 'ada@example.com', 'role': 'admin'}
    """

    model_config = ConfigDict(frozen=True)

    email: str | None = None
    """Email of the member."""
    role: AccountMemberRole | None = None
    """Role of the member in the account."""
    pending_invite: bool | None = None
    """Whether the member has yet to accept their invitation."""


class Account(FicoModel):
    """
    An account (an organization in the API), including its members.

    You can import `Account` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import Account
    ```

    Attributes
    ----------
    account_id : str, optional
        ID of the account (API: `id`).
    name : str, optional
        Name of the account.
    members : list of AccountMember, optional
        Members of the account.

    Examples
    --------
    >>> from fico_sdk.decision import Account
    >>> account = Account.from_dict(
    ...     {"id": "acct-1", "name": "Logistics", "members": [{"email": "ada@example.com", "role": "root"}]},
    ... )
    >>> account.account_id
    'acct-1'
    >>> account.to_dict()
    {'id': 'acct-1', 'name': 'Logistics', 'members': [{'email': 'ada@example.com', 'role': 'root'}]}
    """

    model_config = ConfigDict(frozen=True)

    account_id: str | None = Field(
        default=None,
        validation_alias=AliasChoices("id", "account_id"),
        serialization_alias="id",
    )
    """ID of the account (API: `id`)."""
    name: str | None = None
    """Name of the account."""
    members: list[AccountMember] | None = None
    """Members of the account."""
