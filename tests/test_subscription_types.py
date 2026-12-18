from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List
from gist_api.resources.subscription_types import AsyncSubscriptionTypes, SubscriptionTypes


@pytest.fixture
def subscription_types(mode: str, make_client: Callable[..., Any]) -> Any:
    client = make_client(access_token="tok")
    return (SubscriptionTypes if mode == "sync" else AsyncSubscriptionTypes)(client._transport)


def _body(route: respx.Route) -> Any:
    return json.loads(route.calls[0].request.content)


@pytest.mark.case("RES-272")
@pytest.mark.operation("subscription_types.list")
def test_subscription_types_list_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    subscription_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/subscription_types").mock(
        return_value=httpx.Response(
            200,
            json={"subscription_types": [{"id": 1, "name": "Newsletter"}], "pages": {}},
        )
    )

    page = run(subscription_types.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Newsletter"}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-273")
@pytest.mark.operation("subscription_types.find")
def test_subscription_types_find_fetches_by_id_and_unwraps_envelope(
    run: Callable[[Any], Any],
    subscription_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/subscription_types/5").mock(
        return_value=httpx.Response(
            200,
            json={"subscription_type": {"id": 5, "name": "Newsletter"}},
        )
    )

    result = run(subscription_types.find(5))

    assert result == {"id": 5, "name": "Newsletter"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-274")
@pytest.mark.operation("subscription_types.subscribe")
def test_subscription_types_subscribe_posts_true_status_and_returns_whole_body(
    run: Callable[[Any], Any],
    subscription_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_body = {"id": 77, "email": "a@x.com", "subscribed_status": True}
    route = respx_mock.post("https://api.getgist.com/subscription_types/5").mock(
        return_value=httpx.Response(200, json=response_body)
    )

    result = run(subscription_types.subscribe(5, email="a@x.com"))

    assert result == response_body
    assert _body(route) == {"email": "a@x.com", "subscribed_status": True}
    assert len(route.calls) == 1


@pytest.mark.case("RES-275")
@pytest.mark.operation("subscription_types.subscribe")
def test_subscription_types_subscribe_sends_same_body_for_keyword_and_map_attributes(
    run: Callable[[Any], Any],
    subscription_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_body = {"id": 77, "email": "a@x.com", "subscribed_status": True}
    route = respx_mock.post("https://api.getgist.com/subscription_types/5").mock(
        return_value=httpx.Response(200, json=response_body)
    )
    attrs = {"email": "a@x.com"}

    keyword_result = run(subscription_types.subscribe(5, email="a@x.com"))
    map_result = run(subscription_types.subscribe(5, attrs))

    assert keyword_result == response_body
    assert map_result == response_body
    assert attrs == {"email": "a@x.com"}
    assert len(route.calls) == 2
    for call in route.calls:
        assert json.loads(call.request.content) == {
            "email": "a@x.com",
            "subscribed_status": True,
        }


@pytest.mark.case("RES-276")
@pytest.mark.operation("subscription_types.subscribe")
def test_subscription_types_subscribe_forces_subscribed_status_true(
    run: Callable[[Any], Any],
    subscription_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_body = {"id": 77, "email": "a@x.com", "subscribed_status": True}
    route = respx_mock.post("https://api.getgist.com/subscription_types/5").mock(
        return_value=httpx.Response(200, json=response_body)
    )

    result = run(subscription_types.subscribe(5, email="a@x.com", subscribed_status=False))

    assert result == response_body
    assert _body(route) == {"email": "a@x.com", "subscribed_status": True}
    assert len(route.calls) == 1


@pytest.mark.case("RES-277")
@pytest.mark.operation("subscription_types.unsubscribe")
def test_subscription_types_unsubscribe_posts_false_status_and_returns_whole_body(
    run: Callable[[Any], Any],
    subscription_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_body = {"id": 77, "email": "a@x.com", "subscribed_status": False}
    route = respx_mock.post("https://api.getgist.com/subscription_types/5").mock(
        return_value=httpx.Response(200, json=response_body)
    )

    result = run(subscription_types.unsubscribe(5, email="a@x.com"))

    assert result == response_body
    assert _body(route) == {"email": "a@x.com", "subscribed_status": False}
    assert len(route.calls) == 1


@pytest.mark.case("RES-278")
@pytest.mark.operation("subscription_types.unsubscribe")
def test_subscription_types_unsubscribe_forces_subscribed_status_false(
    run: Callable[[Any], Any],
    subscription_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_body = {"id": 77, "email": "a@x.com", "subscribed_status": False}
    route = respx_mock.post("https://api.getgist.com/subscription_types/5").mock(
        return_value=httpx.Response(200, json=response_body)
    )

    result = run(subscription_types.unsubscribe(5, email="a@x.com", subscribed_status=True))

    assert result == response_body
    assert _body(route) == {"email": "a@x.com", "subscribed_status": False}
    assert len(route.calls) == 1


@pytest.mark.case("RES-279")
@pytest.mark.operation("subscription_types.find")
@pytest.mark.operation("subscription_types.subscribe")
@pytest.mark.operation("subscription_types.unsubscribe")
def test_subscription_types_id_validation_rejects_null_and_blank_ids_before_io(
    run: Callable[[Any], Any],
    subscription_types: Any,
    respx_mock: respx.MockRouter,
) -> None:
    calls = (
        lambda: subscription_types.find(None),
        lambda: subscription_types.find(" "),
        lambda: subscription_types.subscribe(None, email="a@x.com"),
        lambda: subscription_types.unsubscribe(None, email="a@x.com"),
    )
    for call in calls:
        with pytest.raises(ValueError, match="^id is required$"):
            run(call())

    assert len(respx_mock.routes) == 0
