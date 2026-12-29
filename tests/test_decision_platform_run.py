import copy
import io
import json
import tarfile
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from fico_sdk.decision import (
    DEFAULT_CONSOLE_URL,
    ContentFormat,
    Format,
    FormatInput,
    PollingOptions,
    Run,
    RunConfiguration,
    RunInformation,
    RunLog,
    RunQueuing,
    RunResult,
    RunStatus,
    TrackedRun,
    TrackedRunStatus,
)
from fico_sdk.errors import InvalidError, IoError, StatusError, WaitError
from mock_server import MockServer, Request, Response, serve
from support import TOKEN, platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][0]
    return value


FAST = PollingOptions(initial_delay=0, delay=0.01, backoff=0, jitter=0, max_delay=0.01, max_tries=5)
"""Polling that never waits long, for the tests."""

LARGE = 6 * 1024 * 1024
"""A size over the platform's inline limit, 5 MiB, in bytes."""

RUN = sample("run", "Run")
"""A run as the list returns it."""


def information(status: str = "succeeded", input_type: str = "json", output_type: str = "json") -> dict[str, Any]:
    """Return a run's information as `GET …/runs/run-1/metadata` answers it."""
    return {
        "id": "run-1",
        "user_email": "ana@example.com",
        "name": "Monday",
        "description": "Weekly plan",
        "console_url": "https://platform.example.com/runs/run-1",
        "metadata": {
            "status_v2": status,
            "created_at": "2026-10-07T14:19:02Z",
            "initiated_at": "2026-10-07T14:19:03Z",
            "duration": 5021.0,
            "execution_duration": 4890.0,
            "input_size": 1024.0,
            "output_size": 2048.0,
            "error": "",
            "application_id": "routing",
            "application_instance_id": "production",
            "application_version_id": "v1",
            "execution_class": "6c9500mb870s",
            "runtime": "ghcr.io/nextmv-io/runtime/default:latest",
            "run_type": {"type": "standard"},
            "format": {"input": {"type": input_type}, "output": {"type": output_type}},
        },
    }


OUTPUT = {"solutions": [{"routes": [{"vehicle": "truck-1", "stops": ["a", "b"]}]}], "metrics": {"cost": 12.5}}
"""The output of a routing run."""

CREATED = Response.json({"run_id": "run-2"}, status=202)
"""The answer of `POST …/runs`."""


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


def tar_gz(files: dict[str, str]) -> bytes:
    """Return a tar.gz of `files`, by path, as the platform stores multi-file content."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        for path, contents in files.items():
            data = contents.encode()
            entry = tarfile.TarInfo(path)
            entry.size = len(data)
            archive.addfile(entry, io.BytesIO(data))
    return buffer.getvalue()


def untar(data: bytes) -> dict[str, str]:
    """Return the files of the tar.gz `data`, by path."""
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        files = {}
        for entry in archive.getmembers():
            if entry.isfile():
                extracted = archive.extractfile(entry)
                assert extracted is not None
                files[entry.name] = extracted.read().decode()
        return files


@pytest.fixture
def bucket() -> Iterator[MockServer]:
    """A second mock server, on another origin than the API's, for presigned URLs."""
    with serve() as server:
        yield server


def presigned(bucket: MockServer, key: str) -> str:
    """Return a presigned URL on `bucket`."""
    return f"{bucket.url}/{key}?signature=abc"


def upload_url(bucket: MockServer, number: int = 0) -> Response:
    """Return the answer of `POST …/runs/uploadurl`, with an upload URL on `bucket`."""
    return Response.json({"upload_id": f"upload-{number}", "upload_url": presigned(bucket, f"uploads/{number}")})


def assert_presigned(request: Request) -> None:
    """Assert that `request` went to a presigned URL: without the bearer token."""
    assert "authorization" not in request.headers


def assert_authorized(server: MockServer) -> None:
    """Assert that every request to the API sent the bearer token."""
    assert all(request.headers["authorization"] == f"Bearer {TOKEN}" for request in server.requests)


