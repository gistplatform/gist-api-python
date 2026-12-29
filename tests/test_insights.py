from __future__ import annotations

import copy
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import (
    ApiError,
    AsyncList,
    AuthenticationError,
    ConnectionError,
    List,
    NotFoundError,
    PermissionError,
    ServerError,
    UnprocessableEntityError,
)

EXTERNAL_INSIGHT = {
    "id": 42,
    "origin": "external",
    "quote": "Export all results",
    "kind": "asked",
    "said_at": "2026-12-01T09:00:00.000Z",
    "source_name": "Requests",
    "source_url": "https://example.org/cases/12",
    "external_id": "case-12",
    "conversation_id": None,
    "message_id": None,
    "quote_start": None,
    "quote_length": None,
    "idea_id": 7,
    "contact_id": 9,
    "found_by_ai": False,
}
NATIVE_INSIGHT = {
    "id": 43,
    "origin": "gist",
    "quote": "Export",
    "kind": "asked",
    "said_at": "2026-12-02T10:00:00.000Z",
    "source_name": None,
    "source_url": None,
    "external_id": None,
    "conversation_id": 42,
    "message_id": 7,
    "quote_start": 0,
    "quote_length": 6,
    "idea_id": 7,
    "contact_id": 9,
    "found_by_ai": False,
}
SECOND_INSIGHT = {**EXTERNAL_INSIGHT, "id": 44, "quote": "Export selected rows"}


@pytest.fixture
def insights(make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").insights


def _expect_json(request: httpx.Request, expected: dict[str, Any]) -> None:
    assert request.headers["content-type"] == "application/json"
    assert (
        request.content == json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode()
    )


def _pause_callback(mode: str, pauses: list[float]) -> Callable[[float], Any]:
    if mode == "sync":

        def pause_sync(seconds: float) -> None:
            pauses.append(seconds)

        return pause_sync

    async def pause_async(seconds: float) -> None:
        pauses.append(seconds)

    return pause_async


@pytest.mark.case("RES-389")
@pytest.mark.operation("insights.list")
def test_insights_list_sends_filters_and_paging_and_returns_an_insights_list(
    mode: str,
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = (
        "https://api.getgist.com/insights?q=Export+report&origin=external"
        "&source_name=Support+call&kind=asked&idea_id=7&page=2&per_page=20"
    )
    page_metadata = {"first": url, "last": url}
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(
            200,
            json={"insights": [EXTERNAL_INSIGHT], "total_count": 1, "pages": page_metadata},
        )
    )

    page = run(
        insights.list(
            q="Export report",
            origin="external",
            source_name="Support call",
            kind="asked",
            idea_id=7,
            page=2,
            per_page=20,
        )
    )

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [EXTERNAL_INSIGHT]
    assert page.pages == page_metadata
    assert page.has_next_page is False
    assert run(page.next_page()) is None
    assert not hasattr(page, "total_count")
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 1


@pytest.mark.case("RES-390")
@pytest.mark.operation("insights.list")
def test_insights_list_applies_date_filters_across_next_page_and_keeps_total_count_on_wire(
    mode: str,
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    first_url = "https://api.getgist.com/insights?from=2026-01-01&to=2026-02-01&page=1&per_page=1"
    next_url = "https://api.getgist.com/insights?from=2026-01-01&to=2026-02-01&page=2&per_page=1"
    pages = {"first": first_url, "next": next_url, "last": next_url}
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={"insights": [EXTERNAL_INSIGHT], "total_count": 2, "pages": pages},
        )
    )
    next_route = respx_mock.get(next_url).mock(
        return_value=httpx.Response(
            200,
            json={"insights": [SECOND_INSIGHT], "total_count": 2, "pages": {}},
        )
    )

    first_page = run(
        insights.list(**{"from": "2026-01-01", "to": "2026-02-01", "page": 1, "per_page": 1})
    )

    assert isinstance(first_page, List if mode == "sync" else AsyncList)
    assert first_page.to_list() == [EXTERNAL_INSIGHT]
    assert first_page.pages == pages
    assert first_page.has_next_page is True
    assert not hasattr(first_page, "total_count")
    assert len(first_route.calls) == 1
    assert len(next_route.calls) == 0

    last_page = run(first_page.next_page())

    assert isinstance(last_page, List if mode == "sync" else AsyncList)
    assert last_page.to_list() == [SECOND_INSIGHT]
    assert last_page.pages == {}
    assert last_page.has_next_page is False
    assert run(last_page.next_page()) is None
    assert not hasattr(last_page, "total_count")
    assert len(first_route.calls) == 1
    assert len(next_route.calls) == 1
    for route, url in ((first_route, first_url), (next_route, next_url)):
        request = route.calls[0].request
        assert request.method == "GET"
        assert str(request.url) == url
        assert request.headers["authorization"] == "Bearer tok"
        assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 2


@pytest.mark.case("RES-391")
@pytest.mark.operation("insights.find")
def test_insights_find_fetches_an_insight_by_id_and_unwraps_insight_envelope(
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/insights/42"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"insight": EXTERNAL_INSIGHT, "extra": "ignored"})
    )

    result = run(insights.find(42))

    assert result == EXTERNAL_INSIGHT
    assert result["idea_id"] == 7
    assert result["contact_id"] == 9
    assert result["found_by_ai"] is False
    assert result["source_url"] == "https://example.org/cases/12"
    for nullable in ("conversation_id", "message_id", "quote_start", "quote_length"):
        assert result[nullable] is None
    assert isinstance(result, dict)
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 1


