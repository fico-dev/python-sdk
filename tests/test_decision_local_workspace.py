import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import (
    ContentFormat,
    LocalWorkspace,
    LocalWorkspaceRef,
    RunAlreadySynced,
    RunSkipped,
    RunSynced,
)
from fico_sdk.errors import InvalidError, IoError, ManifestError, NotFoundError, StatusError
from mock_server import MockServer, Response, serve
from support import local, local_run_dir, platform, write_local_run, write_workspace

SAMPLES = Path(__file__).parent / "drift" / "samples"

MULTI_FILE_MANIFEST = "files: [main.py]\nconfiguration:\n  content:\n    format: multi-file\n"
"""The manifest of a workspace with multi-file input and output."""


def samples(type_name: str) -> list[dict[str, Any]]:
    """Return the drift samples of the Rust type `type_name`: the JSON that the Rust SDK emits."""
    values: list[dict[str, Any]] = json.loads((SAMPLES / "local_workspace.json").read_text(encoding="utf-8"))[type_name]
    return values


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    """A JSON workspace directory, `routing`, outside the FICO home."""
    return write_workspace(tmp_path / "routing")


@pytest.fixture
def bucket() -> Iterator[MockServer]:
    """A mock server that takes presigned uploads."""
    with serve() as server:
        server.default(Response(200))
        yield server


def registry(home: Path) -> dict[str, Any]:
    """Return the local registry file of `home`, as JSON."""
    value: dict[str, Any] = json.loads((home / "decision" / "registry.json").read_text(encoding="utf-8"))
    return value


def information(src: Path, run_id: str) -> dict[str, Any]:
    """Return the information file of the local run `run_id` of the workspace in `src`, as JSON."""
    path = local_run_dir(src, run_id) / f"{run_id}.json"
    value: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return value


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def track_responses(bucket: MockServer, runs: int, uploads: int = 3) -> list[Response]:
    """Return the platform's answers to tracking `runs` runs with `uploads` uploads each, made `run-<i>`."""
    responses: list[Response] = []
    n = 0
    for i in range(runs):
        for _ in range(uploads):
            url = f"{bucket.url}/uploads/{n}?X-Amz-Signature=abc"
            responses.append(Response.json({"upload_id": f"upload-{n}", "upload_url": url}))
            n += 1
        responses.append(Response.json({"run_id": f"run-{i}"}, status=202))
    return responses


def test_register_workspace_sends_every_parameter(home: Path, workspace: Path) -> None:
    registered = local(home).register_workspace(
        src=workspace,
        workspace_id="routing",
        description="Plans delivery routes.",
    )

    assert isinstance(registered, LocalWorkspace)
    assert registered.workspace_id == "routing"
    assert registered.src.is_absolute()
    assert registered.src.samefile(workspace)
    assert registered.content_format == ContentFormat.JSON
    assert registered.description == "Plans delivery routes."
    assert registered.created_at == registered.updated_at
    assert registered.created_at.utcoffset() is not None
    # The registry holds the entry as the Rust SDK writes it.
    entries = registry(home)["workspaces"]
    assert [entry["workspace_id"] for entry in entries] == ["routing"]
    assert LocalWorkspace.from_dict(entries[0]) == registered


def test_register_workspace_generates_an_id_and_keeps_an_existing_entry(home: Path, workspace: Path) -> None:
    sdk = local(home)
    registered = sdk.register_workspace(src=workspace)

    assert registered.workspace_id.startswith("local-workspace")
    assert registered.description is None
    # A directory that is already registered keeps its entry.
    assert sdk.register_workspace(src=str(workspace)) == registered
    assert len(sdk.list_workspaces()) == 1


def test_register_workspace_reads_the_content_format(home: Path, tmp_path: Path) -> None:
    src = write_workspace(tmp_path / "knapsack", MULTI_FILE_MANIFEST)

    assert local(home).register_workspace(src=src).content_format == ContentFormat.MULTI_FILE


def test_register_workspace_rejects_a_directory_under_another_id(home: Path, workspace: Path) -> None:
    sdk = local(home)
    sdk.register_workspace(src=workspace, workspace_id="routing")

    with pytest.raises(InvalidError, match="already registered as local workspace `routing`"):
        sdk.register_workspace(src=workspace, workspace_id="trucks")