def test_get_run_with_inline_output(server: MockServer) -> None:
    response = {**information(), "output": OUTPUT, "error_log": {"error": "", "stdout": "", "stderr": "solving"}}
    server.respond(Response.json(information()), Response.json(response))
    result = platform(server, console_url="").get_run(workspace_id="routing", run_id="run-1")

    assert calls(server) == [
        "GET /v1/applications/routing/runs/run-1/metadata",
        "GET /v1/applications/routing/runs/run-1",
    ]
    assert server.requests[1].query == {}
    assert_authorized(server)
    assert result == RunResult.from_dict(response)
    assert result.metadata.status is RunStatus.SUCCEEDED
    assert result.output == OUTPUT
    assert result.error_log is not None and result.error_log.stderr == "solving"
    assert result.console_url == "https://platform.example.com/runs/run-1"


def test_get_run_links_the_run_to_the_console(server: MockServer) -> None:
    server.respond(Response.json(information()), Response.json({**information(), "output": OUTPUT}))
    result = platform(server).get_run(workspace_id="routing", run_id="run-1")
    assert result.console_url == f"{DEFAULT_CONSOLE_URL}/app/routing/run/run-1?view=details"


def test_get_run_polls_and_unpacks_multi_file_output(server: MockServer, bucket: MockServer, tmp_path: Path) -> None:
    url = presigned(bucket, "output/run-1.tar.gz")
    running = information("running", output_type="multi-file")
    succeeded = information("succeeded", output_type="multi-file")
    server.respond(
        Response.json(running),
        Response.json(succeeded),
        Response.json({**succeeded, "output": {"url": url}}),
        Response.json({"url": url}),
    )
    bucket.respond(Response(200, tar_gz({"solution.csv": "vehicle,stop\ntruck-1,a\n", "plots/map.json": "{}"})))
    output_dir = tmp_path / "run-1-output"
    result = platform(server).get_run(workspace_id="routing", run_id="run-1", polling=FAST, output_dir=output_dir)

    assert calls(server) == [
        "GET /v1/applications/routing/runs/run-1/metadata",
        "GET /v1/applications/routing/runs/run-1/metadata",
        "GET /v1/applications/routing/runs/run-1",
        "GET /v1/applications/routing/runs/run-1/output",
    ]
    assert server.requests[2].query == {"format": ["url"]}
    assert server.requests[3].query == {"format": ["url"]}
    assert_authorized(server)
    (download,) = bucket.requests
    assert download.path == "/output/run-1.tar.gz"
    assert_presigned(download)
    assert (output_dir / "solution.csv").read_text() == "vehicle,stop\ntruck-1,a\n"
    assert (output_dir / "plots" / "map.json").read_text() == "{}"
    # The files are the output: the `{"url": …}` placeholder is gone.
    assert result.output is None
    assert result.metadata.status is RunStatus.SUCCEEDED


def test_get_run_needs_an_output_dir_for_multi_file_output(server: MockServer) -> None:
    server.respond(Response.json(information(output_type="multi-file")))
    with pytest.raises(InvalidError, match="output_dir"):
        platform(server).get_run(workspace_id="routing", run_id="run-1")
    assert calls(server) == ["GET /v1/applications/routing/runs/run-1/metadata"]


def test_get_run_stops_polling_after_max_tries(server: MockServer) -> None:
    server.default(Response.json(information("running")))
    polling = FAST.model_copy(update={"max_tries": 2})
    with pytest.raises(WaitError):
        platform(server).get_run(workspace_id="routing", run_id="run-1", polling=polling)
    assert calls(server) == ["GET /v1/applications/routing/runs/run-1/metadata"] * 2


def test_get_run_raises_the_status_of_a_missing_run(server: MockServer) -> None:
    server.respond(Response(404, b"run not found"))
    with pytest.raises(StatusError) as caught:
        platform(server).get_run(workspace_id="routing", run_id="missing")
    assert caught.value.status == 404


