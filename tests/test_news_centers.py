from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, List, UnprocessableEntityError
from gist_api.resources.news_centers import AsyncNewsCenters, NewsCenters


@pytest.fixture
def news_centers(mode: str, make_client: Callable[..., Any]) -> Any:
    client = make_client(access_token="tok")
    return (NewsCenters if mode == "sync" else AsyncNewsCenters)(client._transport)


@pytest.mark.case("RES-213")
@pytest.mark.operation("news_centers.list")
def test_news_centers_list_returns_list_with_empty_metadata(
    mode: str,
    run: Callable[[Any], Any],
    news_centers: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/news_centers").mock(
        return_value=httpx.Response(
            200,
            json={"news_centers": [{"id": 1, "name": "Updates"}], "page": {}},
        )
    )

    page = run(news_centers.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Updates"}]
    assert page.pages == {}
    assert len(route.calls) == 1
    assert str(route.calls[0].request.url) == "https://api.getgist.com/news_centers"


@pytest.mark.case("RES-214")
@pytest.mark.operation("news_centers.find")
def test_news_centers_find_fetches_by_id_and_unwraps_news_center_envelope(
    run: Callable[[Any], Any],
    news_centers: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/news_centers/1").mock(
        return_value=httpx.Response(200, json={"news_center": {"id": 1, "name": "Updates"}})
    )

    result = run(news_centers.find(1))

    assert result == {"id": 1, "name": "Updates"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b""
    assert "content-type" not in route.calls[0].request.headers


@pytest.mark.case("RES-215")
@pytest.mark.operation("news_centers.find")
def test_news_centers_find_rejects_invalid_ids_before_io(
    run: Callable[[Any], Any],
    news_centers: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(news_centers.find(value))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^id is invalid$"):
            run(news_centers.find(value))

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("news_centers.find")
def test_news_centers_find_percent_encodes_id(
    run: Callable[[Any], Any],
    news_centers: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/news_centers/a%2Fb%2Ec%20d").mock(
        return_value=httpx.Response(200, json={"news_center": {"slug_id": "a/b.c d"}})
    )

    result = run(news_centers.find("a/b.c d"))

    assert result == {"slug_id": "a/b.c d"}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/news_centers/a%2Fb%2Ec%20d"


@pytest.mark.case("RES-216")
@pytest.mark.operation("news_centers.find")
def test_news_centers_find_raises_on_http_200_errors_body(
    run: Callable[[Any], Any],
    news_centers: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/news_centers/1").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
        run(news_centers.find(1))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.operation("news_centers.list")
def test_news_centers_list_raises_on_200_errors_body_without_records_key(
    run: Callable[[Any], Any],
    news_centers: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/news_centers").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
        run(news_centers.list())

    assert exc_info.value.status == 200
    assert len(route.calls) == 1
