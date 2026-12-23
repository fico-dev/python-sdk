"""Tests of `fico_sdk.Client`, its `Response` and `RetryPolicy`, against the mock server.

The Rust SDK's own tests cover the transport's rules, so these check that every argument reaches it and every result
comes back.
"""

import time
from dataclasses import replace
from typing import Annotated

import pytest
from pydantic import Field

import fico_sdk
from fico_sdk import (
    Client,
    DecodeError,
    EncodeError,
    FicoModel,
    InvalidHeaderError,
    InvalidUrlError,
    Method,
    PaginationError,
    RequestTimeoutError,
    Response,
    RetryPolicy,
    StatusError,
)
from mock_server import MockServer
from mock_server import Response as Answer
from support import TOKEN

FAST = RetryPolicy(backoff_factor=0, jitter=0)
"""The default policy, without its waits."""

SLOW = 2.0
"""How long the server takes to answer in the tests of time limits, far longer than their limits."""


def client(server: MockServer, retry: RetryPolicy | None = FAST) -> Client:
    """Return a client of `server` with the test token, which retries without waiting."""
    return Client(base_url=server.url, bearer_token=TOKEN, retry=retry)


def slow() -> Answer:
    """Return an answer that comes after `SLOW` seconds."""
    return replace(Answer.json({}), delay=SLOW)


# Methods and paths


@pytest.mark.parametrize(
    ("verb", "method"),
    [("get", "GET"), ("post", "POST"), ("put", "PUT"), ("patch", "PATCH"), ("delete", "DELETE")],
)
def test_each_verb_sends_its_method(server: MockServer, verb: str, method: str) -> None:
    server.default(Answer.json({}))
    response = getattr(client(server), verb)(path="/v1/things")
    assert isinstance(response, Response)
    assert [(request.method, request.path) for request in server.requests] == [(method, "/v1/things")]


@pytest.mark.parametrize("method", [Method.PATCH, "PATCH"])
def test_request_takes_a_method_or_its_name(server: MockServer, method: Method | str) -> None:
    server.respond(Answer.json({}))
    client(server).request(method=method, path="/v1/things/thing-1")
    assert server.requests[0].method == "PATCH"


def test_an_unknown_method_is_a_value_error(server: MockServer) -> None:
    with pytest.raises(ValueError, match="TRACE"):
        client(server).request(method="TRACE", path="/v1/things")
    assert server.requests == []


def test_paths_are_appended_to_the_base_path(server: MockServer) -> None:
    server.default(Answer.json({}))
    Client(base_url=f"{server.url}/api").get(path="v1/things")
    assert server.requests[0].path == "/api/v1/things"


def test_a_path_that_leaves_the_base_path_is_an_invalid_url_error(server: MockServer) -> None:
    with pytest.raises(InvalidUrlError):
        Client(base_url=f"{server.url}/api").get(path="../admin")
    assert server.requests == []


# Query and body


def test_a_query_mapping_reaches_the_server(server: MockServer) -> None:
    server.respond(Answer.json({}))
    client(server).get(
        path="/v1/things?sort=name",
        query={"name": "routing", "limit": 10, "archived": False, "tag": ["a", "b"], "skipped": None},
    )
    assert server.requests[0].query == {
        "sort": ["name"],
        "name": ["routing"],
        "limit": ["10"],
        "archived": ["false"],
        "tag": ["a", "b"],
    }


def test_query_pairs_reach_the_server_in_order(server: MockServer) -> None:
    server.respond(Answer.json({}))
    client(server).get(path="/v1/things", query=[("id", "b"), ("id", "a")])
    assert server.requests[0].query == {"id": ["b", "a"]}


def test_a_query_with_nested_values_is_an_encode_error(server: MockServer) -> None:
    with pytest.raises(EncodeError):
        client(server).get(path="/v1/things", query={"filter": {"name": "routing"}})
    assert server.requests == []


def test_a_json_body_is_sent_as_json(server: MockServer) -> None:
    server.respond(Answer.json({}))
    client(server).post(path="/v1/things", json={"name": "routing", "ratio": 0.1, "tags": ["a"]})
    request = server.requests[0]
    assert request.headers["content-type"] == "application/json"
    assert request.json() == {"name": "routing", "ratio": 0.1, "tags": ["a"]}