def test_get_run_information(server: MockServer) -> None:
    server.respond(Response.json(information()))
    result = platform(server, console_url="https://console.example.com/").get_run_information(
        workspace_id="routing", run_id="run-1"
    )

    assert calls(server) == ["GET /v1/applications/routing/runs/run-1/metadata"]
    expected = {**information(), "console_url": "https://console.example.com/app/routing/run/run-1?view=details"}
    assert result == RunInformation.from_dict(expected)
    assert result.metadata.created_at == datetime(2026, 10, 7, 14, 19, 2, tzinfo=UTC)
    assert result.metadata.format.format_input.input_type is ContentFormat.JSON


def test_get_run_information_reads_unknown_statuses(server: MockServer) -> None:
    server.respond(Response.json(information("paused")))
    result = platform(server).get_run_information(workspace_id="routing", run_id="run-1")
    assert result.metadata.status is RunStatus.UNKNOWN


def test_get_run_input_as_json(server: MockServer) -> None:
    run_input = {"stops": [{"id": "A"}]}
    server.respond(Response.json(information()), Response.json(run_input))
    assert platform(server).get_run_input(workspace_id="routing", run_id="run-1") == run_input
    assert calls(server) == [
        "GET /v1/applications/routing/runs/run-1/metadata",
        "GET /v1/applications/routing/runs/run-1/input",
    ]


def test_get_run_input_unpacks_multi_file_input(server: MockServer, bucket: MockServer, tmp_path: Path) -> None:
    url = presigned(bucket, "input/run-1.tar.gz")
    server.respond(Response.json(information(input_type="multi-file")), Response.json({"url": url}))
    bucket.respond(Response(200, tar_gz({"stops.csv": "id\na\n"})))
    output_dir = tmp_path / "input"
    assert platform(server).get_run_input(workspace_id="routing", run_id="run-1", output_dir=output_dir) is None

    assert calls(server) == [
        "GET /v1/applications/routing/runs/run-1/metadata",
        "GET /v1/applications/routing/runs/run-1/input",
    ]
    assert server.requests[1].query == {"format": ["url"]}
    assert_presigned(bucket.requests[0])
    assert (output_dir / "stops.csv").read_text() == "id\na\n"


def test_get_run_input_needs_an_output_dir_for_multi_file_input(server: MockServer) -> None:
    server.respond(Response.json(information(input_type="multi-file")))
    with pytest.raises(InvalidError, match="output_dir"):
        platform(server).get_run_input(workspace_id="routing", run_id="run-1")
    assert calls(server) == ["GET /v1/applications/routing/runs/run-1/metadata"]


def test_get_run_logs_polls_first(server: MockServer) -> None:
    server.respond(
        Response.json(information("running")),
        Response.json(information("failed")),
        Response.json({"log": "solving\nno solution\n"}),
    )
    logs = platform(server).get_run_logs(workspace_id="routing", run_id="run-1", polling=FAST)

    assert calls(server) == [
        "GET /v1/applications/routing/runs/run-1/metadata",
        "GET /v1/applications/routing/runs/run-1/metadata",
        "GET /v1/applications/routing/runs/run-1/logs",
    ]
    assert logs == RunLog(log="solving\nno solution\n")


def test_get_run_logs_without_polling(server: MockServer) -> None:
    server.respond(Response.json({"log": "done\n"}))
    assert platform(server).get_run_logs(workspace_id="routing", run_id="run-1").log == "done\n"
    assert calls(server) == ["GET /v1/applications/routing/runs/run-1/logs"]


def listed(run_id: str, status: str) -> dict[str, Any]:
    """Return a run as the list answers it."""
    return {**RUN, "id": run_id, "status": status, "status_v2": status}


