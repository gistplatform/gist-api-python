from __future__ import annotations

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
