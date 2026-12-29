from __future__ import annotations

import copy
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import (
    AsyncList,
    AuthenticationError,
    BadRequestError,
    ConnectionError,
    List,
    NotFoundError,
    PermissionError,
    ServerError,
    UnprocessableEntityError,
)

TICKET = {
    "id": 7,
    "number": 42,
    "kind": "internal",
    "title": "Refund escalation",
    "description": None,
    "ticket_type": {"id": 9, "name": "Refund request", "icon": "refund"},
    "ticket_state": {
        "id": 3,
        "category": "submitted",
        "team_label": "New",
        "customer_label": "Received",
    },
    "fields": [],
    "contact": None,
    "company_id": None,
    "team_assigned_id": None,
    "teammate_assigned_id": None,
    "open": True,
    "state": "open",
    "snoozed_until": None,
    "conversation_id": None,
    "linked_conversation_id": 42,
    "shared": False,
    "created_by": {"id": 5, "name": "Ada"},
    "created_at": 1735000000,
    "updated_at": 1735000100,
    "state_changed_at": 1735000000,
    "first_resolved_at": None,
    "last_resolved_at": None,
    "url": "https://api.getgist.com/tickets/7",
}


def _expect_json(request: httpx.Request, expected: dict[str, Any]) -> None:
    assert request.headers["content-type"] == "application/json"
    assert (
        request.content == json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode()
    )


@pytest.fixture
def tickets(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").tickets


@pytest.mark.case("RES-335")
@pytest.mark.operation("tickets.list")
def test_tickets_list_filters_by_kind_and_returns_a_tickets_list(
    mode: str,
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = (
        "https://api.getgist.com/tickets"
        "?kind=internal&page=2&per_page=50&order_by=updated_at&order=desc"
    )
    page_metadata = {"first": url, "last": url}
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(
            200,
            json={"tickets": [TICKET], "pages": page_metadata},
        )
    )

    page = run(
        tickets.list(
            kind="internal",
            page=2,
            per_page=50,
            order_by="updated_at",
            order="desc",
        )
    )

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [TICKET]
    assert page.pages == page_metadata
    assert page.has_next_page is False
    assert run(page.next_page()) is None
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-336")
@pytest.mark.operation("tickets.list")
def test_tickets_list_treats_empty_tickets_object_as_empty_and_follows_ascending_bound_cursor(
    mode: str,
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    empty_url = "https://api.getgist.com/tickets?kind=customer"
    cursor = "WyJ1cGRhdGVkX2F0IiwiYXNjIiwxNzM1MDAwMDAwMDAwMDAwLDdd.1735000001000000"
    next_cursor = "WyJ1cGRhdGVkX2F0IiwiYXNjIiwxNzM1MDAwMDAwMDAwMDAwLDhd.1735000001000000"
    cursor_url = (
        "https://api.getgist.com/tickets"
        f"?kind=internal&order_by=updated_at&order=asc&starting_after={cursor}"
    )
    next_url = (
        "https://api.getgist.com/tickets"
        f"?kind=internal&order_by=updated_at&order=asc&starting_after={next_cursor}"
    )
    empty_route = respx_mock.get(empty_url).mock(
        return_value=httpx.Response(200, json={"tickets": {}})
    )
    cursor_route = respx_mock.get(cursor_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "tickets": [TICKET],
                "pages": {"next": next_url, "starting_after": next_cursor},
            },
        )
    )
    next_route = respx_mock.get(next_url).mock(
        return_value=httpx.Response(200, json={"tickets": {}})
    )

    empty = run(tickets.list(kind="customer"))
    cursor_page = run(
        tickets.list(
            kind="internal",
            order_by="updated_at",
            order="asc",
            starting_after=cursor,
        )
    )

    assert isinstance(empty, List if mode == "sync" else AsyncList)
    assert empty.to_list() == []
    assert empty.pages == {}
    assert empty.has_next_page is False
    assert run(empty.next_page()) is None
    assert isinstance(cursor_page, List if mode == "sync" else AsyncList)
    assert cursor_page.to_list() == [TICKET]
    assert cursor_page.pages == {"next": next_url, "starting_after": next_cursor}
    assert cursor_page.has_next_page is True
    assert len(next_route.calls) == 0
    assert str(cursor_route.calls[0].request.url) == cursor_url
    assert cursor_route.calls[0].request.headers["authorization"] == "Bearer tok"
    assert cursor_route.calls[0].request.content == b""
    assert "content-type" not in cursor_route.calls[0].request.headers

    second = run(cursor_page.next_page())

    assert second is not None
    assert isinstance(second, List if mode == "sync" else AsyncList)
    assert second.to_list() == []
    assert second.pages == {}
    assert second.has_next_page is False
    assert run(second.next_page()) is None
    assert len(empty_route.calls) == 1
    assert len(cursor_route.calls) == 1
    assert len(next_route.calls) == 1
    assert str(empty_route.calls[0].request.url) == empty_url
    assert str(next_route.calls[0].request.url) == next_url
    assert next_route.calls[0].request.headers["authorization"] == "Bearer tok"
    assert next_route.calls[0].request.content == b""
    assert "content-type" not in next_route.calls[0].request.headers


@pytest.mark.case("RES-336")
@pytest.mark.operation("tickets.list")
def test_tickets_list_auto_paging_stops_on_empty_tickets_object(
    mode: str,
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    cursor = "WyJ1cGRhdGVkX2F0IiwiYXNjIiwxNzM1MDAwMDAwMDAwMDAwLDld.1735000002000000"
    next_cursor = "WyJ1cGRhdGVkX2F0IiwiYXNjIiwxNzM1MDAwMDAwMDAwMDAwLDEwXQ.1735000003000000"
    first_url = (
        "https://api.getgist.com/tickets"
        f"?kind=internal&order_by=updated_at&order=asc&starting_after={cursor}"
    )
    next_url = (
        "https://api.getgist.com/tickets"
        f"?kind=internal&order_by=updated_at&order=asc&starting_after={next_cursor}"
    )
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "tickets": [TICKET],
                "pages": {"next": next_url, "starting_after": next_cursor},
            },
        )
    )
    next_route = respx_mock.get(next_url).mock(
        return_value=httpx.Response(200, json={"tickets": {}})
    )
    page = run(
        tickets.list(
            kind="internal",
            order_by="updated_at",
            order="asc",
            starting_after=cursor,
        )
    )

    if mode == "sync":
        collected = list(page.auto_paging_iter())
    else:

        async def gather() -> list[Any]:
            return [item async for item in page.auto_paging_iter()]

        collected = run(gather())

    assert collected == [TICKET]
    assert len(first_route.calls) == 1
    assert len(next_route.calls) == 1
    assert str(next_route.calls[0].request.url) == next_url
    assert len(respx_mock.calls) == 2


@pytest.mark.operation("tickets.list")
def test_tickets_list_passes_sort_and_omits_nil_filters(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets?sort=created_at&order=asc&kind=customer"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"tickets": [], "pages": {}})
    )

    page = run(
        tickets.list(
            sort="created_at",
            order="asc",
            kind="customer",
            page=None,
            per_page=None,
            starting_after=None,
        )
    )

    assert page.to_list() == []
    assert page.pages == {}
    assert len(route.calls) == 1
    assert str(route.calls[0].request.url) == url


@pytest.mark.case("RES-337")
@pytest.mark.operation("tickets.find")
def test_tickets_find_fetches_by_id_and_unwraps_ticket_envelope(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"ticket": TICKET, "extra": "ignored"})
    )

    result = run(tickets.find(7))

    assert result == TICKET
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-338")
@pytest.mark.operation("tickets.find")
def test_tickets_find_raises_not_found_when_workspace_or_ticket_is_unavailable(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7"
    errors = [
        {
            "code": "not_found",
            "field": "id",
            "value": "7",
            "message": "Couldn't find Ticket",
        }
    ]
    route = respx_mock.get(url).mock(return_value=httpx.Response(404, json={"errors": errors}))

    with pytest.raises(NotFoundError) as exc_info:
        run(tickets.find(7))

    error = exc_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Ticket"
    assert error.errors == errors
    assert len(route.calls) == 1
    assert str(route.calls[0].request.url) == url
    assert route.calls[0].request.headers["authorization"] == "Bearer tok"


@pytest.mark.operation("tickets.find")
def test_tickets_find_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(tickets.find(value))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(tickets.find(value))
    with pytest.raises(TypeError, match="^id must be a string or integer$"):
        run(tickets.find(True))

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("ticket_types.list")
@pytest.mark.operation("ticket_states.list")
@pytest.mark.operation("tickets.list")
def test_ticket_reads_map_invalid_kind_auth_and_scope_errors(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok")
    kind_url = "https://api.getgist.com/tickets?kind=other"
    states_url = "https://api.getgist.com/ticket_states"
    types_url = "https://api.getgist.com/ticket_types"
    kind_route = respx_mock.get(kind_url).mock(
        return_value=httpx.Response(
            400,
            json={
                "errors": [
                    {"code": "invalid_parameters", "message": "Invalid kind"},
                ]
            },
        )
    )
    states_route = respx_mock.get(states_url).mock(
        return_value=httpx.Response(
            401,
            json={
                "errors": [
                    {
                        "code": "authentication_failed",
                        "message": "Access token is missing in the request",
                    }
                ]
            },
        )
    )
    types_route = respx_mock.get(types_url).mock(return_value=httpx.Response(403, content=b""))

    with pytest.raises(BadRequestError) as bad_request:
        run(client.tickets.list(kind="other"))
    assert bad_request.value.status == 400
    assert bad_request.value.code == "invalid_parameters"
    assert bad_request.value.message == "Invalid kind"
    with pytest.raises(AuthenticationError) as authentication:
        run(client.ticket_states.list())
    assert authentication.value.status == 401
    assert authentication.value.code == "authentication_failed"
    assert authentication.value.message == "Access token is missing in the request"
    with pytest.raises(PermissionError) as permission:
        run(client.ticket_types.list())
    assert permission.value.status == 403
    assert permission.value.message == "HTTP 403"
    assert len(kind_route.calls) == 1
    assert len(states_route.calls) == 1
    assert len(types_route.calls) == 1


@pytest.mark.case("RES-339")
@pytest.mark.operation("tickets.search")
def test_tickets_search_posts_nested_filter_query_with_time_filters(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    filter_query = [
        {
            "criteria": [
                {"key": "kind", "operator": "=", "value": "internal"},
                {"key": "title", "operator": "~", "value": "refund"},
            ]
        },
        {"criteria": [{"key": "ticket_state_id", "operator": "IN", "value": [3, 5]}]},
    ]
    url = (
        "https://api.getgist.com/tickets/search?page=2&per_page=10"
        "&order_by=created_at&order=asc&created_since=1735000000&updated_since=1735000100"
    )
    page_metadata = {"first": url, "last": url}
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"tickets": [TICKET], "pages": page_metadata})
    )
    client = make_client(access_token="sk-gist-read-only")

    page = run(
        client.tickets.search(
            filter_query,
            page=2,
            per_page=10,
            order_by="created_at",
            order="asc",
            created_since=1_735_000_000,
            updated_since=1_735_000_100,
        )
    )

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [TICKET]
    assert page.pages == page_metadata
    assert page.has_next_page is False
    assert run(page.next_page()) is None
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer sk-gist-read-only"
    assert request.headers["content-type"] == "application/json"
    assert (
        request.content
        == json.dumps({"filter_query": filter_query}, separators=(",", ":")).encode()
    )
    assert len(respx_mock.calls) == 1


