from __future__ import annotations

import platform
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import (
    AsyncList,
    AuthenticationError,
    List,
    NotFoundError,
    PermissionError,
    UnprocessableEntityError,
)

BOARD = {"id": 3, "name": "Feature requests"}
SECOND_BOARD = {"id": 4, "name": "Integrations"}


@pytest.fixture
def boards(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").boards


def _pause_callback(mode: str, pauses: list[float]) -> Callable[[float], Any]:
    if mode == "sync":

        def pause_sync(seconds: float) -> None:
            pauses.append(seconds)

        return pause_sync

    async def pause_async(seconds: float) -> None:
        pauses.append(seconds)

    return pause_async


@pytest.mark.case("RES-401")
@pytest.mark.operation("boards.list")
def test_boards_list_pages_boards_with_paging_only_parameters_and_returns_a_boards_list(
    mode: str,
    run: Callable[[Any], Any],
    boards: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/boards?page=2&per_page=20"
    page_metadata = {
        "first": "https://api.getgist.com/boards?page=1&per_page=20",
        "last": url,
    }
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(
            200,
            json={"boards": [BOARD], "total_count": 1, "pages": page_metadata},
        )
    )

    page = run(boards.list(page=2, per_page=20))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [BOARD]
    assert page.pages == page_metadata
    assert page.has_next_page is False
    assert run(page.next_page()) is None
    assert not hasattr(page, "total_count")
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"] == (
        f"gist-api-python/1.0.0 python/{platform.python_version()}"
    )
    assert request.content == b""
    assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-402")
@pytest.mark.operation("boards.list")
def test_boards_list_pages_lazily_and_surfaces_filter_paging_and_read_only_rules(
    mode: str,
    run: Callable[[Any], Any],
    boards: Any,
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    readonly = make_client(access_token="sk-gist-read-only")
    first_url = "https://api.getgist.com/boards?page=1&per_page=1"
    next_url = "https://api.getgist.com/boards?page=2&per_page=1"
    filter_url = "https://api.getgist.com/boards?q=Feature+requests&board_id=3"
    paging_url = "https://api.getgist.com/boards?page=02"
    readonly_url = "https://api.getgist.com/boards?per_page=1"
    pages = {"first": first_url, "next": next_url, "last": next_url}
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={"boards": [BOARD], "total_count": 2, "pages": pages},
        )
    )
    next_route = respx_mock.get(next_url).mock(
        return_value=httpx.Response(
            200,
            json={"boards": [SECOND_BOARD], "total_count": 2, "pages": {}},
        )
    )
    filter_route = respx_mock.get(filter_url).mock(return_value=httpx.Response(422, json=invalid))
    paging_route = respx_mock.get(paging_url).mock(return_value=httpx.Response(422, json=invalid))
    readonly_route = respx_mock.get(readonly_url).mock(
        return_value=httpx.Response(
            200,
            json={"boards": [BOARD], "total_count": 1, "pages": {}},
        )
    )

    first_page = run(boards.list(page=1, per_page=1))

    assert isinstance(first_page, List if mode == "sync" else AsyncList)
    assert first_page.to_list() == [BOARD]
    assert first_page.pages == pages
    assert first_page.has_next_page is True
    assert len(first_route.calls) == 1
    assert len(next_route.calls) == 0

    last_page = run(first_page.next_page())

    assert isinstance(last_page, List if mode == "sync" else AsyncList)
    assert last_page.to_list() == [SECOND_BOARD]
    assert last_page.pages == {}
    assert last_page.has_next_page is False
    assert run(last_page.next_page()) is None

    with pytest.raises(UnprocessableEntityError) as filter_info:
        run(boards.list(q="Feature requests", board_id=3))
    assert filter_info.value.status == 422
    assert filter_info.value.code == "invalid_record"
    assert filter_info.value.message == "Invalid Feedback parameters"

    with pytest.raises(UnprocessableEntityError) as paging_info:
        run(boards.list(page="02"))
    assert paging_info.value.status == 422
    assert paging_info.value.code == "invalid_record"
    assert paging_info.value.message == "Invalid Feedback parameters"

    readonly_list = run(readonly.boards.list(per_page=1))

    assert isinstance(readonly_list, List if mode == "sync" else AsyncList)
    assert readonly_list.to_list() == [BOARD]
    assert readonly_list.pages == {}
    assert readonly_list.has_next_page is False
    assert len(first_route.calls) == 1
    assert len(next_route.calls) == 1
    assert len(filter_route.calls) == 1
    assert len(paging_route.calls) == 1
    assert len(readonly_route.calls) == 1
    for route, url, token in (
        (first_route, first_url, "tok"),
        (next_route, next_url, "tok"),
        (filter_route, filter_url, "tok"),
        (paging_route, paging_url, "tok"),
        (readonly_route, readonly_url, "sk-gist-read-only"),
    ):
        request = route.calls[0].request
        assert request.method == "GET"
        assert str(request.url) == url
        assert request.headers["authorization"] == f"Bearer {token}"
        assert request.content == b""
        assert "content-type" not in request.headers
    assert filter_route.calls[0].request.url.query == b"q=Feature+requests&board_id=3"
    assert len(respx_mock.calls) == 5
    assert all(call.request.method == "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-403")
