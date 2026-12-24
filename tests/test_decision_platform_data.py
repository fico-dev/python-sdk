import io
import json
import tarfile
from pathlib import Path

import pytest

from fico_sdk.errors import InvalidError, IoError, StatusError
from mock_server import MockServer, Request, Response
from support import platform


def upload_url(server: MockServer) -> str:
    """Return a presigned URL on `server`."""
    return f"{server.url}/uploads/upload-1?signature=abc"


def assert_put(request: Request) -> None:
    """Assert that `request` is the upload: a PUT to the presigned URL, with no token and no content type."""
    assert request.method == "PUT"
    assert request.path == "/uploads/upload-1"
    assert request.query == {"signature": ["abc"]}
    assert "authorization" not in request.headers
    assert "content-type" not in request.headers


def test_upload_data_sends_json(server: MockServer) -> None:
    server.respond(Response(200))
    platform(server).upload_data(upload_url=upload_url(server), data={"stops": [{"id": "A"}]})

    (request,) = server.requests
    assert_put(request)
    assert request.body == b'{"stops":[{"id":"A"}]}'


def test_upload_data_sends_a_file_as_it_is(server: MockServer, tmp_path: Path) -> None:
    data_file = tmp_path / "input.json"
    data_file.write_bytes(b'{ "stops": [] }\n')
    server.respond(Response(200))
    platform(server).upload_data(upload_url=upload_url(server), data_file=str(data_file))

    (request,) = server.requests
    assert_put(request)
    assert request.body == b'{ "stops": [] }\n'


def test_upload_data_packs_a_directory(server: MockServer, tmp_path: Path) -> None:
    data_dir = tmp_path / "inputs"
    (data_dir / "nested").mkdir(parents=True)
    (data_dir / "stops.csv").write_bytes(b"id\na\n")
    (data_dir / "nested" / "depots.csv").write_bytes(b"id\nd\n")
    server.respond(Response(200))
    platform(server).upload_data(upload_url=upload_url(server), data_dir=data_dir)

    (request,) = server.requests
    assert_put(request)
    with tarfile.open(fileobj=io.BytesIO(request.body), mode="r:gz") as archive:
        files = {}
        for entry in archive.getmembers():
            if entry.isfile():
                extracted = archive.extractfile(entry)
                assert extracted is not None
                files[entry.name] = extracted.read()
    assert files == {"stops.csv": b"id\na\n", "nested/depots.csv": b"id\nd\n"}


def test_upload_data_sends_bytes_as_they_are(server: MockServer) -> None:
    data = bytes(range(256))
    server.respond(Response(200))
    platform(server).upload_data(upload_url=upload_url(server), bytes=data)

    (request,) = server.requests
    assert_put(request)
    assert request.body == data


def test_upload_data_checks_its_arguments_before_any_request(server: MockServer, tmp_path: Path) -> None:
    root = platform(server)
    with pytest.raises(InvalidError, match="absolute `http` or `https` URL"):
        root.upload_data(upload_url="/uploads/upload-1", data={})
    with pytest.raises(InvalidError, match="set exactly one of"):
        root.upload_data(upload_url=upload_url(server))
    with pytest.raises(InvalidError, match="set exactly one of"):
        root.upload_data(upload_url=upload_url(server), data={}, bytes=b"{}")
    not_a_dir = tmp_path / "input.json"
    not_a_dir.write_text(json.dumps({}))
    with pytest.raises(InvalidError, match="must be a directory"):
        root.upload_data(upload_url=upload_url(server), data_dir=not_a_dir)
    with pytest.raises(IoError):
        root.upload_data(upload_url=upload_url(server), data_file=tmp_path / "missing.json")
    assert server.requests == []


def test_upload_data_raises_the_storage_error(server: MockServer) -> None:
    server.respond(Response(403, b"Request has expired"))
    with pytest.raises(StatusError) as caught:
        platform(server).upload_data(upload_url=upload_url(server), bytes=b"x")
    assert caught.value.status == 403
