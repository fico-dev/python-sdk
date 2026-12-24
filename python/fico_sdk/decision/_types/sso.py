"""The SSO models of `fico_sdk.decision`, from the Rust SDK's `decision/types/sso.rs`."""

from pydantic import ConfigDict

from fico_sdk._models import FicoModel

__all__ = ["SsoConfiguration"]


class SsoConfiguration(FicoModel):
    """
    SSO (SAML single sign-on) configuration of the account.

    A configuration holds one source of the identity provider's SAML
    metadata: `metadata_url` or `metadata_document`.

    You can import `SsoConfiguration` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import SsoConfiguration
    ```

    Attributes
    ----------
    allow_non_domain_users : bool, default=False
        Whether users whose email is not in the SSO domain may also sign in
        to the account.
    enabled : bool, optional
        Whether SSO is enabled for the account.
    metadata_url : str, optional
        URL of the identity provider's SAML metadata document, when the
        configuration uses one.
    metadata_document : str, optional
        The identity provider's SAML metadata document (XML), when the
        configuration holds it instead of a URL.
    mapped_domains : list of str, optional
        Other email domains that sign in through the identity provider.

    Examples
    --------
    >>> from fico_sdk.decision import SsoConfiguration
    >>> sso = SsoConfiguration.from_dict(
    ...     {"enabled": True, "metadata_url": "https://idp.example.com/saml/metadata"},
    ... )
    >>> sso.allow_non_domain_users
    False
    >>> sso.to_dict()
    {'allow_non_domain_users': False, 'enabled': True, 'metadata_url': 'https://idp.example.com/saml/metadata'}
    """

    model_config = ConfigDict(frozen=True)

    allow_non_domain_users: bool = False
    """Whether users whose email is not in the SSO domain may also sign in to the account."""
    enabled: bool | None = None
    """Whether SSO is enabled for the account."""
    metadata_url: str | None = None
    """URL of the identity provider's SAML metadata document, when the configuration uses one."""
    metadata_document: str | None = None
    """The identity provider's SAML metadata document (XML), when the configuration holds it instead of a URL."""
    mapped_domains: list[str] | None = None
    """Other email domains that sign in through the identity provider."""
