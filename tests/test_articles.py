from __future__ import annotations

import copy
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List, UnprocessableEntityError
from gist_api.resources.articles import Articles, AsyncArticles


@pytest.fixture
def articles(mode: str, make_client: Callable[..., Any]) -> Any:
    client = make_client(access_token="tok")
    return (Articles if mode == "sync" else AsyncArticles)(client._transport)


def _expect_json(request: httpx.Request, expected: dict[str, Any]) -> None:
    assert request.headers["content-type"] == "application/json"
    assert (
        request.content == json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode()
    )


@pytest.mark.case("RES-001")
@pytest.mark.operation("articles.list")
def test_articles_list_requests_query_params_and_follows_next_page(
    mode: str,
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    first_route = respx_mock.get("https://api.getgist.com/articles?page=1&per_page=10").mock(
        return_value=httpx.Response(
            200,
            json={
                "articles": [{"id": 1, "slug_id": "how-to"}],
                "page": {"next": "https://api.getgist.com/articles?page=2"},
            },
        )
    )
    second_route = respx_mock.get("https://api.getgist.com/articles?page=2").mock(
        return_value=httpx.Response(
            200,
            json={"articles": [{"id": 2, "slug_id": "next-article"}]},
        )
    )

    page = run(articles.list(page=1, per_page=10))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "slug_id": "how-to"}]
    assert page.has_next_page is True
    next_page = run(page.next_page())
    assert next_page.to_list() == [{"id": 2, "slug_id": "next-article"}]
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 1
    assert str(first_route.calls[0].request.url) == (
        "https://api.getgist.com/articles?page=1&per_page=10"
    )
    assert str(second_route.calls[0].request.url) == "https://api.getgist.com/articles?page=2"


