import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from fico_sdk.decision import UploadUrl
from fico_sdk.errors import StatusError
from mock_server import MockServer, Response
from support import TOKEN, platform

SAMPLES = Path(__file__).parent / "drift" / "samples"


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][0]
    return value


UPLOAD_URL = sample("upload", "UploadUrl")
"""An upload URL, as the Rust SDK emits it."""


def test_create_upload(server: MockServer) -> None:
    server.respond(Response.json(UPLOAD_URL))
    upload = platform(server).create_upload(workspace_id="routing")

    assert [f"{request.method} {request.path}" for request in server.requests] == [
        "POST /v1/applications/routing/runs/uploadurl"
    ]
    assert server.requests[0].headers["authorization"] == f"Bearer {TOKEN}"
    assert upload == UploadUrl.from_dict(UPLOAD_URL)
    assert upload.upload_id == "upload-5d2c"
    assert upload.upload_url == "https://storage.example.com/uploads/upload-5d2c?signature=abc123"


def test_create_upload_raises_the_platform_error(server: MockServer) -> None:
    server.respond(Response(404, b"application not found"))
    with pytest.raises(StatusError) as caught:
        platform(server).create_upload(workspace_id="missing")
    assert caught.value.status == 404


def test_the_sample_round_trips_through_the_model() -> None:
    upload = UploadUrl.model_validate_json(json.dumps(UPLOAD_URL))
    assert upload.to_dict() == UPLOAD_URL
    assert json.loads(upload.to_json()) == UPLOAD_URL


def test_an_upload_url_is_frozen() -> None:
    upload = UploadUrl.from_dict(UPLOAD_URL)
    with pytest.raises(ValidationError):
        upload.upload_id = "other"