def test_a_json_body_is_sent_as_it_is(server: MockServer) -> None:
    server.respond(Answer.json({}))
    client(server).post(path="/v1/things", json={"zeta": 1, "alpha": 2, "big": 10**25})
    assert server.requests[0].body == b'{"zeta":1,"alpha":2,"big":10000000000000000000000000}'


def test_a_json_response_keeps_its_order_and_integers(server: MockServer) -> None:
    body = b'{"n": 12345678901234567890123, "f": 1.1, "i": -9223372036854775809, "a": 1}'
    server.respond(Answer(body=body))
    parsed = client(server).get(path="/v1/things").json()
    assert list(parsed) == ["n", "f", "i", "a"]
    assert parsed["n"] == 12345678901234567890123
    assert parsed["i"] == -9223372036854775809


def test_a_model_is_sent_with_its_wire_names(server: MockServer) -> None:
    class Thing(FicoModel):
        workspace_id: Annotated[str, Field(alias="application_id")]
        note: str | None = None

    server.respond(Answer.json({}))
    client(server).put(path="/v1/things/thing-1", json=Thing(workspace_id="routing"))
    assert server.requests[0].json() == {"application_id": "routing"}


def test_a_raw_body_replaces_json(server: MockServer) -> None:
    server.respond(Answer.json({}))
    client(server).post(
        path="/v1/uploads",
        json={"ignored": True},
        body=b"\x00raw\xff",
        headers={"Content-Type": "application/octet-stream"},
    )
    request = server.requests[0]
    assert request.body == b"\x00raw\xff"
    assert request.headers["content-type"] == "application/octet-stream"


# Headers and tokens


def test_the_client_sends_its_headers_and_user_agent(server: MockServer) -> None:
    server.respond(Answer.json({}))
    Client(base_url=server.url, user_agent="my-app/1.0", headers={"X-Team": "routing"}).get(path="/v1/things")
    headers = server.requests[0].headers
    assert headers["user-agent"] == "my-app/1.0"
    assert headers["x-team"] == "routing"


def test_the_default_user_agent_is_the_rust_sdk_s(server: MockServer) -> None:
    server.respond(Answer.json({}))
    Client(base_url=server.url).get(path="/v1/things")
    assert server.requests[0].headers["user-agent"] == f"fico-sdk/{fico_sdk.RUST_SDK_VERSION}"


def test_request_headers_replace_and_remove_the_client_s(server: MockServer) -> None:
    server.respond(Answer.json({}))
    Client(base_url=server.url, headers={"X-Team": "routing", "X-Trace": "on"}).get(
        path="/v1/things",
        headers={"X-Team": "billing", "X-Trace": None, "User-Agent": None, "X-Request-Id": "abc-123"},
    )
    headers = server.requests[0].headers
    assert headers["x-team"] == "billing"
    assert headers["x-request-id"] == "abc-123"
    assert "x-trace" not in headers
    assert "user-agent" not in headers


def test_an_invalid_header_is_an_invalid_header_error(server: MockServer) -> None:
    with pytest.raises(InvalidHeaderError) as caught:
        Client(base_url=server.url, headers={"bad name": "value"})
    assert caught.value.name == "bad name"
    with pytest.raises(InvalidHeaderError):
        client(server).get(path="/v1/things", headers={"X-Note": "line\nbreak"})
    assert server.requests == []


def test_the_client_sends_its_bearer_token(server: MockServer) -> None:
    server.respond(Answer.json({}))
    client(server).get(path="/v1/things")
    assert server.requests[0].headers["authorization"] == f"Bearer {TOKEN}"


def test_a_request_s_bearer_token_replaces_the_client_s(server: MockServer) -> None:
    server.respond(Answer.json({}))
    client(server).get(path="/v1/things", bearer_token="other-token")
    assert server.requests[0].headers["authorization"] == "Bearer other-token"


def test_no_auth_sends_no_token(server: MockServer) -> None:
    server.respond(Answer.json({}))
    client(server).get(path="/v1/things", bearer_token="other-token", no_auth=True)
    assert "authorization" not in server.requests[0].headers


