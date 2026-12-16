"""The secrets collection methods of `Platform`, from the Rust SDK's `decision/platform/secrets.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["SecretsMixin"]


class SecretsMixin(_PlatformBase):
    """The secrets collection methods of `Platform`."""

    # TODO(secrets): add the secrets collection methods: `create_secrets`, `get_secrets`, `list_secrets`,
    # `update_secrets` and `delete_secrets`.