@pytest.mark.case("RES-392")
@pytest.mark.operation("insights.find")
def test_insights_find_allows_read_only_keys_and_surfaces_permission_denial(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-insights")
    readonly_url = "https://api.getgist.com/insights/42"
    denied_url = "https://api.getgist.com/insights/43"
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    readonly_route = respx_mock.get(readonly_url).mock(
        return_value=httpx.Response(200, json={"insight": EXTERNAL_INSIGHT})
    )
    denied_route = respx_mock.get(denied_url).mock(return_value=httpx.Response(403, json=forbidden))

    assert run(readonly.insights.find(42)) == EXTERNAL_INSIGHT
    with pytest.raises(PermissionError) as exc_info:
        run(oauth.insights.find(43))

    error = exc_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert error.errors == forbidden["errors"]
    assert len(readonly_route.calls) == 1
    assert len(denied_route.calls) == 1
    for route, url, token in (
        (readonly_route, readonly_url, "sk-gist-read-only"),
        (denied_route, denied_url, "oauth-no-insights"),
    ):
        request = route.calls[0].request
        assert request.method == "GET"
        assert str(request.url) == url
        assert request.headers["authorization"] == f"Bearer {token}"
        assert request.content == b""
        assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 2


@pytest.mark.case("RES-393")
@pytest.mark.operation("insights.create")
def test_insights_create_captures_external_evidence_and_unwraps_insight_envelope(
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/insights"
    attrs = {
        "origin": "external",
        "kind": "asked",
        "quote": "Export all results",
        "said_at": "2026-12-01T09:00:00Z",
        "source_name": "Requests",
        "source_url": "https://example.org/cases/12",
        "external_id": "case-12",
        "idea_id": 7,
        "contact_id": 9,
        "request_id": "case-12",
    }
    snapshot = copy.deepcopy(attrs)
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"insight": EXTERNAL_INSIGHT})
    )

    result = run(insights.create(attrs))

    assert result == EXTERNAL_INSIGHT
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert "?" not in str(request.url)
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, attrs)
    body = json.loads(request.content)
    for key in ("origin", "kind", "quote", "said_at", "idea_id", "contact_id", "request_id"):
        assert body[key] == attrs[key]
    assert len(respx_mock.calls) == 1
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-394")
@pytest.mark.operation("insights.create")
def test_insights_create_captures_gist_zero_offsets_and_surfaces_disabled_external_and_conflicts(
    run: Callable[[Any], Any],
    insights: Any,
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/insights"
    retrying = make_client(access_token="tok", max_retries=2)
    gist_attrs = {
        "origin": "gist",
        "conversation_id": 42,
        "message_id": 7,
        "quote": "Export",
        "quote_start": 0,
        "quote_length": 6,
        "kind": "asked",
        "idea_id": 7,
        "request_id": "gist-1",
    }
    gist_snapshot = copy.deepcopy(gist_attrs)
    conflict_attrs = {**gist_attrs, "kind": "struggled"}
    conflict_snapshot = copy.deepcopy(conflict_attrs)
    disabled_attrs = {
        "origin": "external",
        "kind": "asked",
        "quote": "Export",
        "said_at": "2026-12-01T09:00:00Z",
        "request_id": "disabled-1",
    }
    disabled_snapshot = copy.deepcopy(disabled_attrs)
    conflict = {
        "errors": [
            {
                "code": "not_unique",
                "field": "request_id",
                "value": None,
                "message": "Request already used",
            }
        ]
    }
    disabled = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Insight",
            }
        ]
    }
    route = respx_mock.post(url).mock(
        side_effect=[
            httpx.Response(200, json={"insight": NATIVE_INSIGHT}),
            httpx.Response(409, json=conflict),
            httpx.Response(404, json=disabled),
        ]
    )

    result = run(insights.create(gist_attrs))

    assert result == NATIVE_INSIGHT
    assert result["quote"] == "Export"
    assert result["quote_start"] == 0
    assert type(result["quote_start"]) is int
    assert result["quote_length"] == 6
    assert "request_id" not in result
    assert gist_attrs == gist_snapshot

    with pytest.raises(ApiError) as conflict_info:
        run(retrying.insights.create(conflict_attrs))
    conflict_error = conflict_info.value
    assert type(conflict_error) is ApiError
    assert conflict_error.status == 409
    assert conflict_error.code == "not_unique"
    assert conflict_error.message == "Request already used"
    assert conflict_error.errors == conflict["errors"]
    assert conflict_attrs == conflict_snapshot

    with pytest.raises(NotFoundError) as disabled_info:
        run(insights.create(disabled_attrs))
    disabled_error = disabled_info.value
    assert disabled_error.status == 404
    assert disabled_error.code == "not_found"
    assert disabled_error.message == "Couldn't find Insight"
    assert disabled_error.errors == disabled["errors"]
    assert disabled_attrs == disabled_snapshot

    assert len(route.calls) == 3
    payloads = (gist_attrs, conflict_attrs, disabled_attrs)
    for call, payload in zip(route.calls, payloads, strict=True):
        request = call.request
        assert request.method == "POST"
        assert str(request.url) == url
        assert "?" not in str(request.url)
        assert request.headers["authorization"] == "Bearer tok"
        _expect_json(request, payload)
    assert len(respx_mock.calls) == 3
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-395")
@pytest.mark.operation("insights.update")
def test_insights_update_patches_external_insight_fields_and_unwraps_insight_envelope(
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/insights/42"
    attrs = {
        "kind": "struggled",
        "quote": "Export all rows",
        "said_at": "2026-12-02T10:00:00Z",
        "source_name": "Support call",
        "source_url": "https://example.org/cases/13",
        "external_id": "case-13",
        "contact_id": 9,
        "idea_id": 8,
    }
    snapshot = copy.deepcopy(attrs)
    updated = {
        **EXTERNAL_INSIGHT,
        "kind": "struggled",
        "quote": "Export all rows",
        "said_at": "2026-12-02T10:00:00.000Z",
        "source_name": "Support call",
        "source_url": "https://example.org/cases/13",
        "external_id": "case-13",
        "contact_id": 9,
        "idea_id": 8,
    }
    route = respx_mock.patch(url).mock(return_value=httpx.Response(200, json={"insight": updated}))

    result = run(insights.update(42, attrs))

    assert result == updated
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "PATCH"
    assert str(request.url) == url
    assert "?" not in str(request.url)
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, attrs)
    assert len(respx_mock.calls) == 1
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-396")
@pytest.mark.operation("insights.update")
def test_insights_update_preserves_explicit_null_idea_and_source_url(
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/insights/42"
    attrs = {"idea_id": None, "source_url": None}
    snapshot = copy.deepcopy(attrs)
    cleared = {**EXTERNAL_INSIGHT, "idea_id": None, "source_url": None}
    route = respx_mock.patch(url).mock(return_value=httpx.Response(200, json={"insight": cleared}))

    result = run(insights.update(42, attrs))

    assert result == cleared
    assert result["idea_id"] is None
    assert result["source_url"] is None
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "PATCH"
    assert str(request.url) == url
    assert "?" not in str(request.url)
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b'{"idea_id":null,"source_url":null}'
    _expect_json(request, attrs)
    assert len(respx_mock.calls) == 1
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-397")
@pytest.mark.operation("insights.extract")
def test_insights_extract_submits_confirmed_ordered_transcript_and_unwraps_queued_extraction(
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/insights/extractions"
    attrs = {
        "request_id": "interview-42",
        "confirm": True,
        "messages": [
            {"from": "teammate", "text": "We export every Friday."},
            {"from": "customer", "text": "Need a calendar for me@example.org"},
            {"from": "assistant", "text": "I can share a sample."},
        ],
    }
    snapshot = copy.deepcopy(attrs)
    queued = {"status": "queued"}
    route = respx_mock.post(url).mock(return_value=httpx.Response(200, json={"extraction": queued}))

    result = run(insights.extract(attrs))

    assert result == queued
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert "?" not in str(request.url)
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, attrs)
    payload = json.loads(request.content)
    assert list(payload) == ["request_id", "confirm", "messages"]
    assert payload["request_id"] == "interview-42"
    assert payload["confirm"] is True
    assert [
        (index, message["from"], message["text"])
        for index, message in enumerate(payload["messages"])
    ] == [
        (0, "teammate", "We export every Friday."),
        (1, "customer", "Need a calendar for me@example.org"),
        (2, "assistant", "I can share a sample."),
    ]
    assert len(respx_mock.calls) == 1
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-398")
@pytest.mark.operation("insights.extract")
def test_insights_extract_keeps_confirmation_and_id_explicit_and_surfaces_errors_without_leaks(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/insights/extractions"
    pauses: list[float] = []
    client = make_client(access_token="tok")
    insights = client.insights
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    readonly = make_client(access_token="sk-gist-read-only")
    marker = "Need a calendar for me@example.org"
    messages = [
        {"from": "teammate", "text": "We export every Friday."},
        {"from": "customer", "text": marker},
    ]
    original_messages = copy.deepcopy(messages)
    missing_confirm = {"request_id": "interview-43", "messages": messages}
    false_confirm = {"request_id": "interview-44", "confirm": False, "messages": messages}
    no_request_id = {"confirm": True, "messages": messages}
    valid_attrs = {"request_id": "interview-45", "confirm": True, "messages": messages}
    conflict_attrs = {
        "request_id": "interview-45",
        "confirm": True,
        "messages": [{"from": "customer", "text": "Other transcript"}],
    }
    retry_attrs = {"request_id": "retry-1", "confirm": True, "messages": messages}
    failed_attrs = {"request_id": "fail-1", "confirm": True, "messages": messages}
    timeout_attrs = {"request_id": "timeout-1", "confirm": True, "messages": messages}
    payloads = (
        missing_confirm,
        false_confirm,
        no_request_id,
        valid_attrs,
        conflict_attrs,
        retry_attrs,
        failed_attrs,
        timeout_attrs,
    )
    snapshots = [copy.deepcopy(payload) for payload in payloads]
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    readonly_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    conflict = {
        "errors": [
            {
                "code": "not_unique",
                "field": "request_id",
                "value": None,
                "message": "Request already used",
            }
        ]
    }
    unavailable = {"status": "error", "errors": "Unavailable"}
    completed = {"status": "completed", "candidates": [{"quote": "Need a calendar"}]}
    timeout = httpx.ReadTimeout("timed out")
    retry_calls: list[int] = []

    def encoded(payload: dict[str, Any]) -> bytes:
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()

    invalid_bodies = {encoded(missing_confirm), encoded(false_confirm), encoded(no_request_id)}

    def handle(request: httpx.Request) -> httpx.Response:
        if request.headers["authorization"] == "Bearer sk-gist-read-only":
            assert request.content == encoded(valid_attrs)
            return httpx.Response(403, json=readonly_error)
        body = request.content
        if body in invalid_bodies:
            return httpx.Response(422, json=invalid)
        if body == encoded(conflict_attrs):
            return httpx.Response(409, json=conflict)
        if body == encoded(retry_attrs):
            retry_calls.append(1)
            if len(retry_calls) == 1:
                return httpx.Response(429, json={"message": "Too many requests"})
            return httpx.Response(200, json={"extraction": completed})
        if body == encoded(failed_attrs):
            return httpx.Response(503, json=unavailable)
        if body == encoded(timeout_attrs):
            raise timeout
        raise AssertionError("unexpected request body")

    route = respx_mock.post(url).mock(side_effect=handle)

    def assert_diagnostics(error: BaseException, token: str) -> None:
        for text in (str(error), repr(error), getattr(error, "body", None) or ""):
            assert marker not in text
            assert token not in text

    for payload in (missing_confirm, false_confirm, no_request_id):
        with pytest.raises(UnprocessableEntityError) as exc_info:
            run(insights.extract(payload))
        error = exc_info.value
        assert error.status == 422
        assert error.code == "invalid_record"
        assert error.message == "Invalid Feedback parameters"
        assert_diagnostics(error, "tok")
    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.insights.extract(valid_attrs))
    assert readonly_info.value.status == 403
    assert readonly_info.value.code == "action_forbidden"
    assert readonly_info.value.message == "This API key is read only"
    assert_diagnostics(readonly_info.value, "sk-gist-read-only")
    with pytest.raises(ApiError) as conflict_info:
        run(retrying.insights.extract(conflict_attrs))
    conflict_error = conflict_info.value
    assert type(conflict_error) is ApiError
    assert conflict_error.status == 409
    assert conflict_error.code == "not_unique"
    assert conflict_error.errors == conflict["errors"]
    assert conflict_error.message == "Request already used"
    assert_diagnostics(conflict_error, "tok")
    assert run(retrying.insights.extract(retry_attrs)) == completed
    with pytest.raises(ServerError) as failed_info:
        run(retrying.insights.extract(failed_attrs))
    assert failed_info.value.status == 503
    assert failed_info.value.message == "Unavailable"
    assert_diagnostics(failed_info.value, "tok")
    with pytest.raises(ConnectionError) as timeout_info:
        run(retrying.insights.extract(timeout_attrs))
    assert timeout_info.value.cause is timeout
    assert_diagnostics(timeout_info.value, "tok")
    assert messages == original_messages
    for payload, snapshot in zip(payloads, snapshots, strict=True):
        assert payload == snapshot
    for text in (repr(client), repr(insights), repr(readonly), repr(readonly.insights)):
        assert "tok" not in text
        assert "sk-gist-read-only" not in text
    assert len(route.calls) == 9
    expected_payloads = (
        (missing_confirm, "tok"),
        (false_confirm, "tok"),
        (no_request_id, "tok"),
        (valid_attrs, "sk-gist-read-only"),
        (conflict_attrs, "tok"),
        (retry_attrs, "tok"),
        (retry_attrs, "tok"),
        (failed_attrs, "tok"),
        (timeout_attrs, "tok"),
    )
    for call, (payload, token) in zip(route.calls, expected_payloads, strict=True):
        request = call.request
        assert request.method == "POST"
        assert str(request.url) == url
        assert "?" not in str(request.url)
        assert request.headers["authorization"] == f"Bearer {token}"
        _expect_json(request, payload)
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 9
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.operation("insights.extract")
def test_insights_extract_rejects_unencodable_text_without_leaking_transcript(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok")
    url = "https://api.getgist.com/insights/extractions"
    marker = "Need a calendar for me@example.org"
    payload = {
        "request_id": "interview-surrogate",
        "confirm": True,
        "messages": [
            {"from": "teammate", "text": f"{marker} \ud800 tail"},
            {"from": "customer", "text": "Another private sentence"},
        ],
    }
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"extraction": {"status": "queued"}})
    )

    with pytest.raises(ValueError) as exc_info:
        run(client.insights.extract(payload))

    error = exc_info.value
    assert type(error) is ValueError
    assert str(error) == "attributes contain text that cannot be encoded as UTF-8"
    for text in (str(error), repr(error)):
        assert marker not in text
        assert "Another private sentence" not in text
        assert "\ud800" not in text
        assert "interview-surrogate" not in text
    assert error.__cause__ is None
    assert error.__context__ is None
    assert len(route.calls) == 0
    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-399")
