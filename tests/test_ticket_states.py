from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List

STATE = {
    "id": 3,
    "category": "submitted",
    "team_label": "New",
    "customer_label": "Received",
    "archived": False,
}


@pytest.fixture
def ticket_states(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").ticket_states


@pytest.mark.case("RES-333")
@pytest.mark.operation("ticket_states.list")
def test_ticket_states_list_requests_ticket_states_and_returns_single_page_list(
    mode: str,
    run: Callable[[Any], Any],
    ticket_states: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ticket_states"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"ticket_states": [STATE]})
    )

    page = run(ticket_states.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [STATE]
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


@pytest.mark.case("RES-334")
@pytest.mark.operation("ticket_states.list")
def test_ticket_states_list_includes_archived_states_and_never_exposes_a_next_page(
    mode: str,
    run: Callable[[Any], Any],
    ticket_states: Any,
    respx_mock: respx.MockRouter,
) -> None:
    archived_state = {
        **STATE,
        "id": 4,
        "category": "resolved",
        "team_label": "Done",
        "customer_label": "Finished",
        "archived": True,
    }
    url = "https://api.getgist.com/ticket_states"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"ticket_states": [STATE, archived_state]})
    )

    page = run(ticket_states.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [STATE, archived_state]
    assert page[1]["archived"] is True
    assert page.pages == {}
    assert page.has_next_page is False
    assert run(page.next_page()) is None
    assert len(route.calls) == 1
    assert len(respx_mock.calls) == 1
    assert str(route.calls[0].request.url) == url
    assert "?" not in str(route.calls[0].request.url)
    assert route.calls[0].request.headers["authorization"] == "Bearer tok"
    assert route.calls[0].request.content == b""
    assert "content-type" not in route.calls[0].request.headers