def test_list_runs_sends_every_parameter(server: MockServer) -> None:
    server.respond(
        Response.json({"runs": [listed("run-4", "succeeded"), listed("run-3", "failed")], "next_page_token": "p2"}),
        Response.json({"runs": [listed("run-2", "failed"), listed("run-1", "failed")], "next_page_token": "p3"}),
    )
    runs = platform(server).list_runs(
        workspace_id="routing",
        status=RunStatus.FAILED,
        limit=2,
        start_time=datetime(2026, 10, 1, tzinfo=UTC),
        end_time="2026-10-02T00:00:00Z",
        include_experiment_runs=True,
        include_shadow_runs=False,
        include_ensemble_runs=True,
    )

    # The first page has one failed run, so the second is needed, and it has enough.
    assert calls(server) == ["GET /v1/applications/routing/runs"] * 2
    filters = {
        "start": ["2026-10-01T00:00:00+00:00"],
        "end": ["2026-10-02T00:00:00Z"],
        "include_exp_runs": ["true"],
        "include_shad_runs": ["false"],
        "include_ens_runs": ["true"],
        "pagereturn": ["true"],
    }
    assert server.requests[0].query == filters
    assert server.requests[1].query == {**filters, "pagetoken": ["p2"]}
    assert [run.id for run in runs] == ["run-3", "run-2"]
    assert runs[0] == Run.from_dict(listed("run-3", "failed"))


def test_list_runs_with_the_defaults(server: MockServer) -> None:
    server.respond(Response.json({"runs": [RUN]}))
    runs = platform(server).list_runs(workspace_id="routing", start_time="")

    assert calls(server) == ["GET /v1/applications/routing/runs"]
    assert server.requests[0].query == {"pagereturn": ["true"]}
    assert runs == [Run.from_dict(RUN)]


def test_list_runs_checks_its_arguments_before_any_request(server: MockServer) -> None:
    root = platform(server)
    with pytest.raises(InvalidError, match="`limit` must be at least 1"):
        root.list_runs(workspace_id="routing", limit=0)
    with pytest.raises(InvalidError, match="RFC 3339"):
        root.list_runs(workspace_id="routing", start_time=datetime(2026, 10, 1))
    with pytest.raises(ValueError, match="status"):
        root.list_runs(workspace_id="routing", status=RunStatus.UNKNOWN)
    with pytest.raises(ValueError, match="limit"):
        root.list_runs(workspace_id="routing", limit=-1)
    assert server.requests == []


def test_update_run_sends_every_parameter(server: MockServer) -> None:
    updated = {**information(), "name": "Tuesday", "description": ""}
    server.respond(Response.json(updated))
    result = platform(server, console_url="").update_run(
        workspace_id="routing", run_id="run-1", name="Tuesday", description=""
    )

    assert calls(server) == ["PUT /v1/applications/routing/runs/run-1"]
    assert server.requests[0].json() == {"name": "Tuesday", "description": ""}
    assert result == RunInformation.from_dict(updated)


def test_update_run_sends_only_what_is_set(server: MockServer) -> None:
    server.respond(Response.json(information()))
    platform(server).update_run(workspace_id="routing", run_id="run-1", description="New")
    assert server.requests[0].json() == {"description": "New"}


def test_update_run_needs_a_change(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="nothing to update"):
        platform(server).update_run(workspace_id="routing", run_id="run-1")
    assert server.requests == []


def test_cancel_run(server: MockServer) -> None:
    server.respond(Response(200))
    assert platform(server).cancel_run(workspace_id="routing", run_id="run-1") is None  # type: ignore[func-returns-value]
    assert calls(server) == ["PATCH /v1/applications/routing/runs/run-1/cancel"]
    assert_authorized(server)


def test_cancel_run_raises_the_platform_error(server: MockServer) -> None:
    server.respond(Response.json({"status": "error", "error": "Run must be queued or running"}, status=400))
    with pytest.raises(StatusError) as caught:
        platform(server).cancel_run(workspace_id="routing", run_id="run-1")
    assert caught.value.status == 400
    assert "Run must be queued or running" in caught.value.body


def test_delete_run_polls_until_the_run_is_gone(server: MockServer) -> None:
    server.respond(Response(204), Response.json(information()), Response(404, b"run not found"))
    platform(server).delete_run(workspace_id="routing", run_id="run-1", polling=FAST)
    assert calls(server) == [
        "DELETE /v1/applications/routing/runs/run-1",
        "GET /v1/applications/routing/runs/run-1/metadata",
        "GET /v1/applications/routing/runs/run-1/metadata",
    ]


def test_delete_run_without_polling(server: MockServer) -> None:
    server.respond(Response(204))
    platform(server).delete_run(workspace_id="routing", run_id="run-1")
    assert calls(server) == ["DELETE /v1/applications/routing/runs/run-1"]