def test_with_bearer_token_sends_the_new_token_and_keeps_the_rest(server: MockServer) -> None:
    server.default(Answer.json({}))
    original = Client(base_url=server.url, bearer_token=TOKEN, headers={"X-Team": "routing"})
    other = original.with_bearer_token(token="other-token")
    other.get(path="/v1/things")
    original.get(path="/v1/things")
    first, second = server.requests
    assert first.headers["authorization"] == "Bearer other-token"
    assert first.headers["x-team"] == "routing"
    assert second.headers["authorization"] == f"Bearer {TOKEN}"
    with pytest.raises(InvalidHeaderError):
        original.with_bearer_token(token="line\nbreak")


def test_reprs_never_show_the_token(server: MockServer) -> None:
    server.respond(Answer.json({}))
    original = client(server)
    other = original.with_bearer_token(token="other-token")
    response = original.get(path="/v1/things?signature=secret")
    assert repr(original) == repr(other) == f"Client(base_url={server.url!r})"
    assert repr(response) == "Response(status=200)"
    for text in (repr(original), repr(other), repr(response)):
        assert TOKEN not in text
        assert "other-token" not in text
        assert "secret" not in text


# Retries


def test_a_retryable_status_is_retried(server: MockServer) -> None:
    server.respond(Answer(503), Answer.json({"id": "thing-1"}))
    response = client(server).get(path="/v1/things/thing-1")
    assert response.json() == {"id": "thing-1"}
    assert len(server.requests) == 2


def test_no_retry_policy_fails_on_the_first_answer(server: MockServer) -> None:
    server.respond(Answer(503), Answer(503), Answer.json({}))
    with pytest.raises(StatusError):
        client(server, retry=RetryPolicy.none()).get(path="/v1/things")
    with pytest.raises(StatusError):
        client(server).get(path="/v1/things", retry=RetryPolicy.none())
    assert len(server.requests) == 2


def test_a_request_s_retry_policy_replaces_the_client_s(server: MockServer) -> None:
    server.respond(Answer(503), Answer.json({}))
    client(server, retry=RetryPolicy.none()).get(path="/v1/things", retry=FAST)
    assert len(server.requests) == 2


def test_max_retries_caps_the_retries(server: MockServer) -> None:
    server.default(Answer(503))
    with pytest.raises(StatusError):
        client(server, retry=RetryPolicy(max_retries=2, backoff_factor=0, jitter=0)).get(path="/v1/things")
    assert len(server.requests) == 3


def test_statuses_choose_the_statuses_to_retry(server: MockServer) -> None:
    server.respond(Answer(500), Answer.json({}), Answer(503))
    policy = RetryPolicy(statuses=[500], backoff_factor=0, jitter=0)
    client(server, retry=policy).get(path="/v1/things")
    with pytest.raises(StatusError) as caught:
        client(server, retry=policy).get(path="/v1/things")
    assert caught.value.status == 503
    assert len(server.requests) == 3


def test_methods_choose_the_methods_to_retry(server: MockServer) -> None:
    server.respond(Answer(503), Answer(503), Answer.json({}))
    policy = RetryPolicy(methods=[Method.POST], backoff_factor=0, jitter=0)
    with pytest.raises(StatusError):
        client(server, retry=policy).get(path="/v1/things")
    client(server, retry=policy).post(path="/v1/things")
    assert [request.method for request in server.requests] == ["GET", "POST", "POST"]


def test_max_backoff_stops_a_longer_wait_that_the_server_asks_for(server: MockServer) -> None:
    server.respond(Answer(503, headers={"Retry-After": "5"}), Answer.json({}))
    with pytest.raises(StatusError):
        client(server, retry=RetryPolicy(max_backoff=1, jitter=0)).get(path="/v1/things")
    assert len(server.requests) == 1


def test_backoff_factor_sets_the_wait_before_a_retry(server: MockServer) -> None:
    server.respond(Answer(503), Answer.json({}))
    # `perf_counter`, not `monotonic`: before Python 3.13, Windows' `monotonic` ticks every 15.6 ms, so it can measure
    # the 0.3 s wait as 0.297 s.
    started = time.perf_counter()
    client(server, retry=RetryPolicy(backoff_factor=0.3, jitter=0)).get(path="/v1/things")
    assert time.perf_counter() - started >= 0.3


@pytest.mark.parametrize(
    "policy",
    [
        RetryPolicy(max_retries=3),
        RetryPolicy(max_transport_retries=5),
        RetryPolicy(backoff_factor=0.5),
        RetryPolicy(jitter=0.5),
        RetryPolicy(max_backoff=5),
        RetryPolicy(statuses=[503]),
        RetryPolicy(methods=[Method.GET]),
    ],
)
def test_each_retry_setting_reaches_the_rust_policy(policy: RetryPolicy) -> None:
    assert policy != RetryPolicy()


