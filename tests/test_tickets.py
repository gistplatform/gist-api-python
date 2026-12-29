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