def json_format(content_format: str) -> dict[str, Any]:
    """Return a format with `content_format` for the input and the output."""
    return {"input": {"type": content_format}, "output": {"type": content_format}}


def test_create_run_sends_every_parameter(server: MockServer) -> None:
    server.respond(CREATED)
    created = platform(server).create_run(
        workspace_id="routing",
        input={"stops": [{"id": "A"}]},
        instance_id="production",
        name="Monday",
        description="Weekly plan",
        options={"solve.duration": "10s"},
        configuration=RunConfiguration(
            execution_class="8c16gb12h",
            secrets_collection_id="secrets-1",
            queuing=RunQueuing(priority=2, disabled=False),
        ),
    )

    assert created.run_id == "run-2"
    assert calls(server) == ["POST /v1/applications/routing/runs"]
    assert server.requests[0].query == {"instance_id": ["production"]}
    assert_authorized(server)
    assert server.requests[0].json() == {
        "input": {"stops": [{"id": "A"}]},
        "name": "Monday",
        "description": "Weekly plan",
        "options": {"solve.duration": "10s"},
        "configuration": {
            "execution_class": "8c16gb12h",
            "format": json_format("json"),
            "secrets_collection_id": "secrets-1",
            "queuing": {"priority": 2, "disabled": False},
        },
    }


def test_create_run_on_the_default_instance(server: MockServer) -> None:
    server.respond(Response.json({"id": "routing", "name": "Routing", "default_instance": "production"}), CREATED)
    platform(server).create_run(workspace_id="routing", input={}, instance_id="default")
    assert calls(server) == ["GET /v1/applications/routing", "POST /v1/applications/routing/runs"]
    assert server.requests[1].query == {"instance_id": ["production"]}
    assert server.requests[1].json() == {"input": {}, "configuration": {"format": json_format("json")}}


def assert_uploaded(server: MockServer, bucket: MockServer) -> Request:
    """Assert that the run was created after its input was uploaded to `bucket`, and return the upload."""
    assert calls(server) == ["POST /v1/applications/routing/runs/uploadurl", "POST /v1/applications/routing/runs"]
    assert_authorized(server)
    (upload,) = bucket.requests
    assert upload.method == "PUT"
    assert upload.path == "/uploads/0"
    assert upload.query == {"signature": ["abc"]}
    assert_presigned(upload)
    assert "content-type" not in upload.headers
    assert server.requests[1].json()["upload_id"] == "upload-0"
    return upload


def test_create_run_uploads_a_large_input_first(server: MockServer, bucket: MockServer) -> None:
    large = {"blob": "x" * LARGE}
    server.respond(upload_url(bucket), CREATED)
    bucket.respond(Response(200))
    platform(server).create_run(workspace_id="routing", input=large)

    upload = assert_uploaded(server, bucket)
    assert json.loads(upload.body) == large
    assert server.requests[1].json() == {"upload_id": "upload-0", "configuration": {"format": json_format("json")}}


def test_create_run_uploads_an_input_file(server: MockServer, bucket: MockServer, tmp_path: Path) -> None:
    input_file = tmp_path / "input.json"
    input_file.write_text('{"stops": []}')
    server.respond(upload_url(bucket), CREATED)
    bucket.respond(Response(200))
    platform(server).create_run(workspace_id="routing", input_file=str(input_file))

    assert assert_uploaded(server, bucket).body == b'{"stops": []}'
    assert server.requests[1].json()["configuration"] == {"format": json_format("json")}


def test_create_run_uploads_an_input_dir(server: MockServer, bucket: MockServer, tmp_path: Path) -> None:
    input_dir = tmp_path / "inputs"
    input_dir.mkdir()
    (input_dir / "stops.csv").write_bytes(b"id\na\n")
    server.respond(upload_url(bucket), CREATED)
    bucket.respond(Response(200))
    platform(server).create_run(workspace_id="routing", input_dir=input_dir)

    assert untar(assert_uploaded(server, bucket).body) == {"stops.csv": "id\na\n"}
    assert server.requests[1].json()["configuration"] == {"format": json_format("multi-file")}


