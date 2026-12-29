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
    NotFoundError,
    PermissionError,
    UnprocessableEntityError,
)


@pytest.fixture
def redirects(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").article_redirects


def _expect_json(request: httpx.Request, expected: dict[str, Any]) -> None:
    assert request.headers["content-type"] == "application/json"
    assert (
        request.content == json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode()
    )


@pytest.mark.case("RES-311")
@pytest.mark.operation("article_redirects.list")
def test_article_redirects_list_requests_query_params_and_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    redirects: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/article_redirects?page=2&per_page=10"
    page_metadata = {"first": url, "last": url}
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(
            200,
            json={
                "redirects": [{"id": 8, "source_id": 42}],
                "total_count": 1,
                "page": page_metadata,
            },
        )
    )

    page = run(redirects.list(page=2, per_page=10))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 8, "source_id": 42}]
    assert page.pages == page_metadata
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"


@pytest.mark.case("RES-312")
@pytest.mark.operation("article_redirects.list")
def test_article_redirects_list_preserves_locale_and_literal_q_when_following_next_page(
    run: Callable[[Any], Any],
    redirects: Any,
    respx_mock: respx.MockRouter,
) -> None:
    first_url = "https://api.getgist.com/article_redirects?locale=en&q=100%25+old&page=1&per_page=1"
    next_url = "https://api.getgist.com/article_redirects?locale=en&q=100%25+old&page=2&per_page=1"
    first_redirect = {"id": 8, "source_id": 42}
    second_redirect = {"id": 9, "source_id": 43}
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "redirects": [first_redirect],
                "total_count": 2,
                "page": {"next": next_url},
            },
        )
    )
    second_route = respx_mock.get(next_url).mock(
        return_value=httpx.Response(
            200,
            json={"redirects": [second_redirect], "total_count": 2, "page": {}},
        )
    )

    first_page = run(redirects.list(locale="en", q="100% old", page=1, per_page=1))

    assert first_page.to_list() == [first_redirect]
    assert first_page.pages == {"next": next_url}
    assert first_page.has_next_page is True

    second_page = run(first_page.next_page())

    assert second_page is not None
    assert second_page.to_list() == [second_redirect]
    assert second_page.pages == {}
    assert second_page.has_next_page is False
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 1
    assert str(first_route.calls[0].request.url) == first_url
    assert str(second_route.calls[0].request.url) == next_url


@pytest.mark.case("RES-313")
@pytest.mark.operation("article_redirects.find")
def test_article_redirects_find_fetches_by_id_and_unwraps_redirect_envelope(
    run: Callable[[Any], Any],
    redirects: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/article_redirects/8").mock(
        return_value=httpx.Response(
            200,
            json={"redirect": {"id": 8, "source_id": 42}, "extra": "ignored"},
        )
    )

    result = run(redirects.find(8))

    assert result == {"id": 8, "source_id": 42}
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-314")
@pytest.mark.operation("article_redirects.find")
def test_article_redirects_find_raises_not_found_for_foreign_rule(
    run: Callable[[Any], Any],
    redirects: Any,
    respx_mock: respx.MockRouter,
) -> None:
    errors = [
        {
            "code": "not_found",
            "field": "id",
            "value": "999",
            "message": "Couldn't find Article redirect",
        }
    ]
    route = respx_mock.get("https://api.getgist.com/article_redirects/999").mock(
        return_value=httpx.Response(404, json={"errors": errors})
    )

    with pytest.raises(NotFoundError) as exc_info:
        run(redirects.find(999))

    error = exc_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Article redirect"
    assert error.errors == errors
    assert len(route.calls) == 1


@pytest.mark.case("RES-315")
@pytest.mark.operation("article_redirects.create")
def test_article_redirects_create_posts_attributes_and_unwraps_redirect_envelope(
    run: Callable[[Any], Any],
    redirects: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/article_redirects").mock(
        return_value=httpx.Response(200, json={"redirect": {"id": 8}})
    )

    result = run(
        redirects.create(
            from_url="/article/42-old.md?ref=email",
            locale="en",
            target_type="article",
            target_id=71,
            anchor="#tags",
        )
    )

    assert result == {"id": 8}
    assert len(route.calls) == 1
    _expect_json(
        route.calls[0].request,
        {
            "from_url": "/article/42-old.md?ref=email",
            "locale": "en",
            "target_type": "article",
            "target_id": 71,
            "anchor": "#tags",
        },
    )


