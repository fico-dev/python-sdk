"""
The experiment models of `fico_sdk.decision`, from the Rust SDK's `decision/types/experiment.rs`.

They are shared by every experiment: acceptance, scenario, shadow and switchback tests.

- `ExperimentStatus`: the status of an experiment.
"""

from enum import StrEnum

from fico_sdk import _core

__all__ = ["ExperimentStatus"]


class ExperimentStatus(StrEnum):
    """
    Status of an experiment: an acceptance, scenario, shadow or switchback test.

    You can import `ExperimentStatus` directly from `fico_sdk.decision`:

    ```python
    from fico_sdk.decision import ExperimentStatus
    ```

    Attributes
    ----------
    STARTED : str
        The experiment started.
    COMPLETED : str
        The experiment completed.
    FAILED : str
        The experiment failed.
    DRAFT : str
        The experiment is a draft and has not started.
    CANCELED : str
        The experiment was canceled.
    STOPPING : str
        The experiment is stopping.
    DELETING : str
        The experiment is being deleted.
    DELETE_FAILED : str
        Deleting the experiment failed.
    UNKNOWN : str
        A value this version of the SDK does not know.
    """

    STARTED = "started"
    """The experiment started."""
    COMPLETED = "completed"
    """The experiment completed."""
    FAILED = "failed"
    """The experiment failed."""
    DRAFT = "draft"
    """The experiment is a draft and has not started."""
    CANCELED = "canceled"
    """The experiment was canceled."""
    STOPPING = "stopping"
    """The experiment is stopping."""
    DELETING = "deleting"
    """The experiment is being deleted."""
    DELETE_FAILED = "delete-failed"
    """Deleting the experiment failed."""
    UNKNOWN = "unknown"
    """A value this version of the SDK does not know."""

    @classmethod
    def _missing_(cls, value: object) -> "ExperimentStatus":
        """Read a value this version of the SDK does not know as `UNKNOWN`."""
        return cls.UNKNOWN

    def is_terminal(self) -> bool:
        """
        Return whether an experiment with this status has stopped changing.

        An experiment has stopped changing when it completed, failed, is a
        draft, was canceled or failed to delete. A status this version of the
        SDK does not know is not terminal.

        Returns
        -------
        bool
            Whether the experiment has stopped changing.

        Examples
        --------
        >>> from fico_sdk.decision import ExperimentStatus
        >>> ExperimentStatus.COMPLETED.is_terminal()
        True
        >>> ExperimentStatus.STARTED.is_terminal()
        False
        """
        return _core.experiment_status_is_terminal(self.value)
