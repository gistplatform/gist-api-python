from __future__ import annotations

import asyncio
import copy
import json
import platform
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import (
    ApiError,
    AsyncClient,
    AsyncList,
    AuthenticationError,
    Client,
    ConnectionError,
    List,
    NotFoundError,
    PermissionError,
    ServerError,
    UnprocessableEntityError,
)

DRAFT = {
    "title": "Export filtered report",
    "body_html": "<p>Download the selected rows.</p>",
    "board_id": 3,
    "assignee_id": 5,
}
DRAFT_POST = {
    "id": 7,
    "idea_id": 42,
    "state": "draft",
    "version": 2,
    "status": "planned",
    "draft": DRAFT,
    "live": None,
    "votes": 12,
}
SECOND_DRAFT_POST = {
    **DRAFT_POST,
    "id": 9,
    "idea_id": 58,
    "draft": {**DRAFT, "title": "Scheduled exports"},
}
LIVE_DRAFT = {
    "title": "Scheduled exports",
    "body_html": "<p>Run exports on a schedule.</p>",
    "board_id": 3,
    "assignee_id": None,
}
LIVE_POST = {
    "id": 8,
    "idea_id": 57,
    "state": "published",
    "version": 4,
    "status": "in_progress",
    "draft": LIVE_DRAFT,
    "live": dict(LIVE_DRAFT),
    "votes": 8,
}
PUBLISHED_POST = {
    **DRAFT_POST,
    "state": "published",
    "version": 3,
    "live": dict(DRAFT),
}
UNPUBLISHED_POST = {
    **LIVE_POST,
    "state": "unpublished",
    "version": 5,
}
CHANGED_POST = {
    **LIVE_POST,
    "status": "planned",
    "version": 5,
}
POST_PREVIEW = {
    "post": DRAFT_POST,
    "status": "planned",
    "idea_status": "open",
    "audience": {
        "news_center_id": None,
        "ideas_on": True,
        "roadmap_on": True,
        "show_considering": False,
        "site_live": False,
    },
    "names": [],
    "image_alts": [],
    "links": [],
    "images": 0,
    "review": "post-review-token-7",
}
STATUS_PREVIEW = {
    "topic_id": 57,
    "idea": "planned",
    "next_idea": "planned",
    "post": "in_progress",
    "next_post": "planned",
    "state": "published",
    "live_title": "Scheduled exports",
    "can_update_both": True,
    "notification": "followers",
    "review": "status-review-token-8",
    "stops_release": False,
    "shared_release": False,
}


