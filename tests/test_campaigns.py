from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List
from gist_api.resources.campaigns import AsyncCampaigns, Campaigns


@pytest.fixture
def campaigns(mode: str, make_client: Callable[..., Any]) -> Any:
    client = make_client(access_token="tok")
    return (Campaigns if mode == "sync" else AsyncCampaigns)(client._transport)


def _body(route: respx.Route) -> Any:
    return json.loads(route.calls[0].request.content)


@pytest.mark.case("RES-027")
@pytest.mark.operation("campaigns.list")
def test_campaigns_list_passes_list_params_and_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    campaigns: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/campaigns?page=2").mock(
        return_value=httpx.Response(
            200,
            json={"campaigns": [{"id": 1, "name": "Launch"}], "pages": {}},
        )
    )

    page = run(campaigns.list(page=2))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Launch"}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-028")
@pytest.mark.operation("campaigns.find")
def test_campaigns_find_fetches_by_id_and_unwraps_campaign_envelope(
    run: Callable[[Any], Any],
    campaigns: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/campaigns/9").mock(
        return_value=httpx.Response(200, json={"campaign": {"id": 9, "name": "Launch"}})
    )

    result = run(campaigns.find(9))

    assert result == {"id": 9, "name": "Launch"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-029")
@pytest.mark.operation("campaigns.subscribe")
def test_campaigns_subscribe_posts_attributes_with_id_and_returns_whole_body(
    run: Callable[[Any], Any],
    campaigns: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_body = {"id": 39, "email": "a@x.com"}
    route = respx_mock.post("https://api.getgist.com/campaigns").mock(
        return_value=httpx.Response(200, json=response_body)
    )

    result = run(campaigns.subscribe(39, email="a@x.com"))

    assert result == response_body
    body = _body(route)
    assert body == {"email": "a@x.com", "id": 39}
    assert isinstance(body["id"], int)
    assert len(route.calls) == 1


@pytest.mark.case("RES-030")
@pytest.mark.operation("campaigns.subscribe")
def test_campaigns_subscribe_forces_id_argument_over_caller_supplied_id(
    run: Callable[[Any], Any],
    campaigns: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_body = {"id": 39, "email": "a@x.com"}
    route = respx_mock.post("https://api.getgist.com/campaigns").mock(
        return_value=httpx.Response(200, json=response_body)
    )
    attrs = {"email": "a@x.com", "id": 999}

    result = run(campaigns.subscribe(39, attrs))

    assert result == response_body
    assert _body(route) == {"email": "a@x.com", "id": 39}
    assert attrs == {"email": "a@x.com", "id": 999}
    assert len(route.calls) == 1


@pytest.mark.case("RES-030")
@pytest.mark.operation("campaigns.subscribe")
def test_campaigns_subscribe_accepts_caller_id_keyword_without_collision(
    run: Callable[[Any], Any],
    campaigns: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_body = {"id": 39, "email": "a@x.com"}
    route = respx_mock.post("https://api.getgist.com/campaigns").mock(
        return_value=httpx.Response(200, json=response_body)
    )
    attrs = {"email": "a@x.com"}

    result = run(campaigns.subscribe(39, attrs, id=999))

    assert result == response_body
    assert _body(route) == {"email": "a@x.com", "id": 39}
    assert attrs == {"email": "a@x.com"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-031")
@pytest.mark.operation("campaigns.unsubscribe")
def test_campaigns_unsubscribe_posts_id_and_unsubscribed_true_and_returns_whole_body(
    run: Callable[[Any], Any],
    campaigns: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_body = {"id": 3, "email": "a@example.com", "unsubscribed": True}
    route = respx_mock.post("https://api.getgist.com/campaigns").mock(
        return_value=httpx.Response(200, json=response_body)
    )

    result = run(campaigns.unsubscribe(3, email="a@example.com"))

    assert result == response_body
    body = _body(route)
    assert body == {"email": "a@example.com", "id": 3, "unsubscribed": True}
    assert isinstance(body["id"], int)
    assert len(route.calls) == 1


@pytest.mark.case("RES-032")
@pytest.mark.operation("campaigns.unsubscribe")
def test_campaigns_unsubscribe_forces_id_and_unsubscribed_over_caller_values(
    run: Callable[[Any], Any],
    campaigns: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/campaigns").mock(
        return_value=httpx.Response(200, json={"id": 3})
    )
    attrs = {"email": "a@example.com", "id": 999, "unsubscribed": False}

    result = run(campaigns.unsubscribe(3, attrs))

    assert result == {"id": 3}
    assert _body(route) == {"email": "a@example.com", "id": 3, "unsubscribed": True}
    assert attrs == {"email": "a@example.com", "id": 999, "unsubscribed": False}
    assert len(route.calls) == 1


@pytest.mark.case("RES-033")
@pytest.mark.operation("campaigns.find")
@pytest.mark.operation("campaigns.subscribe")
@pytest.mark.operation("campaigns.unsubscribe")
def test_campaigns_id_validation_rejects_null_and_blank_ids_before_io(
    run: Callable[[Any], Any],
    campaigns: Any,
    respx_mock: respx.MockRouter,
) -> None:
    calls = (
        lambda: campaigns.find(None),
        lambda: campaigns.find(" "),
        lambda: campaigns.subscribe(None, email="a@x.com"),
        lambda: campaigns.unsubscribe(None, email="a@x.com"),
        lambda: campaigns.unsubscribe(" ", email="a@x.com"),
    )
    for call in calls:
        with pytest.raises(ValueError, match="^id is required$"):
            run(call())

    assert len(respx_mock.routes) == 0