@pytest.mark.operation("insights.extraction")
def test_insights_extraction_fetches_an_extraction_by_opaque_request_id_in_any_state(
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    base = "https://api.getgist.com"
    opaque_id = "interview/42 +@.v1"
    opaque_url = f"{base}/insights/extractions/interview%2F42%20%2B%40%2Ev1"
    completed_url = f"{base}/insights/extractions/interview-42"
    failed_url = f"{base}/insights/extractions/failed-42"
    running = {"status": "running", "candidates": []}
    completed = {
        "status": "completed",
        "candidates": [{"quote": "Need a calendar", "from": "customer"}],
    }
    failed = {"status": "failed", "error": "outcome_unknown"}
    opaque_route = respx_mock.get(opaque_url).mock(
        return_value=httpx.Response(200, json={"extraction": running})
    )
    completed_route = respx_mock.get(completed_url).mock(
        return_value=httpx.Response(200, json={"extraction": completed})
    )
    failed_route = respx_mock.get(failed_url).mock(
        return_value=httpx.Response(200, json={"extraction": failed})
    )

    results = [
        run(insights.extraction(opaque_id)),
        run(insights.extraction("interview-42")),
        run(insights.extraction("failed-42")),
    ]

    assert results == [running, completed, failed]
    for route, url in (
        (opaque_route, opaque_url),
        (completed_route, completed_url),
        (failed_route, failed_url),
    ):
        assert len(route.calls) == 1
        request = route.calls[0].request
        assert request.method == "GET"
        assert str(request.url) == url
        assert request.headers["authorization"] == "Bearer tok"
        assert request.content == b""
        assert "content-type" not in request.headers
    assert (
        opaque_route.calls[0].request.url.raw_path
        == b"/insights/extractions/interview%2F42%20%2B%40%2Ev1"
    )
    assert len(respx_mock.calls) == 3
    assert all(call.request.method != "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.case("RES-400")
@pytest.mark.operation("insights.extraction")
def test_insights_extraction_scopes_key_and_surfaces_permission_missing_validation_and_retry(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    base = "https://api.getgist.com"
    pauses: list[float] = []
    client = make_client(access_token="tok")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    readonly = make_client(access_token="sk-gist-read-only")
    other = make_client(access_token="other-full-key")
    oauth = make_client(access_token="oauth-no-extraction")
    completed = {"status": "completed", "candidates": [{"quote": "Need a calendar"}]}
    queued = {"status": "queued"}
    shared_url = f"{base}/insights/extractions/shared-42"
    invalid_url = f"{base}/insights/extractions/bad%2Eid"
    oauth_url = f"{base}/insights/extractions/oauth-42"
    retry_url = f"{base}/insights/extractions/retry-42"
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    missing = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Insight_extraction",
            }
        ]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    unavailable = {"status": "error", "errors": "Unavailable"}
    authentication = {
        "errors": [{"code": "authentication_failed", "message": "Invalid access token"}]
    }
    shared_tokens: list[str] = []

    def handle_shared(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["authorization"]
        shared_tokens.append(authorization)
        if authorization == "Bearer tok":
            return httpx.Response(200, json={"extraction": completed})
        if authorization == "Bearer sk-gist-read-only":
            return httpx.Response(403, json=forbidden)
        assert authorization == "Bearer other-full-key"
        return httpx.Response(404, json=missing)

    shared_route = respx_mock.get(shared_url).mock(side_effect=handle_shared)
    invalid_route = respx_mock.get(invalid_url).mock(return_value=httpx.Response(422, json=invalid))
    oauth_route = respx_mock.get(oauth_url).mock(
        return_value=httpx.Response(401, json=authentication)
    )
    retry_route = respx_mock.get(retry_url).mock(
        side_effect=[
            httpx.Response(503, json=unavailable),
            httpx.Response(200, json={"extraction": queued}),
        ]
    )

    assert run(client.insights.extraction("shared-42")) == completed
    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.insights.extraction("shared-42"))
    assert readonly_info.value.status == 403
    assert readonly_info.value.code == "action_forbidden"
    assert readonly_info.value.message == "Feedback access denied"
    assert "sk-gist-read-only" not in str(readonly_info.value)
    with pytest.raises(NotFoundError) as missing_info:
        run(other.insights.extraction("shared-42"))
    assert missing_info.value.status == 404
    assert missing_info.value.code == "not_found"
    assert missing_info.value.message == "Couldn't find Insight_extraction"
    assert "other-full-key" not in str(missing_info.value)
    with pytest.raises(UnprocessableEntityError) as invalid_info:
        run(client.insights.extraction("bad.id"))
    assert invalid_info.value.status == 422
    assert invalid_info.value.code == "invalid_record"
    assert invalid_info.value.message == "Invalid Feedback parameters"
    with pytest.raises(AuthenticationError) as oauth_info:
        run(oauth.insights.extraction("oauth-42"))
    assert oauth_info.value.status == 401
    assert oauth_info.value.code == "authentication_failed"
    assert oauth_info.value.message == "Invalid access token"
    assert "oauth-no-extraction" not in str(oauth_info.value)
    assert run(retrying.insights.extraction("retry-42")) == queued
    for text in (
        repr(client),
        repr(retrying),
        repr(readonly),
        repr(other),
        repr(oauth),
        repr(client.insights),
    ):
        assert "tok" not in text
        assert "sk-gist-read-only" not in text
        assert "other-full-key" not in text
        assert "oauth-no-extraction" not in text
    assert shared_tokens == ["Bearer tok", "Bearer sk-gist-read-only", "Bearer other-full-key"]
    assert len(shared_route.calls) == 3
    assert len(invalid_route.calls) == 1
    assert len(oauth_route.calls) == 1
    assert len(retry_route.calls) == 2
    for call in shared_route.calls:
        request = call.request
        assert request.method == "GET"
        assert str(request.url) == shared_url
        assert request.content == b""
        assert "content-type" not in request.headers
        assert "?" not in str(request.url)
    invalid_request = invalid_route.calls[0].request
    assert invalid_request.method == "GET"
    assert invalid_request.url.raw_path == b"/insights/extractions/bad%2Eid"
    assert str(invalid_request.url) == invalid_url
    assert invalid_request.headers["authorization"] == "Bearer tok"
    assert invalid_request.content == b""
    assert "content-type" not in invalid_request.headers
    oauth_request = oauth_route.calls[0].request
    assert oauth_request.method == "GET"
    assert str(oauth_request.url) == oauth_url
    assert oauth_request.headers["authorization"] == "Bearer oauth-no-extraction"
    assert oauth_request.content == b""
    assert "content-type" not in oauth_request.headers
    for call in retry_route.calls:
        request = call.request
        assert request.method == "GET"
        assert str(request.url) == retry_url
        assert request.headers["authorization"] == "Bearer tok"
        assert request.content == b""
        assert "content-type" not in request.headers
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 7
    assert all(call.request.method != "POST" for call in respx_mock.calls)


@pytest.mark.operation("insights.list")
def test_insights_resource_is_built_once_without_leaking_credentials(
    mode: str,
    make_client: Callable[..., Any],
) -> None:
    client = make_client(access_token="secret-token")

    reader = client.insights

    assert type(reader).__name__ == ("AsyncInsights" if mode == "async" else "Insights")
    assert reader is client.insights
    assert "secret-token" not in repr(reader)
    assert "secret-token" not in repr(client)


@pytest.mark.operation("insights.find")
@pytest.mark.operation("insights.create")
@pytest.mark.operation("insights.update")
@pytest.mark.operation("insights.extract")
@pytest.mark.operation("insights.extraction")
def test_insights_rejects_invalid_ids_and_non_mapping_attrs_before_io(
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    def id_calls(value: Any) -> tuple[Callable[[], Any], ...]:
        return (
            lambda: insights.find(value),
            lambda: insights.update(value, kind="asked"),
        )

    for value in (None, "", "   "):
        for call in id_calls(value):
            with pytest.raises(ValueError, match="^id is required$"):
                run(call())
        with pytest.raises(ValueError, match="^request_id is required$"):
            run(insights.extraction(value))
    for value in (".", ".."):
        for call in id_calls(value):
            with pytest.raises(ValueError, match="^id is invalid$"):
                run(call())
        with pytest.raises(ValueError, match="^request_id is invalid$"):
            run(insights.extraction(value))
    for value in (True, 1.5, []):
        for call in id_calls(value):
            with pytest.raises(TypeError, match="^id must be a string or integer$"):
                run(call())
        with pytest.raises(TypeError, match="^request_id must be a string or integer$"):
            run(insights.extraction(value))
    with pytest.raises(ValueError, match="^id is invalid$"):
        run(insights.update(".", "bad"))
    with pytest.raises(TypeError):
        run(insights.extraction(request_id="interview-42"))
    for bad in ("bad", ["bad"], 42):
        with pytest.raises(TypeError, match="^attributes must be a mapping$"):
            run(insights.create(bad))
        with pytest.raises(TypeError, match="^attributes must be a mapping$"):
            run(insights.update(42, bad))
        with pytest.raises(TypeError, match="^attributes must be a mapping$"):
            run(insights.extract(bad))
    assert len(respx_mock.calls) == 0


@pytest.mark.operation("insights.find")
@pytest.mark.operation("insights.update")
def test_insights_percent_encodes_insight_path_segment_once(
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    insight_id = "a/b +@.x"
    raw_path = b"/insights/a%2Fb%20%2B%40%2Ex"
    url = "https://api.getgist.com/insights/a%2Fb%20%2B%40%2Ex"
    find_route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"insight": EXTERNAL_INSIGHT})
    )
    update_route = respx_mock.patch(url).mock(
        return_value=httpx.Response(200, json={"insight": EXTERNAL_INSIGHT})
    )

    assert run(insights.find(insight_id)) == EXTERNAL_INSIGHT
    assert run(insights.update(insight_id, kind="asked")) == EXTERNAL_INSIGHT

    for route, method, expected_body in (
        (find_route, "GET", None),
        (update_route, "PATCH", {"kind": "asked"}),
    ):
        assert len(route.calls) == 1
        request = route.calls[0].request
        assert request.method == method
        assert request.url.raw_path == raw_path
        if expected_body is None:
            assert request.content == b""
            assert "content-type" not in request.headers
        else:
            _expect_json(request, expected_body)
    assert len(respx_mock.calls) == 2