@pytest.mark.case("RES-002")
@pytest.mark.operation("articles.find")
def test_articles_find_fetches_by_slug_id_and_unwraps_article_envelope(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/articles/how-to").mock(
        return_value=httpx.Response(200, json={"article": {"id": 1, "slug_id": "how-to"}})
    )

    result = run(articles.find("how-to"))

    assert result == {"id": 1, "slug_id": "how-to"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b""
    assert "content-type" not in route.calls[0].request.headers


@pytest.mark.case("RES-003")
@pytest.mark.operation("articles.find")
def test_articles_find_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(articles.find(value))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(articles.find(value))

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("articles.find")
def test_articles_find_percent_encodes_slug_id(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/articles/a%2Fb%2Ec%20d").mock(
        return_value=httpx.Response(200, json={"article": {"slug_id": "a/b.c d"}})
    )

    result = run(articles.find("a/b.c d"))

    assert result == {"slug_id": "a/b.c d"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/articles/a%2Fb%2Ec%20d"


@pytest.mark.case("RES-004")
@pytest.mark.operation("articles.create")
def test_articles_create_posts_keyword_attributes_and_unwraps_article_envelope(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/articles").mock(
        return_value=httpx.Response(201, json={"article": {"id": 1, "title": "How to"}})
    )

    result = run(articles.create(translations={"en": {"title": "How to"}}))

    assert result == {"id": 1, "title": "How to"}
    assert len(route.calls) == 1
    _expect_json(route.calls[0].request, {"translations": {"en": {"title": "How to"}}})


@pytest.mark.case("RES-005")
@pytest.mark.operation("articles.create")
def test_articles_create_raises_on_http_200_errors_body(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/articles").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
        run(articles.create(translations={"en": {"title": "How to"}}))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.case("RES-006")
@pytest.mark.operation("articles.update")
def test_articles_update_patches_keyword_attributes_and_unwraps_article_envelope(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/articles/how-to").mock(
        return_value=httpx.Response(200, json={"article": {"id": 1, "title": "Updated"}})
    )

    result = run(articles.update("how-to", title="Updated"))

    assert result == {"id": 1, "title": "Updated"}
    assert len(route.calls) == 1
    _expect_json(route.calls[0].request, {"title": "Updated"})


@pytest.mark.case("RES-007")
@pytest.mark.operation("articles.update")
def test_articles_update_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(articles.update(value, title="Updated"))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(articles.update(value, title="Updated"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-008")
@pytest.mark.operation("articles.update")
def test_articles_update_raises_on_http_200_errors_body(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/articles/how-to").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
        run(articles.update("how-to", title="Updated"))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.case("RES-009")
@pytest.mark.operation("articles.delete")
def test_articles_delete_deletes_article_and_returns_whole_body(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/articles/how-to").mock(
        return_value=httpx.Response(200, json={"message": "Article deleted successfully."})
    )

    result = run(articles.delete("how-to"))

    assert result == {"message": "Article deleted successfully."}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b""
    assert "content-type" not in route.calls[0].request.headers


@pytest.mark.case("RES-010")
@pytest.mark.operation("articles.delete")
def test_articles_delete_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(articles.delete(value))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(articles.delete(value))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-011")
@pytest.mark.operation("articles.delete")
def test_articles_delete_raises_on_http_200_errors_body_missing_message_marker(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/articles/how-to").mock(
        return_value=httpx.Response(
            200,
            json={"errors": ["Something went wrong. Please try again later."]},
        )
    )

    with pytest.raises(
        UnprocessableEntityError,
        match="^Something went wrong. Please try again later.$",
    ) as exc_info:
        run(articles.delete("how-to"))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.case("RES-012")
@pytest.mark.operation("articles.search")
def test_articles_search_searches_with_search_text_and_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/articles/search?search_text=refund").mock(
        return_value=httpx.Response(
            200,
            json={"articles": [{"id": 3, "slug_id": "refunds"}]},
        )
    )

    page = run(articles.search(search_text="refund"))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 3, "slug_id": "refunds"}]
    assert page.pages == {}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/articles/search?search_text=refund"


@pytest.mark.case("RES-013")
@pytest.mark.operation("articles.search")
def test_articles_search_allows_search_without_search_text(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/articles/search").mock(
        return_value=httpx.Response(
            200,
            json={"articles": [{"id": 4, "slug_id": "all"}]},
        )
    )

    page = run(articles.search())

    assert page.to_list() == [{"id": 4, "slug_id": "all"}]
    assert len(route.calls) == 1
    assert str(route.calls[0].request.url) == "https://api.getgist.com/articles/search"


@pytest.mark.case("RES-014")
@pytest.mark.operation("articles.settings")
def test_articles_settings_unwraps_knowledgebase_setting_envelope(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/articles/settings").mock(
        return_value=httpx.Response(200, json={"knowledgebase_setting": {"enabled": True}})
    )

    result = run(articles.settings())

    assert result == {"enabled": True}
    assert len(route.calls) == 1


@pytest.mark.operation("articles.list")
@pytest.mark.operation("articles.search")
def test_articles_list_operations_raise_on_200_errors_body_without_records_key(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    list_route = respx_mock.get("https://api.getgist.com/articles").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )
    search_route = respx_mock.get("https://api.getgist.com/articles/search").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    for operation in (articles.list, articles.search):
        with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
            run(operation())
        assert exc_info.value.status == 200

    assert len(list_route.calls) == 1
    assert len(search_route.calls) == 1


@pytest.mark.operation("articles.create")
@pytest.mark.operation("articles.update")
def test_articles_attributes_merge_keywords_win_and_inputs_stay_unchanged(
    run: Callable[[Any], Any],
    articles: Any,
    respx_mock: respx.MockRouter,
) -> None:
    create_route = respx_mock.post("https://api.getgist.com/articles").mock(
        return_value=httpx.Response(201, json={"article": {"id": 1}})
    )
    update_route = respx_mock.patch("https://api.getgist.com/articles/how-to").mock(
        return_value=httpx.Response(200, json={"article": {"id": 1}})
    )
    create_attrs = {"translations": {"en": {"title": "Old"}}, "parent_id": "guides"}
    create_snapshot = copy.deepcopy(create_attrs)

    assert run(articles.create(create_attrs, translations={"en": {"title": "New"}})) == {"id": 1}
    _expect_json(
        create_route.calls[0].request,
        {"translations": {"en": {"title": "New"}}, "parent_id": "guides"},
    )
    assert create_attrs == create_snapshot

    update_attrs = {"title": "Old", "parent_id": "guides"}
    update_snapshot = copy.deepcopy(update_attrs)
    assert run(articles.update("how-to", update_attrs, id=7, title="New")) == {"id": 1}
    _expect_json(
        update_route.calls[0].request,
        {"title": "New", "parent_id": "guides", "id": 7},
    )
    assert update_attrs == update_snapshot
