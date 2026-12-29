from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List, NotFoundError

TICKET_TYPE = {
    "id": 7,
    "name": "Refund request",
    "description": "Customer refunds",
    "icon": "refund",
    "kind": "customer",
    "states": [
        {
            "id": 3,
            "category": "submitted",
            "team_label": "New",
            "customer_label": "Received",
            "archived": False,
        }
    ],
    "fields": [
        {
            "id": 11,
            "name": "Order",
            "format": "text",
            "options": [],
            "required_for_team": False,
            "required_for_customer": False,
            "required_to_close": False,
            "visible_to_customer": True,
            "description": None,
            "condition": None,
        }
    ],
}


@pytest.fixture
def ticket_types(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").ticket_types


@pytest.mark.case("RES-329")
@pytest.mark.operation("ticket_types.list")
def test_ticket_types_list_requests_active_ticket_types_and_returns_single_page_list(
    mode: str,
    run: Callable[[Any], Any],
    ticket_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ticket_types"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"ticket_types": [TICKET_TYPE]})
    )

    page = run(ticket_types.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [TICKET_TYPE]
    assert page.pages == {}
    assert page.has_next_page is False
    assert run(page.next_page()) is None
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-330")
@pytest.mark.operation("ticket_types.list")
def test_ticket_types_list_selects_archived_ticket_types_only_with_archived_true(
    mode: str,
    run: Callable[[Any], Any],
    ticket_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    archived_type = {**TICKET_TYPE, "id": 8, "name": "Old refunds"}
    active_url = "https://api.getgist.com/ticket_types"
    archived_url = "https://api.getgist.com/ticket_types?archived=true"
    archived_route = respx_mock.get(archived_url).mock(
        return_value=httpx.Response(200, json={"ticket_types": [archived_type]})
    )
    active_route = respx_mock.get(active_url).mock(
        return_value=httpx.Response(200, json={"ticket_types": [TICKET_TYPE]})
    )

    active = run(ticket_types.list())
    archived = run(ticket_types.list(archived=True))

    assert isinstance(active, List if mode == "sync" else AsyncList)
    assert active.to_list() == [TICKET_TYPE]
    assert active.pages == {}
    assert active.has_next_page is False
    assert run(active.next_page()) is None
    assert isinstance(archived, List if mode == "sync" else AsyncList)
    assert archived.to_list() == [archived_type]
    assert archived.pages == {}
    assert archived.has_next_page is False
    assert run(archived.next_page()) is None
    assert len(active_route.calls) == 1
    assert len(archived_route.calls) == 1
    assert str(active_route.calls[0].request.url) == active_url
    assert str(archived_route.calls[0].request.url) == archived_url
    assert active_route.calls[0].request.headers["authorization"] == "Bearer tok"
    assert archived_route.calls[0].request.headers["authorization"] == "Bearer tok"


@pytest.mark.operation("ticket_types.list")
def test_ticket_types_list_preserves_false_archived_query_value(
    run: Callable[[Any], Any],
    ticket_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ticket_types?archived=false"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"ticket_types": [TICKET_TYPE]})
    )

    page = run(ticket_types.list(archived=False))

    assert page.to_list() == [TICKET_TYPE]
    assert len(route.calls) == 1
    assert str(route.calls[0].request.url) == url


@pytest.mark.case("RES-331")
@pytest.mark.operation("ticket_types.find")
def test_ticket_types_find_fetches_by_id_and_unwraps_ticket_type_envelope(
    run: Callable[[Any], Any],
    ticket_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ticket_types/7"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(
            200,
            json={"ticket_type": TICKET_TYPE, "extra": "ignored"},
        )
    )

    result = run(ticket_types.find(7))

    assert result == TICKET_TYPE
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-332")
@pytest.mark.operation("ticket_types.find")
def test_ticket_types_find_finds_archived_only_with_archived_true_and_returns_404_by_default(
    run: Callable[[Any], Any],
    ticket_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    archived_type = {**TICKET_TYPE, "id": 7, "name": "Old refunds"}
    url = "https://api.getgist.com/ticket_types/7"
    archived_url = "https://api.getgist.com/ticket_types/7?archived=true"
    errors = [
        {
            "code": "not_found",
            "field": "id",
            "value": "7",
            "message": "Couldn't find Ticket type",
        }
    ]
    archived_route = respx_mock.get(archived_url).mock(
        return_value=httpx.Response(200, json={"ticket_type": archived_type})
    )
    default_route = respx_mock.get(url).mock(
        return_value=httpx.Response(404, json={"errors": errors})
    )

    with pytest.raises(NotFoundError) as exc_info:
        run(ticket_types.find(7))

    error = exc_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Ticket type"
    assert error.errors == errors
    assert run(ticket_types.find(7, archived=True)) == archived_type
    assert len(default_route.calls) == 1
    assert len(archived_route.calls) == 1
    assert str(default_route.calls[0].request.url) == url
    assert str(archived_route.calls[0].request.url) == archived_url
    assert default_route.calls[0].request.headers["authorization"] == "Bearer tok"
    assert archived_route.calls[0].request.headers["authorization"] == "Bearer tok"


@pytest.mark.operation("ticket_types.find")
def test_ticket_types_find_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    ticket_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(ticket_types.find(value))
        with pytest.raises(ValueError, match="^id is required$"):
            run(ticket_types.find(value, archived=True))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(ticket_types.find(value))
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(ticket_types.find(value, archived=True))

    assert len(respx_mock.calls) == 0
