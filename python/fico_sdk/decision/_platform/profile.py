"""`Platform.from_profile`, which builds a `Platform` from a profile, with its binding in the bridge's `config.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["ProfileMixin"]


class ProfileMixin(_PlatformBase):
    """`Platform.from_profile`, which builds a `Platform` from a profile."""

    # TODO(config-and-profiles): add `from_profile`.