def test_max_transport_retries_caps_the_retries_without_an_answer(server: MockServer) -> None:
    server.default(slow())
    policy = RetryPolicy(max_transport_retries=1, backoff_factor=0, jitter=0)
    with pytest.raises(RequestTimeoutError):
        Client(base_url=server.url, timeout=0.2, retry=policy).get(path="/v1/things")
    assert len(server.requests) == 2


def test_retry_policies_compare_their_settings_and_show_their_arguments() -> None:
    assert RetryPolicy(max_retries=3) == RetryPolicy(max_retries=3)
    assert RetryPolicy(max_retries=3) != RetryPolicy(max_retries=4)
    assert RetryPolicy() == RetryPolicy()
    assert RetryPolicy.none() == RetryPolicy(max_retries=0)
    assert RetryPolicy() != "RetryPolicy()"
    assert repr(RetryPolicy()) == "RetryPolicy()"
    assert repr(RetryPolicy(jitter=0.5, statuses=(429,), methods=["GET"])) == (
        "RetryPolicy(jitter=0.5, statuses=[429], methods=[<Method.GET: 'GET'>])"
    )


@pytest.mark.parametrize("wait", [-1.0, float("nan"), float("inf")])
def test_a_wait_that_is_not_a_duration_is_a_value_error(wait: float) -> None:
    for name in ("backoff_factor", "jitter", "max_backoff"):
        with pytest.raises(ValueError, match=name):
            RetryPolicy(**{name: wait})  # type: ignore[arg-type]
    for name in ("timeout", "connect_timeout", "read_timeout"):
        with pytest.raises(ValueError, match=name):
            Client(base_url="http://127.0.0.1:9", **{name: wait})  # type: ignore[arg-type]


def test_an_unknown_retry_method_is_a_value_error() -> None:
    with pytest.raises(ValueError, match="TRACE"):
        RetryPolicy(methods=["TRACE"])


# Time limits


def test_an_attempt_that_runs_out_of_time_is_a_request_timeout_error(server: MockServer) -> None:
    server.respond(slow())
    with pytest.raises(RequestTimeoutError) as caught:
        Client(base_url=server.url, timeout=0.2, retry=RetryPolicy.none()).get(path="/v1/things")
    assert isinstance(caught.value, TimeoutError)
    assert caught.value.after == pytest.approx(0.2)
    assert caught.value.url == f"{server.url}/v1/things"


def test_the_connect_and_read_limits_bound_the_wait_for_the_answer(server: MockServer) -> None:
    server.respond(slow())
    client = Client(base_url=server.url, connect_timeout=0.1, read_timeout=0.2, retry=RetryPolicy.none())
    with pytest.raises(RequestTimeoutError) as caught:
        client.get(path="/v1/things")
    assert caught.value.after == pytest.approx(0.3)


def test_a_request_s_time_limits_replace_the_client_s(server: MockServer) -> None:
    server.respond(slow(), slow())
    client = Client(base_url=server.url, timeout=60, connect_timeout=0.1, retry=RetryPolicy.none())
    with pytest.raises(RequestTimeoutError) as caught:
        client.get(path="/v1/things", timeout=0.2)
    assert caught.value.after == pytest.approx(0.2)
    client = Client(base_url=server.url, connect_timeout=0.1, retry=RetryPolicy.none())
    with pytest.raises(RequestTimeoutError) as caught:
        client.get(path="/v1/things", read_timeout=0.2)
    assert caught.value.after == pytest.approx(0.3)


@pytest.mark.parametrize("name", ["timeout", "read_timeout"])
def test_a_request_s_time_limit_that_is_not_a_duration_is_a_value_error(server: MockServer, name: str) -> None:
    with pytest.raises(ValueError, match=name):
        client(server).get(path="/v1/things", **{name: -1.0})  # type: ignore[arg-type]
    assert server.requests == []


# Responses


def test_a_response_has_its_status_url_headers_and_body(server: MockServer) -> None:
    server.respond(Answer(201, b'{"id": "thing-1"}', {"Content-Type": "application/json", "X-Custom": "value"}))
    response = client(server).post(path="/v1/things")
    assert response.status == 201
    assert response.url == f"{server.url}/v1/things"
    assert response.header(name="X-CUSTOM") == "value"
    assert response.header(name="x-missing") is None
    assert response.bytes == b'{"id": "thing-1"}'
    assert response.text() == '{"id": "thing-1"}'
    assert response.json() == {"id": "thing-1"}


