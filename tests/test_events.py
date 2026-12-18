from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List
from gist_api.resources.events import AsyncEvents, Events


@pytest.fixture
def events(mode: str, make_client: Callable[..., Any]) -> Any:
    client = make_client(access_token="tok")
    return (Events if mode == "sync" else AsyncEvents)(client._transport)


@pytest.mark.case("RES-203")
@pytest.mark.operation("events.list")
def test_events_list_requests_query_params_and_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    events: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/events?event_type=all&page=2").mock(
        return_value=httpx.Response(
            200,
            json={"events": [{"id": 1, "name": "signup"}], "pages": {}},
        )
    )

    page = run(events.list(event_type="all", page=2))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "signup"}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-204")
@pytest.mark.operation("events.list")
def test_events_list_adds_no_default_event_type(
    mode: str,
    run: Callable[[Any], Any],
    events: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/events").mock(
        return_value=httpx.Response(200, json={"events": [], "pages": {}})
    )

    page = run(events.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == []
    assert route.calls[0].request.url.query == b""
    assert len(route.calls) == 1


@pytest.mark.case("RES-205")
@pytest.mark.operation("events.track")
def test_events_track_posts_attributes_and_unwraps_event_envelope(
    run: Callable[[Any], Any],
    events: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/events").mock(
        return_value=httpx.Response(
            201,
            json={"event": {"id": 8, "event_name": "signup"}},
        )
    )
    attrs = {"event_name": "ignored", "contact_id": 5}

    result = run(events.track(attrs, event_name="signup"))

    assert result == {"id": 8, "event_name": "signup"}
    assert json.loads(route.calls[0].request.content) == {
        "event_name": "signup",
        "contact_id": 5,
    }
    assert attrs == {"event_name": "ignored", "contact_id": 5}
    assert len(route.calls) == 1
