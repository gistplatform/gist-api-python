from __future__ import annotations

import copy
import json
import platform
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import (
    AsyncList,
    AuthenticationError,
    ConnectionError,
    List,
    PermissionError,
    ServerError,
    UnprocessableEntityError,
)

SHIPPING_PREVIEW = {
    "review": "shipping-review-token-3",
    "changes": [
        {
            "topic_id": 42,
            "idea": "open",
            "next_idea": "shipped",
            "post": "planned",
            "next_post": "planned",
            "state": "published",
            "live_title": "Export reports",
            "can_update_both": True,
            "notification": "followers",
            "stops_release": False,
            "shared_release": False,
            "server_note": "kept",
        },
        {
            "topic_id": 57,
            "idea": "planned",
            "next_idea": "shipped",
            "post": None,
            "next_post": None,
            "state": None,
            "live_title": None,
            "can_update_both": False,
            "notification": "none",
            "stops_release": False,
            "shared_release": False,
            "server_note": "kept-57",
        },
    ],
    "server_extra": "kept",
}


def _pause_callback(mode: str, pauses: list[float]) -> Callable[[float], Any]:
    if mode == "sync":

        def pause_sync(seconds: float) -> None:
            pauses.append(seconds)

        return pause_sync

    async def pause_async(seconds: float) -> None:
        pauses.append(seconds)

    return pause_async


def _assert_no_tokens(instances: list[Any], tokens: tuple[str, ...]) -> None:
    for instance in instances:
        texts = [repr(instance)]
        resource = getattr(instance, "news_items", None)
        if resource is not None:
            texts.append(repr(resource))
        for text in texts:
            for token in tokens:
                assert token not in text


@pytest.fixture
def news_items(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").news_items


def _expect_json(request: httpx.Request, expected: dict[str, Any]) -> None:
    assert request.headers["content-type"] == "application/json"
    assert (
        request.content == json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode()
    )


@pytest.mark.case("RES-217")
@pytest.mark.operation("news_items.list")
def test_news_items_list_requests_query_params_and_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get(
        "https://api.getgist.com/news_centers/7/news_items?page=2&per_page=10"
    ).mock(
        return_value=httpx.Response(
            200,
            json={
                "news_items": [{"id": 11, "title": "Shipping update"}],
                "page": {},
            },
        )
    )

    page = run(news_items.list(7, page=2, per_page=10))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 11, "title": "Shipping update"}]
    assert page.pages == {}
    assert len(route.calls) == 1
    assert str(route.calls[0].request.url) == (
        "https://api.getgist.com/news_centers/7/news_items?page=2&per_page=10"
    )


