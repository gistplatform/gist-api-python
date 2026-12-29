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

LIVE_POST = {
    "id": 7,
    "title": "Export filtered reports",
    "body_html": "<p>Download the selected rows.</p>",
    "board_id": 3,
    "status": "planned",
    "votes": 12,
    "published_at": "2026-12-20T10:00:00.000Z",
}
SECOND_POST = {
    **LIVE_POST,
    "id": 8,
    "title": "Scheduled exports",
    "status": "in_progress",
}


@pytest.fixture
def roadmap(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").roadmap


def _pause_callback(mode: str, pauses: list[float]) -> Callable[[float], Any]:
    if mode == "sync":

        def pause_sync(seconds: float) -> None:
            pauses.append(seconds)

        return pause_sync

    async def pause_async(seconds: float) -> None:
        pauses.append(seconds)

    return pause_async


@pytest.mark.case("RES-405")
@pytest.mark.operation("roadmap.list")
def test_roadmap_list_filters_live_roadmap_rows_by_board_and_status_and_returns_a_roadmap_list(
    mode: str,
    run: Callable[[Any], Any],
    roadmap: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/roadmap?board_id=3&status=planned&page=2&per_page=20"
    page_metadata = {
        "first": "https://api.getgist.com/roadmap?board_id=3&status=planned&page=1&per_page=20",
        "last": url,
    }
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(
            200,
            json={"roadmap": [LIVE_POST], "total_count": 1, "pages": page_metadata},
        )
    )

    page = run(roadmap.list(board_id=3, status="planned", page=2, per_page=20))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [LIVE_POST]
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
        f"gist-api-python/1.1.0 python/{platform.python_version()}"
    )
    assert request.content == b""
    assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "GET" for call in respx_mock.calls)
    assert all(
        not str(call.request.url).startswith(
            ("https://api.getgist.com/boards", "https://api.getgist.com/posts")
        )
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-406")
@pytest.mark.operation("roadmap.list")
def test_roadmap_list_pages_lazily_validates_filters_and_read_only_and_retries(
    mode: str,
    run: Callable[[Any], Any],
    roadmap: Any,
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    readonly = make_client(access_token="sk-gist-read-only")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    first_url = "https://api.getgist.com/roadmap?board_id=3&status=planned&page=1&per_page=1"
    next_url = "https://api.getgist.com/roadmap?board_id=3&status=planned&page=2&per_page=1"
    board_filter_url = "https://api.getgist.com/roadmap?board_id=03"
    status_filter_url = "https://api.getgist.com/roadmap?status=blocked"
    unknown_filter_url = "https://api.getgist.com/roadmap?q=export"
    readonly_url = "https://api.getgist.com/roadmap?board_id=3"
    retry_url = "https://api.getgist.com/roadmap?page=1"
    pages = {"first": first_url, "next": next_url, "last": next_url}
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    unavailable = {"status": "error", "errors": "Unavailable"}
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={"roadmap": [LIVE_POST], "total_count": 2, "pages": pages},
        )
    )
    next_route = respx_mock.get(next_url).mock(
        return_value=httpx.Response(
            200,
            json={"roadmap": [SECOND_POST], "total_count": 2, "pages": {}},
        )
    )
    board_filter_route = respx_mock.get(board_filter_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    status_filter_route = respx_mock.get(status_filter_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    unknown_filter_route = respx_mock.get(unknown_filter_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    readonly_route = respx_mock.get(readonly_url).mock(
        return_value=httpx.Response(
            200,
            json={"roadmap": [LIVE_POST], "total_count": 1, "pages": {}},
        )
    )
    retry_route = respx_mock.get(retry_url).mock(
        side_effect=[
            httpx.Response(503, json=unavailable),
            httpx.Response(
                200,
                json={"roadmap": [LIVE_POST], "total_count": 1, "pages": {}},
            ),
        ]
    )

    first_page = run(roadmap.list(board_id=3, status="planned", page=1, per_page=1))

    assert isinstance(first_page, List if mode == "sync" else AsyncList)
    assert first_page.to_list() == [LIVE_POST]
    assert first_page.pages == pages
    assert first_page.has_next_page is True
    assert len(first_route.calls) == 1
    assert len(next_route.calls) == 0

    last_page = run(first_page.next_page())

    assert isinstance(last_page, List if mode == "sync" else AsyncList)
    assert last_page.to_list() == [SECOND_POST]
    assert last_page.pages == {}
    assert last_page.has_next_page is False
    assert run(last_page.next_page()) is None

    for kwargs in (
        {"board_id": "03"},
        {"status": "blocked"},
        {"q": "export"},
    ):
        with pytest.raises(UnprocessableEntityError) as invalid_info:
            run(roadmap.list(**kwargs))
        assert invalid_info.value.status == 422
        assert invalid_info.value.code == "invalid_record"
        assert invalid_info.value.message == "Invalid Feedback parameters"

    readonly_list = run(readonly.roadmap.list(board_id=3))

    assert isinstance(readonly_list, List if mode == "sync" else AsyncList)
    assert readonly_list.to_list() == [LIVE_POST]
    assert readonly_list.pages == {}
    assert readonly_list.has_next_page is False

    retried_list = run(retrying.roadmap.list(page=1))

    assert isinstance(retried_list, List if mode == "sync" else AsyncList)
    assert retried_list.to_list() == [LIVE_POST]
    assert retried_list.pages == {}
    assert len(first_route.calls) == 1
    assert len(next_route.calls) == 1
    assert len(board_filter_route.calls) == 1
    assert len(status_filter_route.calls) == 1
    assert len(unknown_filter_route.calls) == 1
    assert len(readonly_route.calls) == 1
    assert len(retry_route.calls) == 2
    for route, url, token, count in (
        (first_route, first_url, "tok", 1),
        (next_route, next_url, "tok", 1),
        (board_filter_route, board_filter_url, "tok", 1),
        (status_filter_route, status_filter_url, "tok", 1),
        (unknown_filter_route, unknown_filter_url, "tok", 1),
        (readonly_route, readonly_url, "sk-gist-read-only", 1),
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
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 8
    assert all(call.request.method == "GET" for call in respx_mock.calls)
    assert all(
        not str(call.request.url).startswith(
            (
                "https://api.getgist.com/boards",
                "https://api.getgist.com/posts",
                "https://api.getgist.com/ideas",
            )
        )
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-407")
@pytest.mark.operation("roadmap.find")
def test_roadmap_find_fetches_a_live_roadmap_post_by_public_post_id_and_unwraps_the_post_envelope(
    mode: str,
    run: Callable[[Any], Any],
    roadmap: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/roadmap/7"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"post": LIVE_POST, "extra": "ignored"})
    )

    result = run(roadmap.find(7))

    assert result == LIVE_POST
    assert isinstance(result, dict)
    assert result["id"] == 7
    assert result["title"] == "Export filtered reports"
    assert result["body_html"] == "<p>Download the selected rows.</p>"
    assert result["board_id"] == 3
    assert result["status"] == "planned"
    assert result["votes"] == 12
    assert result["published_at"] == "2026-12-20T10:00:00.000Z"
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"] == (
        f"gist-api-python/1.1.0 python/{platform.python_version()}"
    )
    assert request.content == b""
    assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "GET" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        not str(call.request.url).startswith(
            ("https://api.getgist.com/posts", "https://api.getgist.com/ideas")
        )
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-408")
@pytest.mark.operation("roadmap.find")
def test_roadmap_find_404_unpublished_ids_encoding_permission_and_retries(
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
    missing_url = "https://api.getgist.com/roadmap/8"
    encoded_url = "https://api.getgist.com/roadmap/bad%2Eid"
    shared_url = "https://api.getgist.com/roadmap/7"
    retry_url = "https://api.getgist.com/roadmap/9"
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
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    unavailable = {"status": "error", "errors": "Unavailable"}
    retried_post = {**LIVE_POST, "id": 9, "title": "Post 9"}
    missing_route = respx_mock.get(missing_url).mock(return_value=httpx.Response(404, json=missing))
    encoded_route = respx_mock.get(encoded_url).mock(return_value=httpx.Response(422, json=invalid))
    shared_tokens: list[str] = []

    def handle_shared(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["authorization"]
        shared_tokens.append(authorization)
        if authorization == "Bearer sk-gist-read-only":
            return httpx.Response(200, json={"post": LIVE_POST})
        assert authorization == "Bearer oauth-no-ideas"
        return httpx.Response(403, json=forbidden)

    shared_route = respx_mock.get(shared_url).mock(side_effect=handle_shared)
    retry_route = respx_mock.get(retry_url).mock(
        side_effect=[
            httpx.Response(503, json=unavailable),
            httpx.Response(200, json={"post": retried_post}),
        ]
    )

    for invalid_id in (None, "", " ", ".", ".."):
        message = "post_id is required" if invalid_id in (None, "", " ") else "post_id is invalid"
        with pytest.raises(ValueError, match=f"^{message}$"):
            run(client.roadmap.find(invalid_id))
    assert len(respx_mock.calls) == 0

    assert type(client.roadmap).__name__ == ("AsyncRoadmap" if mode == "async" else "Roadmap")
    assert client.roadmap is client.roadmap
    with pytest.raises(NotFoundError) as missing_info:
        run(client.roadmap.find(8))
    error = missing_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Public_roadmap"
    assert error.errors == missing["errors"]
    assert "tok" not in str(error)
    assert "tok" not in repr(error)
    with pytest.raises(UnprocessableEntityError) as encoded_info:
        run(client.roadmap.find("bad.id"))
    error = encoded_info.value
    assert error.status == 422
    assert error.code == "invalid_record"
    assert error.message == "Invalid Feedback parameters"
    assert run(readonly.roadmap.find(7)) == LIVE_POST
    with pytest.raises(PermissionError) as denied_info:
        run(oauth.roadmap.find(7))
    error = denied_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert error.errors == forbidden["errors"]
    assert "oauth-no-ideas" not in str(error)
    assert "oauth-no-ideas" not in repr(error)
    assert run(retrying.roadmap.find(9)) == retried_post
    for instance in (client, readonly, oauth, retrying):
        text = repr(instance)
        assert "tok" not in text
        assert "sk-gist-read-only" not in text
        assert "oauth-no-ideas" not in text
        resource_text = repr(instance.roadmap)
        assert "tok" not in resource_text
        assert "sk-gist-read-only" not in resource_text
        assert "oauth-no-ideas" not in resource_text

    assert len(missing_route.calls) == 1
    assert len(encoded_route.calls) == 1
    assert len(shared_route.calls) == 2
    assert len(retry_route.calls) == 2
    assert shared_tokens == ["Bearer sk-gist-read-only", "Bearer oauth-no-ideas"]
    for route, url, token, count in (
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
    for call in shared_route.calls:
        request = call.request
        assert request.method == "GET"
        assert str(request.url) == shared_url
        assert request.content == b""
        assert "content-type" not in request.headers
    encoded_request = encoded_route.calls[0].request
    assert encoded_request.url.raw_path == b"/roadmap/bad%2Eid"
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


@pytest.mark.operation("roadmap.list")
@pytest.mark.operation("roadmap.find")
def test_roadmap_list_follows_next_links_lazily_on_configured_host_and_stops_repeated_links(
    mode: str,
    run: Callable[[Any], Any],
    roadmap: Any,
    respx_mock: respx.MockRouter,
) -> None:
    first_url = "https://api.getgist.com/roadmap?page=1&per_page=1"
    next_link = "https://evil.example/roadmap?page=2&per_page=1"
    safe_next_url = "https://api.getgist.com/roadmap?page=2&per_page=1"
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={"roadmap": [LIVE_POST], "total_count": 2, "pages": {"next": next_link}},
        )
    )
    second_route = respx_mock.get(safe_next_url).mock(
        return_value=httpx.Response(
            200,
            json={"roadmap": [SECOND_POST], "total_count": 2, "pages": {"next": next_link}},
        )
    )

    page = run(roadmap.list(page=1, per_page=1))

    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 0
    iterator = page.auto_paging_iter()
    if mode == "sync":
        assert next(iterator) == LIVE_POST
        assert len(second_route.calls) == 0
        iterator.close()
        records = list(page.auto_paging_iter())
    else:

        async def collect() -> list[Any]:
            async_iterator = page.auto_paging_iter()
            first = await async_iterator.__anext__()
            assert first == LIVE_POST
            assert len(second_route.calls) == 0
            await async_iterator.aclose()
            return [record async for record in page.auto_paging_iter()]

        records = run(collect())

    assert records == [LIVE_POST, SECOND_POST]
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 1
    assert str(second_route.calls[0].request.url) == safe_next_url
    assert len(respx_mock.calls) == 2
    assert all("evil.example" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.operation("roadmap.list")
@pytest.mark.operation("roadmap.find")
def test_roadmap_resource_is_built_once_without_leaking_credentials(
    mode: str,
    make_client: Callable[..., Any],
) -> None:
    client = make_client(access_token="secret-token")

    reader = client.roadmap

    assert type(reader).__name__ == ("AsyncRoadmap" if mode == "async" else "Roadmap")
    assert reader is client.roadmap
    assert "secret-token" not in repr(reader)
    assert "secret-token" not in repr(client)


@pytest.mark.operation("roadmap.find")
def test_roadmap_find_rejects_invalid_id_types_before_io(
    run: Callable[[Any], Any],
    roadmap: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (True, 1.5, [], {}):
        with pytest.raises(TypeError, match="^post_id must be a string or integer$"):
            run(roadmap.find(value))
    with pytest.raises(TypeError):
        roadmap.find()
    with pytest.raises(TypeError):
        roadmap.find(post_id=7)

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("roadmap.find")
def test_roadmap_find_preserves_unknown_server_fields(
    run: Callable[[Any], Any],
    roadmap: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_post = {**LIVE_POST, "slug": "export-reports", "comments_count": 4}
    route = respx_mock.get("https://api.getgist.com/roadmap/7").mock(
        return_value=httpx.Response(200, json={"post": response_post})
    )

    assert run(roadmap.find(7)) == response_post
    assert len(route.calls) == 1


@pytest.mark.operation("roadmap.list")
@pytest.mark.operation("roadmap.find")
def test_roadmap_maps_authentication_http200_errors_and_retries_429_get(
    mode: str,
    run: Callable[[Any], Any],
    roadmap: Any,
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
                json={"roadmap": [LIVE_POST], "total_count": 1, "pages": {}},
            )
        assert query == ""
        return httpx.Response(401, json=authentication)

    list_route = respx_mock.get("https://api.getgist.com/roadmap").mock(side_effect=handle_list)
    find_error_route = respx_mock.get("https://api.getgist.com/roadmap/46").mock(
        return_value=httpx.Response(200, json=shared_errors)
    )

    with pytest.raises(AuthenticationError) as auth_info:
        run(roadmap.list())
    assert auth_info.value.status == 401
    assert auth_info.value.code == "authentication_failed"
    assert auth_info.value.message == "Access token is missing in the request"

    with pytest.raises(UnprocessableEntityError) as list_error_200_info:
        run(roadmap.list(q="error200"))
    assert list_error_200_info.value.status == 200
    assert list_error_200_info.value.message == "Something went wrong. Please try again later."

    with pytest.raises(UnprocessableEntityError) as find_error_200_info:
        run(roadmap.find(46))
    assert find_error_200_info.value.status == 200
    assert find_error_200_info.value.message == "Something went wrong. Please try again later."

    retried = run(retrying.roadmap.list(page=1))

    assert isinstance(retried, List if mode == "sync" else AsyncList)
    assert retried.to_list() == [LIVE_POST]
    assert retried.pages == {}
    assert retried.has_next_page is False
    assert [str(call.request.url) for call in list_route.calls] == [
        "https://api.getgist.com/roadmap",
        "https://api.getgist.com/roadmap?q=error200",
        "https://api.getgist.com/roadmap?page=1",
        "https://api.getgist.com/roadmap?page=1",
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
