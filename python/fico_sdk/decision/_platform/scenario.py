"""The scenario test methods of `Platform`, from the Rust SDK's `decision/platform/scenario.rs`."""

from fico_sdk.decision._platform._base import _PlatformBase

__all__ = ["ScenarioMixin"]


class ScenarioMixin(_PlatformBase):
    """The scenario test methods of `Platform`."""

    # TODO(scenario-tests): add the scenario test methods: `create_scenario`, `get_scenario`, `list_scenarios`,
    # `get_scenario_metadata`, `update_scenario` and `delete_scenario`.