@pytest.mark.operation("boards.find")
def test_boards_find_fetches_a_board_by_id_and_unwraps_the_board_envelope(
    mode: str,
    run: Callable[[Any], Any],
    boards: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/boards/3"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"board": BOARD, "extra": "ignored"})
    )

    result = run(boards.find(3))

    assert result == BOARD
    assert isinstance(result, dict)
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"] == (
        f"gist-api-python/1.0.0 python/{platform.python_version()}"
    )
    assert request.content == b""
    assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "GET" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.case("RES-404")
@pytest.mark.operation("boards.find")
def test_boards_find_read_only_invalid_ids_encoding_404_permission_and_retry_rules(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(access_token="tok")
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-ideas")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    readonly_url = "https://api.getgist.com/boards/3"
    denied_url = "https://api.getgist.com/boards/4"
    missing_url = "https://api.getgist.com/boards/99"
    encoded_url = "https://api.getgist.com/boards/b%2F1%20%2B%40%2Ev1"
    retry_url = "https://api.getgist.com/boards/5"
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    missing = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Public_roadmap",
            }
        ]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    unavailable = {"status": "error", "errors": "Unavailable"}
    readonly_route = respx_mock.get(readonly_url).mock(
        return_value=httpx.Response(200, json={"board": BOARD})
    )
    denied_route = respx_mock.get(denied_url).mock(return_value=httpx.Response(403, json=forbidden))
    missing_route = respx_mock.get(missing_url).mock(return_value=httpx.Response(404, json=missing))
    encoded_route = respx_mock.get(encoded_url).mock(return_value=httpx.Response(422, json=invalid))
    retry_route = respx_mock.get(retry_url).mock(
        side_effect=[
            httpx.Response(503, json=unavailable),
            httpx.Response(200, json={"board": {**BOARD, "id": 5}}),
        ]
    )

    for invalid_id in (None, "", " ", ".", ".."):
        message = "id is required" if invalid_id in (None, "", " ") else "id is invalid"
        with pytest.raises(ValueError, match=f"^{message}$"):
            run(client.boards.find(invalid_id))
    assert len(respx_mock.calls) == 0

    assert type(client.boards).__name__ == ("AsyncBoards" if mode == "async" else "Boards")
    assert client.boards is client.boards
    assert run(readonly.boards.find(3)) == BOARD
    with pytest.raises(PermissionError) as denied_info:
        run(oauth.boards.find(4))
    error = denied_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert error.errors == forbidden["errors"]
    assert "oauth-no-ideas" not in str(error)
    assert "oauth-no-ideas" not in repr(error)
    with pytest.raises(NotFoundError) as missing_info:
        run(client.boards.find(99))
    error = missing_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Public_roadmap"
    assert error.errors == missing["errors"]
    assert "tok" not in str(error)
    assert "tok" not in repr(error)
    with pytest.raises(UnprocessableEntityError) as encoded_info:
        run(client.boards.find("b/1 +@.v1"))
    error = encoded_info.value
    assert error.status == 422
    assert error.code == "invalid_record"
    assert error.message == "Invalid Feedback parameters"
    assert run(retrying.boards.find(5)) == {**BOARD, "id": 5}
    for instance in (client, readonly, oauth, retrying):
        text = repr(instance)
        assert "tok" not in text
        assert "sk-gist-read-only" not in text
        assert "oauth-no-ideas" not in text
        resource_text = repr(instance.boards)
        assert "tok" not in resource_text
        assert "sk-gist-read-only" not in resource_text
        assert "oauth-no-ideas" not in resource_text

    assert len(readonly_route.calls) == 1
    assert len(denied_route.calls) == 1
    assert len(missing_route.calls) == 1
    assert len(encoded_route.calls) == 1
    assert len(retry_route.calls) == 2
    for route, url, token, count in (
        (readonly_route, readonly_url, "sk-gist-read-only", 1),
        (denied_route, denied_url, "oauth-no-ideas", 1),
        (missing_route, missing_url, "tok", 1),
        (encoded_route, encoded_url, "tok", 1),
        (retry_route, retry_url, "tok", 2),
    ):
        assert len(route.calls) == count
        for call in route.calls:
            request = call.request
            assert request.method == "GET"
            assert str(request.url) == url
            assert request.headers["authorization"] == f"Bearer {token}"
            assert request.content == b""
            assert "content-type" not in request.headers
    encoded_request = encoded_route.calls[0].request
    assert encoded_request.url.raw_path == b"/boards/b%2F1%20%2B%40%2Ev1"
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 6
    assert all(call.request.method == "GET" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        not str(call.request.url).startswith(
            ("https://api.getgist.com/posts", "https://api.getgist.com/ideas")
        )
        for call in respx_mock.calls
    )


