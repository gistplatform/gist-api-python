from __future__ import annotations

import copy
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List, UnprocessableEntityError
from gist_api.resources.news_items import AsyncNewsItems, NewsItems


@pytest.fixture
def news_items(mode: str, make_client: Callable[..., Any]) -> Any:
    client = make_client(access_token="tok")
    return (NewsItems if mode == "sync" else AsyncNewsItems)(client._transport)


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