@pytest.mark.case("RES-340")
@pytest.mark.operation("tickets.search")
def test_tickets_search_reposts_snapshotted_body_across_cursor_pages_until_empty(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="sk-gist-read-only")
    filter_query = [
        {"criteria": [{"key": "title", "operator": "~", "value": "refund"}]},
        {"criteria": [{"key": "ticket_state_id", "operator": "IN", "value": [3, 5]}]},
    ]
    snapshot = copy.deepcopy(filter_query)
    other_ticket = {**TICKET, "id": 8, "number": 43, "title": "Billing"}
    cursor = "WyJ1cGRhdGVkX2F0IiwiYXNjIiwxNzM1MDAwMDAwMDAwMDAwLDdd.1735000001000000"
    next_cursor = "WyJ1cGRhdGVkX2F0IiwiYXNjIiwxNzM1MDAwMDAwMDAwMDAwLDhd.1735000001000000"
    base_url = (
        "https://api.getgist.com/tickets/search?order_by=updated_at&order=asc&per_page=2"
        "&created_since=1735000000&updated_since=1735000100"
    )
    next_url = f"{base_url}&starting_after={cursor}"
    last_url = f"{base_url}&starting_after={next_cursor}"
    expected_body = json.dumps({"filter_query": snapshot}, separators=(",", ":")).encode()

    def first_response(request: httpx.Request) -> httpx.Response:
        # Simulate a caller editing the filter before the response arrives.
        filter_query[0]["criteria"][0]["value"] = "in flight"
        return httpx.Response(
            200,
            json={
                "tickets": [TICKET],
                "pages": {"next": next_url, "starting_after": cursor},
            },
        )

    first_route = respx_mock.post(base_url).mock(side_effect=first_response)
    second_route = respx_mock.post(next_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "tickets": [other_ticket],
                "pages": {"next": last_url, "starting_after": next_cursor},
            },
        )
    )
    third_route = respx_mock.post(last_url).mock(
        return_value=httpx.Response(200, json={"tickets": {}})
    )
    empty_route = respx_mock.post("https://api.getgist.com/tickets/search").mock(
        return_value=httpx.Response(200, json={"tickets": {}})
    )

    empty = run(client.tickets.search())
    first = run(
        client.tickets.search(
            filter_query,
            order_by="updated_at",
            order="asc",
            per_page=2,
            created_since=1_735_000_000,
            updated_since=1_735_000_100,
        )
    )

    assert isinstance(empty, List if mode == "sync" else AsyncList)
    assert empty.to_list() == []
    assert empty.pages == {}
    assert empty.has_next_page is False
    assert run(empty.next_page()) is None
    assert isinstance(first, List if mode == "sync" else AsyncList)
    assert first.to_list() == [TICKET]
    assert first.pages == {"next": next_url, "starting_after": cursor}
    assert first.has_next_page is True
    assert len(empty_route.calls) == 1
    assert empty_route.calls[0].request.content == b'{"filter_query":[]}'
    assert len(first_route.calls) == 1
    assert first_route.calls[0].request.content == expected_body
    assert len(second_route.calls) == 0

    filter_query[0]["criteria"][0]["value"] = "tampered"
    filter_query[1]["criteria"][0]["value"].append(99)

    second = run(first.next_page())

    assert second is not None
    assert isinstance(second, List if mode == "sync" else AsyncList)
    assert second.to_list() == [other_ticket]
    assert second.pages == {"next": last_url, "starting_after": next_cursor}
    assert second.has_next_page is True
    assert len(second_route.calls) == 1
    assert second_route.calls[0].request.content == expected_body
    assert len(third_route.calls) == 0

    third = run(second.next_page())

    assert third is not None
    assert isinstance(third, List if mode == "sync" else AsyncList)
    assert third.to_list() == []
    assert third.pages == {}
    assert third.has_next_page is False
    assert run(third.next_page()) is None
    assert len(third_route.calls) == 1
    assert third_route.calls[0].request.content == expected_body
    assert len(respx_mock.calls) == 4
    assert all(call.request.method == "POST" for call in respx_mock.calls)


@pytest.mark.operation("tickets.search")
def test_tickets_search_auto_paging_stops_on_repeated_next_link(
    mode: str,
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    filter_query = [{"criteria": [{"key": "kind", "operator": "=", "value": "internal"}]}]
    other_ticket = {**TICKET, "id": 8, "number": 43, "title": "Billing"}
    first_url = "https://api.getgist.com/tickets/search?per_page=1"
    next_url = "https://api.getgist.com/tickets/search?per_page=1&starting_after=repeat"
    first_route = respx_mock.post(first_url).mock(
        return_value=httpx.Response(
            200,
            json={"tickets": [TICKET], "pages": {"next": next_url}},
        )
    )
    second_route = respx_mock.post(next_url).mock(
        return_value=httpx.Response(
            200,
            json={"tickets": [other_ticket], "pages": {"next": next_url}},
        )
    )
    page = run(tickets.search(filter_query, per_page=1))

    if mode == "sync":
        records = list(page.auto_paging_iter())
    else:

        async def gather() -> list[Any]:
            return [item async for item in page.auto_paging_iter()]

        records = run(gather())

    assert records == [TICKET, other_ticket]
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 1
    expected_body = json.dumps({"filter_query": filter_query}, separators=(",", ":")).encode()
    assert first_route.calls[0].request.method == "POST"
    assert second_route.calls[0].request.method == "POST"
    assert first_route.calls[0].request.content == expected_body
    assert second_route.calls[0].request.content == expected_body
    assert len(respx_mock.calls) == 2


@pytest.mark.operation("tickets.search")
def test_tickets_search_auto_paging_stops_at_empty_tickets_object(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="sk-gist-read-only")
    filter_query = [{"criteria": [{"key": "kind", "operator": "=", "value": "internal"}]}]
    first_url = "https://api.getgist.com/tickets/search?order_by=updated_at&order=asc&per_page=2"
    next_url = f"{first_url}&starting_after=bound.1735000001000000"
    expected_body = json.dumps({"filter_query": filter_query}, separators=(",", ":")).encode()
    first_route = respx_mock.post(first_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "tickets": [TICKET],
                "pages": {"next": next_url, "starting_after": "bound.1735000001000000"},
            },
        )
    )
    next_route = respx_mock.post(next_url).mock(
        return_value=httpx.Response(200, json={"tickets": {}})
    )
    page = run(client.tickets.search(filter_query, order_by="updated_at", order="asc", per_page=2))
    assert len(next_route.calls) == 0

    if mode == "sync":
        records = list(page.auto_paging_iter())
    else:

        async def gather() -> list[Any]:
            return [item async for item in page.auto_paging_iter()]

        records = run(gather())

    assert records == [TICKET]
    assert len(first_route.calls) == 1
    assert len(next_route.calls) == 1
    assert first_route.calls[0].request.content == expected_body
    assert next_route.calls[0].request.content == expected_body
    assert len(respx_mock.calls) == 2


@pytest.mark.operation("tickets.search")
def test_tickets_search_does_not_retry_503_even_with_retries_enabled(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/search?page=1"
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(
            503,
            json={"status": "error", "errors": "Unavailable"},
        )
    )
    client = make_client(access_token="sk-gist-read-only", max_retries=2)

    with pytest.raises(ServerError) as exc_info:
        run(client.tickets.search([], page=1))

    assert exc_info.value.status == 503
    assert exc_info.value.message == "Unavailable"
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"filter_query":[]}'