@pytest.mark.case("RES-316")
@pytest.mark.operation("article_redirects.create")
def test_article_redirects_create_accepts_unicode_and_encoded_dot_in_source(
    run: Callable[[Any], Any],
    redirects: Any,
    respx_mock: respx.MockRouter,
) -> None:
    source = "/article/42-café%2Ev2.md/"
    created_redirect = {
        "id": 8,
        "source_id": 42,
        "from_url": "https://help.example.org/en/article/42-caf%C3%A9%2Ev2",
        "locale": "en",
        "target_type": "help_center",
        "target_id": None,
        "anchor": None,
        "target_title": "Help center",
        "to_url": "https://help.example.org/en",
        "status": "active",
    }
    route = respx_mock.post("https://api.getgist.com/article_redirects").mock(
        return_value=httpx.Response(200, json={"redirect": created_redirect})
    )

    result = run(redirects.create(from_url=source, locale="en", target_type="help_center"))

    assert result == created_redirect
    assert result["from_url"].endswith("/en/article/42-caf%C3%A9%2Ev2")
    assert result["target_id"] is None
    assert result["anchor"] is None
    assert result["target_type"] == "help_center"
    assert len(route.calls) == 1
    _expect_json(
        route.calls[0].request,
        {"from_url": source, "locale": "en", "target_type": "help_center"},
    )


@pytest.mark.case("RES-317")
@pytest.mark.operation("article_redirects.update")
def test_article_redirects_update_patches_destination_and_unwraps_redirect_envelope(
    run: Callable[[Any], Any],
    redirects: Any,
    respx_mock: respx.MockRouter,
) -> None:
    updated = {
        "id": 8,
        "target_type": "collection",
        "target_id": 99,
        "anchor": None,
    }
    route = respx_mock.patch("https://api.getgist.com/article_redirects/8").mock(
        return_value=httpx.Response(200, json={"redirect": updated})
    )

    result = run(redirects.update(8, target_type="collection", target_id=99))

    assert result == updated
    assert len(route.calls) == 1
    _expect_json(
        route.calls[0].request,
        {"target_type": "collection", "target_id": 99},
    )


@pytest.mark.case("RES-318")
@pytest.mark.operation("article_redirects.update")
def test_article_redirects_update_raises_unprocessable_entity_when_source_is_edited(
    run: Callable[[Any], Any],
    redirects: Any,
    respx_mock: respx.MockRouter,
) -> None:
    attrs = {"from_url": "/article/42-new", "locale": "en"}
    errors = [
        {
            "code": "not_valid",
            "field": "from_url",
            "value": None,
            "message": "Unsupported field",
        }
    ]
    route = respx_mock.patch("https://api.getgist.com/article_redirects/8").mock(
        return_value=httpx.Response(422, json={"errors": errors})
    )

    with pytest.raises(UnprocessableEntityError) as exc_info:
        run(redirects.update(8, attrs))

    error = exc_info.value
    assert error.status == 422
    assert error.code == "not_valid"
    assert error.message == "Unsupported field"
    assert error.errors == errors
    assert len(route.calls) == 1
    _expect_json(route.calls[0].request, attrs)