@pytest.mark.operation("insights.create")
@pytest.mark.operation("insights.update")
def test_insights_merges_attrs_with_keywords_preserving_explicit_nulls_and_omissions(
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    create_url = "https://api.getgist.com/insights"
    update_url = "https://api.getgist.com/insights/42"
    create_attrs = {
        "quote": "Old",
        "origin": "external",
        "kind": "asked",
        "said_at": "2026-12-01T09:00:00Z",
        "source_url": "https://example.org/old",
    }
    create_snapshot = copy.deepcopy(create_attrs)
    create_body = {
        "quote": "New",
        "origin": "external",
        "kind": "asked",
        "said_at": "2026-12-01T09:00:00Z",
        "source_url": None,
    }
    update_attrs = {"kind": "asked", "idea_id": 7}
    update_snapshot = copy.deepcopy(update_attrs)
    update_body = {"kind": "struggled", "idea_id": None}
    omitted_body = {"kind": "asked"}
    create_route = respx_mock.post(create_url).mock(
        return_value=httpx.Response(200, json={"insight": EXTERNAL_INSIGHT})
    )
    update_route = respx_mock.patch(update_url).mock(
        side_effect=[
            httpx.Response(200, json={"insight": EXTERNAL_INSIGHT}),
            httpx.Response(200, json={"insight": EXTERNAL_INSIGHT}),
        ]
    )

    assert run(insights.create(create_attrs, quote="New", source_url=None)) == EXTERNAL_INSIGHT
    assert (
        run(insights.update(42, update_attrs, kind="struggled", idea_id=None)) == EXTERNAL_INSIGHT
    )
    assert run(insights.update(42, kind="asked")) == EXTERNAL_INSIGHT

    assert create_attrs == create_snapshot
    assert update_attrs == update_snapshot
    assert len(create_route.calls) == 1
    create_request = create_route.calls[0].request
    _expect_json(create_request, create_body)
    assert b'"source_url":null' in create_request.content
    assert len(update_route.calls) == 2
    _expect_json(update_route.calls[0].request, update_body)
    assert update_route.calls[0].request.content == b'{"kind":"struggled","idea_id":null}'
    _expect_json(update_route.calls[1].request, omitted_body)
    assert update_route.calls[1].request.content == b'{"kind":"asked"}'
    assert b"idea_id" not in update_route.calls[1].request.content
    assert len(respx_mock.calls) == 3


@pytest.mark.operation("insights.list")
@pytest.mark.operation("insights.find")
@pytest.mark.operation("insights.create")
@pytest.mark.operation("insights.update")
def test_insights_maps_authentication_read_only_permission_validation_not_found_and_http200_errors(
    run: Callable[[Any], Any],
    insights: Any,
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-read-ideas")
    base = "https://api.getgist.com"
    auth_error = {
        "errors": [
            {
                "code": "authentication_failed",
                "message": "Access token is missing in the request",
            }
        ]
    }
    read_only_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    not_found = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Insight",
            }
        ]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    shared_errors = {"errors": ["Something went wrong. Please try again later."]}
    create_payload = {
        "origin": "external",
        "kind": "asked",
        "quote": "Export",
        "said_at": "2026-12-01T09:00:00Z",
    }
    nested_payload = {**create_payload, "metadata": {"private": True}}
    nested_snapshot = copy.deepcopy(nested_payload)
    update_payload = {"source_url": None}
    update_snapshot = copy.deepcopy(update_payload)
    invalid_update_payload = {"origin": "gist"}
    invalid_update_snapshot = copy.deepcopy(invalid_update_payload)

    def handle_list(request: httpx.Request) -> httpx.Response:
        query = request.url.query.decode()
        if query == "page=0":
            return httpx.Response(422, json=invalid)
        if query == "q=error200":
            return httpx.Response(200, json=shared_errors)
        assert query == ""
        return httpx.Response(401, json=auth_error)

    list_route = respx_mock.get(f"{base}/insights").mock(side_effect=handle_list)
    create_route = respx_mock.post(f"{base}/insights").mock(
        side_effect=[
            httpx.Response(403, json=read_only_error),
            httpx.Response(422, json=invalid),
        ]
    )
    update_route = respx_mock.patch(f"{base}/insights/42").mock(
        return_value=httpx.Response(403, json=read_only_error)
    )
    denied_route = respx_mock.get(f"{base}/insights/43").mock(
        return_value=httpx.Response(403, json=forbidden)
    )
    missing_route = respx_mock.get(f"{base}/insights/44").mock(
        return_value=httpx.Response(404, json=not_found)
    )
    invalid_update_route = respx_mock.patch(f"{base}/insights/45").mock(
        return_value=httpx.Response(422, json=invalid)
    )
    find_error_200_route = respx_mock.get(f"{base}/insights/46").mock(
        return_value=httpx.Response(200, json=shared_errors)
    )

    with pytest.raises(AuthenticationError) as auth_info:
        run(insights.list())
    assert auth_info.value.status == 401
    assert auth_info.value.code == "authentication_failed"
    assert auth_info.value.message == "Access token is missing in the request"

    with pytest.raises(PermissionError) as read_only_create_info:
        run(readonly.insights.create(create_payload))
    assert read_only_create_info.value.status == 403
    assert read_only_create_info.value.code == "action_forbidden"
    assert read_only_create_info.value.message == "This API key is read only"

    with pytest.raises(PermissionError) as read_only_update_info:
        run(readonly.insights.update(42, update_payload))
    assert read_only_update_info.value.status == 403
    assert read_only_update_info.value.code == "action_forbidden"
    assert read_only_update_info.value.message == "This API key is read only"

    with pytest.raises(PermissionError) as denied_info:
        run(oauth.insights.find(43))
    assert denied_info.value.status == 403
    assert denied_info.value.code == "action_forbidden"
    assert denied_info.value.message == "Feedback access denied"

    with pytest.raises(NotFoundError) as missing_info:
        run(insights.find(44))
    assert missing_info.value.status == 404
    assert missing_info.value.code == "not_found"
    assert missing_info.value.message == "Couldn't find Insight"

    with pytest.raises(UnprocessableEntityError) as invalid_list_info:
        run(insights.list(page=0))
    assert invalid_list_info.value.status == 422
    assert invalid_list_info.value.code == "invalid_record"
    assert invalid_list_info.value.message == "Invalid Feedback parameters"

    with pytest.raises(UnprocessableEntityError) as nested_info:
        run(insights.create(nested_payload))
    assert nested_info.value.status == 422
    assert nested_info.value.code == "invalid_record"
    assert nested_info.value.message == "Invalid Feedback parameters"
    assert nested_payload == nested_snapshot

    with pytest.raises(UnprocessableEntityError) as invalid_update_info:
        run(insights.update(45, invalid_update_payload))
    assert invalid_update_info.value.status == 422
    assert invalid_update_info.value.code == "invalid_record"
    assert invalid_update_info.value.message == "Invalid Feedback parameters"
    assert invalid_update_payload == invalid_update_snapshot

    with pytest.raises(UnprocessableEntityError) as list_200_info:
        run(insights.list(q="error200"))
    assert list_200_info.value.status == 200
    assert list_200_info.value.message == "Something went wrong. Please try again later."

    with pytest.raises(UnprocessableEntityError) as find_200_info:
        run(insights.find(46))
    assert find_200_info.value.status == 200
    assert find_200_info.value.message == "Something went wrong. Please try again later."

    assert update_payload == update_snapshot
    assert [str(call.request.url) for call in list_route.calls] == [
        f"{base}/insights",
        f"{base}/insights?page=0",
        f"{base}/insights?q=error200",
    ]
    for call in list_route.calls:
        request = call.request
        assert request.method == "GET"
        assert request.headers["authorization"] == "Bearer tok"
        assert request.content == b""
        assert "content-type" not in request.headers
    assert len(create_route.calls) == 2
    _expect_json(create_route.calls[0].request, create_payload)
    assert create_route.calls[0].request.headers["authorization"] == "Bearer sk-gist-read-only"
    _expect_json(create_route.calls[1].request, nested_payload)
    assert nested_payload["metadata"] == {"private": True}
    expected_routes = (
        (update_route, f"{base}/insights/42", "sk-gist-read-only", update_payload),
        (denied_route, f"{base}/insights/43", "oauth-read-ideas", None),
        (missing_route, f"{base}/insights/44", "tok", None),
        (invalid_update_route, f"{base}/insights/45", "tok", invalid_update_payload),
        (find_error_200_route, f"{base}/insights/46", "tok", None),
    )
    for route, url, token, body in expected_routes:
        assert len(route.calls) == 1
        request = route.calls[0].request
        assert str(request.url) == url
        assert request.headers["authorization"] == f"Bearer {token}"
        if body is not None:
            _expect_json(request, body)
    assert len(respx_mock.calls) == 10