def test_register_workspace_rejects_a_taken_id(home: Path, workspace: Path, tmp_path: Path) -> None:
    sdk = local(home)
    sdk.register_workspace(src=workspace, workspace_id="routing")
    other = write_workspace(tmp_path / "other")

    with pytest.raises(InvalidError, match="`routing` is already registered"):
        sdk.register_workspace(src=other, workspace_id="routing")


def test_register_workspace_raises_for_a_directory_without_a_manifest(home: Path, tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    empty.mkdir()

    with pytest.raises(IoError):
        local(home).register_workspace(src=empty)
    assert local(home).list_workspaces() == []


def test_register_workspace_raises_for_an_invalid_manifest(home: Path, tmp_path: Path) -> None:
    src = write_workspace(tmp_path / "broken", "files: [main.py]\nconfiguration:\n  content:\n    format: xml\n")

    with pytest.raises(ManifestError):
        local(home).register_workspace(src=src)


def test_get_workspace_by_id_by_src_and_by_both(home: Path, workspace: Path) -> None:
    sdk = local(home)
    registered = sdk.register_workspace(src=workspace, workspace_id="routing")

    assert sdk.get_workspace(workspace_id="routing") == registered
    assert sdk.get_workspace(src=workspace) == registered
    assert sdk.get_workspace(workspace_id="routing", src=workspace) == registered


def test_get_workspace_reads_the_manifest_again(home: Path, workspace: Path) -> None:
    sdk = local(home)
    sdk.register_workspace(src=workspace, workspace_id="routing")
    write_workspace(workspace, MULTI_FILE_MANIFEST)

    assert sdk.get_workspace(workspace_id="routing").content_format == ContentFormat.MULTI_FILE
    # The list reads the registry only.
    assert sdk.list_workspaces()[0].content_format == ContentFormat.JSON


def test_get_workspace_raises_when_nothing_matches(home: Path, workspace: Path, tmp_path: Path) -> None:
    sdk = local(home)
    sdk.register_workspace(src=workspace, workspace_id="routing")

    with pytest.raises(NotFoundError) as error:
        sdk.get_workspace(workspace_id="trucks")
    assert (error.value.kind, error.value.id) == ("local workspace", "trucks")
    # With both, both must match.
    with pytest.raises(NotFoundError):
        sdk.get_workspace(workspace_id="routing", src=tmp_path)


def test_get_workspace_raises_when_its_directory_is_gone(home: Path, workspace: Path) -> None:
    sdk = local(home)
    sdk.register_workspace(src=workspace, workspace_id="routing")
    (workspace / "workspace.yaml").unlink()

    with pytest.raises(IoError):
        sdk.get_workspace(workspace_id="routing")


def test_list_workspaces_lists_them_in_the_order_they_were_registered(
    home: Path, workspace: Path, tmp_path: Path
) -> None:
    sdk = local(home)
    assert sdk.list_workspaces() == []
    assert not (home / "decision" / "registry.json").exists()

    first = sdk.register_workspace(src=workspace, workspace_id="routing")
    second = sdk.register_workspace(src=write_workspace(tmp_path / "scheduling"), workspace_id="scheduling")

    assert sdk.list_workspaces() == [first, second]


def test_workspace_registered(home: Path, workspace: Path, tmp_path: Path) -> None:
    sdk = local(home)
    assert not sdk.workspace_registered(workspace_id="routing")
    assert not sdk.workspace_registered(src=workspace)

    sdk.register_workspace(src=workspace, workspace_id="routing")

    assert sdk.workspace_registered(workspace_id="routing")
    assert sdk.workspace_registered(src=workspace)
    assert sdk.workspace_registered(workspace_id="routing", src=workspace)
    assert not sdk.workspace_registered(workspace_id="routing", src=tmp_path)
    assert not sdk.workspace_registered(workspace_id="trucks")


def test_update_workspace_sends_every_parameter(home: Path, workspace: Path) -> None:
    sdk = local(home)
    registered = sdk.register_workspace(src=workspace, workspace_id="routing")

    updated = sdk.update_workspace(
        workspace_id="routing",
        src=workspace,
        description="Plans delivery routes with time windows.",
        new_workspace_id="routing-tw",
    )

    assert updated.workspace_id == "routing-tw"
    assert updated.description == "Plans delivery routes with time windows."
    assert updated.src == registered.src
    assert updated.created_at == registered.created_at
    assert updated.updated_at >= registered.updated_at
    assert sdk.get_workspace(workspace_id="routing-tw") == updated
    assert not sdk.workspace_registered(workspace_id="routing")


def test_update_workspace_keeps_the_fields_it_does_not_set(home: Path, workspace: Path) -> None:
    sdk = local(home)
    sdk.register_workspace(src=workspace, workspace_id="routing", description="Plans delivery routes.")

    updated = sdk.update_workspace(src=workspace, new_workspace_id="routes")

    assert (updated.workspace_id, updated.description) == ("routes", "Plans delivery routes.")


def test_update_workspace_registers_a_new_src(home: Path, workspace: Path) -> None:
    sdk = local(home)

    updated = sdk.update_workspace(workspace_id="routing", src=workspace, description="Plans delivery routes.")

    assert (updated.workspace_id, updated.description) == ("routing", "Plans delivery routes.")
    assert sdk.list_workspaces() == [updated]


def test_update_workspace_rejects_an_update_of_nothing(home: Path, workspace: Path) -> None:
    sdk = local(home)
    sdk.register_workspace(src=workspace, workspace_id="routing")

    with pytest.raises(InvalidError, match="set `description` or `new_workspace_id`"):
        sdk.update_workspace(workspace_id="routing")
    with pytest.raises(InvalidError, match="`new_workspace_id` must not be empty"):
        sdk.update_workspace(workspace_id="routing", new_workspace_id="")


def test_update_workspace_raises_for_an_unknown_id_without_src(home: Path) -> None:
    with pytest.raises(NotFoundError):
        local(home).update_workspace(workspace_id="routing", description="Plans delivery routes.")


def test_delete_workspace_keeps_its_files(home: Path, workspace: Path) -> None:
    sdk = local(home)
    sdk.register_workspace(src=workspace, workspace_id="routing")

    sdk.delete_workspace(src=workspace)

    assert not sdk.workspace_registered(workspace_id="routing")
    assert sdk.list_workspaces() == []
    assert (workspace / "workspace.yaml").exists()


def test_delete_workspace_by_id(home: Path, workspace: Path) -> None:
    sdk = local(home)
    sdk.register_workspace(src=workspace, workspace_id="routing")

    sdk.delete_workspace(workspace_id="routing")

    assert sdk.list_workspaces() == []
    with pytest.raises(NotFoundError):
        sdk.delete_workspace(workspace_id="routing")


@pytest.mark.parametrize(
    "call",
    [
        lambda sdk: sdk.get_workspace(),
        lambda sdk: sdk.delete_workspace(),
        lambda sdk: sdk.workspace_registered(),
        lambda sdk: sdk.update_workspace(description="Plans delivery routes."),
        lambda sdk: sdk.get_workspace(workspace_id="", src=""),
    ],
    ids=["get", "delete", "registered", "update", "empty"],
)
def test_a_workspace_needs_an_id_or_a_src(home: Path, call: Any) -> None:  # noqa: ANN401
    with pytest.raises(InvalidError, match="set `workspace_id` or `src`"):
        call(local(home))


def test_register_workspace_rejects_an_empty_src(home: Path) -> None:
    with pytest.raises(InvalidError, match="`src` must not be empty"):
        local(home).register_workspace(src="")


def test_a_relative_src_is_resolved_against_the_current_directory(
    home: Path, workspace: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(workspace.parent)
    sdk = local(home)

    registered = sdk.register_workspace(src="routing", workspace_id="routing")

    assert registered.src.samefile(workspace)
    assert sdk.get_workspace(src=os.path.join(".", "routing")) == registered


def test_sync_workspace_syncs_the_runs_that_ended(
    server: MockServer, bucket: MockServer, home: Path, workspace: Path
) -> None:
    # Written out of order, to check that the oldest run is synced first.
    write_local_run(workspace, "local-failed", status="failed", created_at="2026-10-13T15:00:02.123456Z")
    write_local_run(workspace, "local-done", created_at="2026-10-13T15:00:01.123456Z", logs="solving local-done\n")
    write_local_run(workspace, "local-running", status="running", created_at="2026-10-13T15:00:03.123456Z")
    server.respond(
        Response.json({"id": "routing-cloud", "default_instance": "production"}),
        *track_responses(bucket, runs=1),
    )
    # The failed run uploads its input and logs: answered after the succeeded run's.
    server.respond(
        Response.json({"upload_id": "upload-3", "upload_url": f"{bucket.url}/uploads/3?X-Amz-Signature=abc"}),
        Response.json({"upload_id": "upload-4", "upload_url": f"{bucket.url}/uploads/4?X-Amz-Signature=abc"}),
        Response.json({"run_id": "run-1"}, status=202),
    )

    result = local(home).sync_workspace(
        platform=platform(server),
        platform_workspace_id="routing-cloud",
        src=workspace,
    )

    # Not registered before: a `src` registers it.
    assert result.workspace_registered
    assert local(home).workspace_registered(src=workspace)
    assert [run.run_id for run in result.runs] == ["local-done", "local-failed", "local-running"]
    done, failed, running = result.runs
    assert isinstance(done, RunSynced)
    assert (done.synced_run.run_id, done.synced_run.workspace_id) == ("run-0", "routing-cloud")
    assert done.synced_run.instance_id is None
    assert isinstance(failed, RunSynced)
    assert failed.synced_run.run_id == "run-1"
    assert isinstance(running, RunSkipped)
    assert "has not ended" in running.reason

    assert calls(server) == [
        # Once, for the default instance, before the first run.
        "GET /v1/applications/routing-cloud",
        "POST /v1/applications/routing-cloud/runs/uploadurl",
        "POST /v1/applications/routing-cloud/runs/uploadurl",
        "POST /v1/applications/routing-cloud/runs/uploadurl",
        "POST /v1/applications/routing-cloud/runs",
        "POST /v1/applications/routing-cloud/runs/uploadurl",
        "POST /v1/applications/routing-cloud/runs/uploadurl",
        "POST /v1/applications/routing-cloud/runs",
    ]
    tracked = server.requests[4]
    assert tracked.query == {"instance_id": ["production"]}
    assert tracked.json() == {
        "upload_id": "upload-0",
        "name": "local run local-done",
        "description": "Local run created at 2026-10-13T15:00:01.123456Z",
        "configuration": {
            "format": {"input": {"type": "json"}, "output": {"type": "json"}},
            "run_type": {"type": "external"},
        },
        "result": {
            "output_upload_id": "upload-1",
            "error_upload_id": "upload-2",
            "status": "succeeded",
            "execution_duration": 1250,
        },
    }
    assert server.requests[7].json()["result"] == {
        "error_upload_id": "upload-4",
        "status": "failed",
        "error_message": "Run failed, please check logs for details.",
        "execution_duration": 1250,
    }
    uploads = [request.body for request in bucket.requests]
    assert [request.method for request in bucket.requests] == ["PUT"] * 5
    assert json.loads(uploads[0]) == {"stops": ["a"]}
    assert json.loads(uploads[1]) == {"routes": []}
    assert uploads[2] == b"solving local-done\n"

    # The information file records the platform run, and only that changes.
    records = information(workspace, "local-done")["synced_runs"]
    assert [(record["run_id"], record["app_id"]) for record in records] == [("run-0", "routing-cloud")]
    assert "instance_id" not in records[0]
    assert "synced_runs" not in information(workspace, "local-running")


def test_sync_workspace_sends_nothing_the_second_time(
    server: MockServer, bucket: MockServer, home: Path, workspace: Path
) -> None:
    write_local_run(workspace, "local-done")
    # Without a default instance: none, for the platform's fallback.
    server.respond(Response.json({"id": "routing-cloud"}), *track_responses(bucket, runs=1))
    sdk = local(home)
    first = sdk.sync_workspace(platform=platform(server), platform_workspace_id="routing-cloud", src=workspace)
    assert server.requests[4].query == {}

    second = sdk.sync_workspace(platform=platform(server), platform_workspace_id="routing-cloud", src=workspace)

    assert len(server.requests) == 5
    assert not second.workspace_registered
    [run] = second.runs
    assert isinstance(run, RunAlreadySynced)
    assert isinstance(first.runs[0], RunSynced)
    assert run.synced_run == first.runs[0].synced_run


def test_sync_workspace_sends_every_parameter(
    server: MockServer, bucket: MockServer, home: Path, workspace: Path
) -> None:
    write_local_run(workspace, "local-done", created_at="2026-10-13T15:00:01.123456Z")
    write_local_run(workspace, "local-other", created_at="2026-10-13T15:00:02.123456Z")
    write_local_run(workspace, "local-running", status="running", created_at="2026-10-13T15:00:03.123456Z")
    sdk = local(home)
    sdk.register_workspace(src=workspace, workspace_id="routing")
    # With an instance other than `default`, nothing reads the platform workspace.
    server.respond(*track_responses(bucket, runs=1))

    result = sdk.sync_workspace(
        platform=platform(server),
        platform_workspace_id="routing-cloud",
        workspace_id="routing",
        src=workspace,
        run_ids=["local-running", "local-done"],
        instance_id="staging",
    )

    assert not result.workspace_registered
    assert [run.run_id for run in result.runs] == ["local-running", "local-done"]
    running, done = result.runs
    assert isinstance(running, RunSkipped)
    assert isinstance(done, RunSynced)
    assert done.synced_run.instance_id == "staging"
    assert calls(server) == [
        "POST /v1/applications/routing-cloud/runs/uploadurl",
        "POST /v1/applications/routing-cloud/runs/uploadurl",
        "POST /v1/applications/routing-cloud/runs/uploadurl",
        "POST /v1/applications/routing-cloud/runs",
    ]
    assert server.requests[3].query == {"instance_id": ["staging"]}
    assert information(workspace, "local-done")["synced_runs"][0]["instance_id"] == "staging"
    assert "synced_runs" not in information(workspace, "local-other")


def test_sync_workspace_checks_its_arguments_before_any_request(
    server: MockServer, home: Path, workspace: Path
) -> None:
    write_local_run(workspace, "local-done")
    sdk = local(home)

    with pytest.raises(InvalidError):
        sdk.sync_workspace(platform=platform(server), platform_workspace_id="routing/cloud", src=workspace)
    with pytest.raises(NotFoundError):
        sdk.sync_workspace(
            platform=platform(server), platform_workspace_id="routing-cloud", src=workspace, run_ids=["local-gone"]
        )
    with pytest.raises(InvalidError, match="set `workspace_id` or `src`"):
        sdk.sync_workspace(platform=platform(server), platform_workspace_id="routing-cloud")

    assert server.requests == []
    # A sync that fails before any run registers nothing.
    assert sdk.list_workspaces() == []


def test_sync_workspace_raises_the_platform_s_error_status(server: MockServer, home: Path, workspace: Path) -> None:
    write_local_run(workspace, "local-done")
    server.respond(Response(404, b"application not found"))

    with pytest.raises(StatusError) as error:
        local(home).sync_workspace(platform=platform(server), platform_workspace_id="routing-cloud", src=workspace)

    assert error.value.status == 404
    assert calls(server) == ["GET /v1/applications/routing-cloud"]
    assert "synced_runs" not in information(workspace, "local-done")


def test_local_workspace_samples_round_trip_through_the_model() -> None:
    for value in samples("LocalWorkspace"):
        assert LocalWorkspace.from_dict(value).to_dict() == value
    for value in samples("LocalWorkspaceRef"):
        assert LocalWorkspaceRef.from_dict(value).to_dict() == value


def test_local_workspace_reads_an_unknown_content_format() -> None:
    workspace = LocalWorkspace.from_dict({**samples("LocalWorkspace")[0], "content_format": "parquet"})

    assert workspace.content_format == ContentFormat.UNKNOWN


def test_local_workspace_is_frozen_and_local_workspace_ref_is_not() -> None:
    workspace = LocalWorkspace.from_dict(samples("LocalWorkspace")[0])
    with pytest.raises(ValidationError):
        workspace.workspace_id = "trucks"

    ref = LocalWorkspaceRef(workspace_id="routing")
    ref.src = Path("routing")
    assert ref.to_dict() == {"workspace_id": "routing", "src": "routing"}