@pytest.mark.operation("boards.list")
@pytest.mark.operation("boards.find")
def test_boards_list_follows_next_links_lazily_on_configured_host_and_stops_repeated_links(
    mode: str,
    run: Callable[[Any], Any],
    boards: Any,
    respx_mock: respx.MockRouter,
) -> None:
    first_url = "https://api.getgist.com/boards?page=1&per_page=1"
    next_link = "https://evil.example/boards?page=2&per_page=1"
    safe_next_url = "https://api.getgist.com/boards?page=2&per_page=1"
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={"boards": [BOARD], "total_count": 2, "pages": {"next": next_link}},
        )
    )
    second_route = respx_mock.get(safe_next_url).mock(
        return_value=httpx.Response(
            200,
            json={"boards": [SECOND_BOARD], "total_count": 2, "pages": {"next": next_link}},
        )
    )

    page = run(boards.list(page=1, per_page=1))

    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 0
    iterator = page.auto_paging_iter()
    if mode == "sync":
        assert next(iterator) == BOARD
        assert len(second_route.calls) == 0
        iterator.close()
        records = list(page.auto_paging_iter())
    else:

        async def collect() -> list[Any]:
            async_iterator = page.auto_paging_iter()
            first = await async_iterator.__anext__()
            assert first == BOARD
            assert len(second_route.calls) == 0
            await async_iterator.aclose()
            return [record async for record in page.auto_paging_iter()]

        records = run(collect())

    assert records == [BOARD, SECOND_BOARD]
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 1
    assert str(second_route.calls[0].request.url) == safe_next_url
    assert len(respx_mock.calls) == 2
    assert all("evil.example" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.operation("boards.list")
@pytest.mark.operation("boards.find")
def test_boards_resource_is_built_once_without_leaking_credentials(
    mode: str,
    make_client: Callable[..., Any],
) -> None:
    client = make_client(access_token="secret-token")

    reader = client.boards

    assert type(reader).__name__ == ("AsyncBoards" if mode == "async" else "Boards")
    assert reader is client.boards
    assert "secret-token" not in repr(reader)
    assert "secret-token" not in repr(client)


@pytest.mark.operation("boards.find")
def test_boards_find_rejects_invalid_id_types_before_io(
    run: Callable[[Any], Any],
    boards: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (True, 1.5, [], {}):
        with pytest.raises(TypeError, match="^id must be a string or integer$"):
            run(boards.find(value))
    with pytest.raises(TypeError):
        boards.find()

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("boards.find")
def test_boards_find_preserves_unknown_server_fields(
    run: Callable[[Any], Any],
    boards: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_board = {**BOARD, "position": 2, "audience": {"visibility": "public"}}
    route = respx_mock.get("https://api.getgist.com/boards/3").mock(
        return_value=httpx.Response(200, json={"board": response_board})
    )

    assert run(boards.find(3)) == response_board
    assert len(route.calls) == 1


@pytest.mark.operation("boards.list")
@pytest.mark.operation("boards.find")
def test_boards_maps_authentication_http200_errors_and_retries_429_get(
    mode: str,
    run: Callable[[Any], Any],
    boards: Any,
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    shared_errors = {"errors": ["Something went wrong. Please try again later."]}
    authentication = {
        "errors": [
            {
                "code": "authentication_failed",
                "message": "Access token is missing in the request",
            }
        ]
    }
    rate_limit_calls: list[int] = []

    def handle_list(request: httpx.Request) -> httpx.Response:
        query = request.url.query.decode()
        if query == "q=error200":
            return httpx.Response(200, json=shared_errors)
        if query == "page=1":
            rate_limit_calls.append(1)
            if len(rate_limit_calls) == 1:
                return httpx.Response(429, json={"message": "Too many requests"})
            return httpx.Response(
                200,
                json={"boards": [BOARD], "total_count": 1, "pages": {}},
            )
        assert query == ""
        return httpx.Response(401, json=authentication)

    list_route = respx_mock.get("https://api.getgist.com/boards").mock(side_effect=handle_list)
    find_error_route = respx_mock.get("https://api.getgist.com/boards/46").mock(
        return_value=httpx.Response(200, json=shared_errors)
    )

    with pytest.raises(AuthenticationError) as auth_info:
        run(boards.list())
    assert auth_info.value.status == 401
    assert auth_info.value.code == "authentication_failed"
    assert auth_info.value.message == "Access token is missing in the request"

    with pytest.raises(UnprocessableEntityError) as list_error_200_info:
        run(boards.list(q="error200"))
    assert list_error_200_info.value.status == 200
    assert list_error_200_info.value.message == "Something went wrong. Please try again later."

    with pytest.raises(UnprocessableEntityError) as find_error_200_info:
        run(boards.find(46))
    assert find_error_200_info.value.status == 200
    assert find_error_200_info.value.message == "Something went wrong. Please try again later."

    retried = run(retrying.boards.list(page=1))

    assert isinstance(retried, List if mode == "sync" else AsyncList)
    assert retried.to_list() == [BOARD]
    assert retried.pages == {}
    assert retried.has_next_page is False
    assert [str(call.request.url) for call in list_route.calls] == [
        "https://api.getgist.com/boards",
        "https://api.getgist.com/boards?q=error200",
        "https://api.getgist.com/boards?page=1",
        "https://api.getgist.com/boards?page=1",
    ]
    assert len(find_error_route.calls) == 1
    for call in list_route.calls:
        request = call.request
        assert request.method == "GET"
        assert request.headers["authorization"] == "Bearer tok"
        assert request.content == b""
        assert "content-type" not in request.headers
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 5
    assert all(call.request.method == "GET" for call in respx_mock.calls)
