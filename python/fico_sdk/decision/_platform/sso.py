"""The SSO methods of `Platform`, from the Rust SDK's `decision/platform/sso.rs`."""

from fico_sdk import _core
from fico_sdk._convert import _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.sso import SsoConfiguration

__all__ = ["SsoMixin"]


class SsoMixin(_PlatformBase):
    """The SSO methods of `Platform`."""

    def create_sso(
        self,
        allow_non_domain_users: bool = False,
        enabled: bool = False,
        metadata_url: str | None = None,
        metadata_document: str | None = None,
    ) -> None:
        """
        Create the SSO configuration of the account.

        The SAML metadata document is passed as content: the SDK never reads
        it from a path. The SSO domain is the domain of the caller's email.

        Parameters
        ----------
        allow_non_domain_users : bool, default=False
            Whether users whose email is not in the SSO domain may also sign
            in to the account.
        enabled : bool, default=False
            Whether to enable SSO right away.
        metadata_url : str, optional
            URL of the identity provider's SAML metadata document. Set this
            or `metadata_document`, not both.
        metadata_document : str, optional
            The identity provider's SAML metadata document, as XML content,
            not a path. Set this or `metadata_url`, not both.

        Raises
        ------
        InvalidError
            Before any request, unless exactly one of `metadata_url` and
            `metadata_document` is set and not empty.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.
        """
        _core.platform_create_sso(self._inner, allow_non_domain_users, enabled, metadata_url, metadata_document)

    def get_sso(self) -> SsoConfiguration:
        """
        Get the SSO configuration of the account.

        Returns
        -------
        SsoConfiguration
            The SSO configuration.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.
        """
        return _parse(SsoConfiguration, _core.platform_get_sso(self._inner))

    def enable_sso(self) -> None:
        """
        Enable SSO for the account.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.
        """
        _core.platform_enable_sso(self._inner)

    def disable_sso(self) -> None:
        """
        Disable SSO for the account.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.
        """
        _core.platform_disable_sso(self._inner)

    def update_sso(
        self,
        metadata_url: str | None = None,
        metadata_document: str | None = None,
        enabled: bool | None = None,
        allow_non_domain_users: bool | None = None,
    ) -> None:
        """
        Update the SSO configuration of the account.

        Only the fields that are set change. A new metadata source replaces
        the old one, so a configuration can switch between a URL and a
        document.

        Parameters
        ----------
        metadata_url : str, optional
            URL of the identity provider's new SAML metadata document. Set
            this or `metadata_document`, not both. Unset keeps the current
            source.
        metadata_document : str, optional
            The identity provider's new SAML metadata document, as XML
            content, not a path. Set this or `metadata_url`, not both. Unset
            keeps the current source.
        enabled : bool, optional
            Whether SSO is enabled for the account. Unset keeps it as it is.
        allow_non_domain_users : bool, optional
            Whether users whose email is not in the SSO domain may also sign
            in to the account. Unset keeps it as it is.

        Raises
        ------
        InvalidError
            Before any request, if no field is set, or both `metadata_url`
            and `metadata_document` are. Empty strings count as unset.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.
        """
        _core.platform_update_sso(self._inner, metadata_url, metadata_document, enabled, allow_non_domain_users)

    def delete_sso(self) -> None:
        """
        Delete the SSO configuration of the account.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.
        """
        _core.platform_delete_sso(self._inner)

    def delete_sso_domain(self, domain: str) -> None:
        """
        Remove a domain from the SSO configuration of the account.

        Parameters
        ----------
        domain : str
            The domain, e.g. `example.com`.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.
        """
        _core.platform_delete_sso_domain(self._inner, domain)