@pytest.mark.case("RES-218")
@pytest.mark.operation("news_items.list")
def test_news_items_list_rejects_invalid_news_center_id_before_io(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^news_center_id is required$"):
            run(news_items.list(value))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^news_center_id is invalid$"):
            run(news_items.list(value))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-219")
@pytest.mark.operation("news_items.find")
def test_news_items_find_fetches_by_id_and_unwraps_news_item_envelope(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/news_centers/7/news_items/11").mock(
        return_value=httpx.Response(
            200,
            json={"news_item": {"id": 11, "title": "Shipping update"}},
        )
    )

    result = run(news_items.find(7, 11))

    assert result == {"id": 11, "title": "Shipping update"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b""
    assert "content-type" not in route.calls[0].request.headers


@pytest.mark.case("RES-220")
@pytest.mark.operation("news_items.find")
def test_news_items_find_rejects_invalid_news_center_id_before_io(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for parent in (None, "", "   "):
        with pytest.raises(ValueError, match="^news_center_id is required$"):
            run(news_items.find(parent, 11))
    for parent in (".", ".."):
        with pytest.raises(ValueError, match="^news_center_id is invalid$"):
            run(news_items.find(parent, 11))
    with pytest.raises(ValueError, match="^news_center_id is required$"):
        run(news_items.find(None, None))
    with pytest.raises(ValueError, match="^news_center_id is invalid$"):
        run(news_items.find(".", "."))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-221")
@pytest.mark.operation("news_items.find")
def test_news_items_find_rejects_invalid_id_before_io(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(news_items.find(7, value))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(news_items.find(7, value))

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("news_items.find")
def test_news_items_find_percent_encodes_parent_and_child_ids(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/news_centers/c%2F1/news_items/i%2F2").mock(
        return_value=httpx.Response(
            200,
            json={"news_item": {"id": "i/2", "news_center_id": "c/1"}},
        )
    )

    result = run(news_items.find("c/1", "i/2"))

    assert result == {"id": "i/2", "news_center_id": "c/1"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/news_centers/c%2F1/news_items/i%2F2"


@pytest.mark.case("RES-222")
@pytest.mark.operation("news_items.create")
def test_news_items_create_posts_keyword_attributes_and_unwraps_news_item_envelope(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/news_centers/7/news_items").mock(
        return_value=httpx.Response(
            201,
            json={"news_item": {"id": 11, "title": "Shipping update"}},
        )
    )

    result = run(news_items.create(7, title="Shipping update"))

    assert result == {"id": 11, "title": "Shipping update"}
    assert len(route.calls) == 1
    _expect_json(route.calls[0].request, {"title": "Shipping update"})


@pytest.mark.case("RES-223")
@pytest.mark.operation("news_items.create")
def test_news_items_create_rejects_invalid_news_center_id_before_io(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^news_center_id is required$"):
            run(news_items.create(value, title="Shipping update"))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^news_center_id is invalid$"):
            run(news_items.create(value, title="Shipping update"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-224")
@pytest.mark.operation("news_items.create")
def test_news_items_create_raises_on_http_200_errors_body(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/news_centers/7/news_items").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
        run(news_items.create(7, title="Shipping update"))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.case("RES-225")
@pytest.mark.operation("news_items.update")
def test_news_items_update_patches_keyword_attributes_and_unwraps_news_item_envelope(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/news_centers/7/news_items/11").mock(
        return_value=httpx.Response(
            200,
            json={"news_item": {"id": 11, "title": "Updated"}},
        )
    )

    result = run(news_items.update(7, 11, title="Updated"))

    assert result == {"id": 11, "title": "Updated"}
    assert len(route.calls) == 1
    _expect_json(route.calls[0].request, {"title": "Updated"})


@pytest.mark.case("RES-226")
@pytest.mark.operation("news_items.update")
def test_news_items_update_rejects_invalid_news_center_id_before_io(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for parent in (None, "", "   "):
        with pytest.raises(ValueError, match="^news_center_id is required$"):
            run(news_items.update(parent, 11, title="Updated"))
    for parent in (".", ".."):
        with pytest.raises(ValueError, match="^news_center_id is invalid$"):
            run(news_items.update(parent, 11, title="Updated"))
    with pytest.raises(ValueError, match="^news_center_id is required$"):
        run(news_items.update(None, None, title="Updated"))
    with pytest.raises(ValueError, match="^news_center_id is invalid$"):
        run(news_items.update(".", ".", title="Updated"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-227")
@pytest.mark.operation("news_items.update")
def test_news_items_update_rejects_invalid_id_before_io(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(news_items.update(7, value, title="Updated"))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(news_items.update(7, value, title="Updated"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-228")
@pytest.mark.operation("news_items.update")
def test_news_items_update_raises_on_http_200_errors_body(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/news_centers/7/news_items/11").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
        run(news_items.update(7, 11, title="Updated"))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.case("RES-229")
@pytest.mark.operation("news_items.delete")
def test_news_items_delete_deletes_item_and_returns_whole_body(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/news_centers/7/news_items/11").mock(
        return_value=httpx.Response(200, json={"message": "News item deleted successfully."})
    )

    result = run(news_items.delete(7, 11))

    assert result == {"message": "News item deleted successfully."}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b""
    assert "content-type" not in route.calls[0].request.headers


@pytest.mark.case("RES-230")
@pytest.mark.operation("news_items.delete")
def test_news_items_delete_rejects_invalid_news_center_id_before_io(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for parent in (None, "", "   "):
        with pytest.raises(ValueError, match="^news_center_id is required$"):
            run(news_items.delete(parent, 11))
    for parent in (".", ".."):
        with pytest.raises(ValueError, match="^news_center_id is invalid$"):
            run(news_items.delete(parent, 11))
    with pytest.raises(ValueError, match="^news_center_id is required$"):
        run(news_items.delete(None, None))
    with pytest.raises(ValueError, match="^news_center_id is invalid$"):
        run(news_items.delete(".", "."))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-231")
@pytest.mark.operation("news_items.delete")
def test_news_items_delete_rejects_invalid_id_before_io(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(news_items.delete(7, value))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(news_items.delete(7, value))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-232")
@pytest.mark.operation("news_items.delete")
def test_news_items_delete_raises_on_http_200_errors_body_missing_message_marker(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/news_centers/7/news_items/11").mock(
        return_value=httpx.Response(
            200,
            json={"errors": ["Something went wrong. Please try again later."]},
        )
    )

    with pytest.raises(
        UnprocessableEntityError,
        match="^Something went wrong. Please try again later.$",
    ) as exc_info:
        run(news_items.delete(7, 11))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.operation("news_items.list")
def test_news_items_list_raises_on_200_errors_body_without_records_key(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/news_centers/7/news_items").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
        run(news_items.list(7))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.operation("news_items.create")
@pytest.mark.operation("news_items.update")
def test_news_items_attributes_merge_keywords_win_and_inputs_stay_unchanged(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    create_route = respx_mock.post("https://api.getgist.com/news_centers/7/news_items").mock(
        return_value=httpx.Response(201, json={"news_item": {"id": 11}})
    )
    update_route = respx_mock.patch("https://api.getgist.com/news_centers/7/news_items/11").mock(
        return_value=httpx.Response(200, json={"news_item": {"id": 11}})
    )
    create_attrs = {"title": "Old", "labels": ["x"]}
    create_snapshot = copy.deepcopy(create_attrs)

    assert run(news_items.create(7, create_attrs, title="New")) == {"id": 11}
    _expect_json(create_route.calls[0].request, {"title": "New", "labels": ["x"]})
    assert create_attrs == create_snapshot

    update_attrs = {"title": "Old"}
    update_snapshot = copy.deepcopy(update_attrs)
    assert run(news_items.update(7, 11, update_attrs, title="New", id=99, news_center_id=88)) == {
        "id": 11
    }
    _expect_json(
        update_route.calls[0].request,
        {"title": "New", "id": 99, "news_center_id": 88},
    )
    assert update_attrs == update_snapshot


@pytest.mark.case("RES-427")
@pytest.mark.operation("news_items.shipping_preview")
def test_news_items_shipping_preview_previews_ordered_idea_ids_without_publishing(
    run: Callable[[Any], Any],
    news_items: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/news_centers/3/news_items/shipping_preview"
    attrs = {"idea_ids": [42, 57], "ship_posts_on_publish": False}
    snapshot = copy.deepcopy(attrs)
    payload = {"idea_ids": [42, 57], "ship_posts_on_publish": False}
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(
            200,
            json={"preview": SHIPPING_PREVIEW, "outer_extra": "ignored"},
        )
    )

    result = run(news_items.shipping_preview(3, attrs))

    assert result == SHIPPING_PREVIEW
    assert result["review"] == "shipping-review-token-3"
    assert [change["topic_id"] for change in result["changes"]] == [42, 57]
    assert result["changes"][0]["server_note"] == "kept"
    assert result["changes"][1]["server_note"] == "kept-57"
    assert result["server_extra"] == "kept"
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.url.raw_path == b"/news_centers/3/news_items/shipping_preview"
    assert request.headers["authorization"] == "Bearer tok"
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"] == (
        f"gist-api-python/1.0.0 python/{platform.python_version()}"
    )
    _expect_json(request, payload)
    body = json.loads(request.content)
    assert body["ship_posts_on_publish"] is False
    assert "shipping_review" not in body
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all("/publish" not in call.request.url.path for call in respx_mock.calls)
    assert all(b"shipping_review" not in call.request.content for call in respx_mock.calls)


@pytest.mark.case("RES-428")
@pytest.mark.operation("news_items.shipping_preview")
def test_news_items_shipping_preview_validates_inputs_encodes_ids_permissions_and_write_retries(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(access_token="tok")
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-news")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    url = "https://api.getgist.com/news_centers/3/news_items/shipping_preview"
    encoded_url = (
        "https://api.getgist.com/news_centers/launch%2F3%20%2B%40%2Ev1/news_items/shipping_preview"
    )
    preview = {
        "review": "shipping-review-token-3",
        "changes": [{"topic_id": 42, "next_idea": "shipped"}],
    }
    omitted_attrs = {"idea_ids": [57, 42]}
    omitted_snapshot = copy.deepcopy(omitted_attrs)
    omitted_payload = {"idea_ids": [57, 42]}
    invalid = {
        "errors": [{"code": "invalid_record", "message": "Invalid News shipping parameters"}]
    }
    readonly_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    oauth_error = {"errors": [{"code": "authentication_failed", "message": "Invalid access token"}]}
    unavailable = {"status": "error", "errors": "Unavailable"}
    timeout = httpx.ReadTimeout("timed out")
    retry_calls: list[int] = []

    def handle_preview(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["authorization"]
        body = json.loads(request.content)
        if authorization == "Bearer sk-gist-read-only":
            assert body == {"idea_ids": [7], "ship_posts_on_publish": False}
            return httpx.Response(403, json=readonly_error)
        if authorization == "Bearer oauth-no-news":
            assert body == {"idea_ids": [8]}
            return httpx.Response(401, json=oauth_error)
        assert authorization == "Bearer tok"
        if body == omitted_payload:
            return httpx.Response(200, json={"preview": preview})
        if body == {"idea_ids": [101, 102], "ship_posts_on_publish": False}:
            retry_calls.append(1)
            if len(retry_calls) == 1:
                return httpx.Response(429, json={"message": "Too many requests"})
            return httpx.Response(200, json={"preview": preview})
        if body == {"idea_ids": [201]}:
            return httpx.Response(503, json=unavailable)
        if body == {"idea_ids": [202]}:
            raise timeout
        raise AssertionError(f"unexpected shipping_preview body: {body!r}")

    route = respx_mock.post(url).mock(side_effect=handle_preview)
    encoded_route = respx_mock.post(encoded_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )

    assert type(client.news_items).__name__ == (
        "AsyncNewsItems" if mode == "async" else "NewsItems"
    )
    assert client.news_items is client.news_items
    for invalid_id in (None, "", " ", ".", ".."):
        message = (
            "news_center_id is required"
            if invalid_id in (None, "", " ")
            else ("news_center_id is invalid")
        )
        with pytest.raises(ValueError, match=f"^{message}$"):
            run(client.news_items.shipping_preview(invalid_id, {"idea_ids": [42]}))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(client.news_items.shipping_preview(3, "bad"))
    review_attrs = {"idea_ids": [42], "shipping_review": "never-send"}
    review_snapshot = copy.deepcopy(review_attrs)
    with pytest.raises(ValueError, match="^shipping_review is not accepted$"):
        run(client.news_items.shipping_preview(3, review_attrs))
    assert review_attrs == review_snapshot
    with pytest.raises(ValueError, match="^shipping_review is not accepted$"):
        run(client.news_items.shipping_preview(3, idea_ids=[42], shipping_review="never-send"))
    with pytest.raises(ValueError, match="^shipping_review is not accepted$"):
        run(client.news_items.shipping_preview(3, {"idea_ids": [42], "shipping_review": None}))
    assert len(respx_mock.calls) == 0

    assert run(client.news_items.shipping_preview(3, omitted_attrs)) == preview
    assert omitted_attrs == omitted_snapshot
    _expect_json(route.calls[0].request, omitted_payload)

    with pytest.raises(UnprocessableEntityError) as encoded_info:
        run(client.news_items.shipping_preview("launch/3 +@.v1", idea_ids=[42, 42]))
    error = encoded_info.value
    assert error.status == 422
    assert error.code == "invalid_record"
    assert error.message == "Invalid News shipping parameters"
    assert error.errors == invalid["errors"]
    assert encoded_route.calls[0].request.url.raw_path == (
        b"/news_centers/launch%2F3%20%2B%40%2Ev1/news_items/shipping_preview"
    )
    _expect_json(encoded_route.calls[0].request, {"idea_ids": [42, 42]})

    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.news_items.shipping_preview(3, idea_ids=[7], ship_posts_on_publish=False))
    error = readonly_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "This API key is read only"
    assert "sk-gist-read-only" not in str(error)
    assert "sk-gist-read-only" not in repr(error)

    with pytest.raises(AuthenticationError) as oauth_info:
        run(oauth.news_items.shipping_preview(3, idea_ids=[8]))
    error = oauth_info.value
    assert error.status == 401
    assert error.code == "authentication_failed"
    assert error.message == "Invalid access token"
    assert "oauth-no-news" not in str(error)
    assert "oauth-no-news" not in repr(error)

    assert (
        run(
            retrying.news_items.shipping_preview(
                3, idea_ids=[101, 102], ship_posts_on_publish=False
            )
        )
        == preview
    )

    with pytest.raises(ServerError) as unavailable_info:
        run(retrying.news_items.shipping_preview(3, idea_ids=[201]))
    error = unavailable_info.value
    assert error.status == 503
    assert error.message == "Unavailable"
    assert "tok" not in str(error)
    assert "tok" not in repr(error)

    with pytest.raises(ConnectionError) as timeout_info:
        run(retrying.news_items.shipping_preview(3, idea_ids=[202]))
    error = timeout_info.value
    assert error.cause is timeout
    assert str(error) == "read timeout: timed out"
    assert "tok" not in str(error)
    assert "tok" not in repr(error)

    _assert_no_tokens(
        [client, retrying, readonly, oauth],
        ("tok", "sk-gist-read-only", "oauth-no-news"),
    )
    expected_payloads = [
        omitted_payload,
        {"idea_ids": [7], "ship_posts_on_publish": False},
        {"idea_ids": [8]},
        {"idea_ids": [101, 102], "ship_posts_on_publish": False},
        {"idea_ids": [101, 102], "ship_posts_on_publish": False},
        {"idea_ids": [201]},
        {"idea_ids": [202]},
    ]
    assert [json.loads(call.request.content) for call in route.calls] == expected_payloads
    assert [call.request.headers["authorization"] for call in route.calls] == [
        "Bearer tok",
        "Bearer sk-gist-read-only",
        "Bearer oauth-no-news",
        "Bearer tok",
        "Bearer tok",
        "Bearer tok",
        "Bearer tok",
    ]
    for call, expected in zip(route.calls, expected_payloads, strict=True):
        request = call.request
        assert request.method == "POST"
        assert str(request.url) == url
        _expect_json(request, expected)
    assert len(encoded_route.calls) == 1
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 8
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all("/publish" not in call.request.url.path for call in respx_mock.calls)
    assert all(b"shipping_review" not in call.request.content for call in respx_mock.calls)