@pytest.mark.operation("tickets.search")
def test_tickets_search_maps_errors_and_preserves_permissions(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok")
    urls = {
        "invalid_filter": "https://api.getgist.com/tickets/search?page=1",
        "pagination": "https://api.getgist.com/tickets/search?page=0",
        "unauthorized": "https://api.getgist.com/tickets/search?order=desc",
        "forbidden": "https://api.getgist.com/tickets/search?order=asc",
        "missing": "https://api.getgist.com/tickets/search?per_page=1",
        "errors": "https://api.getgist.com/tickets/search?per_page=2",
    }
    invalid_filter_route = respx_mock.post(urls["invalid_filter"]).mock(
        return_value=httpx.Response(
            400,
            json={
                "errors": [
                    {
                        "code": "invalid_parameters",
                        "message": "filter_query must be an array of blocks with criteria",
                    }
                ]
            },
        )
    )
    pagination_route = respx_mock.post(urls["pagination"]).mock(
        return_value=httpx.Response(
            400,
            json={
                "errors": [{"code": "invalid_parameters", "message": "Invalid ticket pagination"}]
            },
        )
    )
    unauthorized_route = respx_mock.post(urls["unauthorized"]).mock(
        return_value=httpx.Response(
            401,
            json={
                "errors": [
                    {
                        "code": "authentication_failed",
                        "message": "Access token is missing in the request",
                    }
                ]
            },
        )
    )
    forbidden_route = respx_mock.post(urls["forbidden"]).mock(
        return_value=httpx.Response(
            403,
            json={"errors": [{"code": "action_forbidden", "message": "Forbidden"}]},
        )
    )
    missing_route = respx_mock.post(urls["missing"]).mock(
        return_value=httpx.Response(
            404,
            json={
                "errors": [
                    {
                        "code": "not_found",
                        "field": "id",
                        "value": None,
                        "message": "Couldn't find Ticket",
                    }
                ]
            },
        )
    )
    errors_route = respx_mock.post(urls["errors"]).mock(
        return_value=httpx.Response(
            200,
            json={"errors": ["Something went wrong. Please try again later."]},
        )
    )

    with pytest.raises(BadRequestError) as invalid_filter:
        run(client.tickets.search("bad", page=1))  # type: ignore[arg-type]
    assert invalid_filter.value.status == 400
    assert invalid_filter.value.code == "invalid_parameters"
    assert invalid_filter.value.message == "filter_query must be an array of blocks with criteria"
    with pytest.raises(BadRequestError) as pagination:
        run(client.tickets.search([], page=0))
    assert pagination.value.status == 400
    assert pagination.value.code == "invalid_parameters"
    assert pagination.value.message == "Invalid ticket pagination"
    with pytest.raises(AuthenticationError) as unauthorized:
        run(client.tickets.search([], order="desc"))
    assert unauthorized.value.status == 401
    assert unauthorized.value.code == "authentication_failed"
    assert unauthorized.value.message == "Access token is missing in the request"
    with pytest.raises(PermissionError) as forbidden:
        run(client.tickets.search([], order="asc"))
    assert forbidden.value.status == 403
    assert forbidden.value.code == "action_forbidden"
    assert forbidden.value.message == "Forbidden"
    with pytest.raises(NotFoundError) as missing:
        run(client.tickets.search([], per_page=1))
    assert missing.value.status == 404
    assert missing.value.code == "not_found"
    assert missing.value.message == "Couldn't find Ticket"
    with pytest.raises(UnprocessableEntityError) as errors:
        run(client.tickets.search([], per_page=2))
    assert errors.value.status == 200
    assert errors.value.message == "Something went wrong. Please try again later."

    assert invalid_filter_route.calls[0].request.content == b'{"filter_query":"bad"}'
    assert invalid_filter_route.calls[0].request.method == "POST"
    assert pagination_route.calls[0].request.content == b'{"filter_query":[]}'
    assert unauthorized_route.calls[0].request.content == b'{"filter_query":[]}'
    assert forbidden_route.calls[0].request.content == b'{"filter_query":[]}'
    assert missing_route.calls[0].request.content == b'{"filter_query":[]}'
    assert errors_route.calls[0].request.content == b'{"filter_query":[]}'
    assert len(respx_mock.calls) == 6
    assert all(call.request.method == "POST" for call in respx_mock.calls)


@pytest.mark.case("RES-341")
@pytest.mark.operation("tickets.create")
def test_tickets_create_posts_customer_ticket_with_contact_message_actor_and_fields(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets"
    customer_ticket = {
        **TICKET,
        "id": 7,
        "kind": "customer",
        "title": "Refund",
        "description": "Charged twice",
        "company_id": 12,
        "team_assigned_id": None,
        "linked_conversation_id": None,
    }
    payload = {
        "ticket_type_id": 9,
        "ticket_state_id": 3,
        "company_id": 12,
        "title": "Refund",
        "description": "Charged twice",
        "fields": {"14": "Size", "15": True},
        "skip_notifications": False,
        "contact": {"email": "ada@example.com"},
        "message": {"body": "I was charged twice", "from": {"type": "contact"}},
        "teammate_id": 5,
    }
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(201, json={"ticket": customer_ticket})
    )
    fields = {"14": "Size", "15": True}

    result = run(
        tickets.create(
            ticket_type_id=9,
            ticket_state_id=3,
            company_id=12,
            title="Refund",
            description="Charged twice",
            fields=fields,
            skip_notifications=False,
            contact={"email": "ada@example.com"},
            message={"body": "I was charged twice", "from": {"type": "contact"}},
            teammate_id=5,
        )
    )

    assert result == customer_ticket
    assert fields == {"14": "Size", "15": True}
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)


