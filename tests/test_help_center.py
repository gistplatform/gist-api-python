from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import (
    AsyncList,
    ConnectionError,
    List,
    PermissionError,
    UnprocessableEntityError,
)


@pytest.fixture
def help_center(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").help_center


def _expect_json(request: httpx.Request, expected: dict[str, Any]) -> None:
    assert request.headers["content-type"] == "application/json"
    assert (
        request.content == json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode()
    )


@pytest.mark.case("RES-325")
@pytest.mark.operation("help_center.contents")
def test_help_center_contents_requests_home_items_with_query_params_and_returns_items_list(
    mode: str,
    run: Callable[[Any], Any],
    help_center: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/help_center/contents?language=en&page=1&per_page=20"
    page_metadata = {"first": url, "last": url}
    items = [
        {"type": "collection", "id": 42, "name": "Guides", "position": 1},
        {"type": "collection", "id": 57, "name": "Help", "position": 2},
    ]
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"items": items, "page": page_metadata})
    )

    page = run(help_center.contents(language="en", page=1, per_page=20))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == items
    assert page.pages == page_metadata
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-326")
@pytest.mark.operation("help_center.contents")
def test_help_center_contents_returns_empty_list_for_empty_home(
    mode: str,
    run: Callable[[Any], Any],
    help_center: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/help_center/contents"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"items": [], "page": {}})
    )

    page = run(help_center.contents())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == []
    assert page.pages == {}
    assert page.has_next_page is False
    assert len(route.calls) == 1
    assert str(route.calls[0].request.url) == url


@pytest.mark.case("RES-327")
@pytest.mark.operation("help_center.update_contents")
def test_help_center_update_contents_patches_json_and_returns_whole_success_body(
    run: Callable[[Any], Any],
    help_center: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/help_center/contents"
    payload = {"order": ["collection_42", "collection_57"]}
    route = respx_mock.patch(url).mock(return_value=httpx.Response(200, json={"success": True}))

    result = run(help_center.update_contents(order=["collection_42", "collection_57"]))

    assert result == {"success": True}
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)


@pytest.mark.case("RES-328")
@pytest.mark.operation("help_center.update_contents")
def test_help_center_update_contents_orders_and_removes_home_collections_and_rejects_articles(
    run: Callable[[Any], Any],
    help_center: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/help_center/contents"
    order_payload = {"order": ["collection_42", "collection_57"]}
    remove_payload = {"remove": ["collection_57"]}
    reject_payload = {"order": ["article_7"]}
    message = "Only collections can be removed or placed on home"
    route = respx_mock.patch(url).mock(
        side_effect=[
            httpx.Response(200, json={"success": True}),
            httpx.Response(200, json={"success": True}),
            httpx.Response(422, json={"message": message}),
        ]
    )

    assert run(help_center.update_contents(order=["collection_42", "collection_57"])) == {
        "success": True
    }
    assert run(help_center.update_contents(remove=["collection_57"])) == {"success": True}
    with pytest.raises(UnprocessableEntityError, match=f"^{message}$") as exc_info:
        run(help_center.update_contents(order=["article_7"]))

    assert exc_info.value.status == 422
    assert exc_info.value.message == message
    assert len(route.calls) == 3
    requests = [call.request for call in route.calls]
    assert all(request.headers["authorization"] == "Bearer tok" for request in requests)
    _expect_json(requests[0], order_payload)
    _expect_json(requests[1], remove_payload)
    _expect_json(requests[2], reject_payload)


@pytest.mark.operation("help_center.update_contents")
def test_help_center_update_contents_raises_flat_422_message_for_mixed_actions(
    run: Callable[[Any], Any],
    help_center: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/help_center/contents"
    payload = {"order": ["collection_42"], "move": ["collection_57"]}
    message = "Supply one array of order, move or remove and optional position for move only"
    route = respx_mock.patch(url).mock(return_value=httpx.Response(422, json={"message": message}))

    with pytest.raises(UnprocessableEntityError) as exc_info:
        run(help_center.update_contents(order=["collection_42"], move=["collection_57"]))

    error = exc_info.value
    assert error.status == 422
    assert error.message == message
    assert error.errors == []
    assert len(route.calls) == 1
    _expect_json(route.calls[0].request, payload)


@pytest.mark.operation("help_center.update_contents")
def test_help_center_update_contents_raises_permission_error_for_read_only_key(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/help_center/contents"
    errors = [{"code": "action_forbidden", "message": "This API key is read only"}]
    route = respx_mock.patch(url).mock(return_value=httpx.Response(403, json={"errors": errors}))
    client = make_client(access_token="read-only-tok")

    with pytest.raises(PermissionError) as exc_info:
        run(client.help_center.update_contents(order=["collection_42"]))

    error = exc_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "This API key is read only"
    assert len(route.calls) == 1
    assert route.calls[0].request.headers["authorization"] == "Bearer read-only-tok"
    _expect_json(route.calls[0].request, {"order": ["collection_42"]})


@pytest.mark.operation("help_center.update_contents")
def test_help_center_update_contents_does_not_retry_after_lost_response(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/help_center/contents"
    timeout = httpx.ReadTimeout("timed out")
    route = respx_mock.patch(url).mock(side_effect=timeout)
    client = make_client(access_token="tok", max_retries=2)

    with pytest.raises(ConnectionError) as exc_info:
        run(client.help_center.update_contents(order=["collection_42"]))

    assert exc_info.value.cause is timeout
    assert len(route.calls) == 1
    _expect_json(route.calls[0].request, {"order": ["collection_42"]})
