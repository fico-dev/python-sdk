"""The ensemble methods of `Platform`, from the Rust SDK's `decision/platform/ensemble.rs`."""

from fico_sdk import _core
from fico_sdk._convert import _json, _parse
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.ensemble import EnsembleDefinition, EvaluationRule, RunGroup

__all__ = ["EnsembleMixin"]


class EnsembleMixin(_PlatformBase):
    """The ensemble methods of `Platform`."""

    def create_ensemble(
        self,
        workspace_id: str,
        run_groups: list[RunGroup],
        rules: list[EvaluationRule],
        ensemble_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
    ) -> EnsembleDefinition:
        """
        Create an ensemble definition.

        An unset or empty `ensemble_id` is generated, an unset or empty
        `name` defaults to the ID, and an unset or empty `description`
        defaults to the name.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_groups : list of RunGroup
            Groups of child runs that each ensemble run starts. Needs at
            least one.
        rules : list of EvaluationRule
            Rules that pick the result of an ensemble run from its child
            runs. Needs at least one.
        ensemble_id : str, optional
            ID of the ensemble definition. Generated when not set.
        name : str, optional
            Name of the ensemble definition. Defaults to its ID.
        description : str, optional
            Description of the ensemble definition. Defaults to its name.

        Returns
        -------
        EnsembleDefinition
            The new ensemble definition.

        Raises
        ------
        InvalidError
            Before any request, if `run_groups` or `rules` is empty, a run
            group has an empty `group_id` or `instance_id`, a rule has an
            empty `rule_id` or `metrics_path` or an `UNKNOWN` objective or
            tolerance type, or two rules have the same `rule_id`.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import (
        ...     EvaluationRule,
        ...     Platform,
        ...     RuleObjective,
        ...     RuleTolerance,
        ...     RuleToleranceType,
        ...     RunGroup,
        ... )
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> ensemble = platform.create_ensemble(
        ...     workspace_id="routing",
        ...     run_groups=[
        ...         RunGroup(group_id="quick", instance_id="quick", options={"solve.duration": "5s"}),
        ...         RunGroup(group_id="thorough", instance_id="thorough", repetitions=2),
        ...     ],
        ...     rules=[
        ...         EvaluationRule(
        ...             rule_id="cost",
        ...             metrics_path="$.result.value",
        ...             objective=RuleObjective.MINIMIZE,
        ...             tolerance=RuleTolerance(value=0.05, tolerance_type=RuleToleranceType.RELATIVE),
        ...             index=0,
        ...         ),
        ...     ],
        ...     ensemble_id="fast-or-cheap",
        ... )  # doctest: +SKIP
        >>> ensemble.name  # doctest: +SKIP
        'fast-or-cheap'
        """
        return _parse(
            EnsembleDefinition,
            _core.platform_create_ensemble(
                self._inner,
                workspace_id,
                ensemble_id,
                name,
                description,
                _json(run_groups) or b"[]",
                _json(rules) or b"[]",
            ),
        )

    def get_ensemble(self, workspace_id: str, ensemble_id: str) -> EnsembleDefinition:
        """
        Get an ensemble definition.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        ensemble_id : str
            ID of the ensemble definition.

        Returns
        -------
        EnsembleDefinition
            The ensemble definition.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            ensemble definition does not exist. See `Platform` for the
            errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> ensemble = platform.get_ensemble(workspace_id="routing", ensemble_id="fast-or-cheap")  # doctest: +SKIP
        >>> [group.instance_id for group in ensemble.run_groups]  # doctest: +SKIP
        ['quick', 'thorough']
        """
        return _parse(EnsembleDefinition, _core.platform_get_ensemble(self._inner, workspace_id, ensemble_id))

    def list_ensembles(self, workspace_id: str) -> list[EnsembleDefinition]:
        """
        List the ensemble definitions of a workspace.

        Reads every page of the list.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.

        Returns
        -------
        list of EnsembleDefinition
            Every ensemble definition of the workspace.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> [ensemble.ensemble_id for ensemble in platform.list_ensembles(workspace_id="routing")]  # doctest: +SKIP
        ['fast-or-cheap', 'cheap-only']
        """
        return _parse(list[EnsembleDefinition], _core.platform_list_ensembles(self._inner, workspace_id))

    def update_ensemble(
        self,
        workspace_id: str,
        ensemble_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> EnsembleDefinition:
        """
        Update an ensemble definition.

        Fields left unset keep their values. An empty string counts as set.
        Only the name and description can change: to change the run groups
        or rules, delete the ensemble definition and create it again.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        ensemble_id : str
            ID of the ensemble definition.
        name : str, optional
            New name of the ensemble definition.
        description : str, optional
            New description of the ensemble definition.

        Returns
        -------
        EnsembleDefinition
            The updated ensemble definition.

        Raises
        ------
        InvalidError
            Before any request, if neither `name` nor `description` is set.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> ensemble = platform.update_ensemble(
        ...     workspace_id="routing",
        ...     ensemble_id="fast-or-cheap",
        ...     description="Cheapest plan wins.",
        ... )  # doctest: +SKIP
        >>> ensemble.description  # doctest: +SKIP
        'Cheapest plan wins.'
        """
        return _parse(
            EnsembleDefinition,
            _core.platform_update_ensemble(self._inner, workspace_id, ensemble_id, name, description),
        )

    def delete_ensemble(self, workspace_id: str, ensemble_id: str) -> None:
        """
        Delete an ensemble definition.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        ensemble_id : str
            ID of the ensemble definition.

        Raises
        ------
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_ensemble(workspace_id="routing", ensemble_id="fast-or-cheap")  # doctest: +SKIP
        """
        _core.platform_delete_ensemble(self._inner, workspace_id, ensemble_id)