@pytest.fixture
def posts(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").posts


def _expect_json(request: httpx.Request, expected: dict[str, Any]) -> None:
    assert request.headers["content-type"] == "application/json"
    assert (
        request.content == json.dumps(expected, ensure_ascii=False, separators=(",", ":")).encode()
    )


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
        resource = getattr(instance, "posts", None)
        if resource is not None:
            texts.append(repr(resource))
        for text in texts:
            for token in tokens:
                assert token not in text


@pytest.mark.case("RES-409")
@pytest.mark.operation("posts.list")
def test_posts_list_filters_private_posts_by_state_and_idea_id_and_returns_a_posts_list(
    mode: str,
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/posts?state=draft&idea_id=42&page=2&per_page=20"
    page_metadata = {
        "first": "https://api.getgist.com/posts?state=draft&idea_id=42&page=1&per_page=20",
        "last": url,
    }
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(
            200,
            json={"posts": [DRAFT_POST], "total_count": 1, "pages": page_metadata},
        )
    )

    page = run(posts.list(state="draft", idea_id=42, page=2, per_page=20))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [DRAFT_POST]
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
    assert all(
        not str(call.request.url).startswith(
            ("https://api.getgist.com/boards", "https://api.getgist.com/roadmap")
        )
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-410")
@pytest.mark.operation("posts.list")
def test_posts_list_pages_denies_readonly_oauth_get_rejects_bad_filters_and_retries(
    mode: str,
    run: Callable[[Any], Any],
    posts: Any,
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-publish")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    first_url = "https://api.getgist.com/posts?state=draft&idea_id=42&page=1&per_page=1"
    next_url = "https://api.getgist.com/posts?state=draft&idea_id=42&page=2&per_page=1"
    readonly_url = "https://api.getgist.com/posts?state=draft"
    oauth_url = "https://api.getgist.com/posts?idea_id=42"
    state_url = "https://api.getgist.com/posts?state=open"
    filter_url = "https://api.getgist.com/posts?q=export"
    idea_url = "https://api.getgist.com/posts?idea_id=03"
    page_url = "https://api.getgist.com/posts?page=02"
    retry_url = "https://api.getgist.com/posts?page=1"
    first_pages = {"first": first_url, "next": next_url, "last": next_url}
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    unavailable = {"status": "error", "errors": "Unavailable"}
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={"posts": [DRAFT_POST], "total_count": 2, "pages": first_pages},
        )
    )
    next_route = respx_mock.get(next_url).mock(
        return_value=httpx.Response(
            200,
            json={"posts": [SECOND_DRAFT_POST], "total_count": 2, "pages": {}},
        )
    )
    readonly_route = respx_mock.get(readonly_url).mock(
        return_value=httpx.Response(403, json=forbidden)
    )
    oauth_route = respx_mock.get(oauth_url).mock(return_value=httpx.Response(403, json=forbidden))
    invalid_routes = {
        url: respx_mock.get(url).mock(return_value=httpx.Response(422, json=invalid))
        for url in (state_url, filter_url, idea_url, page_url)
    }
    retry_route = respx_mock.get(retry_url).mock(
        side_effect=[
            httpx.Response(503, json=unavailable),
            httpx.Response(
                200,
                json={"posts": [DRAFT_POST], "total_count": 1, "pages": {}},
            ),
        ]
    )

    first_page = run(posts.list(state="draft", idea_id=42, page=1, per_page=1))

    assert isinstance(first_page, List if mode == "sync" else AsyncList)
    assert first_page.to_list() == [DRAFT_POST]
    assert first_page.pages == first_pages
    assert first_page.has_next_page is True
    assert len(first_route.calls) == 1
    assert len(next_route.calls) == 0

    last_page = run(first_page.next_page())

    assert isinstance(last_page, List if mode == "sync" else AsyncList)
    assert last_page.to_list() == [SECOND_DRAFT_POST]
    assert last_page.pages == {}
    assert last_page.has_next_page is False
    assert run(last_page.next_page()) is None

    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.posts.list(state="draft"))
    error = readonly_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert error.errors == forbidden["errors"]
    assert "sk-gist-read-only" not in str(error)
    assert "sk-gist-read-only" not in repr(error)

    with pytest.raises(PermissionError) as oauth_info:
        run(oauth.posts.list(idea_id=42))
    error = oauth_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert error.errors == forbidden["errors"]
    assert "oauth-no-publish" not in str(error)
    assert "oauth-no-publish" not in repr(error)

    for kwargs in (
        {"state": "open"},
        {"q": "export"},
        {"idea_id": "03"},
        {"page": "02"},
    ):
        with pytest.raises(UnprocessableEntityError) as invalid_info:
            run(posts.list(**kwargs))
        error = invalid_info.value
        assert error.status == 422
        assert error.code == "invalid_record"
        assert error.message == "Invalid Feedback parameters"
        assert error.errors == invalid["errors"]

    retried = run(retrying.posts.list(page=1))

    assert isinstance(retried, List if mode == "sync" else AsyncList)
    assert retried.to_list() == [DRAFT_POST]
    assert retried.pages == {}
    assert retried.has_next_page is False
    _assert_no_tokens(
        [posts, readonly, oauth, retrying],
        ("tok", "sk-gist-read-only", "oauth-no-publish"),
    )
    assert len(first_route.calls) == 1
    assert len(next_route.calls) == 1
    assert len(readonly_route.calls) == 1
    assert len(oauth_route.calls) == 1
    for url, route in invalid_routes.items():
        assert len(route.calls) == 1
        assert str(route.calls[0].request.url) == url
    assert len(retry_route.calls) == 2
    for route, url, token, count in (
        (first_route, first_url, "tok", 1),
        (next_route, next_url, "tok", 1),
        (readonly_route, readonly_url, "sk-gist-read-only", 1),
        (oauth_route, oauth_url, "oauth-no-publish", 1),
        (invalid_routes[state_url], state_url, "tok", 1),
        (invalid_routes[filter_url], filter_url, "tok", 1),
        (invalid_routes[idea_url], idea_url, "tok", 1),
        (invalid_routes[page_url], page_url, "tok", 1),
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
    assert len(respx_mock.calls) == 10
    assert all(call.request.method == "GET" for call in respx_mock.calls)
    assert all(
        not str(call.request.url).startswith(
            ("https://api.getgist.com/boards", "https://api.getgist.com/roadmap")
        )
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-411")
@pytest.mark.operation("posts.find")
def test_posts_find_fetches_a_draft_post_by_id_and_unwraps_the_post_envelope(
    mode: str,
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/posts/7"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(200, json={"post": DRAFT_POST, "extra": "ignored"})
    )

    result = run(posts.find(7))

    assert result == DRAFT_POST
    assert isinstance(result, dict)
    assert result["state"] == "draft"
    assert result["live"] is None
    assert result["draft"] == DRAFT
    assert result["version"] == 2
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
    assert all(
        not str(call.request.url).startswith(
            ("https://api.getgist.com/boards", "https://api.getgist.com/roadmap")
        )
        for call in respx_mock.calls
    )
    assert all(
        call.request.url.path.split("/")[-1]
        not in {
            "preview",
            "publish",
            "unpublish",
            "status_preview",
            "change_status",
        }
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-412")
@pytest.mark.operation("posts.find")
def test_posts_find_covers_live_payload_permissions_missing_ids_encoding_and_retries(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(access_token="tok")
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-publish")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    live_url = "https://api.getgist.com/posts/8"
    shared_url = "https://api.getgist.com/posts/7"
    missing_url = "https://api.getgist.com/posts/99"
    encoded_url = "https://api.getgist.com/posts/p%2F1%20%2B%40%2Ev1"
    retry_url = "https://api.getgist.com/posts/9"
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    missing = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Post",
            }
        ]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    unavailable = {"status": "error", "errors": "Unavailable"}
    retried_post = {**LIVE_POST, "id": 9}
    live_route = respx_mock.get(live_url).mock(
        return_value=httpx.Response(200, json={"post": LIVE_POST})
    )
    shared_tokens: list[str] = []

    def handle_shared(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["authorization"]
        shared_tokens.append(authorization)
        assert authorization in (
            "Bearer sk-gist-read-only",
            "Bearer oauth-no-publish",
        )
        return httpx.Response(403, json=forbidden)

    shared_route = respx_mock.get(shared_url).mock(side_effect=handle_shared)
    missing_route = respx_mock.get(missing_url).mock(return_value=httpx.Response(404, json=missing))
    encoded_route = respx_mock.get(encoded_url).mock(return_value=httpx.Response(422, json=invalid))
    retry_route = respx_mock.get(retry_url).mock(
        side_effect=[
            httpx.Response(503, json=unavailable),
            httpx.Response(200, json={"post": retried_post}),
        ]
    )

    for invalid_id in (None, "", " ", ".", ".."):
        message = "id is required" if invalid_id in (None, "", " ") else "id is invalid"
        with pytest.raises(ValueError, match=f"^{message}$"):
            run(client.posts.find(invalid_id))
    assert len(respx_mock.calls) == 0

    assert type(client.posts).__name__ == ("AsyncPosts" if mode == "async" else "Posts")
    assert client.posts is client.posts
    live_result = run(client.posts.find(8))

    assert live_result == LIVE_POST
    assert live_result["state"] == "published"
    assert live_result["draft"] == LIVE_DRAFT
    assert live_result["live"] == LIVE_POST["live"]
    assert live_result["draft"] is not live_result["live"]

    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.posts.find(7))
    error = readonly_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert "sk-gist-read-only" not in str(error)
    assert "sk-gist-read-only" not in repr(error)

    with pytest.raises(PermissionError) as oauth_info:
        run(oauth.posts.find(7))
    error = oauth_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert "oauth-no-publish" not in str(error)
    assert "oauth-no-publish" not in repr(error)

    with pytest.raises(NotFoundError) as missing_info:
        run(client.posts.find(99))
    error = missing_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Post"
    assert error.errors == missing["errors"]
    assert "tok" not in str(error)
    assert "tok" not in repr(error)

    with pytest.raises(UnprocessableEntityError) as encoded_info:
        run(client.posts.find("p/1 +@.v1"))
    error = encoded_info.value
    assert error.status == 422
    assert error.code == "invalid_record"
    assert error.message == "Invalid Feedback parameters"
    assert error.errors == invalid["errors"]

    assert run(retrying.posts.find(9)) == retried_post
    _assert_no_tokens(
        [client, readonly, oauth, retrying],
        ("tok", "sk-gist-read-only", "oauth-no-publish"),
    )
    assert len(live_route.calls) == 1
    assert len(shared_route.calls) == 2
    assert len(missing_route.calls) == 1
    assert len(encoded_route.calls) == 1
    assert len(retry_route.calls) == 2
    assert shared_tokens == ["Bearer sk-gist-read-only", "Bearer oauth-no-publish"]
    assert encoded_route.calls[0].request.url.raw_path == (b"/posts/p%2F1%20%2B%40%2Ev1")
    for route, url, token, count in (
        (live_route, live_url, "tok", 1),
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
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 7
    assert all(call.request.method == "GET" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1]
        not in {
            "preview",
            "publish",
            "unpublish",
            "status_preview",
            "change_status",
        }
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-413")
@pytest.mark.operation("posts.create")
def test_posts_create_creates_a_draft_from_an_idea_id_and_unwraps_the_post_envelope(
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/posts"
    payload = {"idea_id": 42}
    route = respx_mock.post(url).mock(return_value=httpx.Response(200, json={"post": DRAFT_POST}))

    result = run(posts.create(idea_id=42))

    assert result == DRAFT_POST
    assert result["state"] == "draft"
    assert result["live"] is None
    assert result["draft"] == DRAFT
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        not str(call.request.url).startswith(
            ("https://api.getgist.com/boards", "https://api.getgist.com/roadmap")
        )
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-414")
@pytest.mark.operation("posts.create")
def test_posts_create_covers_duplicates_validation_permissions_and_write_retries(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(access_token="tok")
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-publish")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    url = "https://api.getgist.com/posts"
    conflict = {
        "errors": [
            {
                "code": "not_valid",
                "field": "post",
                "value": None,
                "message": "Feedback changed or already exists",
            }
        ]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    readonly_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    unavailable = {"status": "error", "errors": "Unavailable"}
    timeout = httpx.ReadTimeout("timed out")
    created_post = {**DRAFT_POST, "id": 10, "idea_id": 57}
    retry_calls: list[int] = []
    attrs = {"idea_id": 42}
    attrs_snapshot = copy.deepcopy(attrs)

    def handle_create(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["authorization"]
        body = json.loads(request.content)
        if authorization == "Bearer sk-gist-read-only":
            assert body == {"idea_id": 44}
            return httpx.Response(403, json=readonly_error)
        if authorization == "Bearer oauth-no-publish":
            assert body == {"idea_id": 45}
            return httpx.Response(403, json=forbidden)
        assert authorization == "Bearer tok"
        if body == {"idea_id": 42}:
            return httpx.Response(409, json=conflict)
        if body in ({}, {"idea_id": "03"}, {"idea_id": 43, "title": "New"}):
            return httpx.Response(422, json=invalid)
        if body == {"idea_id": 57}:
            retry_calls.append(1)
            if len(retry_calls) == 1:
                return httpx.Response(429, json={"message": "Too many requests"})
            return httpx.Response(200, json={"post": created_post})
        if body == {"idea_id": 58}:
            return httpx.Response(503, json=unavailable)
        if body == {"idea_id": 59}:
            raise timeout
        raise AssertionError(f"unexpected create body: {body!r}")

    route = respx_mock.post(url).mock(side_effect=handle_create)

    assert type(client.posts).__name__ == ("AsyncPosts" if mode == "async" else "Posts")
    assert client.posts is client.posts

    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(client.posts.create("bad"))
    assert len(respx_mock.calls) == 0

    with pytest.raises(ApiError) as conflict_info:
        run(retrying.posts.create(attrs))
    error = conflict_info.value
    assert type(error) is ApiError
    assert error.status == 409
    assert error.code == "not_valid"
    assert error.message == "Feedback changed or already exists"
    assert error.errors == conflict["errors"]
    assert "tok" not in str(error)
    assert "tok" not in repr(error)
    assert attrs == attrs_snapshot

    for call in (
        lambda: retrying.posts.create({}),
        lambda: retrying.posts.create(idea_id="03"),
        lambda: retrying.posts.create(idea_id=43, title="New"),
    ):
        with pytest.raises(UnprocessableEntityError) as invalid_info:
            run(call())
        error = invalid_info.value
        assert error.status == 422
        assert error.code == "invalid_record"
        assert error.message == "Invalid Feedback parameters"
        assert error.errors == invalid["errors"]

    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.posts.create(idea_id=44))
    error = readonly_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "This API key is read only"
    assert "sk-gist-read-only" not in str(error)
    assert "sk-gist-read-only" not in repr(error)

    with pytest.raises(PermissionError) as oauth_info:
        run(oauth.posts.create(idea_id=45))
    error = oauth_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert "oauth-no-publish" not in str(error)
    assert "oauth-no-publish" not in repr(error)

    assert run(retrying.posts.create(idea_id=57)) == created_post

    with pytest.raises(ServerError) as unavailable_info:
        run(retrying.posts.create(idea_id=58))
    error = unavailable_info.value
    assert error.status == 503
    assert error.message == "Unavailable"

    with pytest.raises(ConnectionError) as timeout_info:
        run(retrying.posts.create(idea_id=59))
    error = timeout_info.value
    assert error.cause is timeout
    assert str(error) == "read timeout: timed out"

    _assert_no_tokens(
        [client, retrying, readonly, oauth],
        ("tok", "sk-gist-read-only", "oauth-no-publish"),
    )
    assert len(route.calls) == 10
    expected_payloads = [
        {"idea_id": 42},
        {},
        {"idea_id": "03"},
        {"idea_id": 43, "title": "New"},
        {"idea_id": 44},
        {"idea_id": 45},
        {"idea_id": 57},
        {"idea_id": 57},
        {"idea_id": 58},
        {"idea_id": 59},
    ]
    expected_tokens = [
        "tok",
        "tok",
        "tok",
        "tok",
        "sk-gist-read-only",
        "oauth-no-publish",
        "tok",
        "tok",
        "tok",
        "tok",
    ]
    assert [json.loads(call.request.content) for call in route.calls] == expected_payloads
    assert [call.request.headers["authorization"] for call in route.calls] == [
        f"Bearer {token}" for token in expected_tokens
    ]
    for call in route.calls:
        request = call.request
        assert request.method == "POST"
        assert str(request.url) == url
        assert request.headers["content-type"] == "application/json"
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 10
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1]
        not in {
            "preview",
            "publish",
            "unpublish",
            "status_preview",
            "change_status",
        }
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-415")
@pytest.mark.operation("posts.update")
def test_posts_update_replaces_full_versioned_draft_and_unwraps_updated_post_envelope(
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/posts/7"
    payload = {
        "title": "Export filtered reports",
        "body_html": "<p>Download the selected rows.</p>",
        "board_id": 3,
        "assignee_id": 5,
        "version": 2,
    }
    updated_post = {
        **DRAFT_POST,
        "version": 3,
        "draft": {
            "title": "Export filtered reports",
            "body_html": "<p>Download the selected rows.</p>",
            "board_id": 3,
            "assignee_id": 5,
        },
    }
    route = respx_mock.patch(url).mock(
        return_value=httpx.Response(200, json={"post": updated_post})
    )

    result = run(
        posts.update(
            7,
            title="Export filtered reports",
            body_html="<p>Download the selected rows.</p>",
            board_id=3,
            assignee_id=5,
            version=2,
        )
    )

    assert result == updated_post
    assert result["version"] == 3
    assert result["state"] == "draft"
    assert result["draft"]["title"] == "Export filtered reports"
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "PATCH"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "PATCH" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        not str(call.request.url).startswith(
            ("https://api.getgist.com/boards", "https://api.getgist.com/roadmap")
        )
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-416")
@pytest.mark.operation("posts.update")
def test_posts_update_covers_explicit_nulls_validation_permissions_and_retries(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(access_token="tok")
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-publish")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    url = "https://api.getgist.com/posts/7"
    encoded_url = "https://api.getgist.com/posts/p%2F1%20%2B%40%2Ev1"
    missing_url = "https://api.getgist.com/posts/99"
    retried_url = "https://api.getgist.com/posts/8"
    unavailable_url = "https://api.getgist.com/posts/9"
    timeout_url = "https://api.getgist.com/posts/10"
    attrs = {
        "title": "Export filtered reports",
        "body_html": "<p>Download the selected rows.</p>",
        "board_id": None,
        "assignee_id": None,
        "version": 3,
    }
    attrs_snapshot = copy.deepcopy(attrs)
    payload = {
        "title": "Export filtered reports",
        "body_html": "<p>Download the selected rows.</p>",
        "board_id": None,
        "assignee_id": None,
        "version": 3,
    }
    null_post = {
        **DRAFT_POST,
        "version": 4,
        "draft": {
            "title": "Export filtered reports",
            "body_html": "<p>Download the selected rows.</p>",
            "board_id": None,
            "assignee_id": None,
        },
    }
    conflict = {
        "errors": [
            {
                "code": "not_valid",
                "field": "post",
                "value": None,
                "message": "Feedback changed or already exists",
            }
        ]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    readonly_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    missing = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Post",
            }
        ]
    }
    unavailable = {"status": "error", "errors": "Unavailable"}
    bad_version = {**payload, "version": "3"}
    with_extra = {**payload, "extra": True}
    stale_payload = {**payload, "version": 1}
    permission_payload = {**payload, "version": 5}
    retried_post = {**null_post, "id": 8}
    timeout = httpx.ReadTimeout("timed out")
    retry_calls: list[int] = []

    def handle_update(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["authorization"]
        body = json.loads(request.content)
        if authorization == "Bearer sk-gist-read-only":
            assert body == permission_payload
            return httpx.Response(403, json=readonly_error)
        if authorization == "Bearer oauth-no-publish":
            assert body == permission_payload
            return httpx.Response(403, json=forbidden)
        assert authorization == "Bearer tok"
        if body == payload:
            return httpx.Response(200, json={"post": null_post})
        if body == {"title": "Only title"}:
            return httpx.Response(422, json=invalid)
        if body == bad_version:
            return httpx.Response(422, json=invalid)
        if body == with_extra:
            return httpx.Response(422, json=invalid)
        if body == stale_payload:
            return httpx.Response(409, json=conflict)
        raise AssertionError(f"unexpected update body: {body!r}")

    def handle_retried(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer tok"
        assert json.loads(request.content) == payload
        retry_calls.append(1)
        if len(retry_calls) == 1:
            return httpx.Response(429, json={"message": "Too many requests"})
        return httpx.Response(200, json={"post": retried_post})

    route = respx_mock.patch(url).mock(side_effect=handle_update)
    encoded_route = respx_mock.patch(encoded_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    missing_route = respx_mock.patch(missing_url).mock(
        return_value=httpx.Response(404, json=missing)
    )
    retried_route = respx_mock.patch(retried_url).mock(side_effect=handle_retried)
    unavailable_route = respx_mock.patch(unavailable_url).mock(
        return_value=httpx.Response(503, json=unavailable)
    )
    timeout_route = respx_mock.patch(timeout_url).mock(side_effect=timeout)

    assert type(client.posts).__name__ == ("AsyncPosts" if mode == "async" else "Posts")
    assert client.posts is client.posts
    for invalid_id in (None, "", " ", ".", ".."):
        message = "id is required" if invalid_id in (None, "", " ") else "id is invalid"
        with pytest.raises(ValueError, match=f"^{message}$"):
            run(client.posts.update(invalid_id, attrs))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(client.posts.update(7, "bad"))
    assert len(respx_mock.calls) == 0

    result = run(client.posts.update(7, attrs))

    assert result == null_post
    assert result["version"] == 4
    assert result["draft"]["board_id"] is None
    assert result["draft"]["assignee_id"] is None
    assert attrs == attrs_snapshot
    assert route.calls[0].request.content == (
        b'{"title":"Export filtered reports",'
        b'"body_html":"<p>Download the selected rows.</p>",'
        b'"board_id":null,"assignee_id":null,"version":3}'
    )
    _expect_json(route.calls[0].request, payload)

    with pytest.raises(UnprocessableEntityError) as encoded_info:
        run(client.posts.update("p/1 +@.v1", attrs))
    error = encoded_info.value
    assert error.status == 422
    assert error.code == "invalid_record"
    assert error.message == "Invalid Feedback parameters"
    assert error.errors == invalid["errors"]
    assert encoded_route.calls[0].request.url.raw_path == (b"/posts/p%2F1%20%2B%40%2Ev1")
    _expect_json(encoded_route.calls[0].request, payload)

    with pytest.raises(UnprocessableEntityError) as partial_info:
        run(client.posts.update(7, title="Only title"))
    assert partial_info.value.status == 422
    assert partial_info.value.code == "invalid_record"
    assert partial_info.value.message == "Invalid Feedback parameters"

    with pytest.raises(UnprocessableEntityError) as version_info:
        run(client.posts.update(7, {**attrs, "version": "3"}))
    assert version_info.value.status == 422
    assert version_info.value.code == "invalid_record"
    assert version_info.value.message == "Invalid Feedback parameters"

    with pytest.raises(UnprocessableEntityError) as extra_info:
        run(client.posts.update(7, {**attrs, "extra": True}))
    assert extra_info.value.status == 422
    assert extra_info.value.code == "invalid_record"
    assert extra_info.value.message == "Invalid Feedback parameters"

    with pytest.raises(ApiError) as conflict_info:
        run(retrying.posts.update(7, {**attrs, "version": 1}))
    error = conflict_info.value
    assert type(error) is ApiError
    assert error.status == 409
    assert error.code == "not_valid"
    assert error.message == "Feedback changed or already exists"
    assert error.errors == conflict["errors"]
    assert "tok" not in str(error)
    assert "tok" not in repr(error)

    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.posts.update(7, {**attrs, "version": 5}))
    error = readonly_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "This API key is read only"
    assert "sk-gist-read-only" not in str(error)
    assert "sk-gist-read-only" not in repr(error)

    with pytest.raises(PermissionError) as oauth_info:
        run(oauth.posts.update(7, {**attrs, "version": 5}))
    error = oauth_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert "oauth-no-publish" not in str(error)
    assert "oauth-no-publish" not in repr(error)

    with pytest.raises(NotFoundError) as missing_info:
        run(client.posts.update(99, {**attrs, "version": 1}))
    error = missing_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Post"
    assert error.errors == missing["errors"]

    assert run(retrying.posts.update(8, attrs)) == retried_post
    with pytest.raises(ServerError) as unavailable_info:
        run(retrying.posts.update(9, attrs))
    error = unavailable_info.value
    assert error.status == 503
    assert error.message == "Unavailable"

    with pytest.raises(ConnectionError) as timeout_info:
        run(retrying.posts.update(10, attrs))
    error = timeout_info.value
    assert error.cause is timeout
    assert str(error) == "read timeout: timed out"

    _assert_no_tokens(
        [client, retrying, readonly, oauth],
        ("tok", "sk-gist-read-only", "oauth-no-publish"),
    )
    assert len(route.calls) == 7
    assert len(encoded_route.calls) == 1
    assert len(missing_route.calls) == 1
    assert len(retried_route.calls) == 2
    assert len(unavailable_route.calls) == 1
    assert len(timeout_route.calls) == 1
    assert [call.request.headers["authorization"] for call in route.calls] == [
        "Bearer tok",
        "Bearer tok",
        "Bearer tok",
        "Bearer tok",
        "Bearer tok",
        "Bearer sk-gist-read-only",
        "Bearer oauth-no-publish",
    ]
    assert [json.loads(call.request.content) for call in route.calls] == [
        payload,
        {"title": "Only title"},
        bad_version,
        with_extra,
        stale_payload,
        permission_payload,
        permission_payload,
    ]
    for call in route.calls:
        assert call.request.method == "PATCH"
        assert str(call.request.url) == url
        assert call.request.headers["content-type"] == "application/json"
    for call in encoded_route.calls:
        assert call.request.method == "PATCH"
        assert str(call.request.url) == encoded_url
        assert call.request.headers["authorization"] == "Bearer tok"
        assert call.request.headers["content-type"] == "application/json"
    for call in missing_route.calls:
        assert call.request.method == "PATCH"
        assert str(call.request.url) == missing_url
        assert call.request.headers["authorization"] == "Bearer tok"
        _expect_json(call.request, stale_payload)
    for call in retried_route.calls:
        assert call.request.method == "PATCH"
        assert str(call.request.url) == retried_url
        assert call.request.headers["authorization"] == "Bearer tok"
        _expect_json(call.request, payload)
    for call in unavailable_route.calls:
        assert call.request.method == "PATCH"
        assert str(call.request.url) == unavailable_url
        assert call.request.headers["authorization"] == "Bearer tok"
        _expect_json(call.request, payload)
    assert timeout_route.calls[0].request.method == "PATCH"
    assert str(timeout_route.calls[0].request.url) == timeout_url
    _expect_json(timeout_route.calls[0].request, payload)
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 13
    assert all(call.request.method == "PATCH" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1]
        not in {
            "preview",
            "publish",
            "unpublish",
            "status_preview",
            "change_status",
        }
        for call in respx_mock.calls
    )
    assert attrs == attrs_snapshot


@pytest.mark.operation("posts.list")
def test_posts_list_follows_next_links_lazily_on_configured_host_and_stops_repeated_links(
    mode: str,
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    first_url = "https://api.getgist.com/posts?state=draft&idea_id=42&page=1&per_page=1"
    next_link = "https://evil.example/posts?state=draft&idea_id=42&page=2&per_page=1"
    safe_next_url = "https://api.getgist.com/posts?state=draft&idea_id=42&page=2&per_page=1"
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "posts": [DRAFT_POST],
                "total_count": 2,
                "pages": {"next": next_link},
            },
        )
    )
    second_route = respx_mock.get(safe_next_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "posts": [SECOND_DRAFT_POST],
                "total_count": 2,
                "pages": {"next": next_link},
            },
        )
    )

    page = run(posts.list(state="draft", idea_id=42, page=1, per_page=1))

    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 0
    iterator = page.auto_paging_iter()
    if mode == "sync":
        assert next(iterator) == DRAFT_POST
        assert len(second_route.calls) == 0
        iterator.close()
        records = list(page.auto_paging_iter())
    else:

        async def collect() -> list[Any]:
            async_iterator = page.auto_paging_iter()
            first = await async_iterator.__anext__()
            assert first == DRAFT_POST
            assert len(second_route.calls) == 0
            await async_iterator.aclose()
            return [record async for record in page.auto_paging_iter()]

        records = run(collect())

    assert records == [DRAFT_POST, SECOND_DRAFT_POST]
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 1
    assert str(second_route.calls[0].request.url) == safe_next_url
    assert len(respx_mock.calls) == 2
    assert all("evil.example" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.operation("posts.list")
def test_posts_paging_early_break_and_async_cancellation_do_not_prefetch(
    mode: str,
    run: Callable[[Any], Any],
) -> None:
    if mode == "sync":
        with respx.mock(assert_all_called=False, assert_all_mocked=True) as mock:
            page2_route = mock.get("https://api.getgist.com/posts?page=2").mock(
                return_value=httpx.Response(200, json={"posts": [SECOND_DRAFT_POST], "pages": {}})
            )
            mock.get("https://api.getgist.com/posts").mock(
                return_value=httpx.Response(
                    200,
                    json={
                        "posts": [DRAFT_POST],
                        "pages": {"next": "https://api.getgist.com/posts?page=2"},
                    },
                )
            )
            with Client("tok") as client:
                page = client.posts.list()
                iterator = page.auto_paging_iter()
                assert next(iterator) == DRAFT_POST
                iterator.close()
                assert len(page2_route.calls) == 0
        return

    async def scenario() -> bool:
        with respx.mock(assert_all_called=False, assert_all_mocked=True) as mock:
            started = asyncio.Event()
            page2_calls: list[httpx.Request] = []

            async def slow_page2(request: httpx.Request) -> httpx.Response:
                page2_calls.append(request)
                started.set()
                await asyncio.sleep(30)
                return httpx.Response(200, json={"posts": [SECOND_DRAFT_POST], "pages": {}})

            mock.get("https://api.getgist.com/posts?page=2").mock(side_effect=slow_page2)
            first_route = mock.get("https://api.getgist.com/posts").mock(
                return_value=httpx.Response(
                    200,
                    json={
                        "posts": [DRAFT_POST],
                        "pages": {"next": "https://api.getgist.com/posts?page=2"},
                    },
                )
            )
            async with AsyncClient("tok") as client:
                page = await client.posts.list()
                iterator = page.auto_paging_iter()
                assert await iterator.__anext__() == DRAFT_POST
                await iterator.aclose()
                assert page2_calls == []

                async def consume() -> None:
                    async for _record in page.auto_paging_iter():
                        pass

                task = asyncio.create_task(consume())
                await started.wait()
                task.cancel()
                with pytest.raises(asyncio.CancelledError):
                    await task
                assert len(page2_calls) == 1
                assert len(first_route.calls) == 1
        return True

    assert run(scenario()) is True


@pytest.mark.operation("posts.find")
@pytest.mark.operation("posts.create")
@pytest.mark.operation("posts.update")
@pytest.mark.operation("posts.preview")
@pytest.mark.operation("posts.publish")
@pytest.mark.operation("posts.unpublish")
@pytest.mark.operation("posts.status_preview")
@pytest.mark.operation("posts.change_status")
def test_posts_rejects_invalid_id_types_and_non_mapping_attrs_before_io(
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    attrs = {"title": "Only title"}
    for value in (True, 1.5, [], {}):
        with pytest.raises(TypeError, match="^id must be a string or integer$"):
            run(posts.find(value))
        with pytest.raises(TypeError, match="^id must be a string or integer$"):
            run(posts.update(value, attrs))
        with pytest.raises(TypeError, match="^id must be a string or integer$"):
            run(posts.preview(value, version=2, status="planned"))
        with pytest.raises(TypeError, match="^id must be a string or integer$"):
            run(posts.publish(value, attrs))
        with pytest.raises(TypeError, match="^id must be a string or integer$"):
            run(posts.unpublish(value, version=4))
        with pytest.raises(TypeError, match="^id must be a string or integer$"):
            run(posts.status_preview(value, status="planned"))
        with pytest.raises(TypeError, match="^id must be a string or integer$"):
            run(posts.change_status(value, attrs))
    with pytest.raises(TypeError):
        posts.find()
    with pytest.raises(TypeError):
        posts.find(id=7)
    with pytest.raises(TypeError):
        posts.update()
    with pytest.raises(TypeError):
        posts.update(id=7, attrs=attrs)
    with pytest.raises(TypeError):
        posts.preview()
    with pytest.raises(TypeError):
        posts.publish()
    with pytest.raises(TypeError):
        posts.unpublish()
    with pytest.raises(TypeError):
        posts.status_preview()
    with pytest.raises(TypeError):
        posts.change_status()
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(posts.create("bad"))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(posts.update(7, "bad"))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(posts.preview(7, "bad"))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(posts.publish(7, "bad"))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(posts.unpublish(8, "bad"))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(posts.status_preview(8, "bad"))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(posts.change_status(8, "bad"))

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("posts.create")
@pytest.mark.operation("posts.update")
def test_posts_merges_attribute_maps_with_keywords_winning_and_inputs_unchanged(
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    create_route = respx_mock.post("https://api.getgist.com/posts").mock(
        return_value=httpx.Response(200, json={"post": DRAFT_POST})
    )
    update_route = respx_mock.patch("https://api.getgist.com/posts/7").mock(
        return_value=httpx.Response(200, json={"post": DRAFT_POST})
    )

    create_attrs = {"idea_id": 42, "title": "Old"}
    create_snapshot = copy.deepcopy(create_attrs)
    assert run(posts.create(create_attrs, title="New")) == DRAFT_POST
    _expect_json(
        create_route.calls[0].request,
        {"idea_id": 42, "title": "New"},
    )
    assert create_attrs == create_snapshot

    update_attrs = {"board_id": 3, "assignee_id": 5, "version": 1}
    update_snapshot = copy.deepcopy(update_attrs)
    assert run(posts.update(7, update_attrs, assignee_id=None, version=2)) == DRAFT_POST
    _expect_json(
        update_route.calls[0].request,
        {"board_id": 3, "assignee_id": None, "version": 2},
    )
    assert update_attrs == update_snapshot


@pytest.mark.operation("posts.list")
@pytest.mark.operation("posts.find")
@pytest.mark.operation("posts.create")
@pytest.mark.operation("posts.update")
def test_posts_preserves_unknown_server_fields(
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    response_draft = {
        **DRAFT_POST,
        "slug": "export-filtered-report",
        "comments_count": 4,
        "draft": {**DRAFT, "custom_field": "kept"},
    }
    response_live = {
        **LIVE_POST,
        "slug": "scheduled-exports",
        "live": {**LIVE_POST["live"], "custom_field": "kept-live"},
    }
    list_route = respx_mock.get("https://api.getgist.com/posts").mock(
        return_value=httpx.Response(
            200,
            json={
                "posts": [response_live],
                "total_count": 1,
                "provider_meta": {"x": 1},
                "pages": {},
            },
        )
    )
    find_route = respx_mock.get("https://api.getgist.com/posts/8").mock(
        return_value=httpx.Response(200, json={"post": response_live, "extra": "ignored"})
    )
    create_route = respx_mock.post("https://api.getgist.com/posts").mock(
        return_value=httpx.Response(200, json={"post": response_draft, "extra": "ignored"})
    )
    update_route = respx_mock.patch("https://api.getgist.com/posts/7").mock(
        return_value=httpx.Response(200, json={"post": response_draft})
    )

    page = run(posts.list())

    assert page.to_list() == [response_live]
    assert page.pages == {}
    assert run(posts.find(8)) == response_live
    assert run(posts.create(idea_id=42)) == response_draft
    assert run(posts.update(7, title="Only title")) == response_draft
    assert len(list_route.calls) == 1
    assert len(find_route.calls) == 1
    assert len(create_route.calls) == 1
    assert len(update_route.calls) == 1


@pytest.mark.operation("posts.list")
@pytest.mark.operation("posts.find")
@pytest.mark.operation("posts.create")
@pytest.mark.operation("posts.update")
def test_posts_maps_authentication_and_http200_error_bodies_for_all_operations(
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    shared_errors = {"errors": ["Something went wrong. Please try again later."]}
    authentication = {
        "errors": [
            {
                "code": "authentication_failed",
                "message": "Access token is missing in the request",
            }
        ]
    }
    list_error_route = respx_mock.get("https://api.getgist.com/posts?q=error200").mock(
        return_value=httpx.Response(200, json=shared_errors)
    )
    list_auth_route = respx_mock.get("https://api.getgist.com/posts").mock(
        return_value=httpx.Response(401, json=authentication)
    )
    find_error_route = respx_mock.get("https://api.getgist.com/posts/46").mock(
        return_value=httpx.Response(200, json=shared_errors)
    )
    create_error_route = respx_mock.post("https://api.getgist.com/posts").mock(
        return_value=httpx.Response(200, json=shared_errors)
    )
    update_error_route = respx_mock.patch("https://api.getgist.com/posts/7").mock(
        return_value=httpx.Response(200, json=shared_errors)
    )

    with pytest.raises(AuthenticationError) as auth_info:
        run(posts.list())
    assert auth_info.value.status == 401
    assert auth_info.value.code == "authentication_failed"
    assert auth_info.value.message == "Access token is missing in the request"

    for call in (
        lambda: posts.list(q="error200"),
        lambda: posts.find(46),
        lambda: posts.create(idea_id=42),
        lambda: posts.update(
            7, title="Only title", body_html="<p>x</p>", board_id=None, assignee_id=None, version=1
        ),
    ):
        with pytest.raises(UnprocessableEntityError) as error_info:
            run(call())
        assert error_info.value.status == 200
        assert error_info.value.message == ("Something went wrong. Please try again later.")

    assert len(list_auth_route.calls) == 1
    assert len(list_error_route.calls) == 1
    assert len(find_error_route.calls) == 1
    assert len(create_error_route.calls) == 1
    assert len(update_error_route.calls) == 1


@pytest.mark.operation("posts.create")
@pytest.mark.operation("posts.update")
def test_posts_retries_pre_connection_connect_failures_on_writes(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    create_route = respx_mock.post("https://api.getgist.com/posts").mock(
        side_effect=[
            httpx.ConnectError("connection refused"),
            httpx.Response(200, json={"post": DRAFT_POST}),
        ]
    )
    attrs = {
        "title": "Export filtered reports",
        "body_html": "<p>Download the selected rows.</p>",
        "board_id": None,
        "assignee_id": 5,
        "version": 2,
    }
    update_route = respx_mock.patch("https://api.getgist.com/posts/7").mock(
        side_effect=[
            httpx.ConnectError("connection refused"),
            httpx.Response(200, json={"post": DRAFT_POST}),
        ]
    )

    assert run(client.posts.create(idea_id=42)) == DRAFT_POST
    assert run(client.posts.update(7, attrs)) == DRAFT_POST

    assert len(create_route.calls) == 2
    assert len(update_route.calls) == 2
    for call in create_route.calls:
        _expect_json(call.request, {"idea_id": 42})
    for call in update_route.calls:
        _expect_json(call.request, attrs)
    assert len(pauses) == 2
    assert all(seconds > 0 for seconds in pauses)


@pytest.mark.case("RES-417")
@pytest.mark.operation("posts.preview")
def test_posts_preview_previews_versioned_status_and_unwraps_review_without_publishing(
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/posts/7/preview"
    attrs = {"version": 2, "status": "planned"}
    snapshot = copy.deepcopy(attrs)
    payload = {"version": 2, "status": "planned"}
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"preview": POST_PREVIEW, "extra": "ignored"})
    )

    result = run(posts.preview(7, attrs))

    assert result == POST_PREVIEW
    assert result["review"] == "post-review-token-7"
    assert result["post"] == DRAFT_POST
    assert result["status"] == "planned"
    assert result["idea_status"] == "open"
    assert result["audience"] == POST_PREVIEW["audience"]
    assert result["images"] == 0
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1]
        not in {"publish", "unpublish", "status_preview", "change_status"}
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-418")
@pytest.mark.operation("posts.preview")
def test_posts_preview_validates_inputs_encodes_ids_permissions_and_write_retries(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(access_token="tok")
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-publish")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    url = "https://api.getgist.com/posts/7/preview"
    encoded_url = "https://api.getgist.com/posts/p%2F1%20%2B%40%2Ev1/preview"
    missing_url = "https://api.getgist.com/posts/99/preview"
    preview_body = {"version": 2, "status": "planned"}
    invalid_bodies = [
        {"status": "planned"},
        {"version": "2", "status": "planned"},
        {"version": 2, "status": "planned", "review": "post-review-token-7"},
        {"version": 2, "status": "blocked"},
    ]
    stale_body = {"version": 1, "status": "planned"}
    permission_body = {"version": 5, "status": "planned"}
    retry_body = {"version": 6, "status": "planned"}
    fail_body = {"version": 7, "status": "planned"}
    timeout_body = {"version": 8, "status": "planned"}
    conflict = {
        "errors": [
            {
                "code": "not_valid",
                "field": "post",
                "value": None,
                "message": "Feedback changed or already exists",
            }
        ]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    readonly_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    missing = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Post",
            }
        ]
    }
    unavailable = {"status": "error", "errors": "Unavailable"}
    timeout = httpx.ReadTimeout("timed out")
    retry_calls: list[int] = []

    def handle_preview(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["authorization"]
        body = json.loads(request.content)
        if authorization == "Bearer sk-gist-read-only":
            assert body == permission_body
            return httpx.Response(403, json=readonly_error)
        if authorization == "Bearer oauth-no-publish":
            assert body == permission_body
            return httpx.Response(403, json=forbidden)
        assert authorization == "Bearer tok"
        if body in invalid_bodies:
            return httpx.Response(422, json=invalid)
        if body == stale_body:
            return httpx.Response(409, json=conflict)
        if body == retry_body:
            retry_calls.append(1)
            if len(retry_calls) == 1:
                return httpx.Response(429, json={"message": "Too many requests"})
            return httpx.Response(200, json={"preview": POST_PREVIEW})
        if body == fail_body:
            return httpx.Response(503, json=unavailable)
        if body == timeout_body:
            raise timeout
        raise AssertionError(f"unexpected preview body: {body!r}")

    route = respx_mock.post(url).mock(side_effect=handle_preview)
    encoded_route = respx_mock.post(encoded_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    missing_route = respx_mock.post(missing_url).mock(
        return_value=httpx.Response(404, json=missing)
    )

    assert type(client.posts).__name__ == ("AsyncPosts" if mode == "async" else "Posts")
    assert client.posts is client.posts
    for invalid_id in (None, "", " ", ".", ".."):
        message = "id is required" if invalid_id in (None, "", " ") else "id is invalid"
        with pytest.raises(ValueError, match=f"^{message}$"):
            run(client.posts.preview(invalid_id, preview_body))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(client.posts.preview(7, "bad"))
    assert len(respx_mock.calls) == 0

    with pytest.raises(UnprocessableEntityError) as encoded_info:
        run(client.posts.preview("p/1 +@.v1", preview_body))
    error = encoded_info.value
    assert error.status == 422
    assert error.code == "invalid_record"
    assert error.message == "Invalid Feedback parameters"
    assert error.errors == invalid["errors"]
    assert encoded_route.calls[0].request.url.raw_path == b"/posts/p%2F1%20%2B%40%2Ev1/preview"
    _expect_json(encoded_route.calls[0].request, preview_body)

    for payload in invalid_bodies:
        with pytest.raises(UnprocessableEntityError) as invalid_info:
            run(client.posts.preview(7, payload))
        error = invalid_info.value
        assert error.status == 422
        assert error.code == "invalid_record"
        assert error.message == "Invalid Feedback parameters"
        assert error.errors == invalid["errors"]

    with pytest.raises(ApiError) as conflict_info:
        run(retrying.posts.preview(7, stale_body))
    error = conflict_info.value
    assert type(error) is ApiError
    assert error.status == 409
    assert error.code == "not_valid"
    assert error.message == "Feedback changed or already exists"
    assert error.errors == conflict["errors"]
    assert "tok" not in str(error)
    assert "tok" not in repr(error)

    with pytest.raises(NotFoundError) as missing_info:
        run(client.posts.preview(99, preview_body))
    error = missing_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Post"
    assert error.errors == missing["errors"]

    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.posts.preview(7, permission_body))
    error = readonly_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "This API key is read only"
    assert "sk-gist-read-only" not in str(error)
    assert "sk-gist-read-only" not in repr(error)

    with pytest.raises(PermissionError) as oauth_info:
        run(oauth.posts.preview(7, permission_body))
    error = oauth_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert "oauth-no-publish" not in str(error)
    assert "oauth-no-publish" not in repr(error)

    assert run(retrying.posts.preview(7, retry_body)) == POST_PREVIEW

    with pytest.raises(ServerError) as unavailable_info:
        run(retrying.posts.preview(7, fail_body))
    error = unavailable_info.value
    assert error.status == 503
    assert error.message == "Unavailable"

    with pytest.raises(ConnectionError) as timeout_info:
        run(retrying.posts.preview(7, timeout_body))
    error = timeout_info.value
    assert error.cause is timeout
    assert str(error) == "read timeout: timed out"

    _assert_no_tokens(
        [client, retrying, readonly, oauth],
        ("tok", "sk-gist-read-only", "oauth-no-publish"),
    )
    assert len(route.calls) == 11
    assert len(encoded_route.calls) == 1
    assert len(missing_route.calls) == 1
    expected_payloads = [
        *invalid_bodies,
        stale_body,
        permission_body,
        permission_body,
        retry_body,
        retry_body,
        fail_body,
        timeout_body,
    ]
    expected_tokens = [
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "sk-gist-read-only",
        "oauth-no-publish",
        "tok",
        "tok",
        "tok",
        "tok",
    ]
    assert [json.loads(call.request.content) for call in route.calls] == expected_payloads
    assert [call.request.headers["authorization"] for call in route.calls] == [
        f"Bearer {token}" for token in expected_tokens
    ]
    for call in route.calls:
        assert call.request.method == "POST"
        assert str(call.request.url) == url
        assert call.request.headers["content-type"] == "application/json"
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 13
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1]
        not in {"publish", "unpublish", "status_preview", "change_status"}
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-419")
@pytest.mark.operation("posts.publish")
def test_posts_publish_publishes_reviewed_version_and_unwraps_published_post(
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/posts/7/publish"
    attrs = {"version": 2, "status": "planned", "review": "post-review-token-7"}
    snapshot = copy.deepcopy(attrs)
    payload = {"version": 2, "status": "planned", "review": "post-review-token-7"}
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"post": PUBLISHED_POST, "extra": "ignored"})
    )

    result = run(posts.publish(7, attrs))

    assert result == PUBLISHED_POST
    assert result["state"] == "published"
    assert result["version"] == 3
    assert result["status"] == "planned"
    assert result["live"] == DRAFT
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1]
        not in {"preview", "unpublish", "status_preview", "change_status"}
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-420")
@pytest.mark.operation("posts.publish")
def test_posts_publish_rejects_stale_reviews_and_versions_validates_permissions_and_retries(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(access_token="tok")
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-publish")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    url = "https://api.getgist.com/posts/7/publish"
    encoded_url = "https://api.getgist.com/posts/p%2F1%20%2B%40%2Ev1/publish"
    missing_url = "https://api.getgist.com/posts/99/publish"
    publish_body = {"version": 2, "status": "planned", "review": "post-review-token-7"}
    invalid_bodies = [
        {"version": 2, "status": "planned"},
        {"version": 2, "status": "planned", "review": "   "},
        {
            "version": 2,
            "status": "planned",
            "review": "post-review-token-7",
            "extra": True,
        },
        {"version": "2", "status": "planned", "review": "post-review-token-7"},
        {"version": 2, "status": "blocked", "review": "post-review-token-7"},
    ]
    stale_review_body = {"version": 2, "status": "planned", "review": "stale-review"}
    stale_version_body = {"version": 1, "status": "planned", "review": "post-review-token-7"}
    mismatch_body = {"version": 2, "status": "in_progress", "review": "post-review-token-7"}
    permission_body = {"version": 5, "status": "planned", "review": "post-review-token-7"}
    retry_body = {"version": 6, "status": "planned", "review": "post-review-token-7"}
    fail_body = {"version": 7, "status": "planned", "review": "post-review-token-7"}
    timeout_body = {"version": 8, "status": "planned", "review": "post-review-token-7"}
    conflict = {
        "errors": [
            {
                "code": "not_valid",
                "field": "post",
                "value": None,
                "message": "Feedback changed or already exists",
            }
        ]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    readonly_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    missing = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Post",
            }
        ]
    }
    unavailable = {"status": "error", "errors": "Unavailable"}
    timeout = httpx.ReadTimeout("timed out")
    retry_calls: list[int] = []
    conflict_bodies = [stale_review_body, stale_version_body, mismatch_body]

    def handle_publish(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["authorization"]
        body = json.loads(request.content)
        if authorization == "Bearer sk-gist-read-only":
            assert body == permission_body
            return httpx.Response(403, json=readonly_error)
        if authorization == "Bearer oauth-no-publish":
            assert body == permission_body
            return httpx.Response(403, json=forbidden)
        assert authorization == "Bearer tok"
        if body in invalid_bodies:
            return httpx.Response(422, json=invalid)
        if body in conflict_bodies:
            return httpx.Response(409, json=conflict)
        if body == retry_body:
            retry_calls.append(1)
            if len(retry_calls) == 1:
                return httpx.Response(429, json={"message": "Too many requests"})
            return httpx.Response(200, json={"post": PUBLISHED_POST})
        if body == fail_body:
            return httpx.Response(503, json=unavailable)
        if body == timeout_body:
            raise timeout
        raise AssertionError(f"unexpected publish body: {body!r}")

    route = respx_mock.post(url).mock(side_effect=handle_publish)
    encoded_route = respx_mock.post(encoded_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    missing_route = respx_mock.post(missing_url).mock(
        return_value=httpx.Response(404, json=missing)
    )

    assert type(client.posts).__name__ == ("AsyncPosts" if mode == "async" else "Posts")
    assert client.posts is client.posts
    for invalid_id in (None, "", " ", ".", ".."):
        message = "id is required" if invalid_id in (None, "", " ") else "id is invalid"
        with pytest.raises(ValueError, match=f"^{message}$"):
            run(client.posts.publish(invalid_id, publish_body))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(client.posts.publish(7, "bad"))
    assert len(respx_mock.calls) == 0

    with pytest.raises(UnprocessableEntityError) as encoded_info:
        run(client.posts.publish("p/1 +@.v1", publish_body))
    error = encoded_info.value
    assert error.status == 422
    assert error.code == "invalid_record"
    assert error.message == "Invalid Feedback parameters"
    assert error.errors == invalid["errors"]
    assert encoded_route.calls[0].request.url.raw_path == b"/posts/p%2F1%20%2B%40%2Ev1/publish"
    _expect_json(encoded_route.calls[0].request, publish_body)

    for payload in invalid_bodies:
        with pytest.raises(UnprocessableEntityError) as invalid_info:
            run(client.posts.publish(7, payload))
        error = invalid_info.value
        assert error.status == 422
        assert error.code == "invalid_record"
        assert error.message == "Invalid Feedback parameters"
        assert error.errors == invalid["errors"]

    for payload in conflict_bodies:
        with pytest.raises(ApiError) as conflict_info:
            run(retrying.posts.publish(7, payload))
        error = conflict_info.value
        assert type(error) is ApiError
        assert error.status == 409
        assert error.code == "not_valid"
        assert error.message == "Feedback changed or already exists"
        assert error.errors == conflict["errors"]
        assert "tok" not in str(error)
        assert "tok" not in repr(error)

    with pytest.raises(NotFoundError) as missing_info:
        run(client.posts.publish(99, publish_body))
    error = missing_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Post"
    assert error.errors == missing["errors"]

    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.posts.publish(7, permission_body))
    error = readonly_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "This API key is read only"
    assert "sk-gist-read-only" not in str(error)
    assert "sk-gist-read-only" not in repr(error)

    with pytest.raises(PermissionError) as oauth_info:
        run(oauth.posts.publish(7, permission_body))
    error = oauth_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert "oauth-no-publish" not in str(error)
    assert "oauth-no-publish" not in repr(error)

    assert run(retrying.posts.publish(7, retry_body)) == PUBLISHED_POST

    with pytest.raises(ServerError) as unavailable_info:
        run(retrying.posts.publish(7, fail_body))
    error = unavailable_info.value
    assert error.status == 503
    assert error.message == "Unavailable"

    with pytest.raises(ConnectionError) as timeout_info:
        run(retrying.posts.publish(7, timeout_body))
    error = timeout_info.value
    assert error.cause is timeout
    assert str(error) == "read timeout: timed out"

    _assert_no_tokens(
        [client, retrying, readonly, oauth],
        ("tok", "sk-gist-read-only", "oauth-no-publish"),
    )
    assert len(route.calls) == 14
    assert len(encoded_route.calls) == 1
    assert len(missing_route.calls) == 1
    expected_payloads = [
        *invalid_bodies,
        stale_review_body,
        stale_version_body,
        mismatch_body,
        permission_body,
        permission_body,
        retry_body,
        retry_body,
        fail_body,
        timeout_body,
    ]
    expected_tokens = [
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "sk-gist-read-only",
        "oauth-no-publish",
        "tok",
        "tok",
        "tok",
        "tok",
    ]
    assert [json.loads(call.request.content) for call in route.calls] == expected_payloads
    assert [call.request.headers["authorization"] for call in route.calls] == [
        f"Bearer {token}" for token in expected_tokens
    ]
    for call in route.calls:
        assert call.request.method == "POST"
        assert str(call.request.url) == url
        assert call.request.headers["content-type"] == "application/json"
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 16
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1]
        not in {"preview", "unpublish", "status_preview", "change_status"}
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-421")
@pytest.mark.operation("posts.unpublish")
def test_posts_unpublish_sends_only_version_and_unwraps_unpublished_post(
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/posts/8/unpublish"
    attrs = {"version": 4}
    snapshot = copy.deepcopy(attrs)
    payload = {"version": 4}
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"post": UNPUBLISHED_POST, "extra": "ignored"})
    )

    result = run(posts.unpublish(8, attrs))

    assert result == UNPUBLISHED_POST
    assert result["state"] == "unpublished"
    assert result["version"] == 5
    assert result["status"] == "in_progress"
    assert result["draft"] == LIVE_DRAFT
    assert result["live"] == LIVE_POST["live"]
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert set(json.loads(request.content)) == {"version"}
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1]
        not in {"preview", "publish", "status_preview", "change_status"}
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-422")
@pytest.mark.operation("posts.unpublish")
def test_posts_unpublish_validates_inputs_permissions_and_never_retries_uncertain_delivery(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(access_token="tok")
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-publish")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    url = "https://api.getgist.com/posts/8/unpublish"
    encoded_url = "https://api.getgist.com/posts/p%2F1%20%2B%40%2Ev1/unpublish"
    draft_url = "https://api.getgist.com/posts/7/unpublish"
    missing_url = "https://api.getgist.com/posts/99/unpublish"
    unpublish_body = {"version": 4}
    invalid_bodies = [
        {},
        {"version": "4"},
        {"version": 4, "status": "planned"},
        {"version": 4, "review": "post-review-token-7"},
    ]
    stale_body = {"version": 3}
    draft_body = {"version": 2}
    permission_body = {"version": 5}
    retry_body = {"version": 6}
    fail_body = {"version": 7}
    timeout_body = {"version": 8}
    conflict = {
        "errors": [
            {
                "code": "not_valid",
                "field": "post",
                "value": None,
                "message": "Feedback changed or already exists",
            }
        ]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    readonly_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    missing = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Post",
            }
        ]
    }
    unavailable = {"status": "error", "errors": "Unavailable"}
    timeout = httpx.ReadTimeout("timed out")
    retry_calls: list[int] = []

    def handle_unpublish(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["authorization"]
        body = json.loads(request.content)
        if authorization == "Bearer sk-gist-read-only":
            assert body == permission_body
            return httpx.Response(403, json=readonly_error)
        if authorization == "Bearer oauth-no-publish":
            assert body == permission_body
            return httpx.Response(403, json=forbidden)
        assert authorization == "Bearer tok"
        if body in invalid_bodies:
            return httpx.Response(422, json=invalid)
        if body == stale_body:
            return httpx.Response(409, json=conflict)
        if body == retry_body:
            retry_calls.append(1)
            if len(retry_calls) == 1:
                return httpx.Response(429, json={"message": "Too many requests"})
            return httpx.Response(200, json={"post": UNPUBLISHED_POST})
        if body == fail_body:
            return httpx.Response(503, json=unavailable)
        if body == timeout_body:
            raise timeout
        raise AssertionError(f"unexpected unpublish body: {body!r}")

    route = respx_mock.post(url).mock(side_effect=handle_unpublish)
    encoded_route = respx_mock.post(encoded_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    draft_route = respx_mock.post(draft_url).mock(return_value=httpx.Response(409, json=conflict))
    missing_route = respx_mock.post(missing_url).mock(
        return_value=httpx.Response(404, json=missing)
    )

    assert type(client.posts).__name__ == ("AsyncPosts" if mode == "async" else "Posts")
    assert client.posts is client.posts
    for invalid_id in (None, "", " ", ".", ".."):
        message = "id is required" if invalid_id in (None, "", " ") else "id is invalid"
        with pytest.raises(ValueError, match=f"^{message}$"):
            run(client.posts.unpublish(invalid_id, unpublish_body))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(client.posts.unpublish(8, "bad"))
    assert len(respx_mock.calls) == 0

    with pytest.raises(UnprocessableEntityError) as encoded_info:
        run(client.posts.unpublish("p/1 +@.v1", unpublish_body))
    error = encoded_info.value
    assert error.status == 422
    assert error.code == "invalid_record"
    assert error.message == "Invalid Feedback parameters"
    assert error.errors == invalid["errors"]
    assert encoded_route.calls[0].request.url.raw_path == b"/posts/p%2F1%20%2B%40%2Ev1/unpublish"
    _expect_json(encoded_route.calls[0].request, unpublish_body)

    for payload in invalid_bodies:
        with pytest.raises(UnprocessableEntityError) as invalid_info:
            run(client.posts.unpublish(8, payload))
        error = invalid_info.value
        assert error.status == 422
        assert error.code == "invalid_record"
        assert error.message == "Invalid Feedback parameters"
        assert error.errors == invalid["errors"]

    with pytest.raises(ApiError) as conflict_info:
        run(retrying.posts.unpublish(8, stale_body))
    error = conflict_info.value
    assert type(error) is ApiError
    assert error.status == 409
    assert error.code == "not_valid"
    assert error.message == "Feedback changed or already exists"
    assert error.errors == conflict["errors"]
    assert "tok" not in str(error)
    assert "tok" not in repr(error)

    with pytest.raises(ApiError) as draft_info:
        run(client.posts.unpublish(7, draft_body))
    error = draft_info.value
    assert type(error) is ApiError
    assert error.status == 409
    assert error.code == "not_valid"
    assert error.message == "Feedback changed or already exists"
    assert error.errors == conflict["errors"]

    with pytest.raises(NotFoundError) as missing_info:
        run(client.posts.unpublish(99, unpublish_body))
    error = missing_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Post"
    assert error.errors == missing["errors"]

    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.posts.unpublish(8, permission_body))
    error = readonly_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "This API key is read only"
    assert "sk-gist-read-only" not in str(error)
    assert "sk-gist-read-only" not in repr(error)

    with pytest.raises(PermissionError) as oauth_info:
        run(oauth.posts.unpublish(8, permission_body))
    error = oauth_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert "oauth-no-publish" not in str(error)
    assert "oauth-no-publish" not in repr(error)

    assert run(retrying.posts.unpublish(8, retry_body)) == UNPUBLISHED_POST

    with pytest.raises(ServerError) as unavailable_info:
        run(retrying.posts.unpublish(8, fail_body))
    error = unavailable_info.value
    assert error.status == 503
    assert error.message == "Unavailable"

    with pytest.raises(ConnectionError) as timeout_info:
        run(retrying.posts.unpublish(8, timeout_body))
    error = timeout_info.value
    assert error.cause is timeout
    assert str(error) == "read timeout: timed out"

    _assert_no_tokens(
        [client, retrying, readonly, oauth],
        ("tok", "sk-gist-read-only", "oauth-no-publish"),
    )
    assert len(route.calls) == 11
    assert len(encoded_route.calls) == 1
    assert len(draft_route.calls) == 1
    assert len(missing_route.calls) == 1
    expected_payloads = [
        *invalid_bodies,
        stale_body,
        permission_body,
        permission_body,
        retry_body,
        retry_body,
        fail_body,
        timeout_body,
    ]
    expected_tokens = [
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "sk-gist-read-only",
        "oauth-no-publish",
        "tok",
        "tok",
        "tok",
        "tok",
    ]
    assert [json.loads(call.request.content) for call in route.calls] == expected_payloads
    assert [call.request.headers["authorization"] for call in route.calls] == [
        f"Bearer {token}" for token in expected_tokens
    ]
    for call in route.calls:
        assert call.request.method == "POST"
        assert str(call.request.url) == url
        assert call.request.headers["content-type"] == "application/json"
    _expect_json(draft_route.calls[0].request, draft_body)
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 14
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1]
        not in {"preview", "publish", "status_preview", "change_status"}
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-423")
@pytest.mark.operation("posts.status_preview")
def test_posts_status_preview_preserves_false_update_both_and_unwraps_preview(
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/posts/8/status_preview"
    attrs = {"version": 4, "status": "planned", "update_both": False}
    snapshot = copy.deepcopy(attrs)
    payload = {"version": 4, "status": "planned", "update_both": False}
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"preview": STATUS_PREVIEW, "extra": "ignored"})
    )

    result = run(posts.status_preview(8, attrs))

    assert result == STATUS_PREVIEW
    assert result["topic_id"] == 57
    assert result["post"] == "in_progress"
    assert result["next_post"] == "planned"
    assert result["state"] == "published"
    assert result["can_update_both"] is True
    assert result["review"] == "status-review-token-8"
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert json.loads(request.content)["update_both"] is False
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1]
        not in {"preview", "publish", "unpublish", "change_status"}
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-424")
@pytest.mark.operation("posts.status_preview")
def test_posts_status_preview_validates_update_both_permissions_and_write_retries(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(access_token="tok")
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-publish")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    url = "https://api.getgist.com/posts/8/status_preview"
    encoded_url = "https://api.getgist.com/posts/p%2F1%20%2B%40%2Ev1/status_preview"
    draft_url = "https://api.getgist.com/posts/7/status_preview"
    missing_url = "https://api.getgist.com/posts/99/status_preview"
    status_body = {"version": 4, "status": "planned", "update_both": False}
    invalid_bodies = [
        {"status": "planned", "update_both": False},
        {"version": 0, "status": "planned", "update_both": False},
        {"version": 4, "status": "planned", "update_both": "no"},
        {
            "version": 4,
            "status": "planned",
            "update_both": False,
            "review": "status-review-token-8",
        },
        {"version": 4, "status": "blocked", "update_both": False},
    ]
    stale_body = {"version": 3, "status": "planned", "update_both": False}
    draft_body = {"version": 2, "status": "planned", "update_both": False}
    both_body = {"version": 4, "status": "planned", "update_both": True}
    permission_body = {"version": 5, "status": "planned", "update_both": False}
    retry_body = {"version": 6, "status": "planned", "update_both": False}
    fail_body = {"version": 7, "status": "planned", "update_both": False}
    timeout_body = {"version": 8, "status": "planned", "update_both": False}
    conflict = {
        "errors": [
            {
                "code": "not_valid",
                "field": "post",
                "value": None,
                "message": "Feedback changed or already exists",
            }
        ]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    readonly_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    missing = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Post",
            }
        ]
    }
    unavailable = {"status": "error", "errors": "Unavailable"}
    timeout = httpx.ReadTimeout("timed out")
    retry_calls: list[int] = []

    def handle_status_preview(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["authorization"]
        body = json.loads(request.content)
        if authorization == "Bearer sk-gist-read-only":
            assert body == permission_body
            return httpx.Response(403, json=readonly_error)
        if authorization == "Bearer oauth-no-publish":
            assert body == permission_body
            return httpx.Response(403, json=forbidden)
        assert authorization == "Bearer tok"
        if body in invalid_bodies:
            return httpx.Response(422, json=invalid)
        if body in (stale_body, both_body):
            return httpx.Response(409, json=conflict)
        if body == retry_body:
            retry_calls.append(1)
            if len(retry_calls) == 1:
                return httpx.Response(429, json={"message": "Too many requests"})
            return httpx.Response(200, json={"preview": STATUS_PREVIEW})
        if body == fail_body:
            return httpx.Response(503, json=unavailable)
        if body == timeout_body:
            raise timeout
        raise AssertionError(f"unexpected status_preview body: {body!r}")

    route = respx_mock.post(url).mock(side_effect=handle_status_preview)
    encoded_route = respx_mock.post(encoded_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    draft_route = respx_mock.post(draft_url).mock(return_value=httpx.Response(409, json=conflict))
    missing_route = respx_mock.post(missing_url).mock(
        return_value=httpx.Response(404, json=missing)
    )

    assert type(client.posts).__name__ == ("AsyncPosts" if mode == "async" else "Posts")
    assert client.posts is client.posts
    for invalid_id in (None, "", " ", ".", ".."):
        message = "id is required" if invalid_id in (None, "", " ") else "id is invalid"
        with pytest.raises(ValueError, match=f"^{message}$"):
            run(client.posts.status_preview(invalid_id, status_body))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(client.posts.status_preview(8, "bad"))
    assert len(respx_mock.calls) == 0

    with pytest.raises(UnprocessableEntityError) as encoded_info:
        run(client.posts.status_preview("p/1 +@.v1", status_body))
    error = encoded_info.value
    assert error.status == 422
    assert error.code == "invalid_record"
    assert error.message == "Invalid Feedback parameters"
    assert error.errors == invalid["errors"]
    assert (
        encoded_route.calls[0].request.url.raw_path == b"/posts/p%2F1%20%2B%40%2Ev1/status_preview"
    )
    _expect_json(encoded_route.calls[0].request, status_body)

    for payload in invalid_bodies:
        with pytest.raises(UnprocessableEntityError) as invalid_info:
            run(client.posts.status_preview(8, payload))
        error = invalid_info.value
        assert error.status == 422
        assert error.code == "invalid_record"
        assert error.message == "Invalid Feedback parameters"
        assert error.errors == invalid["errors"]

    for payload in (stale_body, both_body):
        with pytest.raises(ApiError) as conflict_info:
            run(retrying.posts.status_preview(8, payload))
        error = conflict_info.value
        assert type(error) is ApiError
        assert error.status == 409
        assert error.code == "not_valid"
        assert error.message == "Feedback changed or already exists"
        assert error.errors == conflict["errors"]
        assert "tok" not in str(error)
        assert "tok" not in repr(error)

    with pytest.raises(ApiError) as draft_info:
        run(client.posts.status_preview(7, draft_body))
    error = draft_info.value
    assert type(error) is ApiError
    assert error.status == 409
    assert error.code == "not_valid"
    assert error.message == "Feedback changed or already exists"
    assert error.errors == conflict["errors"]

    with pytest.raises(NotFoundError) as missing_info:
        run(client.posts.status_preview(99, status_body))
    error = missing_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Post"
    assert error.errors == missing["errors"]

    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.posts.status_preview(8, permission_body))
    error = readonly_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "This API key is read only"
    assert "sk-gist-read-only" not in str(error)
    assert "sk-gist-read-only" not in repr(error)

    with pytest.raises(PermissionError) as oauth_info:
        run(oauth.posts.status_preview(8, permission_body))
    error = oauth_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert "oauth-no-publish" not in str(error)
    assert "oauth-no-publish" not in repr(error)

    assert run(retrying.posts.status_preview(8, retry_body)) == STATUS_PREVIEW

    with pytest.raises(ServerError) as unavailable_info:
        run(retrying.posts.status_preview(8, fail_body))
    error = unavailable_info.value
    assert error.status == 503
    assert error.message == "Unavailable"

    with pytest.raises(ConnectionError) as timeout_info:
        run(retrying.posts.status_preview(8, timeout_body))
    error = timeout_info.value
    assert error.cause is timeout
    assert str(error) == "read timeout: timed out"

    _assert_no_tokens(
        [client, retrying, readonly, oauth],
        ("tok", "sk-gist-read-only", "oauth-no-publish"),
    )
    assert len(route.calls) == 13
    assert len(encoded_route.calls) == 1
    assert len(draft_route.calls) == 1
    assert len(missing_route.calls) == 1
    expected_payloads = [
        *invalid_bodies,
        stale_body,
        both_body,
        permission_body,
        permission_body,
        retry_body,
        retry_body,
        fail_body,
        timeout_body,
    ]
    expected_tokens = [
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "sk-gist-read-only",
        "oauth-no-publish",
        "tok",
        "tok",
        "tok",
        "tok",
    ]
    assert [json.loads(call.request.content) for call in route.calls] == expected_payloads
    assert [call.request.headers["authorization"] for call in route.calls] == [
        f"Bearer {token}" for token in expected_tokens
    ]
    for call in route.calls:
        assert call.request.method == "POST"
        assert str(call.request.url) == url
        assert call.request.headers["content-type"] == "application/json"
    _expect_json(draft_route.calls[0].request, draft_body)
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 16
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all(call.request.url.path.split("/")[-1] != "change_status" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1] not in {"preview", "publish", "unpublish"}
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-425")
@pytest.mark.operation("posts.change_status")
def test_posts_change_status_applies_caller_approved_review_and_unwraps_updated_post(
    run: Callable[[Any], Any],
    posts: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/posts/8/change_status"
    attrs = {
        "version": 4,
        "status": "planned",
        "update_both": False,
        "review": "status-review-token-8",
    }
    snapshot = copy.deepcopy(attrs)
    payload = {
        "version": 4,
        "status": "planned",
        "update_both": False,
        "review": "status-review-token-8",
    }
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"post": CHANGED_POST, "extra": "ignored"})
    )

    result = run(posts.change_status(8, attrs))

    assert result == CHANGED_POST
    assert result["state"] == "published"
    assert result["version"] == 5
    assert result["status"] == "planned"
    assert result["draft"] == LIVE_DRAFT
    assert result["live"] == LIVE_POST["live"]
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    body = json.loads(request.content)
    assert body["update_both"] is False
    assert body["version"] == 4
    assert body["status"] == "planned"
    assert body["review"] == "status-review-token-8"
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1]
        not in {"preview", "publish", "unpublish", "status_preview"}
        for call in respx_mock.calls
    )