def test_create_run_on_a_managed_input(server: MockServer) -> None:
    managed_input = {
        "id": "monday",
        "name": "Monday",
        "app_id": "routing",
        "upload_id": "upload-0",
        "format": json_format("multi-file"),
        "created_at": "2026-10-01T12:00:00Z",
        "updated_at": "2026-10-01T12:00:00Z",
    }
    server.respond(Response.json(managed_input), CREATED)
    platform(server).create_run(workspace_id="routing", managed_input_id="monday")

    assert calls(server) == ["GET /v1/applications/routing/inputs/monday", "POST /v1/applications/routing/runs"]
    assert server.requests[1].json() == {"input_id": "monday", "configuration": {"format": json_format("multi-file")}}


def test_create_run_on_an_upload(server: MockServer) -> None:
    server.respond(CREATED)
    platform(server).create_run(workspace_id="routing", upload_id="upload-0")
    assert calls(server) == ["POST /v1/applications/routing/runs"]
    # The platform takes the format of the instance or the build.
    assert server.requests[0].json() == {"upload_id": "upload-0", "configuration": {}}


def test_create_run_checks_its_arguments_before_any_request(server: MockServer, tmp_path: Path) -> None:
    not_a_dir = tmp_path / "input.json"
    not_a_dir.write_text("{}")
    root = platform(server)
    with pytest.raises(InvalidError, match="set exactly one of"):
        root.create_run(workspace_id="routing")
    with pytest.raises(InvalidError, match="set exactly one of"):
        root.create_run(workspace_id="routing", input={}, upload_id="upload-0")
    with pytest.raises(InvalidError, match="must be a directory"):
        root.create_run(workspace_id="routing", input_dir=not_a_dir)
    with pytest.raises(InvalidError, match="`configuration.format`"):
        root.create_run(
            workspace_id="routing",
            input={},
            configuration=RunConfiguration(format=Format(format_input=FormatInput(input_type=ContentFormat.UNKNOWN))),
        )
    with pytest.raises(IoError):
        root.create_run(workspace_id="routing", input_file=tmp_path / "missing.json")
    assert server.requests == []


def cloned() -> dict[str, Any]:
    """Return the information of the run to clone."""
    value = information()
    metadata = value["metadata"]
    metadata["options"] = {
        "active_options": {"solve.duration": "10s", "solve.iterations": "50"},
        "request_options": {"solve.duration": "10s"},
        "options_summary": [
            {"name": "solve.duration", "source": "run", "value": "10s"},
            {"name": "solve.iterations", "source": "instance", "value": "50"},
        ],
    }
    metadata["queuing_priority"] = 3
    metadata["queuing_disabled"] = False
    metadata["secrets_collection_id"] = "secrets-1"
    metadata["tracking"] = {"cloned_run_id": "", "input_id": ""}
    return value


def test_clone_run_sends_every_parameter(server: MockServer) -> None:
    server.respond(Response.json(cloned()), CREATED)
    created = platform(server).clone_run(
        workspace_id="routing",
        run_id="run-1",
        input={"stops": []},
        instance_id="staging",
        name="Retry",
        description="With no stops",
        options={"solve.duration": "30s"},
        configuration=RunConfiguration(execution_class="8c16gb12h", queuing=RunQueuing(disabled=True)),
    )

    assert created.run_id == "run-2"
    # A new input: the cloned run's is not read.
    assert calls(server) == ["GET /v1/applications/routing/runs/run-1/metadata", "POST /v1/applications/routing/runs"]
    assert server.requests[1].query == {"instance_id": ["staging"]}
    assert server.requests[1].json() == {
        "input": {"stops": []},
        "name": "Retry",
        "description": "With no stops",
        "options": {"solve.duration": "30s"},
        "configuration": {
            "execution_class": "8c16gb12h",
            "format": json_format("json"),
            "run_type": {"type": "standard"},
            "secrets_collection_id": "secrets-1",
            "queuing": {"priority": 3, "disabled": True},
        },
        "tracking": {"cloned_run_id": "run-1"},
    }