@pytest.mark.case("RES-342")
@pytest.mark.operation("tickets.create")
def test_tickets_create_creates_internal_with_omitted_null_team_and_teammate_message(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets"
    internal_ticket = {
        **TICKET,
        "id": 8,
        "title": "Stock",
        "team_assigned_id": 6,
        "teammate_assigned_id": 5,
    }
    null_team_ticket = {**internal_ticket, "id": 9, "team_assigned_id": None}
    customer_ticket = {
        **TICKET,
        "id": 10,
        "kind": "customer",
        "title": "Follow up",
        "team_assigned_id": None,
        "teammate_assigned_id": None,
    }
    internal = {
        "ticket_type_id": 10,
        "title": "Stock",
        "contact": {"id": 42},
        "conversation_id": 77,
        "teammate_assigned_id": 5,
        "from": {"type": "bot"},
    }
    explicit_null = {
        "ticket_type_id": 10,
        "title": "Stock",
        "contact": {"id": 42},
        "conversation_id": 77,
        "team_assigned_id": None,
        "teammate_assigned_id": 5,
        "from": {"type": "bot"},
    }
    teammate_message = {
        "ticket_type_id": 9,
        "title": "Follow up",
        "contact": {"user_id": "buyer-1"},
        "message": {
            "body": "We are on it",
            "from": {"type": "teammate", "email": "ada@example.com"},
        },
        "email": "ada@example.com",
        "skip_notifications": False,
    }
    route = respx_mock.post(url).mock(
        side_effect=[
            httpx.Response(201, json={"ticket": internal_ticket}),
            httpx.Response(201, json={"ticket": null_team_ticket}),
            httpx.Response(201, json={"ticket": customer_ticket}),
        ]
    )

    first = run(
        tickets.create(
            ticket_type_id=10,
            title="Stock",
            contact={"id": 42},
            conversation_id=77,
            teammate_assigned_id=5,
            from_={"type": "bot"},
        )
    )
    second = run(
        tickets.create(
            ticket_type_id=10,
            title="Stock",
            contact={"id": 42},
            conversation_id=77,
            team_assigned_id=None,
            teammate_assigned_id=5,
            from_={"type": "bot"},
        )
    )
    third = run(
        tickets.create(
            ticket_type_id=9,
            title="Follow up",
            contact={"user_id": "buyer-1"},
            message={
                "body": "We are on it",
                "from": {"type": "teammate", "email": "ada@example.com"},
            },
            email="ada@example.com",
            skip_notifications=False,
        )
    )

    assert first["team_assigned_id"] == 6
    assert second["team_assigned_id"] is None
    assert third == customer_ticket
    assert len(route.calls) == 3
    requests = [call.request for call in route.calls]
    assert all(request.method == "POST" and str(request.url) == url for request in requests)
    assert all(request.headers["authorization"] == "Bearer tok" for request in requests)
    _expect_json(requests[0], internal)
    assert "team_assigned_id" not in json.loads(requests[0].content)
    _expect_json(requests[1], explicit_null)
    assert json.loads(requests[1].content)["team_assigned_id"] is None
    _expect_json(requests[2], teammate_message)


@pytest.mark.operation("tickets.create")
@pytest.mark.operation("tickets.update")
def test_ticket_writes_merge_attributes_map_from_keyword_and_reject_bad_attrs_before_io(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    create_url = "https://api.getgist.com/tickets"
    update_url = "https://api.getgist.com/tickets/7"
    create_route = respx_mock.post(create_url).mock(
        return_value=httpx.Response(201, json={"ticket": {"id": 7}})
    )
    update_route = respx_mock.patch(update_url).mock(
        return_value=httpx.Response(200, json={"ticket": {"id": 7}})
    )
    create_attrs = {"from": {"type": "contact"}, "from_": "literal", "title": "Refund"}
    create_snapshot = copy.deepcopy(create_attrs)
    update_attrs = {"title": "Old", "from_": "literal"}
    update_snapshot = copy.deepcopy(update_attrs)

    assert run(tickets.create(create_attrs, title="Override", from_={"type": "bot"})) == {"id": 7}
    _expect_json(
        create_route.calls[0].request,
        {"from": {"type": "bot"}, "from_": "literal", "title": "Override"},
    )
    assert create_attrs == create_snapshot

    assert run(
        tickets.update(
            7,
            update_attrs,
            from_={"type": "teammate", "teammate_id": 5},
        )
    ) == {"id": 7}
    _expect_json(
        update_route.calls[0].request,
        {
            "title": "Old",
            "from_": "literal",
            "from": {"type": "teammate", "teammate_id": 5},
        },
    )
    assert update_attrs == update_snapshot

    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(tickets.create("bad"))  # type: ignore[arg-type]
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(tickets.update(7, "bad"))  # type: ignore[arg-type]
    assert len(create_route.calls) == 1
    assert len(update_route.calls) == 1


@pytest.mark.operation("tickets.update")
def test_tickets_update_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(tickets.update(value, title="Changed"))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(tickets.update(value, title="Changed"))
    with pytest.raises(TypeError, match="^id must be a string or integer$"):
        run(tickets.update(True, title="Changed"))

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("tickets.create")
@pytest.mark.operation("tickets.update")
def test_ticket_writes_map_validation_and_scope_denial(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="sk-gist-read-only")
    create_url = "https://api.getgist.com/tickets"
    update_url = "https://api.getgist.com/tickets/7"
    validation_error = {
        "code": "not_valid",
        "field": "title",
        "value": None,
        "message": "Enter a title.",
    }
    forbidden = [{"code": "action_forbidden", "message": "Forbidden"}]
    create_route = respx_mock.post(create_url).mock(
        side_effect=[
            httpx.Response(422, json={"errors": [validation_error]}),
            httpx.Response(403, json={"errors": forbidden}),
        ]
    )
    update_route = respx_mock.patch(update_url).mock(
        side_effect=[
            httpx.Response(422, json={"errors": [validation_error]}),
            httpx.Response(403, json={"errors": forbidden}),
        ]
    )

    with pytest.raises(UnprocessableEntityError) as create_invalid:
        run(client.tickets.create(ticket_type_id=9, title="", contact={"id": 42}))
    assert create_invalid.value.status == 422
    assert create_invalid.value.code == "not_valid"
    assert create_invalid.value.message == "Enter a title."
    assert create_invalid.value.errors == [validation_error]

    with pytest.raises(PermissionError) as create_denied:
        run(client.tickets.create(ticket_type_id=9, title="Denied", contact={"id": 42}))
    assert create_denied.value.status == 403
    assert create_denied.value.code == "action_forbidden"
    assert create_denied.value.message == "Forbidden"

    with pytest.raises(UnprocessableEntityError) as update_invalid:
        run(client.tickets.update(7, title=""))
    assert update_invalid.value.status == 422
    assert update_invalid.value.message == "Enter a title."

    with pytest.raises(PermissionError) as update_denied:
        run(client.tickets.update(7, title="Denied"))
    assert update_denied.value.status == 403
    assert update_denied.value.code == "action_forbidden"
    assert update_denied.value.message == "Forbidden"

    assert len(create_route.calls) == 2
    assert len(update_route.calls) == 2
    requests = [call.request for call in (*create_route.calls, *update_route.calls)]
    assert all(
        request.headers["authorization"] == "Bearer sk-gist-read-only" for request in requests
    )
    _expect_json(
        create_route.calls[0].request,
        {"ticket_type_id": 9, "title": "", "contact": {"id": 42}},
    )
    _expect_json(
        create_route.calls[1].request,
        {"ticket_type_id": 9, "title": "Denied", "contact": {"id": 42}},
    )
    _expect_json(update_route.calls[0].request, {"title": ""})
    _expect_json(update_route.calls[1].request, {"title": "Denied"})


@pytest.mark.operation("tickets.create")
@pytest.mark.operation("tickets.update")
def test_ticket_writes_never_retry_lost_response_or_503_with_retries_enabled(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok", max_retries=2)
    create_url = "https://api.getgist.com/tickets"
    create_timeout = httpx.ReadTimeout("timed out")
    update_timeout = httpx.ReadTimeout("timed out")

    def create_response(request: httpx.Request) -> httpx.Response:
        if json.loads(request.content)["title"] == "Lost":
            raise create_timeout
        return httpx.Response(503, json={"status": "error", "errors": "Unavailable"})

    create_route = respx_mock.post(create_url).mock(side_effect=create_response)
    lost_update_route = respx_mock.patch("https://api.getgist.com/tickets/8").mock(
        side_effect=update_timeout
    )
    unavailable_update_route = respx_mock.patch("https://api.getgist.com/tickets/9").mock(
        return_value=httpx.Response(503, json={"status": "error", "errors": "Unavailable"})
    )

    with pytest.raises(ConnectionError) as create_lost:
        run(client.tickets.create(ticket_type_id=9, title="Lost", contact={"id": 42}))
    assert create_lost.value.cause is create_timeout
    assert str(create_lost.value) == "read timeout: timed out"

    with pytest.raises(ServerError) as create_unavailable:
        run(client.tickets.create(ticket_type_id=9, title="Unavailable", contact={"id": 42}))
    assert create_unavailable.value.status == 503
    assert create_unavailable.value.message == "Unavailable"

    with pytest.raises(ConnectionError) as update_lost:
        run(client.tickets.update(8, title="Lost"))
    assert update_lost.value.cause is update_timeout

    with pytest.raises(ServerError) as update_unavailable:
        run(client.tickets.update(9, title="Unavailable"))
    assert update_unavailable.value.status == 503
    assert update_unavailable.value.message == "Unavailable"

    assert len(create_route.calls) == 2
    assert len(lost_update_route.calls) == 1
    assert len(unavailable_update_route.calls) == 1
    _expect_json(
        create_route.calls[0].request,
        {"ticket_type_id": 9, "title": "Lost", "contact": {"id": 42}},
    )
    _expect_json(
        create_route.calls[1].request,
        {"ticket_type_id": 9, "title": "Unavailable", "contact": {"id": 42}},
    )
    _expect_json(lost_update_route.calls[0].request, {"title": "Lost"})
    _expect_json(unavailable_update_route.calls[0].request, {"title": "Unavailable"})


@pytest.mark.case("RES-345")
@pytest.mark.operation("tickets.update")
def test_tickets_update_patches_ticket_attributes_and_unwraps_ticket_envelope(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7"
    updated = {
        **TICKET,
        "title": "Recount",
        "description": None,
        "company_id": 12,
        "ticket_state_id": 3,
    }
    payload = {
        "title": "Recount",
        "description": None,
        "company_id": 12,
        "ticket_state_id": 3,
        "ticket_type_id": 9,
        "from": {"type": "bot"},
    }
    route = respx_mock.patch(url).mock(return_value=httpx.Response(200, json={"ticket": updated}))

    result = run(
        tickets.update(
            7,
            title="Recount",
            description=None,
            company_id=12,
            ticket_state_id=3,
            ticket_type_id=9,
            from_={"type": "bot"},
        )
    )

    assert result == updated
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "PATCH"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)


@pytest.mark.case("RES-346")
@pytest.mark.operation("tickets.update")
def test_tickets_update_preserves_false_skip_notifications_and_custom_fields_without_overrides(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7"
    updated = {**TICKET, "title": "Recount"}
    fields = {"14": "Billing", "15": None, "16": 3, "17": False}
    snapshot = copy.deepcopy(fields)
    payload = {
        "title": "Recount",
        "fields": {"14": "Billing", "15": None, "16": 3, "17": False},
        "skip_notifications": False,
        "from": {"type": "teammate", "teammate_id": 5},
    }
    route = respx_mock.patch(url).mock(return_value=httpx.Response(200, json={"ticket": updated}))

    result = run(
        tickets.update(
            7,
            title="Recount",
            fields=fields,
            skip_notifications=False,
            from_={"type": "teammate", "teammate_id": 5},
        )
    )

    assert result == updated
    assert fields == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "PATCH"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    body = json.loads(request.content)
    assert body["skip_notifications"] is False
    assert body["fields"]["15"] is None
    assert body["fields"]["17"] is False
    for forbidden_key in (
        "contact",
        "message",
        "conversation_id",
        "team_assigned_id",
        "teammate_assigned_id",
    ):
        assert forbidden_key not in body


NOTE = {
    "id": 21,
    "ticket_id": 7,
    "message_type": "note",
    "is_inbound": False,
    "created_at": 1735000200,
    "updated_at": 1735000200,
    "channel": "api",
    "author": {"type": "teammate", "id": 5, "email": "ada@example.com"},
    "body": "Stock checked",
}


def _pause_callback(mode: str, pauses: list[float]) -> Callable[[float], Any]:
    if mode == "sync":

        def pause_sync(seconds: float) -> None:
            pauses.append(seconds)

        return pause_sync

    async def pause_async(seconds: float) -> None:
        pauses.append(seconds)

    return pause_async


@pytest.mark.case("RES-347")
@pytest.mark.operation("tickets.messages")
def test_tickets_messages_requests_notes_with_paging_filters_and_returns_messages_list(
    mode: str,
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = (
        "https://api.getgist.com/tickets/7/messages"
        "?page=2&per_page=50&order_by=created_at&order=desc"
    )
    page_metadata = {"first": url, "last": url}
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(
            200,
            json={"messages": [NOTE], "pages": page_metadata},
        )
    )

    page = run(tickets.messages(7, page=2, per_page=50, order_by="created_at", order="desc"))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [NOTE]
    assert page.pages == page_metadata
    assert page.has_next_page is False
    assert run(page.next_page()) is None
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-348")
@pytest.mark.operation("tickets.messages")
def test_tickets_messages_preserves_cursor_order_and_returns_empty_messages_array_page(
    mode: str,
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    cursor = "WyJ1cGRhdGVkX2F0IiwiYXNjIiwxNzM1MDAwMDAwMDAwMDAwLDdd.1735000001000000"
    next_cursor = "WyJ1cGRhdGVkX2F0IiwiYXNjIiwxNzM1MDAwMDAwMDAwMDAwLDhd.1735000001000000"
    first_url = (
        "https://api.getgist.com/tickets/7/messages"
        f"?per_page=1&order_by=updated_at&order=asc&starting_after={cursor}"
    )
    next_url = (
        "https://api.getgist.com/tickets/7/messages"
        f"?per_page=1&order_by=updated_at&order=asc&starting_after={next_cursor}"
    )
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "messages": [NOTE],
                "pages": {"next": next_url, "starting_after": next_cursor},
            },
        )
    )
    next_route = respx_mock.get(next_url).mock(
        return_value=httpx.Response(200, json={"messages": [], "pages": {}})
    )

    page = run(
        tickets.messages(
            7,
            per_page=1,
            order_by="updated_at",
            order="asc",
            starting_after=cursor,
        )
    )

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [NOTE]
    assert page.pages == {"next": next_url, "starting_after": next_cursor}
    assert page.has_next_page is True
    assert len(next_route.calls) == 0

    second = run(page.next_page())

    assert second is not None
    assert isinstance(second, List if mode == "sync" else AsyncList)
    assert second.to_list() == []
    assert second.pages == {}
    assert second.has_next_page is False
    assert run(second.next_page()) is None
    assert len(first_route.calls) == 1
    assert len(next_route.calls) == 1
    assert str(first_route.calls[0].request.url) == first_url
    assert str(next_route.calls[0].request.url) == next_url
    assert first_route.calls[0].request.headers["authorization"] == "Bearer tok"
    assert next_route.calls[0].request.headers["authorization"] == "Bearer tok"
    assert first_route.calls[0].request.content == b""
    assert next_route.calls[0].request.content == b""
    assert "content-type" not in first_route.calls[0].request.headers
    assert "content-type" not in next_route.calls[0].request.headers


@pytest.mark.case("RES-349")
@pytest.mark.operation("tickets.add_note")
def test_tickets_add_note_posts_private_note_with_actor_and_unwraps_message_envelope(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7/messages"
    payload = {"teammate_id": 5, "body": "Stock checked", "message_type": "note"}
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"message": NOTE, "extra": "ignored"})
    )

    result = run(tickets.add_note(7, teammate_id=5, body="Stock checked", message_type="note"))

    assert result == NOTE
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1
    assert all("/conversations/" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.case("RES-350")
@pytest.mark.operation("tickets.add_note")
def test_tickets_add_note_accepts_bot_and_email_actors_and_rejects_public_reply(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7/messages"
    bot_note = {
        **NOTE,
        "id": 22,
        "author": {"type": "bot"},
        "body": "Automated note",
    }
    human_note = {**NOTE, "id": 23, "body": "Reviewing"}
    bot_payload = {"from": {"type": "bot"}, "body": "Automated note"}
    human_payload = {"email": "ada@example.com", "body": "Reviewing"}
    reply_payload = {"teammate_id": 5, "body": "Public?", "message_type": "reply"}
    route = respx_mock.post(url).mock(
        side_effect=[
            httpx.Response(200, json={"message": bot_note}),
            httpx.Response(200, json={"message": human_note}),
            httpx.Response(
                422,
                json={
                    "errors": [
                        {
                            "code": "internal_ticket_notes_only",
                            "message": "Internal tickets accept notes only.",
                        }
                    ]
                },
            ),
        ]
    )

    bot_result = run(tickets.add_note(7, from_={"type": "bot"}, body="Automated note"))
    human_result = run(tickets.add_note(7, email="ada@example.com", body="Reviewing"))
    with pytest.raises(UnprocessableEntityError) as exc_info:
        run(tickets.add_note(7, teammate_id=5, body="Public?", message_type="reply"))

    error = exc_info.value
    assert error.status == 422
    assert error.code == "internal_ticket_notes_only"
    assert error.message == "Internal tickets accept notes only."
    assert bot_result == bot_note
    assert bot_result["author"] == {"type": "bot"}
    assert human_result == human_note
    assert human_result["author"] == {
        "type": "teammate",
        "id": 5,
        "email": "ada@example.com",
    }
    assert len(route.calls) == 3
    assert all(
        call.request.method == "POST" and str(call.request.url) == url for call in route.calls
    )
    _expect_json(route.calls[0].request, bot_payload)
    _expect_json(route.calls[1].request, human_payload)
    _expect_json(route.calls[2].request, reply_payload)
    assert len(respx_mock.calls) == 3
    assert all("/conversations/" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.case("RES-351")
@pytest.mark.operation("tickets.assign")
def test_tickets_assign_assigns_teammate_and_unwraps_ticket_envelope(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7/assign"
    assigned = {**TICKET, "teammate_assigned_id": 5, "team_assigned_id": None}
    payload = {"assignee_id": 5, "from": {"type": "bot"}}
    route = respx_mock.patch(url).mock(
        return_value=httpx.Response(200, json={"ticket": assigned, "extra": "ignored"})
    )

    result = run(tickets.assign(7, assignee_id=5, from_={"type": "bot"}))

    assert result == assigned
    assert result["teammate_assigned_id"] == 5
    assert result["team_assigned_id"] is None
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "PATCH"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)


@pytest.mark.case("RES-352")
@pytest.mark.operation("tickets.assign")
def test_tickets_assign_assigns_team_and_clears_assignment_with_explicit_null(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7/assign"
    team_ticket = {**TICKET, "team_assigned_id": 9, "teammate_assigned_id": None}
    unassigned = {**TICKET, "team_assigned_id": None, "teammate_assigned_id": None}
    team_payload = {"assignee_id": 9, "assignee_type": "team"}
    null_payload = {"assignee_id": None}
    route = respx_mock.patch(url).mock(
        side_effect=[
            httpx.Response(200, json={"ticket": team_ticket}),
            httpx.Response(200, json={"ticket": unassigned}),
        ]
    )

    team_result = run(tickets.assign(7, assignee_id=9, assignee_type="team"))
    cleared_result = run(tickets.assign(7, assignee_id=None))

    assert team_result["team_assigned_id"] == 9
    assert team_result["teammate_assigned_id"] is None
    assert cleared_result["team_assigned_id"] is None
    assert len(route.calls) == 2
    requests = [call.request for call in route.calls]
    assert all(request.method == "PATCH" and str(request.url) == url for request in requests)
    assert all(request.headers["authorization"] == "Bearer tok" for request in requests)
    _expect_json(requests[0], team_payload)
    _expect_json(requests[1], null_payload)
    assert requests[1].content == b'{"assignee_id":null}'


@pytest.mark.case("RES-353")
@pytest.mark.operation("tickets.change_status")
def test_tickets_change_status_closes_ticket_and_unwraps_ticket_envelope(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7/status"
    closed = {**TICKET, "state": "closed", "snoozed_until": None}
    payload = {"state": "closed", "from": {"type": "bot"}}
    route = respx_mock.patch(url).mock(
        return_value=httpx.Response(200, json={"ticket": closed, "extra": "ignored"})
    )

    result = run(tickets.change_status(7, state="closed", from_={"type": "bot"}))

    assert result == closed
    assert result["state"] == "closed"
    assert result["snoozed_until"] is None
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "PATCH"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)


@pytest.mark.case("RES-354")
@pytest.mark.operation("tickets.change_status")
def test_tickets_change_status_snoozes_until_explicit_timestamp_and_surfaces_customer_refusal(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7/status"
    customer_url = "https://api.getgist.com/tickets/8/status"
    wake = 1_800_000_000
    snoozed = {**TICKET, "state": "snoozed", "snoozed_until": wake}
    payload = {"state": "snoozed", "snooze_until": wake, "email": "ada@example.com"}
    route = respx_mock.patch(url).mock(return_value=httpx.Response(200, json={"ticket": snoozed}))
    customer_route = respx_mock.patch(customer_url).mock(
        return_value=httpx.Response(
            422,
            json={
                "errors": [
                    {
                        "code": "use_conversation",
                        "message": "Use the conversation for this customer ticket.",
                    }
                ]
            },
        )
    )

    result = run(
        tickets.change_status(7, state="snoozed", snooze_until=wake, email="ada@example.com")
    )
    with pytest.raises(UnprocessableEntityError) as exc_info:
        run(tickets.change_status(8, state="closed", teammate_id=5))

    error = exc_info.value
    assert error.status == 422
    assert error.code == "use_conversation"
    assert error.message == "Use the conversation for this customer ticket."
    assert result["state"] == "snoozed"
    assert result["snoozed_until"] == wake
    assert len(route.calls) == 1
    assert len(customer_route.calls) == 1
    _expect_json(route.calls[0].request, payload)
    _expect_json(customer_route.calls[0].request, {"state": "closed", "teammate_id": 5})
    assert len(respx_mock.calls) == 2
    assert all(call.request.method == "PATCH" for call in respx_mock.calls)
    assert all("/conversations/" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.operation("tickets.messages")
@pytest.mark.operation("tickets.add_note")
@pytest.mark.operation("tickets.assign")
@pytest.mark.operation("tickets.change_status")
def test_ticket_private_activity_rejects_invalid_ticket_ids_and_bad_attrs_before_io(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    calls = [
        lambda value: tickets.messages(value),
        lambda value: tickets.add_note(value, body="Note"),
        lambda value: tickets.assign(value, assignee_id=5),
        lambda value: tickets.change_status(value, state="closed"),
    ]
    for value, pattern in (
        (None, "^ticket_id is required$"),
        ("", "^ticket_id is required$"),
        ("   ", "^ticket_id is required$"),
        (".", "^ticket_id is invalid$"),
        ("..", "^ticket_id is invalid$"),
    ):
        for call in calls:
            with pytest.raises(ValueError, match=pattern):
                run(call(value))
    for call in calls:
        with pytest.raises(TypeError, match="^ticket_id must be a string or integer$"):
            run(call(True))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(tickets.add_note(7, "bad"))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(tickets.assign(7, "bad"))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(tickets.change_status(7, "bad"))

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("tickets.add_note")
@pytest.mark.operation("tickets.assign")
@pytest.mark.operation("tickets.change_status")
def test_ticket_private_activity_merges_attribute_maps_and_preserves_from_mapping(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    note_url = "https://api.getgist.com/tickets/7/messages"
    assign_url = "https://api.getgist.com/tickets/7/assign"
    status_url = "https://api.getgist.com/tickets/7/status"
    note_route = respx_mock.post(note_url).mock(
        return_value=httpx.Response(200, json={"message": NOTE})
    )
    assign_route = respx_mock.patch(assign_url).mock(
        return_value=httpx.Response(200, json={"ticket": TICKET})
    )
    status_route = respx_mock.patch(status_url).mock(
        return_value=httpx.Response(200, json={"ticket": TICKET})
    )
    note_attrs = {
        "from": {"type": "teammate", "teammate_id": 5},
        "from_": "literal",
        "body": "Old",
    }
    note_snapshot = copy.deepcopy(note_attrs)
    assign_attrs = {"assignee_id": 5, "from_": "literal"}
    assign_snapshot = copy.deepcopy(assign_attrs)
    status_attrs = {"state": "open", "email": "old@example.com"}
    status_snapshot = copy.deepcopy(status_attrs)

    run(tickets.add_note(7, note_attrs, body="Override", from_={"type": "bot"}))
    run(tickets.assign(7, assign_attrs, assignee_id=9, from_={"type": "bot"}))
    run(tickets.change_status(7, status_attrs, state="snoozed", snooze_until=1_800_000_000))

    assert note_attrs == note_snapshot
    assert assign_attrs == assign_snapshot
    assert status_attrs == status_snapshot
    _expect_json(
        note_route.calls[0].request,
        {"from": {"type": "bot"}, "from_": "literal", "body": "Override"},
    )
    _expect_json(
        assign_route.calls[0].request,
        {"assignee_id": 9, "from_": "literal", "from": {"type": "bot"}},
    )
    _expect_json(
        status_route.calls[0].request,
        {"state": "snoozed", "email": "old@example.com", "snooze_until": 1_800_000_000},
    )
    assert len(note_route.calls) == 1
    assert len(assign_route.calls) == 1
    assert len(status_route.calls) == 1


@pytest.mark.operation("tickets.messages")
@pytest.mark.operation("tickets.add_note")
@pytest.mark.operation("tickets.assign")
@pytest.mark.operation("tickets.change_status")
def test_ticket_private_activity_maps_paging_auth_scope_unavailable_and_validation_errors(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    messages_url = "https://api.getgist.com/tickets/7/messages"
    note_url = "https://api.getgist.com/tickets/8/messages"
    assign_url = "https://api.getgist.com/tickets/7/assign"
    status_url = "https://api.getgist.com/tickets/9/status"
    auth_body = {"email": "ada@example.com", "body": "Note"}
    blank_body = {"teammate_id": 5, "body": " "}
    paging_route = respx_mock.get(f"{messages_url}?page=0").mock(
        return_value=httpx.Response(
            400,
            json={
                "errors": [
                    {
                        "code": "invalid_parameters",
                        "message": "Invalid ticket pagination",
                    }
                ]
            },
        )
    )
    note_route = respx_mock.post(note_url).mock(
        side_effect=[
            httpx.Response(
                401,
                json={
                    "errors": [
                        {
                            "code": "authentication_failed",
                            "message": "Access token is missing in the request",
                        }
                    ]
                },
            ),
            httpx.Response(
                422,
                json={
                    "errors": [
                        {
                            "code": "not_valid",
                            "field": "body",
                            "message": "Write a note within the message limit.",
                        }
                    ]
                },
            ),
        ]
    )
    forbidden_route = respx_mock.patch(assign_url).mock(
        return_value=httpx.Response(
            403,
            json={
                "errors": [
                    {
                        "code": "action_forbidden",
                        "message": "This API key is read only",
                    }
                ]
            },
        )
    )
    missing_route = respx_mock.patch(status_url).mock(
        return_value=httpx.Response(
            404,
            json={
                "errors": [
                    {
                        "code": "not_found",
                        "field": "id",
                        "value": "9",
                        "message": "Couldn't find Ticket",
                    }
                ]
            },
        )
    )

    with pytest.raises(BadRequestError) as paging:
        run(tickets.messages(7, page=0))
    assert paging.value.status == 400
    assert paging.value.code == "invalid_parameters"
    assert paging.value.message == "Invalid ticket pagination"
    with pytest.raises(AuthenticationError) as authentication:
        run(tickets.add_note(8, email="ada@example.com", body="Note"))
    assert authentication.value.status == 401
    assert authentication.value.code == "authentication_failed"
    assert authentication.value.message == "Access token is missing in the request"
    with pytest.raises(PermissionError) as permission:
        run(tickets.assign(7, assignee_id=5))
    assert permission.value.status == 403
    assert permission.value.code == "action_forbidden"
    assert permission.value.message == "This API key is read only"
    with pytest.raises(NotFoundError) as not_found:
        run(tickets.change_status(9, state="closed"))
    assert not_found.value.status == 404
    assert not_found.value.code == "not_found"
    assert not_found.value.message == "Couldn't find Ticket"
    with pytest.raises(UnprocessableEntityError) as validation:
        run(tickets.add_note(8, teammate_id=5, body=" "))
    assert validation.value.status == 422
    assert validation.value.code == "not_valid"
    assert validation.value.message == "Write a note within the message limit."

    assert len(paging_route.calls) == 1
    assert len(note_route.calls) == 2
    assert len(forbidden_route.calls) == 1
    assert len(missing_route.calls) == 1
    _expect_json(note_route.calls[0].request, auth_body)
    _expect_json(note_route.calls[1].request, blank_body)
    assert len(respx_mock.calls) == 5
    assert all("/conversations/" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.operation("tickets.messages")
@pytest.mark.operation("tickets.add_note")
@pytest.mark.operation("tickets.assign")
@pytest.mark.operation("tickets.change_status")
def test_ticket_private_activity_customer_ticket_refusal_never_calls_conversations(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    urls = {
        "messages": "https://api.getgist.com/tickets/10/messages",
        "assign": "https://api.getgist.com/tickets/10/assign",
        "status": "https://api.getgist.com/tickets/10/status",
    }
    refusal = {
        "errors": [
            {
                "code": "use_conversation",
                "message": "Use the conversation for this customer ticket.",
            }
        ]
    }
    messages_get_route = respx_mock.get(urls["messages"]).mock(
        return_value=httpx.Response(422, json=refusal)
    )
    messages_post_route = respx_mock.post(urls["messages"]).mock(
        return_value=httpx.Response(422, json=refusal)
    )
    assign_route = respx_mock.patch(urls["assign"]).mock(
        return_value=httpx.Response(422, json=refusal)
    )
    status_route = respx_mock.patch(urls["status"]).mock(
        return_value=httpx.Response(422, json=refusal)
    )
    calls = [
        lambda: tickets.messages(10),
        lambda: tickets.add_note(10, teammate_id=5, body="Public?"),
        lambda: tickets.assign(10, assignee_id=5),
        lambda: tickets.change_status(10, state="closed"),
    ]

    for call in calls:
        with pytest.raises(UnprocessableEntityError) as exc_info:
            run(call())
        error = exc_info.value
        assert error.status == 422
        assert error.code == "use_conversation"
        assert error.message == "Use the conversation for this customer ticket."

    assert len(messages_get_route.calls) == 1
    assert len(messages_post_route.calls) == 1
    assert len(assign_route.calls) == 1
    assert len(status_route.calls) == 1
    assert len(respx_mock.calls) == 4
    assert all("/conversations/" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.operation("tickets.messages")
@pytest.mark.operation("tickets.add_note")
@pytest.mark.operation("tickets.assign")
@pytest.mark.operation("tickets.change_status")
def test_ticket_private_activity_retries_429_on_writes_and_get_transient_failures(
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
    messages_url = "https://api.getgist.com/tickets/7/messages"
    timeout_url = "https://api.getgist.com/tickets/6/messages"
    assign_url = "https://api.getgist.com/tickets/7/assign"
    status_url = "https://api.getgist.com/tickets/7/status"
    note = {
        "id": 21,
        "ticket_id": 7,
        "message_type": "note",
        "author": {"type": "teammate", "id": 5},
        "body": "Retry note",
    }
    note_payload = {"teammate_id": 5, "body": "Retry note"}
    messages_route = respx_mock.get(messages_url).mock(
        side_effect=[
            httpx.Response(503, json={"status": "error", "errors": "Unavailable"}),
            httpx.Response(200, json={"messages": [], "pages": {}}),
        ]
    )
    timeout_outcomes: list[Any] = [
        httpx.ReadTimeout("timed out"),
        httpx.Response(200, json={"messages": [], "pages": {}}),
    ]

    def timeout_response(_request: httpx.Request) -> httpx.Response:
        outcome = timeout_outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    timeout_route = respx_mock.get(timeout_url).mock(side_effect=timeout_response)
    note_route = respx_mock.post(messages_url).mock(
        side_effect=[
            httpx.Response(429, json={"message": "Too many requests"}),
            httpx.Response(200, json={"message": note}),
        ]
    )
    assign_route = respx_mock.patch(assign_url).mock(
        side_effect=[
            httpx.Response(429, json={"message": "Too many requests"}),
            httpx.Response(
                200,
                json={"ticket": {**TICKET, "teammate_assigned_id": 5}},
            ),
        ]
    )
    status_route = respx_mock.patch(status_url).mock(
        side_effect=[
            httpx.Response(429, json={"message": "Too many requests"}),
            httpx.Response(200, json={"ticket": {**TICKET, "state": "closed"}}),
        ]
    )

    assert run(client.tickets.messages(7)).to_list() == []
    assert run(client.tickets.messages(6)).to_list() == []
    assert run(client.tickets.add_note(7, teammate_id=5, body="Retry note")) == note
    assert run(client.tickets.assign(7, assignee_id=5))["teammate_assigned_id"] == 5
    assert run(client.tickets.change_status(7, state="closed"))["state"] == "closed"

    assert len(messages_route.calls) == 2
    assert len(timeout_route.calls) == 2
    assert len(note_route.calls) == 2
    assert len(assign_route.calls) == 2
    assert len(status_route.calls) == 2
    _expect_json(note_route.calls[0].request, note_payload)
    _expect_json(note_route.calls[1].request, note_payload)
    _expect_json(assign_route.calls[0].request, {"assignee_id": 5})
    _expect_json(assign_route.calls[1].request, {"assignee_id": 5})
    _expect_json(status_route.calls[0].request, {"state": "closed"})
    _expect_json(status_route.calls[1].request, {"state": "closed"})
    assert len(pauses) == 5
    assert all(seconds > 0 for seconds in pauses)


@pytest.mark.operation("tickets.add_note")
@pytest.mark.operation("tickets.assign")
@pytest.mark.operation("tickets.change_status")
def test_ticket_private_activity_never_retries_lost_response_or_503_with_retries_enabled(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok", max_retries=2)
    note_url = "https://api.getgist.com/tickets/7/messages"
    assign_url = "https://api.getgist.com/tickets/8/assign"
    status_url = "https://api.getgist.com/tickets/9/status"
    note_body = {"teammate_id": 5, "body": "Lost"}
    assign_body = {"assignee_id": 5}
    status_body = {"state": "closed"}
    note_timeout = httpx.ReadTimeout("timed out")
    status_timeout = httpx.ReadTimeout("timed out")
    note_route = respx_mock.post(note_url).mock(side_effect=note_timeout)
    assign_route = respx_mock.patch(assign_url).mock(
        return_value=httpx.Response(503, json={"status": "error", "errors": "Unavailable"})
    )
    status_route = respx_mock.patch(status_url).mock(side_effect=status_timeout)

    with pytest.raises(ConnectionError) as note_lost:
        run(client.tickets.add_note(7, teammate_id=5, body="Lost"))
    assert note_lost.value.cause is note_timeout
    with pytest.raises(ServerError) as assign_unavailable:
        run(client.tickets.assign(8, assignee_id=5))
    assert assign_unavailable.value.status == 503
    assert assign_unavailable.value.message == "Unavailable"
    with pytest.raises(ConnectionError) as status_lost:
        run(client.tickets.change_status(9, state="closed"))
    assert status_lost.value.cause is status_timeout

    assert len(note_route.calls) == 1
    assert len(assign_route.calls) == 1
    assert len(status_route.calls) == 1
    _expect_json(note_route.calls[0].request, note_body)
    _expect_json(assign_route.calls[0].request, assign_body)
    _expect_json(status_route.calls[0].request, status_body)


@pytest.mark.case("RES-355")
@pytest.mark.operation("tickets.link")
def test_tickets_link_links_conversation_with_actor_and_unwraps_ticket_envelope(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7/link"
    linked = {**TICKET, "linked_conversation_id": 42}
    payload = {"conversation_id": 42, "from": {"type": "bot"}}
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"ticket": linked, "extra": "ignored"})
    )

    result = run(tickets.link(7, conversation_id=42, from_={"type": "bot"}))

    assert result == linked
    assert result["linked_conversation_id"] == 42
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1


@pytest.mark.case("RES-356")
@pytest.mark.operation("tickets.link")
def test_tickets_link_rejects_conversation_with_different_contact(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7/link"
    payload = {"conversation_id": 43}
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(
            422,
            json={
                "errors": [
                    {
                        "code": "other_contact",
                        "message": "Choose a conversation with the same contact.",
                    }
                ]
            },
        )
    )

    with pytest.raises(UnprocessableEntityError) as exc_info:
        run(tickets.link(7, conversation_id=43))

    error = exc_info.value
    assert error.status == 422
    assert error.code == "other_contact"
    assert error.message == "Choose a conversation with the same contact."
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)


@pytest.mark.case("RES-357")
@pytest.mark.operation("tickets.unlink")
def test_tickets_unlink_sends_conversation_id_and_actor_in_delete_json_body(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7/link"
    unlinked = {**TICKET, "linked_conversation_id": None}
    payload = {"conversation_id": 42, "teammate_id": 5}
    route = respx_mock.delete(url).mock(
        return_value=httpx.Response(200, json={"ticket": unlinked, "extra": "ignored"})
    )

    result = run(tickets.unlink(7, conversation_id=42, teammate_id=5))

    assert result == unlinked
    assert result["linked_conversation_id"] is None
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "DELETE"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1


@pytest.mark.case("RES-358")
@pytest.mark.operation("tickets.unlink")
def test_tickets_unlink_keeps_conversation_id_out_of_query_and_surfaces_shared_refusal(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/8/link"
    shared_url = "https://api.getgist.com/tickets/9/link"
    unlinked = {**TICKET, "id": 8, "linked_conversation_id": None}
    payload = {"conversation_id": 42}
    route = respx_mock.delete(url).mock(return_value=httpx.Response(200, json={"ticket": unlinked}))
    shared_route = respx_mock.delete(shared_url).mock(
        return_value=httpx.Response(
            422,
            json={
                "errors": [
                    {
                        "code": "shared",
                        "message": "A shared ticket cannot be unlinked or moved.",
                    }
                ]
            },
        )
    )

    result = run(tickets.unlink(8, conversation_id=42))
    with pytest.raises(UnprocessableEntityError) as exc_info:
        run(tickets.unlink(9, conversation_id=42))

    error = exc_info.value
    assert result == unlinked
    assert result["linked_conversation_id"] is None
    assert error.status == 422
    assert error.code == "shared"
    assert error.message == "A shared ticket cannot be unlinked or moved."
    assert len(route.calls) == 1
    assert len(shared_route.calls) == 1
    assert str(route.calls[0].request.url) == url
    assert str(shared_route.calls[0].request.url) == shared_url
    for call in (route.calls[0], shared_route.calls[0]):
        request = call.request
        assert request.method == "DELETE"
        assert request.headers["authorization"] == "Bearer tok"
        _expect_json(request, payload)
    assert len(respx_mock.calls) == 2


@pytest.mark.case("RES-359")
@pytest.mark.operation("tickets.share")
def test_tickets_share_shares_ticket_with_actor_and_unwraps_ticket_envelope(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7/share"
    shared = {**TICKET, "shared": True}
    payload = {"from": {"type": "bot"}}
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"ticket": shared, "extra": "ignored"})
    )

    result = run(tickets.share(7, from_={"type": "bot"}))

    assert result == shared
    assert result["shared"] is True
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)


@pytest.mark.case("RES-360")
@pytest.mark.operation("tickets.share")
def test_tickets_share_allows_omitted_attrs_and_surfaces_shared_ticket_refusal(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/8/share"
    refused_url = "https://api.getgist.com/tickets/7/share"
    shared = {**TICKET, "id": 8, "shared": True}
    route = respx_mock.post(url).mock(return_value=httpx.Response(200, json={"ticket": shared}))
    refused_route = respx_mock.post(refused_url).mock(
        return_value=httpx.Response(
            422,
            json={
                "errors": [
                    {
                        "code": "already_shared",
                        "message": "This conversation already shares a ticket.",
                    }
                ]
            },
        )
    )

    result = run(tickets.share(8))
    with pytest.raises(UnprocessableEntityError) as exc_info:
        run(tickets.share(7))

    error = exc_info.value
    assert result == shared
    assert result["shared"] is True
    assert error.status == 422
    assert error.code == "already_shared"
    assert error.message == "This conversation already shares a ticket."
    assert len(route.calls) == 1
    assert len(refused_route.calls) == 1
    assert str(route.calls[0].request.url) == url
    assert str(refused_route.calls[0].request.url) == refused_url
    for call in (route.calls[0], refused_route.calls[0]):
        request = call.request
        assert request.method == "POST"
        assert request.headers["authorization"] == "Bearer tok"
        _expect_json(request, {})
    assert len(respx_mock.calls) == 2


@pytest.mark.case("RES-361")
@pytest.mark.operation("tickets.delete")
def test_tickets_delete_sends_no_body_and_returns_deleted_ticket(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7"
    deleted = {**TICKET, "title": "Deleted ticket"}
    route = respx_mock.delete(url).mock(
        return_value=httpx.Response(200, json={"ticket": deleted, "extra": "ignored"})
    )

    result = run(tickets.delete(7))

    assert result == deleted
    assert result["id"] == 7
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "DELETE"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 1


@pytest.mark.case("RES-362")
@pytest.mark.operation("tickets.delete")
def test_tickets_delete_accepts_actor_body_and_never_replays_lost_response(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/tickets/7"
    deleted = {**TICKET, "id": 7, "title": "Deleted"}
    payload = {"from": {"type": "bot"}}
    route = respx_mock.delete(url).mock(return_value=httpx.Response(200, json={"ticket": deleted}))

    result = run(tickets.delete(7, from_={"type": "bot"}))

    assert result == deleted
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "DELETE"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)

    retrying = make_client(access_token="tok", max_retries=2)
    lost_url = "https://api.getgist.com/tickets/8"
    timeout = httpx.ReadTimeout("timed out")
    lost_route = respx_mock.delete(lost_url).mock(side_effect=timeout)

    with pytest.raises(ConnectionError) as lost:
        run(retrying.tickets.delete(8))

    assert lost.value.cause is timeout
    assert len(lost_route.calls) == 1
    assert len(respx_mock.calls) == 2


@pytest.mark.operation("tickets.link")
@pytest.mark.operation("tickets.unlink")
@pytest.mark.operation("tickets.share")
@pytest.mark.operation("tickets.delete")
def test_ticket_link_share_delete_rejects_invalid_ids_and_bad_attrs_before_io(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    ticket_calls = [
        lambda value: tickets.link(value, conversation_id=42),
        lambda value: tickets.unlink(value, conversation_id=42),
        lambda value: tickets.share(value),
    ]
    for value, pattern in (
        (None, "^ticket_id is required$"),
        ("", "^ticket_id is required$"),
        ("   ", "^ticket_id is required$"),
        (".", "^ticket_id is invalid$"),
        ("..", "^ticket_id is invalid$"),
    ):
        for call in ticket_calls:
            with pytest.raises(ValueError, match=pattern):
                run(call(value))
        id_pattern = pattern.replace("ticket_id", "id")
        with pytest.raises(ValueError, match=id_pattern):
            run(tickets.delete(value))
    for call in ticket_calls:
        with pytest.raises(TypeError, match="^ticket_id must be a string or integer$"):
            run(call(True))
    with pytest.raises(TypeError, match="^id must be a string or integer$"):
        run(tickets.delete(True))
    for bad_attrs in (
        lambda: tickets.link(7, "bad"),
        lambda: tickets.unlink(7, "bad"),
        lambda: tickets.share(7, "bad"),
        lambda: tickets.delete(7, "bad"),
    ):
        with pytest.raises(TypeError, match="^attributes must be a mapping$"):
            run(bad_attrs())

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("tickets.link")
@pytest.mark.operation("tickets.unlink")
@pytest.mark.operation("tickets.share")
@pytest.mark.operation("tickets.delete")
def test_ticket_link_share_delete_merges_attribute_maps_and_preserves_from_mapping(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    link_url = "https://api.getgist.com/tickets/7/link"
    unlink_url = "https://api.getgist.com/tickets/8/link"
    share_url = "https://api.getgist.com/tickets/9/share"
    delete_url = "https://api.getgist.com/tickets/10"
    empty_delete_url = "https://api.getgist.com/tickets/11"
    link_route = respx_mock.post(link_url).mock(
        return_value=httpx.Response(200, json={"ticket": TICKET})
    )
    unlink_route = respx_mock.delete(unlink_url).mock(
        return_value=httpx.Response(200, json={"ticket": TICKET})
    )
    share_route = respx_mock.post(share_url).mock(
        return_value=httpx.Response(200, json={"ticket": TICKET})
    )
    delete_route = respx_mock.delete(delete_url).mock(
        return_value=httpx.Response(200, json={"ticket": TICKET})
    )
    empty_delete_route = respx_mock.delete(empty_delete_url).mock(
        return_value=httpx.Response(200, json={"ticket": TICKET})
    )
    link_attrs = {
        "conversation_id": 42,
        "from_": "literal",
        "from": {"type": "teammate", "teammate_id": 5},
    }
    unlink_attrs = {
        "conversation_id": 42,
        "from": {"type": "teammate", "teammate_id": 5},
        "teammate_id": 5,
    }
    share_attrs = {
        "from": {"type": "teammate", "teammate_id": 5},
        "from_": "literal",
    }
    delete_attrs = {
        "from": {"type": "teammate", "teammate_id": 5},
        "from_": "literal",
    }
    snapshots = [
        copy.deepcopy(link_attrs),
        copy.deepcopy(unlink_attrs),
        copy.deepcopy(share_attrs),
        copy.deepcopy(delete_attrs),
    ]

    run(tickets.link(7, link_attrs, conversation_id=43, from_={"type": "bot"}))
    run(tickets.unlink(8, unlink_attrs, conversation_id=43, email="ada@example.com"))
    run(tickets.share(9, share_attrs, from_={"type": "bot"}))
    run(tickets.delete(10, delete_attrs, email="ada@example.com"))
    run(tickets.delete(11, {}))

    assert [link_attrs, unlink_attrs, share_attrs, delete_attrs] == snapshots
    _expect_json(
        link_route.calls[0].request,
        {"conversation_id": 43, "from_": "literal", "from": {"type": "bot"}},
    )
    _expect_json(
        unlink_route.calls[0].request,
        {
            "conversation_id": 43,
            "from": {"type": "teammate", "teammate_id": 5},
            "teammate_id": 5,
            "email": "ada@example.com",
        },
    )
    _expect_json(
        share_route.calls[0].request,
        {"from": {"type": "bot"}, "from_": "literal"},
    )
    _expect_json(
        delete_route.calls[0].request,
        {
            "from": {"type": "teammate", "teammate_id": 5},
            "from_": "literal",
            "email": "ada@example.com",
        },
    )
    empty_request = empty_delete_route.calls[0].request
    assert empty_request.method == "DELETE"
    assert empty_request.content == b""
    assert "content-type" not in empty_request.headers
    assert len(link_route.calls) == 1
    assert len(unlink_route.calls) == 1
    assert len(share_route.calls) == 1
    assert len(delete_route.calls) == 1
    assert len(empty_delete_route.calls) == 1


@pytest.mark.operation("tickets.link")
@pytest.mark.operation("tickets.unlink")
@pytest.mark.operation("tickets.share")
@pytest.mark.operation("tickets.delete")
def test_ticket_link_share_delete_maps_unlink_body_auth_permission_unavailable_and_refusals(
    run: Callable[[Any], Any],
    tickets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    unlink_url = "https://api.getgist.com/tickets/7/link"
    link_url = "https://api.getgist.com/tickets/8/link"
    share_url = "https://api.getgist.com/tickets/9/share"
    delete_url = "https://api.getgist.com/tickets/10"
    customer_url = "https://api.getgist.com/tickets/11/link"
    unlink_route = respx_mock.delete(unlink_url).mock(
        return_value=httpx.Response(
            400,
            json={
                "errors": [
                    {
                        "code": "invalid_parameters",
                        "message": "Provide conversation_id in the JSON body.",
                    }
                ]
            },
        )
    )
    link_route = respx_mock.post(link_url).mock(
        return_value=httpx.Response(
            401,
            json={
                "errors": [
                    {
                        "code": "authentication_failed",
                        "message": "Access token is missing in the request",
                    }
                ]
            },
        )
    )
    share_route = respx_mock.post(share_url).mock(
        return_value=httpx.Response(
            403,
            json={
                "errors": [
                    {
                        "code": "action_forbidden",
                        "message": "This API key is read only",
                    }
                ]
            },
        )
    )
    delete_route = respx_mock.delete(delete_url).mock(
        return_value=httpx.Response(
            404,
            json={
                "errors": [
                    {
                        "code": "not_found",
                        "field": "id",
                        "value": "10",
                        "message": "Couldn't find Ticket",
                    }
                ]
            },
        )
    )
    customer_route = respx_mock.post(customer_url).mock(
        return_value=httpx.Response(
            422,
            json={
                "errors": [
                    {
                        "code": "use_conversation",
                        "message": "Use the conversation for this customer ticket.",
                    }
                ]
            },
        )
    )

    with pytest.raises(BadRequestError) as bad_request:
        run(tickets.unlink(7, conversation_id=42))
    assert bad_request.value.status == 400
    assert bad_request.value.code == "invalid_parameters"
    assert bad_request.value.message == "Provide conversation_id in the JSON body."
    with pytest.raises(AuthenticationError) as authentication:
        run(tickets.link(8, conversation_id=42))
    assert authentication.value.status == 401
    assert authentication.value.code == "authentication_failed"
    assert authentication.value.message == "Access token is missing in the request"
    with pytest.raises(PermissionError) as permission:
        run(tickets.share(9))
    assert permission.value.status == 403
    assert permission.value.code == "action_forbidden"
    assert permission.value.message == "This API key is read only"
    with pytest.raises(NotFoundError) as not_found:
        run(tickets.delete(10))
    assert not_found.value.status == 404
    assert not_found.value.code == "not_found"
    assert not_found.value.message == "Couldn't find Ticket"
    with pytest.raises(UnprocessableEntityError) as customer:
        run(tickets.link(11, conversation_id=43))
    assert customer.value.status == 422
    assert customer.value.code == "use_conversation"
    assert customer.value.message == "Use the conversation for this customer ticket."

    assert len(unlink_route.calls) == 1
    assert len(link_route.calls) == 1
    assert len(share_route.calls) == 1
    assert len(delete_route.calls) == 1
    assert len(customer_route.calls) == 1
    _expect_json(unlink_route.calls[0].request, {"conversation_id": 42})
    _expect_json(link_route.calls[0].request, {"conversation_id": 42})
    _expect_json(share_route.calls[0].request, {})
    assert delete_route.calls[0].request.content == b""
    assert "content-type" not in delete_route.calls[0].request.headers
    _expect_json(customer_route.calls[0].request, {"conversation_id": 43})
    assert len(respx_mock.calls) == 5
    assert all("/conversations/" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.operation("tickets.link")
@pytest.mark.operation("tickets.unlink")
@pytest.mark.operation("tickets.share")
@pytest.mark.operation("tickets.delete")
def test_ticket_link_share_delete_retries_429_on_writes(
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
    link_url = "https://api.getgist.com/tickets/7/link"
    unlink_url = "https://api.getgist.com/tickets/8/link"
    share_url = "https://api.getgist.com/tickets/9/share"
    delete_url = "https://api.getgist.com/tickets/10"
    linked = {**TICKET, "id": 7, "linked_conversation_id": 42}
    unlinked = {**TICKET, "id": 8, "linked_conversation_id": None}
    shared = {**TICKET, "id": 9, "shared": True}
    deleted = {**TICKET, "id": 10, "title": "Deleted"}
    link_body = {"conversation_id": 42}
    unlink_body = {"conversation_id": 42}
    link_route = respx_mock.post(link_url).mock(
        side_effect=[
            httpx.Response(429, json={"message": "Too many requests"}),
            httpx.Response(200, json={"ticket": linked}),
        ]
    )
    unlink_route = respx_mock.delete(unlink_url).mock(
        side_effect=[
            httpx.Response(429, json={"message": "Too many requests"}),
            httpx.Response(200, json={"ticket": unlinked}),
        ]
    )
    share_route = respx_mock.post(share_url).mock(
        side_effect=[
            httpx.Response(429, json={"message": "Too many requests"}),
            httpx.Response(200, json={"ticket": shared}),
        ]
    )
    delete_route = respx_mock.delete(delete_url).mock(
        side_effect=[
            httpx.Response(429, json={"message": "Too many requests"}),
            httpx.Response(200, json={"ticket": deleted}),
        ]
    )

    assert run(client.tickets.link(7, conversation_id=42)) == linked
    assert run(client.tickets.unlink(8, conversation_id=42)) == unlinked
    assert run(client.tickets.share(9)) == shared
    assert run(client.tickets.delete(10)) == deleted

    assert len(link_route.calls) == 2
    assert len(unlink_route.calls) == 2
    assert len(share_route.calls) == 2
    assert len(delete_route.calls) == 2
    for call in link_route.calls:
        _expect_json(call.request, link_body)
    for call in unlink_route.calls:
        _expect_json(call.request, unlink_body)
    for call in share_route.calls:
        _expect_json(call.request, {})
    for call in delete_route.calls:
        assert call.request.content == b""
        assert "content-type" not in call.request.headers
    assert len(pauses) == 4
    assert all(seconds > 0 for seconds in pauses)


@pytest.mark.operation("tickets.link")
@pytest.mark.operation("tickets.unlink")
@pytest.mark.operation("tickets.share")
@pytest.mark.operation("tickets.delete")
def test_ticket_link_share_delete_never_retries_lost_response_or_503_with_retries_enabled(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok", max_retries=2)
    link_url = "https://api.getgist.com/tickets/7/link"
    unlink_url = "https://api.getgist.com/tickets/8/link"
    share_url = "https://api.getgist.com/tickets/9/share"
    delete_url = "https://api.getgist.com/tickets/10"
    link_body = {"conversation_id": 42}
    unlink_body = {"conversation_id": 42}
    link_timeout = httpx.ReadTimeout("timed out")
    share_timeout = httpx.ReadTimeout("timed out")
    link_route = respx_mock.post(link_url).mock(side_effect=link_timeout)
    unlink_route = respx_mock.delete(unlink_url).mock(
        return_value=httpx.Response(503, json={"status": "error", "errors": "Unavailable"})
    )
    share_route = respx_mock.post(share_url).mock(side_effect=share_timeout)
    delete_route = respx_mock.delete(delete_url).mock(
        return_value=httpx.Response(503, json={"status": "error", "errors": "Unavailable"})
    )

    with pytest.raises(ConnectionError) as link_lost:
        run(client.tickets.link(7, conversation_id=42))
    assert link_lost.value.cause is link_timeout
    with pytest.raises(ServerError) as unlink_unavailable:
        run(client.tickets.unlink(8, conversation_id=42))
    assert unlink_unavailable.value.status == 503
    assert unlink_unavailable.value.message == "Unavailable"
    with pytest.raises(ConnectionError) as share_lost:
        run(client.tickets.share(9))
    assert share_lost.value.cause is share_timeout
    with pytest.raises(ServerError) as delete_unavailable:
        run(client.tickets.delete(10))
    assert delete_unavailable.value.status == 503
    assert delete_unavailable.value.message == "Unavailable"

    assert len(link_route.calls) == 1
    assert len(unlink_route.calls) == 1
    assert len(share_route.calls) == 1
    assert len(delete_route.calls) == 1
    _expect_json(link_route.calls[0].request, link_body)
    _expect_json(unlink_route.calls[0].request, unlink_body)
    _expect_json(share_route.calls[0].request, {})
    assert delete_route.calls[0].request.content == b""
    assert "content-type" not in delete_route.calls[0].request.headers
