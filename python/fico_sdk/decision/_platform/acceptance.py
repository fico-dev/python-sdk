"""The acceptance test methods of `Platform`, from the Rust SDK's `decision/platform/acceptance.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["AcceptanceMixin"]


class AcceptanceMixin(_PlatformBase):
    """The acceptance test methods of `Platform`."""

    # TODO(acceptance-tests): add the acceptance test methods: `create_acceptance`, `get_acceptance`,
    # `list_acceptances`, `update_acceptance` and `delete_acceptance`.
