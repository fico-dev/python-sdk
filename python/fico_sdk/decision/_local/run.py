"""The local run methods of `Local`, from the Rust SDK's `decision/local/run.rs`."""

import os
from pathlib import Path
from typing import Any

import pydantic_core

from fico_sdk import _core
from fico_sdk._convert import _json, _parse, _parse_any
from fico_sdk.decision._local._base import _LocalBase
from fico_sdk.decision._types.polling import PollingOptions
from fico_sdk.decision._types.run import (
    ContentFormat,
    Run,
    RunComparison,
    RunCreated,
    RunInformation,
    RunLog,
    RunResult,
    RunStatus,
)

__all__ = ["RunMixin"]


def _options(options: dict[str, str] | None) -> bytes:
    """Write a run's `options` for the bridge, with Rust's default, no options, for `None`."""
    return pydantic_core.to_json({} if options is None else options)


class RunMixin(_LocalBase):
    """The local run methods of `Local`."""

    def create_run(
        self,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
        input: dict[str, Any] | None = None,
        input_file: str | os.PathLike[str] | None = None,
        input_dir: str | os.PathLike[str] | None = None,
        content_format: ContentFormat | None = None,
        name: str | None = None,
        description: str | None = None,
        options: dict[str, str] | None = None,
    ) -> RunCreated:
        """
        Start a local run of a workspace.

        Returns as soon as the run is created. To wait for it, call
        `get_run` with `polling`.

        The input is checked first: exactly one of `input`, `input_file` and
        `input_dir` is set, a JSON input, given or read from the file, is an
        object and needs the `json` content format, and an input directory
        needs the `multi-file` one. Then a workspace that is not registered
        is registered, and the result's `workspace_registered` says so. The
        run starts out `queued`, with its input in its directory. A detached
        `Local` hands it to this package's executor, which keeps it going
        after this process exits; an attached one runs it in this process.

        A Python workspace runs with the `uv` that the `Local` was given,
        else `FICO_UV`, else the SDK's own: the first Python run in a FICO
        home downloads it (about 15 MB, `fico_sdk.uv.install`) before this
        returns.

        Parameters
        ----------
        workspace_id : str, optional
            ID of the workspace in the local registry. With `src`, the ID
            to register the workspace under if it is not registered yet.
        src : str or os.PathLike, optional
            Directory of the workspace, which holds its `workspace.yaml`.
            Set `workspace_id`, `src` or both.
        input : dict, optional
            Input of the run, as a JSON object, for a workspace with JSON
            input. Set exactly one of `input`, `input_file` and
            `input_dir`.
        input_file : str or os.PathLike, optional
            JSON file that holds the run's input, a JSON object, for a
            workspace with JSON input. For multi-file input, use
            `input_dir`.
        input_dir : str or os.PathLike, optional
            Directory whose files are the run's input, for a workspace with
            multi-file input. Links to files count as files; links to
            directories, broken links and special files are left out.
        content_format : ContentFormat, optional
            Format of the run's input: `json` for `input` and `input_file`,
            `multi-file` for `input_dir`. Defaults to the one in the
            workspace's manifest, which also sets the format of the output.
        name : str, optional
            Name of the run. Defaults to `local run <run ID>`.
        description : str, optional
            Description of the run. Defaults to when the run was created.
        options : dict of str to str, optional
            Options to run the workspace with, by name, e.g.
            `{"solve.duration": "10s"}`. No options when not set.

        Returns
        -------
        RunCreated
            The ID of the new run, and whether the workspace was registered
            for it.

        Raises
        ------
        InvalidError
            If neither `workspace_id` nor `src` is set, if the input breaks
            the rules above, or if the workspace can't be registered under
            `workspace_id`.
        NotFoundError
            If only `workspace_id` is set and no registered workspace has
            it.
        ManifestError
            If the workspace's manifest is invalid.
        IoError
            If the input file or directory can't be read, the run's
            directory can't be written, or the workspace or the executor
            can't be started.
        CommandError
            If the workspace can't be started.
        ConnectError, RequestTimeoutError, RequestError, StatusError
            If the first Python run in the FICO home downloads `uv`, and the
            download fails.
        ValueError
            If `content_format` is `ContentFormat.UNKNOWN`, which no run can
            have.

        See Also
        --------
        get_run : Get a local run, and wait for it to end.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> created = local.create_run(
        ...     src="routing",
        ...     input={"vehicles": 2},
        ...     options={"solve.duration": "10s"},
        ... )  # doctest: +SKIP
        >>> created.run_id  # doctest: +SKIP
        'local-3k9x0q2a'
        """
        return _parse(
            RunCreated,
            _core.local_create_run(
                self._inner,
                workspace_id,
                src,
                _json(input),
                input_file,
                input_dir,
                content_format,
                name,
                description,
                _options(options),
            ),
        )

    def get_run(
        self,
        run_id: str,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
        polling: PollingOptions | None = None,
        output_dir: str | os.PathLike[str] | None = None,
    ) -> RunResult:
        """
        Get a local run, including its output.

        With `polling`, waits until the run reaches a terminal state.
        Polling without `max_duration` or `max_tries` waits as long as the
        run does, and forever on a status this SDK does not know.

        The result has the run's metrics, an `error_log` when the run
        recorded an error, and, for a run that succeeded with JSON output,
        its output. The output files of a run that succeeded with
        multi-file output are copied into `output_dir`, if it is set; the
        result has no `output` then, and its output format says so.

        Every read of a run whose workspace has exited finalizes it first:
        the run gets its status, metrics, assets and visuals.

        Parameters
        ----------
        run_id : str
            ID of the local run.
        workspace_id : str, optional
            ID of the workspace in the local registry. Set `workspace_id`,
            `src` or both.
        src : str or os.PathLike, optional
            Directory of the workspace, which needs no registration.
        polling : PollingOptions, optional
            How to wait until the run reaches a terminal state. When `None`,
            returns the run as it is now.
        output_dir : str or os.PathLike, optional
            Directory to copy the run's output files into, for multi-file
            output. Files already there with the same names are overwritten.
            JSON output comes in the result instead.

        Returns
        -------
        RunResult
            The run's information and metadata, its output when it is JSON,
            and its error when it failed.

        Raises
        ------
        NotFoundError
            If the run does not exist, or only `workspace_id` is set and no
            registered workspace has it.
        InvalidError
            If neither `workspace_id` nor `src` is set, if `run_id` can't be
            a local run ID, if the run has an output format this SDK does
            not know, or if `output_dir` is inside the output.
        WaitError
            If `polling` runs out of time or tries.
        IoError
            If the run's files can't be read, hold invalid JSON or can't be
            copied.
        ManifestError
            If the workspace's manifest is invalid.

        See Also
        --------
        get_run_information : Get a local run without its output.

        Examples
        --------
        >>> from fico_sdk.decision import Local, PollingOptions
        >>> local = Local()
        >>> result = local.get_run(
        ...     run_id="local-3k9x0q2a",
        ...     src="routing",
        ...     polling=PollingOptions(max_duration=300),
        ... )  # doctest: +SKIP
        >>> result.metadata.status  # doctest: +SKIP
        <RunStatus.SUCCEEDED: 'succeeded'>
        """
        return _parse(
            RunResult,
            _core.local_get_run(self._inner, workspace_id, src, run_id, _json(polling), output_dir),
        )

    def get_run_information(
        self,
        run_id: str,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
    ) -> RunInformation:
        """
        Get a local run's information and metadata, without its output.

        The metadata has the run's metrics, unless they are not a JSON
        object.

        Parameters
        ----------
        run_id : str
            ID of the local run.
        workspace_id : str, optional
            ID of the workspace in the local registry. Set `workspace_id`,
            `src` or both.
        src : str or os.PathLike, optional
            Directory of the workspace, which needs no registration.

        Returns
        -------
        RunInformation
            The run's information and metadata.

        Raises
        ------
        NotFoundError
            If the run does not exist, or only `workspace_id` is set and no
            registered workspace has it.
        InvalidError
            If neither `workspace_id` nor `src` is set, or if `run_id` can't
            be a local run ID.
        IoError
            If the run's files can't be read or hold invalid JSON.
        ManifestError
            If the workspace's manifest is invalid.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> information = local.get_run_information(run_id="local-3k9x0q2a", src="routing")  # doctest: +SKIP
        >>> information.name  # doctest: +SKIP
        'local run local-3k9x0q2a'
        """
        return _parse(RunInformation, _core.local_get_run_information(self._inner, workspace_id, src, run_id))

    def get_run_input(
        self,
        run_id: str,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
        output_dir: str | os.PathLike[str] | None = None,
    ) -> Any:  # noqa: ANN401
        """
        Get the input of a local run.

        Returns `None` for multi-file input: its files are copied into
        `output_dir` instead. JSON input that was never written is `None`
        too.

        Parameters
        ----------
        run_id : str
            ID of the local run.
        workspace_id : str, optional
            ID of the workspace in the local registry. Set `workspace_id`,
            `src` or both.
        src : str or os.PathLike, optional
            Directory of the workspace, which needs no registration.
        output_dir : str or os.PathLike, optional
            Directory to copy the run's input files into, for multi-file
            input. Files already there with the same names are overwritten.

        Returns
        -------
        Any
            The run's JSON input, or `None` for multi-file input.

        Raises
        ------
        NotFoundError
            If the run does not exist, or only `workspace_id` is set and no
            registered workspace has it.
        InvalidError
            If neither `workspace_id` nor `src` is set, if `run_id` can't be
            a local run ID, if the input is multi-file and `output_dir` is
            not set or is inside the input, or if the run has an input
            format this SDK does not know.
        IoError
            If the run's files can't be read or copied.
        ManifestError
            If the workspace's manifest is invalid.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> local.get_run_input(run_id="local-3k9x0q2a", src="routing")  # doctest: +SKIP
        {'vehicles': 2}
        """
        return _parse_any(_core.local_get_run_input(self._inner, workspace_id, src, run_id, output_dir))

    def get_run_logs(
        self,
        run_id: str,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
        polling: PollingOptions | None = None,
    ) -> RunLog:
        """
        Get the logs of a local run: what its workspace wrote to stderr.

        With `polling`, waits until the run reaches a terminal state, with
        the same limits as `get_run`. A run that has written no logs has
        empty logs.

        Parameters
        ----------
        run_id : str
            ID of the local run.
        workspace_id : str, optional
            ID of the workspace in the local registry. Set `workspace_id`,
            `src` or both.
        src : str or os.PathLike, optional
            Directory of the workspace, which needs no registration.
        polling : PollingOptions, optional
            How to wait until the run reaches a terminal state. When `None`,
            returns the logs so far.

        Returns
        -------
        RunLog
            The run's logs.

        Raises
        ------
        NotFoundError
            If the run does not exist, or only `workspace_id` is set and no
            registered workspace has it.
        InvalidError
            If neither `workspace_id` nor `src` is set, or if `run_id` can't
            be a local run ID.
        WaitError
            If `polling` runs out of time or tries.
        IoError
            If the run's files can't be read.
        ManifestError
            If the workspace's manifest is invalid.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> logs = local.get_run_logs(run_id="local-3k9x0q2a", src="routing")  # doctest: +SKIP
        >>> logs.log.splitlines()  # doctest: +SKIP
        ['solving for 2 vehicles']
        """
        return _parse(RunLog, _core.local_get_run_logs(self._inner, workspace_id, src, run_id, _json(polling)))

    def list_runs(
        self,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
        status: RunStatus | None = None,
    ) -> list[Run]:
        """
        List the local runs of a workspace.

        The newest runs come first. A workspace without runs has none, and
        directories without a readable run are skipped. A run that can't be
        finalized is listed as its files have it. Each run has no metrics or
        options, and an empty `run_type`, `execution_class` and `runtime`.

        Parameters
        ----------
        workspace_id : str, optional
            ID of the workspace in the local registry. Set `workspace_id`,
            `src` or both.
        src : str or os.PathLike, optional
            Directory of the workspace, which needs no registration.
        status : RunStatus, optional
            Only runs with this status. Every run when not set.

        Returns
        -------
        list of Run
            The workspace's runs, newest first.

        Raises
        ------
        InvalidError
            If neither `workspace_id` nor `src` is set.
        NotFoundError
            If only `workspace_id` is set and no registered workspace has
            it.
        IoError
            If the runs directory can't be read.
        ManifestError
            If the workspace's manifest is invalid.
        ValueError
            If `status` is `RunStatus.UNKNOWN`, which no run has.

        Examples
        --------
        >>> from fico_sdk.decision import Local, RunStatus
        >>> local = Local()
        >>> runs = local.list_runs(src="routing", status=RunStatus.SUCCEEDED)  # doctest: +SKIP
        >>> [run.id for run in runs]  # doctest: +SKIP
        ['local-3k9x0q2a']
        """
        return _parse(list[Run], _core.local_list_runs(self._inner, workspace_id, src, status))

    def clone_run(
        self,
        run_id: str,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
        input: dict[str, Any] | None = None,
        input_file: str | os.PathLike[str] | None = None,
        input_dir: str | os.PathLike[str] | None = None,
        content_format: ContentFormat | None = None,
        name: str | None = None,
        description: str | None = None,
        options: dict[str, str] | None = None,
    ) -> RunCreated:
        """
        Start a local run with the input and configuration of an existing one.

        What the parameters set replaces the cloned run's: the input, its
        format, the name, the description and the options; an empty name,
        description or set of options counts as unset. Without an input,
        the run gets the cloned run's, from its directory. The new run
        records the cloned run's ID in `metadata.tracking.cloned_run_id`.
        Returns as soon as the run is created, as `create_run` does, and
        registers the workspace the same way.

        Parameters
        ----------
        run_id : str
            ID of the local run to clone.
        workspace_id : str, optional
            ID of the workspace in the local registry. With `src`, the ID
            to register the workspace under if it is not registered yet.
        src : str or os.PathLike, optional
            Directory of the workspace, which holds its `workspace.yaml`.
            Set `workspace_id`, `src` or both.
        input : dict, optional
            Input of the run, as a JSON object, for a workspace with JSON
            input. Set at most one of `input`, `input_file` and
            `input_dir`; with none, the run gets the cloned run's input.
        input_file : str or os.PathLike, optional
            JSON file that holds the run's input, a JSON object, for a
            workspace with JSON input. For multi-file input, use
            `input_dir`.
        input_dir : str or os.PathLike, optional
            Directory whose files are the run's input, for a workspace with
            multi-file input. Links to files count as files; links to
            directories, broken links and special files are left out.
        content_format : ContentFormat, optional
            Format of the run's input: `json` for `input` and `input_file`,
            `multi-file` for `input_dir`. Defaults to the format of the
            input given, or, without one, to the cloned run's, which also
            sets the format of the output.
        name : str, optional
            Name of the run, cut to 128 characters. Defaults to the cloned
            run's name, or its ID if it has none, followed by ` clone`.
        description : str, optional
            Description of the run, cut to 256 characters. Defaults to
            `Clone of ` and the cloned run's description, or its ID if it
            has none.
        options : dict of str to str, optional
            Options to run the workspace with, by name, e.g.
            `{"solve.duration": "10s"}`. Defaults to the cloned run's
            options.

        Returns
        -------
        RunCreated
            The ID of the new run, and whether the workspace was registered
            for it.

        Raises
        ------
        NotFoundError
            If the cloned run does not exist, or only `workspace_id` is set
            and no registered workspace has it.
        InvalidError
            If neither `workspace_id` nor `src` is set, if `run_id` can't be
            a local run ID, if more than one input is set, if the input does
            not fit the run's format as in `create_run`, if the cloned run
            has no input to reuse, or if the workspace can't be registered
            under `workspace_id`.
        ManifestError
            If the workspace's manifest is invalid.
        IoError
            If the input or the cloned run's files can't be read, the run's
            directory can't be written, or the workspace or the executor
            can't be started.
        CommandError
            If the workspace can't be started.
        ConnectError, RequestTimeoutError, RequestError, StatusError
            If the first Python run in the FICO home downloads `uv`, and the
            download fails.
        ValueError
            If `content_format` is `ContentFormat.UNKNOWN`, which no run can
            have.

        See Also
        --------
        compare_runs : Compare a clone with the run it cloned.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> created = local.clone_run(
        ...     run_id="local-3k9x0q2a",
        ...     src="routing",
        ...     input={"vehicles": 4},
        ... )  # doctest: +SKIP
        >>> created.workspace_registered  # doctest: +SKIP
        False
        """
        return _parse(
            RunCreated,
            _core.local_clone_run(
                self._inner,
                workspace_id,
                src,
                run_id,
                _json(input),
                input_file,
                input_dir,
                content_format,
                name,
                description,
                _options(options),
            ),
        )

    def compare_runs(
        self,
        run_ids: list[str],
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
    ) -> RunComparison:
        """
        Compare local runs field by field.

        It compares the runs' information fields but `metadata` and
        `console_url`; their metadata fields but metrics and options, with
        the format as `content_format`, the integration's and the
        tracking's fields on their own, the run type as its type and
        `status_v2` as `status`; their metrics, with decimals rounded to 5
        digits; and their options. Field names are the API's, and each field
        has the value of every run that has it, by run ID. `has_differences`
        says whether those values are not all equal as JSON, numbers
        compared by value. `metrics` and `options` are unset when no run has
        any.

        Parameters
        ----------
        run_ids : list of str
            IDs of the local runs to compare, from 1 to 20, each one once.
        workspace_id : str, optional
            ID of the workspace in the local registry. Set `workspace_id`,
            `src` or both.
        src : str or os.PathLike, optional
            Directory of the workspace, which needs no registration.

        Returns
        -------
        RunComparison
            The runs' fields, metrics and options, each with every run's
            value.

        Raises
        ------
        InvalidError
            If `run_ids` has fewer than 1 or more than 20 runs, the same run
            twice, or an ID that can't be a local run ID, or if neither
            `workspace_id` nor `src` is set.
        NotFoundError
            If a run does not exist, or only `workspace_id` is set and no
            registered workspace has it.
        IoError
            If a run's files can't be read or hold invalid JSON.
        ManifestError
            If the workspace's manifest is invalid.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> comparison = local.compare_runs(
        ...     run_ids=["local-3k9x0q2a", "local-7m2p4r8t"],
        ...     src="routing",
        ... )  # doctest: +SKIP
        >>> comparison.metrics["cost"].has_differences  # doctest: +SKIP
        True
        """
        return _parse(
            RunComparison,
            _core.local_compare_runs(self._inner, workspace_id, src, pydantic_core.to_json(run_ids)),
        )

    def get_run_visuals(
        self,
        run_id: str,
        workspace_id: str | None = None,
        src: str | os.PathLike[str] | None = None,
    ) -> list[Path]:
        """
        Get the HTML files that show a local run's visuals.

        Opening them is up to the caller, e.g. with `webbrowser.open`. The
        paths are absolute, in the run's `visuals/` directory, one per
        Plotly or GeoJSON visual in the run's assets, in their order.
        Finalizing a run renders its visuals; this renders them again, the
        same way, so that a rendering error comes back here. A run that has
        not ended has no visuals yet.

        Parameters
        ----------
        run_id : str
            ID of the local run.
        workspace_id : str, optional
            ID of the workspace in the local registry. Set `workspace_id`,
            `src` or both.
        src : str or os.PathLike, optional
            Directory of the workspace, which needs no registration.

        Returns
        -------
        list of Path
            The HTML file of each visual.

        Raises
        ------
        NotFoundError
            If the run does not exist, or only `workspace_id` is set and no
            registered workspace has it.
        InvalidError
            If neither `workspace_id` nor `src` is set, or if `run_id` can't
            be a local run ID.
        IoError
            If the run's files can't be read, its assets are not JSON, or
            the visuals can't be written.
        ManifestError
            If the workspace's manifest is invalid.

        Examples
        --------
        >>> from fico_sdk.decision import Local
        >>> local = Local()
        >>> paths = local.get_run_visuals(run_id="local-3k9x0q2a", src="routing")  # doctest: +SKIP
        >>> [path.name for path in paths]  # doctest: +SKIP
        ['cost.html']
        """
        return _parse(list[Path], _core.local_get_run_visuals(self._inner, workspace_id, src, run_id))
