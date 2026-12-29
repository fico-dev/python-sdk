"""The run methods of `Platform`, from the Rust SDK's `decision/platform/run.rs`."""

import os
from datetime import datetime
from typing import Any

import pydantic_core

from fico_sdk import _core
from fico_sdk._convert import _json, _parse, _parse_any
from fico_sdk.decision._platform._base import _PlatformBase
from fico_sdk.decision._types.polling import PollingOptions
from fico_sdk.decision._types.run import (
    ContentFormat,
    Run,
    RunComparison,
    RunConfiguration,
    RunCreated,
    RunInformation,
    RunLog,
    RunResult,
    RunStatus,
    TrackedRun,
)

__all__ = ["RunMixin"]


def _timestamp(value: datetime | str | None) -> str | None:
    """Return `value` as the text that the Rust SDK reads: a `datetime` in ISO 8601, a string as it is."""
    return value.isoformat() if isinstance(value, datetime) else value


def _options(options: dict[str, str] | None) -> bytes:
    """Return `options` as JSON bytes for the bridge, with the Rust default, an empty map, for `None`."""
    return pydantic_core.to_json(options or {})


class RunMixin(_PlatformBase):
    """The run methods of `Platform`."""

    def get_run(
        self,
        workspace_id: str,
        run_id: str,
        polling: PollingOptions | None = None,
        output_dir: str | os.PathLike[str] | None = None,
    ) -> RunResult:
        """
        Get a run, including its output.

        Reads the run's information, and its output once the run has
        succeeded: JSON output is returned inline, downloaded first when it
        is large, and multi-file output is unpacked into `output_dir`
        instead, with `output` left out. With `polling`, waits until the run
        reaches a final status first. A status this SDK does not know is not
        final, so polling then waits until a limit stops it.

        A failed run whose output is over the platform's inline limit, about
        5.8 MiB, has no `error_log`: `output` holds the `{"error_log_url": …}`
        link that the platform returns instead. With a console base URL (the
        `console_url` of `Platform`), `console_url` is the run's
        `run_console_url`; without one, it is what the platform sends.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.
        polling : PollingOptions, optional
            How to wait until the run reaches a final status. When `None`,
            makes one request and returns the run as it is now. With the
            defaults of `PollingOptions`, polling has no time or try limit.
        output_dir : str or os.PathLike, optional
            Directory to unpack a succeeded run's multi-file output into.
            Required for multi-file output. It is created only when files
            are downloaded, and files already there with the same names are
            overwritten.

        Returns
        -------
        RunResult
            The run's information and metadata, its output when it is JSON,
            and its error log when it failed.

        Raises
        ------
        InvalidError
            If the run has multi-file output and `output_dir` is not set.
        WaitError
            If `polling` runs out of time or tries before the run ends.
        IoError
            If the multi-file output can't be written into `output_dir`.
        StatusError
            If the platform answers with an error status, e.g. 404 for a
            run that does not exist. See `Platform` for the errors that
            every method raises.

        See Also
        --------
        follow_run_logs : Hand over a run's logs while it runs.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> result = platform.get_run(
        ...     workspace_id="routing",
        ...     run_id="run-123",
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        >>> result.metadata.status  # doctest: +SKIP
        <RunStatus.SUCCEEDED: 'succeeded'>
        """
        return _parse(
            RunResult,
            _core.platform_get_run(self._inner, workspace_id, run_id, _json(polling), output_dir),
        )

    def get_run_information(self, workspace_id: str, run_id: str) -> RunInformation:
        """
        Get a run's information and metadata, without its output.

        With a console base URL (the `console_url` of `Platform`),
        `console_url` is the run's `run_console_url`; without one, it is
        what the platform sends.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.

        Returns
        -------
        RunInformation
            The run's information and metadata.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            run does not exist. See `Platform` for the errors that every
            method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> information = platform.get_run_information(workspace_id="routing", run_id="run-123")  # doctest: +SKIP
        >>> information.metadata.status  # doctest: +SKIP
        <RunStatus.RUNNING: 'running'>
        """
        return _parse(RunInformation, _core.platform_get_run_information(self._inner, workspace_id, run_id))

    def get_run_input(
        self,
        workspace_id: str,
        run_id: str,
        output_dir: str | os.PathLike[str] | None = None,
    ) -> Any:  # noqa: ANN401
        """
        Get the input of a run.

        JSON input is returned, downloaded first when it is large.
        Multi-file input is downloaded into `output_dir` instead, and `None`
        is returned.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.
        output_dir : str or os.PathLike, optional
            Directory to download multi-file input into. Required for
            multi-file input. It is created only when files are downloaded,
            and files already there with the same names are overwritten.

        Returns
        -------
        Any
            The run's JSON input, or `None` for multi-file input.

        Raises
        ------
        InvalidError
            If the run's input is multi-file and `output_dir` is not set.
        IoError
            If the multi-file input can't be written into `output_dir`.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.get_run_input(workspace_id="routing", run_id="run-123")  # doctest: +SKIP
        {'stops': [{'id': 'A'}]}
        """
        return _parse_any(_core.platform_get_run_input(self._inner, workspace_id, run_id, output_dir))

    def get_run_logs(self, workspace_id: str, run_id: str, polling: PollingOptions | None = None) -> RunLog:
        """
        Get the logs of a run.

        The platform has the logs once the run reaches a final status, and
        rejects the request with a 400 before. With `polling`, waits until
        the run gets there. A status this SDK does not know is not final, so
        polling then waits until a limit stops it. Logs over the platform's
        inline limit, about 5.8 MiB, get a 400 too: the platform only serves
        them as a download, which this method does not fetch.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.
        polling : PollingOptions, optional
            How to wait until the run reaches a final status. When `None`,
            the run must have finished. With the defaults of
            `PollingOptions`, polling has no time or try limit.

        Returns
        -------
        RunLog
            The run's logs.

        Raises
        ------
        WaitError
            If `polling` runs out of time or tries before the run ends.
        StatusError
            If the platform answers with an error status, e.g. 400 while the
            run is queued or running. See `Platform` for the errors that
            every method raises.

        See Also
        --------
        follow_run_logs : Hand over a run's logs while it runs.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> logs = platform.get_run_logs(
        ...     workspace_id="routing",
        ...     run_id="run-123",
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        >>> print(logs.log)  # doctest: +SKIP
        solving
        done
        """
        return _parse(RunLog, _core.platform_get_run_logs(self._inner, workspace_id, run_id, _json(polling)))

    def list_runs(
        self,
        workspace_id: str,
        status: RunStatus | None = None,
        limit: int | None = None,
        start_time: datetime | str | None = None,
        end_time: datetime | str | None = None,
        include_experiment_runs: bool | None = None,
        include_shadow_runs: bool | None = None,
        include_ensemble_runs: bool | None = None,
    ) -> list[Run]:
        """
        List the runs of a workspace.

        Reads the pages of the list until it has `limit` runs, or every
        page. The platform lists the newest runs first, those of the past
        year by default, and leaves out the runs of experiments, of shadow
        tests' candidates and of ensemble runs' children unless the
        `include_*` parameters ask for them. `status` keeps only the runs
        with that status, which the Rust SDK filters, since the platform
        does not. An empty `start_time` or `end_time` counts as unset.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        status : RunStatus, optional
            Lists only the runs with this status. Runs of every status when
            `None`.
        limit : int, optional
            Most runs to list, at least 1. No limit when `None`.
        start_time : datetime or str, optional
            Lists only the runs created at or after this time: a `datetime`
            with a time zone, or an RFC 3339 timestamp. Defaults to a year
            before `end_time`.
        end_time : datetime or str, optional
            Lists only the runs created before this time: a `datetime` with
            a time zone, or an RFC 3339 timestamp. Defaults to now.
        include_experiment_runs : bool, optional
            Whether to list the runs of experiments too, such as those of an
            acceptance or a scenario test. The platform's default is
            `False` (API: `include_exp_runs`).
        include_shadow_runs : bool, optional
            Whether to list the runs that a shadow test made on its
            candidates too. The platform's default is `False` (API:
            `include_shad_runs`).
        include_ensemble_runs : bool, optional
            Whether to list the child runs of ensemble runs too. The
            platform's default is `False` (API: `include_ens_runs`).

        Returns
        -------
        list of Run
            The runs, newest first.

        Raises
        ------
        InvalidError
            Before any request, if `limit` is 0, or if `start_time` or
            `end_time` is not an RFC 3339 timestamp (a `datetime` without a
            time zone included).
        ValueError
            If `status` is `RunStatus.UNKNOWN`, or `limit` is negative,
            which the bridge can't read.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, RunStatus
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> runs = platform.list_runs(
        ...     workspace_id="routing",
        ...     status=RunStatus.FAILED,
        ...     limit=10,
        ... )  # doctest: +SKIP
        >>> [run.run_id for run in runs]  # doctest: +SKIP
        ['run-123', 'run-122']
        """
        return _parse(
            list[Run],
            _core.platform_list_runs(
                self._inner,
                workspace_id,
                status,
                limit,
                _timestamp(start_time),
                _timestamp(end_time),
                include_experiment_runs,
                include_shadow_runs,
                include_ensemble_runs,
            ),
        )

    def update_run(
        self,
        workspace_id: str,
        run_id: str,
        name: str | None = None,
        description: str | None = None,
    ) -> RunInformation:
        """
        Update a run's name and description.

        Fields left unset keep their values. An empty string counts as set.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.
        name : str, optional
            New name of the run.
        description : str, optional
            New description of the run.

        Returns
        -------
        RunInformation
            The updated run's information.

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
        >>> information = platform.update_run(
        ...     workspace_id="routing",
        ...     run_id="run-123",
        ...     name="Monday",
        ... )  # doctest: +SKIP
        >>> information.name  # doctest: +SKIP
        'Monday'
        """
        return _parse(
            RunInformation,
            _core.platform_update_run(self._inner, workspace_id, run_id, name, description),
        )

    def cancel_run(self, workspace_id: str, run_id: str) -> None:
        """
        Cancel a run.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.

        Raises
        ------
        StatusError
            If the platform answers with an error status, e.g. for a run
            that already finished. See `Platform` for the errors that every
            method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.cancel_run(workspace_id="routing", run_id="run-123")  # doctest: +SKIP
        """
        _core.platform_cancel_run(self._inner, workspace_id, run_id)

    def delete_run(self, workspace_id: str, run_id: str, polling: PollingOptions | None = None) -> None:
        """
        Delete a run.

        The platform deletes an ensemble run, and its child runs, in the
        background: with `polling`, this waits until a GET of the run is a
        404. Other runs are gone once the delete returns.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run.
        polling : PollingOptions, optional
            How to poll until the run is gone. When `None`, returns once the
            platform accepts the delete. With the defaults of
            `PollingOptions`, polling has no time or try limit.

        Raises
        ------
        WaitError
            If `polling` runs out of time or tries.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> platform.delete_run(
        ...     workspace_id="routing",
        ...     run_id="run-123",
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        """
        _core.platform_delete_run(self._inner, workspace_id, run_id, _json(polling))

    def create_run(
        self,
        workspace_id: str,
        input: dict[str, Any] | None = None,
        input_file: str | os.PathLike[str] | None = None,
        input_dir: str | os.PathLike[str] | None = None,
        managed_input_id: str | None = None,
        upload_id: str | None = None,
        instance_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        options: dict[str, str] | None = None,
        configuration: RunConfiguration | None = None,
    ) -> RunCreated:
        """
        Start a run.

        Set exactly one input: `input`, `input_file`, `input_dir`,
        `managed_input_id` or `upload_id`. Returns as soon as the run is
        created; to wait for it, call `get_run` with `polling`.

        An `input` over 5 MiB, an `input_file` and an `input_dir` are
        uploaded first, through `create_upload` and a presigned PUT whose
        read limit grows with the upload's size, as `upload_data` says. For
        a `managed_input_id`, the managed input is read first, for its
        format. For the instance `default`, the workspace is read first, for
        its default instance.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        input : dict[str, Any], optional
            Input of the run, as a JSON object, for a workspace with JSON
            input. Uploaded first when it is over 5 MiB.
        input_file : str or os.PathLike, optional
            File whose contents are the run's input: a JSON file, or a
            tar.gz of input files for a workspace with multi-file input.
            Uploaded as it is.
        input_dir : str or os.PathLike, optional
            Directory whose files are the run's input, for workspaces that
            read several files. Uploaded as a tar.gz.
        managed_input_id : str, optional
            ID of the managed input to run on.
        upload_id : str, optional
            ID of an upload whose data is the run's input, once uploaded.
        instance_id : str, optional
            ID of the instance to run in. Defaults to the workspace's
            default instance, which `default` names too. Ensemble runs take
            no instance: their definition sets one per run group.
        name : str, optional
            Name of the run.
        description : str, optional
            Description of the run.
        options : dict[str, str], optional
            Options to run the workspace with, by name, e.g.
            `{"solve.duration": "10s"}`. When `None`, the run gets none.
        configuration : RunConfiguration, optional
            Configuration of the run. When it sets no format, the format
            follows the input: `multi-file` for a directory or a tar.gz, the
            managed input's own format, and `json` for JSON. For an
            `upload_id`, the platform takes the instance's or the build's.
            An ensemble run needs `run_type.definition_id`, and a definition
            ID with no run type makes an ensemble run.

        Returns
        -------
        RunCreated
            The ID of the new run.

        Raises
        ------
        InvalidError
            Before any request, if not exactly one input is set, `input_file`
            is neither JSON nor a tar.gz, `input_dir` is not a directory,
            the queuing priority is not between 1 and 9, `integration_id` is
            set with an execution class other than `integration`, an
            ensemble run has no definition ID, another kind of run has one,
            or the run type or a format of `configuration` is `UNKNOWN`.
        IoError
            If `input_file` or `input_dir` can't be read.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, PollingOptions
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> created = platform.create_run(
        ...     workspace_id="routing",
        ...     input={"stops": [{"id": "A"}, {"id": "B"}]},
        ...     options={"solve.duration": "10s"},
        ... )  # doctest: +SKIP
        >>> result = platform.get_run(
        ...     workspace_id="routing",
        ...     run_id=created.run_id,
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        """
        return _parse(
            RunCreated,
            _core.platform_create_run(
                self._inner,
                workspace_id,
                _json(input),
                input_file,
                input_dir,
                managed_input_id,
                upload_id,
                instance_id,
                name,
                description,
                _options(options),
                _json(configuration),
            ),
        )

    def clone_run(
        self,
        workspace_id: str,
        run_id: str,
        input: dict[str, Any] | None = None,
        input_file: str | os.PathLike[str] | None = None,
        input_dir: str | os.PathLike[str] | None = None,
        managed_input_id: str | None = None,
        upload_id: str | None = None,
        instance_id: str | None = None,
        name: str | None = None,
        description: str | None = None,
        options: dict[str, str] | None = None,
        configuration: RunConfiguration | None = None,
    ) -> RunCreated:
        """
        Start a run with the input and configuration of an existing run.

        Each parameter that is set replaces the cloned run's, read with
        `get_run_information`, and empty values count as unset: the input,
        the instance, the name and description, the options, and each field
        of the configuration on its own. Set at most one input: `input`,
        `input_file`, `input_dir`, `managed_input_id` or `upload_id`. The
        new run records the cloned run's ID in its `tracking.cloned_run_id`.
        Returns as soon as the run is created, as `create_run` does.

        Without an input, the clone runs on the cloned run's managed input,
        if it had one. Otherwise its input is read: JSON of up to 5 MiB is
        sent inline, and larger or multi-file input is downloaded from a
        presigned URL and uploaded again as it is. A new input is read and
        uploaded as `create_run` does, replaces the cloned run's managed
        input, and an `upload_id` skips reading the cloned run's input. The
        instance `default` is resolved as `create_run` does.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_id : str
            ID of the run to clone.
        input : dict[str, Any], optional
            Input of the run, as a JSON object, for a workspace with JSON
            input. Uploaded first when it is over 5 MiB.
        input_file : str or os.PathLike, optional
            File whose contents are the run's input: a JSON file, or a
            tar.gz of input files for a workspace with multi-file input.
            Uploaded as it is.
        input_dir : str or os.PathLike, optional
            Directory whose files are the run's input, for workspaces that
            read several files. Uploaded as a tar.gz.
        managed_input_id : str, optional
            ID of the managed input to run on.
        upload_id : str, optional
            ID of an upload whose data is the run's input, once uploaded.
        instance_id : str, optional
            ID of the instance to run in. Defaults to the cloned run's.
            `default` names the workspace's default instance. Ensemble runs
            take no instance: their definition sets one per run group.
        name : str, optional
            Name of the run, cut to 128 characters. Defaults to the cloned
            run's name, or its ID if it has none, followed by ` clone`.
        description : str, optional
            Description of the run, cut to 256 characters. Defaults to
            `Clone of ` and the cloned run's description, or its ID if it
            has none.
        options : dict[str, str], optional
            Options to run the workspace with, by name, e.g.
            `{"solve.duration": "10s"}`. Defaults to the cloned run's
            options.
        configuration : RunConfiguration, optional
            Configuration of the run. Each field it sets replaces the cloned
            run's: `queuing.priority` and `queuing.disabled` each on its own,
            and `run_type` as a whole. The other fields are the cloned
            run's, except what the platform sets itself: the run type and
            execution class of a tracked run, and the run type of an
            ensemble child. Without a format here, the format follows a new
            input as it does for a new run, and is otherwise the cloned
            run's. An ensemble run needs `run_type.definition_id`, and a
            definition ID with no run type makes an ensemble run.

        Returns
        -------
        RunCreated
            The ID of the new run.

        Raises
        ------
        InvalidError
            Before any request, if more than one input is set or the
            configuration is not valid, both as for `create_run`.
        IoError
            If `input_file` or `input_dir` can't be read.
        StatusError
            If the platform answers with an error status, e.g. 404 if the
            run to clone does not exist. See `Platform` for the errors that
            every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> created = platform.clone_run(
        ...     workspace_id="routing",
        ...     run_id="run-123",
        ...     options={"solve.duration": "30s"},
        ... )  # doctest: +SKIP
        >>> created.run_id  # doctest: +SKIP
        'run-124'
        """
        return _parse(
            RunCreated,
            _core.platform_clone_run(
                self._inner,
                workspace_id,
                run_id,
                _json(input),
                input_file,
                input_dir,
                managed_input_id,
                upload_id,
                instance_id,
                name,
                description,
                _options(options),
                _json(configuration),
            ),
        )

    def compare_runs(self, workspace_id: str, run_ids: list[str]) -> RunComparison:
        """
        Compare runs field by field.

        Reads each run's information with `get_run_information`, in order,
        and compares them: the runs' information fields but `metadata` and
        `console_url`; their metadata fields but metrics and options, with
        the format as `content_format`, the integration's and the tracking's
        fields on their own, the run type as its type and `status_v2` as
        `status`; their metrics, out of a lone `metrics` key that wraps
        them, with decimals rounded to 5 digits; and their active options.
        Field names are the API's, and each field has the value of every run
        that has it, by run ID. `has_differences` says whether those values
        are not all equal as JSON, numbers compared by value. `metrics` and
        `options` are unset when no run has any.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        run_ids : list[str]
            IDs of the runs to compare, from 1 to 20, each one once.

        Returns
        -------
        RunComparison
            The runs' fields, side by side.

        Raises
        ------
        InvalidError
            Before any request, if `run_ids` has fewer than 1 or more than
            20 runs, or the same run twice.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> comparison = platform.compare_runs(
        ...     workspace_id="routing",
        ...     run_ids=["run-123", "run-124"],
        ... )  # doctest: +SKIP
        >>> comparison.metrics["cost"].has_differences  # doctest: +SKIP
        True
        """
        return _parse(
            RunComparison,
            _core.platform_compare_runs(self._inner, workspace_id, pydantic_core.to_json(run_ids)),
        )

    def track_run(
        self,
        workspace_id: str,
        tracked_run: TrackedRun,
        instance_id: str | None = None,
        content_format: ContentFormat | None = None,
    ) -> RunCreated:
        """
        Record a run that ran outside the platform.

        Uploads each part of the run through `create_upload` and a presigned
        PUT whose read limit grows with the part's size, as `upload_data`
        says, in this order: the input, the output, the logs, the metrics
        and the assets, wrapped as `{"assets": […]}`. Then records the run
        with an `external` run type, the content format for the input and
        the output, and the uploads' IDs. Directories are uploaded as a
        tar.gz. Every file is read, and every directory packed, before any
        request.

        The instance defaults to `latest`, and `default` is resolved before
        the uploads, as `create_run` does.

        Parameters
        ----------
        workspace_id : str
            ID of the workspace.
        tracked_run : TrackedRun
            The run to record: its status, input, output, logs, metrics and
            assets.
        instance_id : str, optional
            ID of the instance to record the run in. Defaults to `latest`.
            `default` names the workspace's default instance; for a
            workspace without one, the platform records the run in its
            reserved `devint`, which needs no push.
        content_format : ContentFormat, optional
            Format of the run's input and output: `json`, or `multi-file`
            for input and output directories. Defaults to `multi-file` when
            the input is a directory, and to `json` otherwise.

        Returns
        -------
        RunCreated
            The ID of the new run.

        Raises
        ------
        InvalidError
            Before any request, if `tracked_run` does not set exactly one
            input, sets more than one output or more than one source of
            logs, or sets neither an output nor logs, which the platform
            needs; if it has an error message but did not fail; if `input`
            is not a JSON object, a file is not a file or does not hold what
            it should, or a directory is not one; or if the content format
            does not fit the input and output.
        ValueError
            If `content_format` is `ContentFormat.UNKNOWN`, which no request
            takes.
        IoError
            If a file or directory of `tracked_run` can't be read.
        StatusError
            If the platform answers with an error status. See `Platform`
            for the errors that every method raises.

        Examples
        --------
        >>> from fico_sdk.decision import Platform, TrackedRun, TrackedRunStatus
        >>> platform = Platform.from_profile()  # doctest: +SKIP
        >>> created = platform.track_run(
        ...     workspace_id="routing",
        ...     tracked_run=TrackedRun(
        ...         status=TrackedRunStatus.SUCCEEDED,
        ...         input={"stops": [{"id": "A"}]},
        ...         output={"routes": []},
        ...         duration=5000,
        ...     ),
        ... )  # doctest: +SKIP
        >>> created.run_id  # doctest: +SKIP
        'run-125'
        """
        return _parse(
            RunCreated,
            _core.platform_track_run(
                self._inner,
                workspace_id,
                tracked_run.model_dump_json(by_alias=True, exclude_none=True).encode(),
                instance_id,
                content_format,
            ),
        )