@pytest.mark.operation("insights.list")
@pytest.mark.operation("insights.find")
@pytest.mark.operation("insights.create")
@pytest.mark.operation("insights.update")
def test_insights_retries_get_list_and_find_and_429_writes_without_replaying_ambiguous_writes(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    insights = client.insights
    base = "https://api.getgist.com"
    list_url = f"{base}/insights?q=retry"
    find_url = f"{base}/insights/44"
    create_url = f"{base}/insights"
    update_url = f"{base}/insights/42"
    timeout_url = f"{base}/insights/43"
    rate_limit = {"message": "Too many requests"}
    unavailable = {"status": "error", "errors": "Unavailable"}
    retry_create_payload = {
        "origin": "external",
        "kind": "asked",
        "quote": "Export",
        "said_at": "2026-12-01T09:00:00Z",
        "request_id": "retry-1",
    }
    failed_create_payload = {
        **retry_create_payload,
        "request_id": "fail-1",
        "quote": "Lost",
    }
    update_payload = {"idea_id": None, "source_url": None}
    timeout_payload = {"kind": "struggled"}
    cleared = {**EXTERNAL_INSIGHT, "idea_id": None, "source_url": None}
    timeout = httpx.ReadTimeout("timed out")
    list_route = respx_mock.get(list_url).mock(
        side_effect=[
            httpx.Response(503, json=unavailable),
            httpx.Response(
                200,
                json={
                    "insights": [EXTERNAL_INSIGHT],
                    "total_count": 1,
                    "pages": {},
                },
            ),
        ]
    )
    find_route = respx_mock.get(find_url).mock(
        side_effect=[
            httpx.Response(503, json=unavailable),
            httpx.Response(200, json={"insight": EXTERNAL_INSIGHT}),
        ]
    )
    create_route = respx_mock.post(create_url).mock(
        side_effect=[
            httpx.Response(429, json=rate_limit),
            httpx.Response(200, json={"insight": EXTERNAL_INSIGHT}),
            httpx.Response(503, json=unavailable),
        ]
    )
    update_route = respx_mock.patch(update_url).mock(
        side_effect=[
            httpx.Response(429, json=rate_limit),
            httpx.Response(200, json={"insight": cleared}),
        ]
    )
    timeout_route = respx_mock.patch(timeout_url).mock(side_effect=[timeout])

    list_page = run(insights.list(q="retry"))

    assert isinstance(list_page, List if mode == "sync" else AsyncList)
    assert list_page.to_list() == [EXTERNAL_INSIGHT]
    assert run(insights.find(44)) == EXTERNAL_INSIGHT
    assert run(insights.create(retry_create_payload)) == EXTERNAL_INSIGHT
    assert run(insights.update(42, update_payload)) == cleared

    with pytest.raises(ServerError) as failed_info:
        run(insights.create(failed_create_payload))
    assert failed_info.value.status == 503
    assert failed_info.value.message == "Unavailable"

    with pytest.raises(ConnectionError) as timeout_info:
        run(insights.update(43, timeout_payload))
    assert timeout_info.value.cause is timeout

    assert len(list_route.calls) == 2
    for call in list_route.calls:
        request = call.request
        assert request.method == "GET"
        assert str(request.url) == list_url
        assert request.headers["authorization"] == "Bearer tok"
        assert request.content == b""
        assert "content-type" not in request.headers
    assert len(find_route.calls) == 2
    for call in find_route.calls:
        request = call.request
        assert request.method == "GET"
        assert str(request.url) == find_url
        assert request.headers["authorization"] == "Bearer tok"
        assert request.content == b""
        assert "content-type" not in request.headers
    assert len(create_route.calls) == 3
    _expect_json(create_route.calls[0].request, retry_create_payload)
    _expect_json(create_route.calls[1].request, retry_create_payload)
    _expect_json(create_route.calls[2].request, failed_create_payload)
    assert create_route.calls[2].request.headers["authorization"] == "Bearer tok"
    assert len(update_route.calls) == 2
    _expect_json(update_route.calls[0].request, update_payload)
    _expect_json(update_route.calls[1].request, update_payload)
    assert len(timeout_route.calls) == 1
    _expect_json(timeout_route.calls[0].request, timeout_payload)
    assert len(pauses) == 4
    assert all(seconds > 0 for seconds in pauses)
    assert len(respx_mock.calls) == 10


@pytest.mark.operation("insights.list")
def test_insights_list_follows_next_links_lazily_on_configured_host_and_stops_repeated_links(
    mode: str,
    run: Callable[[Any], Any],
    insights: Any,
    respx_mock: respx.MockRouter,
) -> None:
    first_url = "https://api.getgist.com/insights?page=1&per_page=1"
    next_link = "https://evil.example/insights?page=2&per_page=1"
    safe_next_url = "https://api.getgist.com/insights?page=2&per_page=1"
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "insights": [EXTERNAL_INSIGHT],
                "total_count": 2,
                "pages": {"next": next_link},
            },
        )
    )
    second_route = respx_mock.get(safe_next_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "insights": [SECOND_INSIGHT],
                "total_count": 2,
                "pages": {"next": next_link},
            },
        )
    )

    page = run(insights.list(page=1, per_page=1))

    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 0
    iterator = page.auto_paging_iter()
    if mode == "sync":
        assert next(iterator) == EXTERNAL_INSIGHT
        assert len(second_route.calls) == 0
        iterator.close()
        records = list(page.auto_paging_iter())
    else:

        async def collect() -> list[Any]:
            async_iterator = page.auto_paging_iter()
            first = await async_iterator.__anext__()
            assert first == EXTERNAL_INSIGHT
            assert len(second_route.calls) == 0
            await async_iterator.aclose()
            return [record async for record in page.auto_paging_iter()]

        records = run(collect())

    assert records == [EXTERNAL_INSIGHT, SECOND_INSIGHT]
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 1
    assert str(second_route.calls[0].request.url) == safe_next_url
    assert len(respx_mock.calls) == 2
    assert all("evil.example" not in str(call.request.url) for call in respx_mock.calls)