def test_clone_run_with_the_defaults(server: MockServer) -> None:
    run_input = {"stops": [{"id": "A"}]}
    server.respond(Response.json(cloned()), Response.json(run_input), CREATED)
    platform(server).clone_run(workspace_id="routing", run_id="run-1")

    assert calls(server) == [
        "GET /v1/applications/routing/runs/run-1/metadata",
        "GET /v1/applications/routing/runs/run-1/input",
        "POST /v1/applications/routing/runs",
    ]
    assert server.requests[2].query == {"instance_id": ["production"]}
    assert server.requests[2].json() == {
        "input": run_input,
        "name": "Monday clone",
        "description": "Clone of Weekly plan",
        "options": {"solve.duration": "10s", "solve.iterations": "50"},
        "configuration": {
            "execution_class": "6c9500mb870s",
            "format": json_format("json"),
            "run_type": {"type": "standard"},
            "secrets_collection_id": "secrets-1",
            "queuing": {"priority": 3, "disabled": False},
        },
        "tracking": {"cloned_run_id": "run-1"},
    }


def test_clone_run_uploads_a_new_input_dir(server: MockServer, bucket: MockServer, tmp_path: Path) -> None:
    input_dir = tmp_path / "inputs"
    input_dir.mkdir()
    (input_dir / "stops.csv").write_bytes(b"id\nb\n")
    server.respond(Response.json(cloned()), upload_url(bucket), CREATED)
    bucket.respond(Response(200))
    platform(server).clone_run(workspace_id="routing", run_id="run-1", input_dir=str(input_dir))

    assert calls(server) == [
        "GET /v1/applications/routing/runs/run-1/metadata",
        "POST /v1/applications/routing/runs/uploadurl",
        "POST /v1/applications/routing/runs",
    ]
    assert untar(bucket.requests[0].body) == {"stops.csv": "id\nb\n"}
    body = server.requests[2].json()
    assert body["upload_id"] == "upload-0"
    assert body["configuration"]["format"] == json_format("multi-file")


def test_clone_run_takes_at_most_one_input(server: MockServer) -> None:
    with pytest.raises(InvalidError, match="set at most one of"):
        platform(server).clone_run(workspace_id="routing", run_id="run-1", input={}, managed_input_id="monday")
    assert server.requests == []


def test_compare_runs(server: MockServer) -> None:
    first = information()
    second = copy.deepcopy(information("failed"))
    second["id"] = "run-2"
    second["name"] = "Tuesday"
    first["metadata"]["metrics"] = {"metrics": {"cost": 12.3456789}}
    second["metadata"]["metrics"] = {"cost": 12.345681}
    server.respond(Response.json(first), Response.json(second))
    comparison = platform(server).compare_runs(workspace_id="routing", run_ids=["run-1", "run-2"])

    assert calls(server) == [
        "GET /v1/applications/routing/runs/run-1/metadata",
        "GET /v1/applications/routing/runs/run-2/metadata",
    ]
    assert comparison.run_ids == ["run-1", "run-2"]
    name = comparison.information["name"]
    assert name.has_differences is True
    assert name.values == {"run-1": "Monday", "run-2": "Tuesday"}
    assert comparison.metadata["status"].values == {"run-1": "succeeded", "run-2": "failed"}
    assert comparison.metrics is not None
    cost = comparison.metrics["cost"]
    assert cost.has_differences is False
    assert cost.values == {"run-1": 12.34568, "run-2": 12.34568}
    assert comparison.options is None


def test_compare_runs_checks_the_runs_before_any_request(server: MockServer) -> None:
    root = platform(server)
    with pytest.raises(InvalidError):
        root.compare_runs(workspace_id="routing", run_ids=[])
    with pytest.raises(InvalidError):
        root.compare_runs(workspace_id="routing", run_ids=["run-1", "run-1"])
    with pytest.raises(InvalidError):
        root.compare_runs(workspace_id="routing", run_ids=[f"run-{n}" for n in range(21)])
    assert server.requests == []


