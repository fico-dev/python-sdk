import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from fico_sdk.decision import RunAsset, RunAssetContent
from fico_sdk.errors import DecodeError, InvalidError, StatusError
from mock_server import MockServer, Response, serve
from support import TOKEN, platform

SAMPLES = Path(__file__).parent / "drift" / "samples"

ASSET_ID = "6f1c2d3e-0000-4000-8000-000000000001"
ASSET_PATH = f"/v1/applications/routing/runs/run-1/assets/{ASSET_ID}"


def sample(rust_file: str, type_name: str) -> dict[str, Any]:
    """Return the first drift sample of the Rust type `type_name`, of `rust_file`: the JSON that the Rust SDK emits."""
    value: dict[str, Any] = json.loads((SAMPLES / f"{rust_file}.json").read_text(encoding="utf-8"))[type_name][0]
    return value


ASSET = sample("run", "RunAsset")
"""An asset of a run, with every field."""


def calls(server: MockServer) -> list[str]:
    return [f"{request.method} {request.path}" for request in server.requests]


@pytest.fixture
def bucket() -> Iterator[MockServer]:
    """A second mock server, on another origin than the API's, for presigned URLs."""
    with serve() as server:
        yield server


def stored(bucket: MockServer, content_type: str | None = "json") -> dict[str, Any]:
    """Return the asset, downloadable from `bucket`, with `content_type`."""
    asset = {**ASSET, "download_url": f"{bucket.url}/assets/map?signature=abc"}
    if content_type is None:
        del asset["content_type"]
    else:
        asset["content_type"] = content_type
    return asset


def test_list_run_assets(server: MockServer) -> None:
    chart = {"id": "6f1c2d3e-0000-4000-8000-000000000002", "name": "chart", "created_at": "2026-10-07T14:19:03Z"}
    server.respond(Response.json({"items": [ASSET, chart]}))
    assets = platform(server).list_run_assets(workspace_id="routing", run_id="run-1")

    assert calls(server) == ["GET /v1/applications/routing/runs/run-1/assets"]
    assert server.requests[0].headers["authorization"] == f"Bearer {TOKEN}"
    assert assets == [RunAsset.from_dict(ASSET), RunAsset.from_dict(chart)]
    assert assets[0].asset_id == ASSET_ID
    assert assets[0].visual is not None and assets[0].visual.visual_schema == "geojson"
    assert assets[1].download_url is None


def test_list_run_assets_of_a_run_without_any(server: MockServer) -> None:
    server.respond(Response.json({}))
    assert platform(server).list_run_assets(workspace_id="routing", run_id="run-1") == []


def test_get_run_asset_with_json_content(server: MockServer, bucket: MockServer) -> None:
    content = {"type": "FeatureCollection", "features": []}
    for content_type in ("json", None):
        asset = stored(bucket, content_type)
        server.respond(Response.json(asset))
        bucket.respond(Response.json(content))
        result = platform(server).get_run_asset(workspace_id="routing", run_id="run-1", asset_id=ASSET_ID)
        assert result == RunAssetContent.from_dict({"asset": asset, "content": content})

    assert calls(server) == [f"GET {ASSET_PATH}"] * 2
    for download in bucket.requests:
        assert download.path == "/assets/map"
        assert "authorization" not in download.headers


def test_get_run_asset_into_an_output_file(server: MockServer, bucket: MockServer, tmp_path: Path) -> None:
    asset = stored(bucket, "csv")
    server.respond(Response.json(asset))
    bucket.respond(Response(200, b"vehicle,cost\ntruck-1,12.5\n"))
    output_file = tmp_path / "assets" / "costs.csv"
    result = platform(server).get_run_asset(
        workspace_id="routing", run_id="run-1", asset_id=ASSET_ID, output_file=str(output_file)
    )

    assert output_file.read_bytes() == b"vehicle,cost\ntruck-1,12.5\n"
    assert result.content is None
    assert result.asset == RunAsset.from_dict(asset)


def test_get_run_asset_needs_an_output_file_for_other_content(server: MockServer, bucket: MockServer) -> None:
    server.respond(Response.json(stored(bucket, "csv")))
    with pytest.raises(InvalidError, match="set `output_file`"):
        platform(server).get_run_asset(workspace_id="routing", run_id="run-1", asset_id=ASSET_ID)
    assert bucket.requests == []


def test_get_run_asset_needs_a_download_url(server: MockServer) -> None:
    asset = {key: value for key, value in ASSET.items() if key != "download_url"}
    server.respond(Response.json(asset))
    with pytest.raises(InvalidError, match="no content to download"):
        platform(server).get_run_asset(workspace_id="routing", run_id="run-1", asset_id=ASSET_ID)


def test_get_run_asset_raises_for_json_content_that_is_not_json(server: MockServer, bucket: MockServer) -> None:
    server.respond(Response.json(stored(bucket)))
    bucket.respond(Response(200, b"not json"))
    with pytest.raises(DecodeError):
        platform(server).get_run_asset(workspace_id="routing", run_id="run-1", asset_id=ASSET_ID)


def test_delete_run_asset(server: MockServer) -> None:
    server.respond(Response(204))
    platform(server).delete_run_asset(workspace_id="routing", run_id="run-1", asset_id=ASSET_ID)
    assert calls(server) == [f"DELETE {ASSET_PATH}"]


def test_delete_run_asset_raises_the_status_of_a_missing_asset(server: MockServer) -> None:
    server.respond(Response(404, b"asset not found"))
    with pytest.raises(StatusError) as caught:
        platform(server).delete_run_asset(workspace_id="routing", run_id="run-1", asset_id="missing")
    assert caught.value.status == 404