@pytest.mark.case("RES-319")
@pytest.mark.operation("article_redirects.delete")
def test_article_redirects_delete_sends_bodyless_delete_and_returns_whole_result(
    run: Callable[[Any], Any],
    redirects: Any,
    respx_mock: respx.MockRouter,
) -> None:
    body = {"id": 8, "deleted": True}
    route = respx_mock.delete("https://api.getgist.com/article_redirects/8").mock(
        return_value=httpx.Response(200, json=body)
    )

    result = run(redirects.delete(8))

    assert result == body
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-320")
@pytest.mark.operation("article_redirects.delete")
def test_article_redirects_delete_raises_permission_error_for_read_only_key(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    errors = [{"code": "action_forbidden", "message": "This API key is read only"}]
    route = respx_mock.delete("https://api.getgist.com/article_redirects/8").mock(
        return_value=httpx.Response(403, json={"errors": errors})
    )
    client = make_client(access_token="read-only-tok")

    with pytest.raises(PermissionError) as exc_info:
        run(client.article_redirects.delete(8))

    error = exc_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "This API key is read only"
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.content == b""
    assert request.headers["authorization"] == "Bearer read-only-tok"


@pytest.mark.operation("article_redirects.find")
@pytest.mark.operation("article_redirects.update")
@pytest.mark.operation("article_redirects.delete")
def test_article_redirects_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    redirects: Any,
    respx_mock: respx.MockRouter,
) -> None:
    def calls(value: Any) -> tuple[Callable[[], Any], ...]:
        return (
            lambda: redirects.find(value),
            lambda: redirects.update(value, target_type="help_center"),
            lambda: redirects.delete(value),
        )

    for value in (None, "", "   "):
        for call in calls(value):
            with pytest.raises(ValueError, match="^id is required$"):
                run(call())
    for value in (".", ".."):
        for call in calls(value):
            with pytest.raises(ValueError, match="^id is invalid$"):
                run(call())

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("article_redirects.create")
@pytest.mark.operation("article_redirects.update")
def test_article_redirects_attributes_merge_keywords_win_and_inputs_stay_unchanged(
    run: Callable[[Any], Any],
    redirects: Any,
    respx_mock: respx.MockRouter,
) -> None:
    create_route = respx_mock.post("https://api.getgist.com/article_redirects").mock(
        return_value=httpx.Response(200, json={"redirect": {"id": 8}})
    )
    update_route = respx_mock.patch("https://api.getgist.com/article_redirects/8").mock(
        return_value=httpx.Response(200, json={"redirect": {"id": 8}})
    )
    create_attrs = {
        "from_url": "/article/42-old",
        "locale": "en",
        "target_type": "help_center",
    }
    create_snapshot = copy.deepcopy(create_attrs)

    assert run(
        redirects.create(
            create_attrs,
            locale="fr",
            target_type="article",
            target_id=71,
        )
    ) == {"id": 8}
    _expect_json(
        create_route.calls[0].request,
        {
            "from_url": "/article/42-old",
            "locale": "fr",
            "target_type": "article",
            "target_id": 71,
        },
    )
    assert create_attrs == create_snapshot

    update_attrs = {"target_type": "collection"}
    update_snapshot = copy.deepcopy(update_attrs)

    assert run(redirects.update(8, update_attrs, target_id=99, anchor="#tags")) == {"id": 8}
    _expect_json(
        update_route.calls[0].request,
        {"target_type": "collection", "target_id": 99, "anchor": "#tags"},
    )
    assert update_attrs == update_snapshot

    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(redirects.create("bad"))  # type: ignore[arg-type]

    assert len(create_route.calls) == 1
    assert len(update_route.calls) == 1


@pytest.mark.operation("article_redirects.create")
@pytest.mark.operation("article_redirects.update")
@pytest.mark.operation("article_redirects.delete")
def test_article_redirects_does_not_retry_writes_after_lost_response(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok", max_retries=2)
    redirects = client.article_redirects
    create_timeout = httpx.ReadTimeout("timed out")
    update_timeout = httpx.ReadTimeout("timed out")
    delete_timeout = httpx.ReadTimeout("timed out")
    create_route = respx_mock.post("https://api.getgist.com/article_redirects").mock(
        side_effect=create_timeout
    )
    update_route = respx_mock.patch("https://api.getgist.com/article_redirects/8").mock(
        side_effect=update_timeout
    )
    delete_route = respx_mock.delete("https://api.getgist.com/article_redirects/8").mock(
        side_effect=delete_timeout
    )

    calls = (
        (
            create_route,
            create_timeout,
            lambda: redirects.create(
                from_url="/article/42-old",
                locale="en",
                target_type="help_center",
            ),
        ),
        (
            update_route,
            update_timeout,
            lambda: redirects.update(8, target_type="help_center"),
        ),
        (delete_route, delete_timeout, lambda: redirects.delete(8)),
    )
    for route, timeout, call in calls:
        with pytest.raises(ConnectionError) as exc_info:
            run(call())
        assert exc_info.value.cause is timeout
        assert len(route.calls) == 1
