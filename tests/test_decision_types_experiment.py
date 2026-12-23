"""The experiment status: which values are terminal, and the ones the SDK doesn't know."""

from pydantic import TypeAdapter

from fico_sdk.decision import ExperimentStatus


def test_experiment_statuses_are_terminal_as_in_rust() -> None:
    terminal = {status for status in ExperimentStatus if status.is_terminal()}
    assert terminal == {
        ExperimentStatus.COMPLETED,
        ExperimentStatus.FAILED,
        ExperimentStatus.DRAFT,
        ExperimentStatus.CANCELED,
        ExperimentStatus.DELETE_FAILED,
    }


def test_a_status_the_sdk_does_not_know_reads_as_unknown() -> None:
    status = TypeAdapter(ExperimentStatus).validate_json(b'"paused"')
    assert status is ExperimentStatus.UNKNOWN
    assert ExperimentStatus("paused") is ExperimentStatus.UNKNOWN
    assert not status.is_terminal()