def test_an_empty_body_reads_as_none(server: MockServer) -> None:
    server.respond(Answer(204))
    response = client(server).delete(path="/v1/things/thing-1")
    assert response.bytes == b""
    assert response.json() is None


def test_a_body_that_is_not_json_or_utf_8_is_a_decode_error(server: MockServer) -> None:
    server.respond(Answer(200, b"\xff not json"))
    response = client(server).get(path="/v1/things")
    with pytest.raises(DecodeError) as caught:
        response.json()
    assert caught.value.url == f"{server.url}/v1/things"
    with pytest.raises(DecodeError):
        response.text()


def test_an_error_status_is_a_status_error_with_the_body(server: MockServer) -> None:
    server.respond(Answer(404, b'{"error": "not found"}'))
    with pytest.raises(StatusError) as caught:
        client(server).get(path="/v1/things/missing")
    assert caught.value.status == 404
    assert caught.value.body == '{"error": "not found"}'


# Pagination


def page(items: list[object], next_page_token: str | None = None, key: str = "items") -> Answer:
    """Return a page of a paginated list."""
    body: dict[str, object] = {key: items}
    if next_page_token is not None:
        body["next_page_token"] = next_page_token
    return Answer.json(body)


def test_paginate_collects_every_page(server: MockServer) -> None:
    server.respond(page([{"id": 1}, {"id": 2}], "token-1"), page([{"id": 3}], "token-2"), page([{"id": 4}]))
    items = client(server).paginate(path="/v1/things", query={"name": "routing"})
    assert items == [{"id": 1}, {"id": 2}, {"id": 3}, {"id": 4}]
    assert [request.method for request in server.requests] == ["GET", "GET", "GET"]
    assert [request.query for request in server.requests] == [
        {"name": ["routing"], "pagereturn": ["true"]},
        {"name": ["routing"], "pagereturn": ["true"], "pagetoken": ["token-1"]},
        {"name": ["routing"], "pagereturn": ["true"], "pagetoken": ["token-2"]},
    ]


def test_paginate_reads_its_items_key(server: MockServer) -> None:
    server.respond(page(["run-1"], "token-1", key="runs"), page(["run-2"], key="runs"))
    assert client(server).paginate(path="/v1/runs", items_key="runs") == ["run-1", "run-2"]


def test_paginate_stops_at_max_pages(server: MockServer) -> None:
    server.default(page([1], "again"))
    with pytest.raises(PaginationError) as caught:
        client(server).paginate(path="/v1/things", max_pages=2)
    assert "maximum number of pages (2)" in caught.value.reason
    assert len(server.requests) == 2


def test_paginate_takes_the_request_options(server: MockServer) -> None:
    server.respond(Answer(503), page([1], "token-1"), page([2]))
    items = client(server, retry=RetryPolicy.none()).paginate(
        path="/v1/things",
        headers={"X-Team": "routing", "User-Agent": None},
        bearer_token="other-token",
        timeout=5,
        read_timeout=5,
        retry=FAST,
    )
    assert items == [1, 2]
    assert len(server.requests) == 3
    for request in server.requests:
        assert request.headers["authorization"] == "Bearer other-token"
        assert request.headers["x-team"] == "routing"
        assert "user-agent" not in request.headers


def test_paginate_with_no_auth_sends_no_token(server: MockServer) -> None:
    server.respond(page([1]))
    client(server).paginate(path="/v1/things", no_auth=True)
    assert "authorization" not in server.requests[0].headers


def test_paginate_runs_out_of_time_as_a_request_does(server: MockServer) -> None:
    server.respond(slow())
    with pytest.raises(RequestTimeoutError) as caught:
        client(server, retry=RetryPolicy.none()).paginate(path="/v1/things", timeout=0.2)
    assert caught.value.after == pytest.approx(0.2)


def test_the_http_types_are_exported_from_fico_sdk() -> None:
    from fico_sdk import http

    for name in ("Client", "Method", "Response", "RetryPolicy"):
        assert getattr(fico_sdk, name) is getattr(http, name)
        assert name in fico_sdk.__all__