@pytest.mark.case("RES-426")
@pytest.mark.operation("posts.change_status")
def test_posts_change_status_rejects_missing_or_stale_reviews_versions_permissions_and_retries(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    client = make_client(access_token="tok")
    readonly = make_client(access_token="sk-gist-read-only")
    oauth = make_client(access_token="oauth-no-publish")
    retrying = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )
    url = "https://api.getgist.com/posts/8/change_status"
    encoded_url = "https://api.getgist.com/posts/p%2F1%20%2B%40%2Ev1/change_status"
    draft_url = "https://api.getgist.com/posts/7/change_status"
    missing_url = "https://api.getgist.com/posts/99/change_status"
    change_body = {
        "version": 4,
        "status": "planned",
        "update_both": False,
        "review": "status-review-token-8",
    }
    invalid_bodies = [
        {"status": "planned"},
        {"version": 4, "status": "planned", "review": "   "},
        {"version": "4", "status": "planned", "review": "status-review-token-8"},
        {
            "version": 4,
            "status": "planned",
            "review": "status-review-token-8",
            "extra": True,
        },
        {"version": 4, "status": "blocked", "review": "status-review-token-8"},
    ]
    stale_review_body = {
        "version": 4,
        "status": "planned",
        "update_both": False,
        "review": "stale-status-review",
    }
    stale_version_body = {
        "version": 3,
        "status": "planned",
        "update_both": False,
        "review": "status-review-token-8",
    }
    mismatch_body = {
        "version": 4,
        "status": "in_progress",
        "update_both": False,
        "review": "status-review-token-8",
    }
    draft_body = {
        "version": 2,
        "status": "planned",
        "update_both": False,
        "review": "status-review-token-7",
    }
    permission_body = {
        "version": 5,
        "status": "planned",
        "update_both": False,
        "review": "status-review-token-8",
    }
    retry_body = {
        "version": 6,
        "status": "planned",
        "update_both": False,
        "review": "status-review-token-8",
    }
    fail_body = {
        "version": 7,
        "status": "planned",
        "update_both": False,
        "review": "status-review-token-8",
    }
    timeout_body = {
        "version": 8,
        "status": "planned",
        "update_both": False,
        "review": "status-review-token-8",
    }
    conflict = {
        "errors": [
            {
                "code": "not_valid",
                "field": "post",
                "value": None,
                "message": "Feedback changed or already exists",
            }
        ]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    readonly_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    missing = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Post",
            }
        ]
    }
    unavailable = {"status": "error", "errors": "Unavailable"}
    timeout = httpx.ReadTimeout("timed out")
    retry_calls: list[int] = []
    conflict_bodies = [stale_review_body, stale_version_body, mismatch_body]

    def handle_change_status(request: httpx.Request) -> httpx.Response:
        authorization = request.headers["authorization"]
        body = json.loads(request.content)
        if authorization == "Bearer sk-gist-read-only":
            assert body == permission_body
            return httpx.Response(403, json=readonly_error)
        if authorization == "Bearer oauth-no-publish":
            assert body == permission_body
            return httpx.Response(403, json=forbidden)
        assert authorization == "Bearer tok"
        if body in invalid_bodies:
            return httpx.Response(422, json=invalid)
        if body in conflict_bodies:
            return httpx.Response(409, json=conflict)
        if body == retry_body:
            retry_calls.append(1)
            if len(retry_calls) == 1:
                return httpx.Response(429, json={"message": "Too many requests"})
            return httpx.Response(200, json={"post": CHANGED_POST})
        if body == fail_body:
            return httpx.Response(503, json=unavailable)
        if body == timeout_body:
            raise timeout
        raise AssertionError(f"unexpected change_status body: {body!r}")

    route = respx_mock.post(url).mock(side_effect=handle_change_status)
    encoded_route = respx_mock.post(encoded_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    draft_route = respx_mock.post(draft_url).mock(return_value=httpx.Response(409, json=conflict))
    missing_route = respx_mock.post(missing_url).mock(
        return_value=httpx.Response(404, json=missing)
    )

    assert type(client.posts).__name__ == ("AsyncPosts" if mode == "async" else "Posts")
    assert client.posts is client.posts
    for invalid_id in (None, "", " ", ".", ".."):
        message = "id is required" if invalid_id in (None, "", " ") else "id is invalid"
        with pytest.raises(ValueError, match=f"^{message}$"):
            run(client.posts.change_status(invalid_id, change_body))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(client.posts.change_status(8, "bad"))
    assert len(respx_mock.calls) == 0

    with pytest.raises(UnprocessableEntityError) as encoded_info:
        run(client.posts.change_status("p/1 +@.v1", change_body))
    error = encoded_info.value
    assert error.status == 422
    assert error.code == "invalid_record"
    assert error.message == "Invalid Feedback parameters"
    assert error.errors == invalid["errors"]
    assert (
        encoded_route.calls[0].request.url.raw_path == b"/posts/p%2F1%20%2B%40%2Ev1/change_status"
    )
    _expect_json(encoded_route.calls[0].request, change_body)

    for payload in invalid_bodies:
        with pytest.raises(UnprocessableEntityError) as invalid_info:
            run(client.posts.change_status(8, payload))
        error = invalid_info.value
        assert error.status == 422
        assert error.code == "invalid_record"
        assert error.message == "Invalid Feedback parameters"
        assert error.errors == invalid["errors"]

    for payload in conflict_bodies:
        with pytest.raises(ApiError) as conflict_info:
            run(retrying.posts.change_status(8, payload))
        error = conflict_info.value
        assert type(error) is ApiError
        assert error.status == 409
        assert error.code == "not_valid"
        assert error.message == "Feedback changed or already exists"
        assert error.errors == conflict["errors"]
        assert "tok" not in str(error)
        assert "tok" not in repr(error)

    with pytest.raises(ApiError) as draft_info:
        run(client.posts.change_status(7, draft_body))
    error = draft_info.value
    assert type(error) is ApiError
    assert error.status == 409
    assert error.code == "not_valid"
    assert error.message == "Feedback changed or already exists"
    assert error.errors == conflict["errors"]

    with pytest.raises(NotFoundError) as missing_info:
        run(client.posts.change_status(99, change_body))
    error = missing_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Post"
    assert error.errors == missing["errors"]

    with pytest.raises(PermissionError) as readonly_info:
        run(readonly.posts.change_status(8, permission_body))
    error = readonly_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "This API key is read only"
    assert "sk-gist-read-only" not in str(error)
    assert "sk-gist-read-only" not in repr(error)

    with pytest.raises(PermissionError) as oauth_info:
        run(oauth.posts.change_status(8, permission_body))
    error = oauth_info.value
    assert error.status == 403
    assert error.code == "action_forbidden"
    assert error.message == "Feedback access denied"
    assert "oauth-no-publish" not in str(error)
    assert "oauth-no-publish" not in repr(error)

    assert run(retrying.posts.change_status(8, retry_body)) == CHANGED_POST

    with pytest.raises(ServerError) as unavailable_info:
        run(retrying.posts.change_status(8, fail_body))
    error = unavailable_info.value
    assert error.status == 503
    assert error.message == "Unavailable"

    with pytest.raises(ConnectionError) as timeout_info:
        run(retrying.posts.change_status(8, timeout_body))
    error = timeout_info.value
    assert error.cause is timeout
    assert str(error) == "read timeout: timed out"

    _assert_no_tokens(
        [client, retrying, readonly, oauth],
        ("tok", "sk-gist-read-only", "oauth-no-publish"),
    )
    assert len(route.calls) == 14
    assert len(encoded_route.calls) == 1
    assert len(draft_route.calls) == 1
    assert len(missing_route.calls) == 1
    expected_payloads = [
        *invalid_bodies,
        stale_review_body,
        stale_version_body,
        mismatch_body,
        permission_body,
        permission_body,
        retry_body,
        retry_body,
        fail_body,
        timeout_body,
    ]
    expected_tokens = [
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "tok",
        "sk-gist-read-only",
        "oauth-no-publish",
        "tok",
        "tok",
        "tok",
        "tok",
    ]
    assert [json.loads(call.request.content) for call in route.calls] == expected_payloads
    assert [call.request.headers["authorization"] for call in route.calls] == [
        f"Bearer {token}" for token in expected_tokens
    ]
    for call in route.calls:
        assert call.request.method == "POST"
        assert str(call.request.url) == url
        assert call.request.headers["content-type"] == "application/json"
    _expect_json(draft_route.calls[0].request, draft_body)
    assert len(pauses) == 1
    assert pauses[0] > 0
    assert len(respx_mock.calls) == 17
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all(
        call.request.url.path.split("/")[-1] not in {"preview", "publish", "unpublish"}
        for call in respx_mock.calls
    )
    assert all(
        call.request.url.path.split("/")[-1] != "status_preview" for call in respx_mock.calls
    )
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)