def test_track_run_sends_every_parameter(server: MockServer, bucket: MockServer) -> None:
    server.respond(*(upload_url(bucket, number) for number in range(5)), CREATED)
    bucket.respond(*[Response(200)] * 5)
    created = platform(server).track_run(
        workspace_id="routing",
        tracked_run=TrackedRun(
            status=TrackedRunStatus.FAILED,
            input={"stops": ["a"]},
            output={"solutions": [], "metrics": {"cost": 1}},
            duration=5000,
            error="infeasible",
            logs="solving\nno solution\n",
            name="Monday",
            description="Ran on my laptop",
            metrics={"cost": 1},
            assets=[{"name": "map"}],
        ),
        instance_id="production",
        content_format=ContentFormat.JSON,
    )

    assert created.run_id == "run-2"
    assert calls(server) == ["POST /v1/applications/routing/runs/uploadurl"] * 5 + [
        "POST /v1/applications/routing/runs"
    ]
    assert_authorized(server)
    uploads = bucket.requests
    assert [upload.path for upload in uploads] == [f"/uploads/{number}" for number in range(5)]
    for upload in uploads:
        assert upload.method == "PUT"
        assert_presigned(upload)
    assert json.loads(uploads[0].body) == {"stops": ["a"]}
    assert json.loads(uploads[1].body) == {"solutions": [], "metrics": {"cost": 1}}
    assert uploads[2].body == b"solving\nno solution\n"
    assert json.loads(uploads[3].body) == {"cost": 1}
    assert json.loads(uploads[4].body) == {"assets": [{"name": "map"}]}
    record = server.requests[5]
    assert record.query == {"instance_id": ["production"]}
    assert record.json() == {
        "upload_id": "upload-0",
        "name": "Monday",
        "description": "Ran on my laptop",
        "configuration": {"format": json_format("json"), "run_type": {"type": "external"}},
        "result": {
            "output_upload_id": "upload-1",
            "error_upload_id": "upload-2",
            "status": "failed",
            "error_message": "infeasible",
            "execution_duration": 5000,
            "metrics_upload_id": "upload-3",
            "assets_upload_id": "upload-4",
        },
    }


def test_track_run_from_directories(server: MockServer, bucket: MockServer, tmp_path: Path) -> None:
    inputs, outputs = tmp_path / "inputs", tmp_path / "outputs"
    inputs.mkdir()
    outputs.mkdir()
    (inputs / "stops.csv").write_bytes(b"id\na\n")
    (outputs / "routes.csv").write_bytes(b"vehicle\ntruck-1\n")
    server.respond(upload_url(bucket, 0), upload_url(bucket, 1), CREATED)
    bucket.respond(Response(200), Response(200))
    platform(server).track_run(
        workspace_id="routing",
        tracked_run=TrackedRun(status=TrackedRunStatus.SUCCEEDED, input_dir_path=inputs, output_dir_path=outputs),
    )

    assert untar(bucket.requests[0].body) == {"stops.csv": "id\na\n"}
    assert untar(bucket.requests[1].body) == {"routes.csv": "vehicle\ntruck-1\n"}
    record = server.requests[2]
    # The instance defaults to `latest`, and the format follows the input directory.
    assert record.query == {"instance_id": ["latest"]}
    assert record.json()["configuration"]["format"] == json_format("multi-file")


def test_track_run_checks_the_run_before_any_request(server: MockServer) -> None:
    root = platform(server)
    with pytest.raises(InvalidError, match="set exactly one of `tracked_run.input`"):
        root.track_run(workspace_id="routing", tracked_run=TrackedRun(status=TrackedRunStatus.SUCCEEDED, logs="x"))
    with pytest.raises(InvalidError, match="`error` is only for runs that failed"):
        root.track_run(
            workspace_id="routing",
            tracked_run=TrackedRun(status=TrackedRunStatus.SUCCEEDED, input={}, logs="x", error="oops"),
        )
    with pytest.raises(ValueError, match="content_format"):
        root.track_run(
            workspace_id="routing",
            tracked_run=TrackedRun(status=TrackedRunStatus.SUCCEEDED, input={}, logs="x"),
            content_format=ContentFormat.UNKNOWN,
        )
    assert server.requests == []
