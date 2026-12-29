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
    ConnectionError,
    List,
    PermissionError,
    UnprocessableEntityError,
)


@pytest.fixture
def collections(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").collections


def _expect_json(request: httpx.Request, expected: dict[str, Any]) -> None:
    assert request.headers["content-type"] == "application/json"
    assert (
        request.content == json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode()
    )


@pytest.mark.case("RES-034")
@pytest.mark.operation("collections.list")
def test_collections_list_requests_query_params_and_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/collections?page=2&per_page=10").mock(
        return_value=httpx.Response(
            200,
            json={
                "collections": [{"id": 1, "slug_id": "getting-started"}],
                "page": {},
            },
        )
    )

    page = run(collections.list(page=2, per_page=10))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "slug_id": "getting-started"}]
    assert page.pages == {}
    assert len(route.calls) == 1
    assert str(route.calls[0].request.url) == (
        "https://api.getgist.com/collections?page=2&per_page=10"
    )


@pytest.mark.case("RES-035")
@pytest.mark.operation("collections.find")
def test_collections_find_fetches_by_slug_id_and_unwraps_collection_envelope(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/collections/getting-started").mock(
        return_value=httpx.Response(
            200,
            json={"collection": {"id": 1, "slug_id": "getting-started"}},
        )
    )

    result = run(collections.find("getting-started"))

    assert result == {"id": 1, "slug_id": "getting-started"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b""
    assert "content-type" not in route.calls[0].request.headers


@pytest.mark.case("RES-036")
@pytest.mark.operation("collections.find")
def test_collections_find_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(collections.find(value))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(collections.find(value))

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("collections.find")
def test_collections_find_percent_encodes_slug_id(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/collections/a%2Fb%2Ec%20d").mock(
        return_value=httpx.Response(200, json={"collection": {"slug_id": "a/b.c d"}})
    )

    result = run(collections.find("a/b.c d"))

    assert result == {"slug_id": "a/b.c d"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/collections/a%2Fb%2Ec%20d"


@pytest.mark.case("RES-037")
@pytest.mark.operation("collections.create")
def test_collections_create_posts_keyword_attributes_and_unwraps_collection_envelope(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/collections").mock(
        return_value=httpx.Response(
            201,
            json={"collection": {"id": 1, "name": "Getting started"}},
        )
    )

    result = run(collections.create(translations={"en": {"name": "Getting started"}}))

    assert result == {"id": 1, "name": "Getting started"}
    assert len(route.calls) == 1
    _expect_json(
        route.calls[0].request,
        {"translations": {"en": {"name": "Getting started"}}},
    )


@pytest.mark.case("RES-038")
@pytest.mark.operation("collections.create")
def test_collections_create_raises_on_http_200_errors_body(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/collections").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
        run(collections.create(translations={"en": {"name": "Getting started"}}))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.case("RES-039")
@pytest.mark.operation("collections.update")
def test_collections_update_patches_keyword_attributes_and_unwraps_collection_envelope(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/collections/getting-started").mock(
        return_value=httpx.Response(
            200,
            json={"collection": {"id": 1, "name": "Updated"}},
        )
    )

    result = run(collections.update("getting-started", name="Updated"))

    assert result == {"id": 1, "name": "Updated"}
    assert len(route.calls) == 1
    _expect_json(route.calls[0].request, {"name": "Updated"})


@pytest.mark.case("RES-040")
@pytest.mark.operation("collections.update")
def test_collections_update_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(collections.update(value, name="Updated"))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(collections.update(value, name="Updated"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-041")
@pytest.mark.operation("collections.update")
def test_collections_update_raises_on_http_200_errors_body(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/collections/getting-started").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
        run(collections.update("getting-started", name="Updated"))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.case("RES-042")
@pytest.mark.operation("collections.delete")
def test_collections_delete_deletes_collection_and_returns_whole_body(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/collections/getting-started").mock(
        return_value=httpx.Response(200, json={"message": "Collection deleted successfully."})
    )

    result = run(collections.delete("getting-started"))

    assert result == {"message": "Collection deleted successfully."}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b""
    assert "content-type" not in route.calls[0].request.headers


@pytest.mark.case("RES-043")
@pytest.mark.operation("collections.delete")
def test_collections_delete_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(collections.delete(value))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(collections.delete(value))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-044")
@pytest.mark.operation("collections.delete")
def test_collections_delete_raises_on_http_200_errors_body_missing_message_marker(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/collections/getting-started").mock(
        return_value=httpx.Response(
            200,
            json={"errors": ["Something went wrong. Please try again later."]},
        )
    )

    with pytest.raises(
        UnprocessableEntityError,
        match="^Something went wrong. Please try again later.$",
    ) as exc_info:
        run(collections.delete("getting-started"))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.operation("collections.list")
def test_collections_list_raises_on_200_errors_body_without_records_key(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/collections").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
        run(collections.list())

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.operation("collections.create")
@pytest.mark.operation("collections.update")
def test_collections_attributes_merge_keywords_win_and_inputs_stay_unchanged(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    create_route = respx_mock.post("https://api.getgist.com/collections").mock(
        return_value=httpx.Response(201, json={"collection": {"id": 1}})
    )
    update_route = respx_mock.patch("https://api.getgist.com/collections/getting-started").mock(
        return_value=httpx.Response(200, json={"collection": {"id": 1}})
    )
    create_attrs = {"translations": {"en": {"name": "Old"}}, "parent_collection_id": "root"}
    create_snapshot = copy.deepcopy(create_attrs)

    assert run(collections.create(create_attrs, translations={"en": {"name": "New"}})) == {"id": 1}
    _expect_json(
        create_route.calls[0].request,
        {"translations": {"en": {"name": "New"}}, "parent_collection_id": "root"},
    )
    assert create_attrs == create_snapshot

    update_attrs = {"translations": {"en": {"name": "Old"}}}
    update_snapshot = copy.deepcopy(update_attrs)
    assert run(collections.update("getting-started", update_attrs, id=7, name="Updated")) == {
        "id": 1
    }
    _expect_json(
        update_route.calls[0].request,
        {"translations": {"en": {"name": "Old"}}, "id": 7, "name": "Updated"},
    )
    assert update_attrs == update_snapshot


@pytest.mark.case("RES-321")
@pytest.mark.operation("collections.contents")
def test_collections_contents_requests_contents_with_query_params_and_returns_items_list(
    mode: str,
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/collections/42/contents?language=en&page=2&per_page=10"
    page_metadata = {"first": url, "last": url}
    items = [
        {
            "type": "article",
            "id": 7,
            "title": "Reset",
            "language": "en",
            "status": "published",
            "position": 1,
        },
        {"type": "collection", "id": 8, "name": "Guides", "position": 2},
    ]
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"items": items, "page": page_metadata})
    )

    page = run(collections.contents("42", language="en", page=2, per_page=10))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == items
    assert page.pages == page_metadata
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-322")
@pytest.mark.operation("collections.contents")
def test_collections_contents_preserves_language_when_following_next_page(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    first_url = "https://api.getgist.com/collections/42/contents?language=en&page=1&per_page=1"
    next_url = "https://api.getgist.com/collections/42/contents?language=en&page=2&per_page=1"
    first_item = {
        "type": "article",
        "id": 7,
        "title": "Reset",
        "language": "en",
        "status": "published",
        "position": 1,
    }
    second_item = {
        "type": "article",
        "id": 9,
        "title": "Billing",
        "language": "en",
        "status": "draft",
        "position": 2,
    }
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={"items": [first_item], "page": {"next": next_url}},
        )
    )
    second_route = respx_mock.get(next_url).mock(
        return_value=httpx.Response(200, json={"items": [second_item], "page": {}})
    )

    first_page = run(collections.contents("42", language="en", page=1, per_page=1))

    assert first_page.to_list() == [first_item]
    assert first_page.pages == {"next": next_url}
    assert first_page.has_next_page is True

    second_page = run(first_page.next_page())

    assert second_page is not None
    assert second_page.to_list() == [second_item]
    assert second_page.pages == {}
    assert second_page.has_next_page is False
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 1
    assert str(first_route.calls[0].request.url) == first_url
    assert str(second_route.calls[0].request.url) == next_url


@pytest.mark.case("RES-323")
@pytest.mark.operation("collections.update_contents")
def test_collections_update_contents_patches_json_and_returns_whole_success_body(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/collections/42/contents"
    payload = {"order": ["article_7", "collection_8"]}
    route = respx_mock.patch(url).mock(return_value=httpx.Response(200, json={"success": True}))

    result = run(collections.update_contents("42", order=["article_7", "collection_8"]))

    assert result == {"success": True}
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)


@pytest.mark.case("RES-324")
@pytest.mark.operation("collections.update_contents")
def test_collections_update_contents_moves_mixed_item_shapes_with_position(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/collections/42/contents"
    entries = ["article_7", {"type": "collection", "id": 8}]
    snapshot = copy.deepcopy(entries)
    payload = {"move": ["article_7", {"type": "collection", "id": 8}], "position": 1}
    route = respx_mock.patch(url).mock(return_value=httpx.Response(200, json={"success": True}))

    result = run(collections.update_contents("42", move=entries, position=1))

    assert result == {"success": True}
    assert entries == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)


@pytest.mark.operation("collections.update_contents")
def test_collections_update_contents_raises_flat_422_message_for_invalid_position(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/collections/42/contents"
    payload = {"move": ["article_7"], "position": 0}
    route = respx_mock.patch(url).mock(
        return_value=httpx.Response(
            422,
            json={"message": "Position must be a positive integer"},
        )
    )

    with pytest.raises(UnprocessableEntityError) as exc_info:
        run(collections.update_contents("42", move=["article_7"], position=0))

    error = exc_info.value
    assert error.status == 422
    assert error.message == "Position must be a positive integer"
    assert error.errors == []
    assert len(route.calls) == 1
    _expect_json(route.calls[0].request, payload)


@pytest.mark.operation("collections.update_contents")
def test_collections_update_contents_raises_permission_error_for_read_only_key(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/collections/42/contents"
    errors = [{"code": "action_forbidden", "message": "This API key is read only"}]
    route = respx_mock.patch(url).mock(return_value=httpx.Response(403, json={"errors": errors}))
    client = make_client(access_token="read-only-tok")

    with pytest.raises(PermissionError) as exc_info:
        run(client.collections.update_contents("42", order=["article_7"]))

    error = exc_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "This API key is read only"
    assert len(route.calls) == 1
    assert route.calls[0].request.headers["authorization"] == "Bearer read-only-tok"
    _expect_json(route.calls[0].request, {"order": ["article_7"]})


@pytest.mark.operation("collections.contents")
@pytest.mark.operation("collections.update_contents")
def test_collections_contents_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    collections: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^collection_id is required$"):
            run(collections.contents(value))
        with pytest.raises(ValueError, match="^collection_id is required$"):
            run(collections.update_contents(value, order=["article_7"]))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^collection_id is invalid$"):
            run(collections.contents(value))
        with pytest.raises(ValueError, match="^collection_id is invalid$"):
            run(collections.update_contents(value, order=["article_7"]))

    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(collections.update_contents("42", "bad"))  # type: ignore[arg-type]

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("collections.update_contents")
def test_collections_update_contents_does_not_retry_after_lost_response(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/collections/42/contents"
    timeout = httpx.ReadTimeout("timed out")
    route = respx_mock.patch(url).mock(side_effect=timeout)
    client = make_client(access_token="tok", max_retries=2)

    with pytest.raises(ConnectionError) as exc_info:
        run(client.collections.update_contents("42", order=["article_7"]))

    assert exc_info.value.cause is timeout
    assert len(route.calls) == 1
    _expect_json(route.calls[0].request, {"order": ["article_7"]})
