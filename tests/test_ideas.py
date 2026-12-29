from __future__ import annotations

import copy
import json
from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import (
    ApiError,
    AsyncList,
    AuthenticationError,
    ConnectionError,
    List,
    NotFoundError,
    PermissionError,
    ServerError,
    UnprocessableEntityError,
)

IDEA = {
    "id": 42,
    "title": "Export reports as CSV",
    "description": "Download the filtered report.",
    "status": "open",
    "created_at": "2026-12-01T09:00:00.000Z",
    "updated_at": "2026-12-01T09:00:00.000Z",
}
PREVIEW = {
    "topic_id": 42,
    "idea": "open",
    "next_idea": "in_progress",
    "post": "planned",
    "next_post": "planned",
    "state": "published",
    "live_title": "Export reports as CSV",
    "can_update_both": True,
    "notification": "none",
    "review": "review-token-42",
    "stops_release": False,
    "shared_release": False,
}


@pytest.fixture
def ideas(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").ideas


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


@pytest.mark.case("RES-363")
@pytest.mark.operation("ideas.list")
def test_ideas_list_sends_filters_and_paging_and_returns_an_ideas_list(
    mode: str,
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas?q=export+report&status=open&page=2&per_page=20"
    page_metadata = {"first": url, "last": url}
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(
            200,
            json={"ideas": [IDEA], "total_count": 1, "pages": page_metadata},
        )
    )

    page = run(ideas.list(q="export report", status="open", page=2, per_page=20))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [IDEA]
    assert page.pages == page_metadata
    assert page.has_next_page is False
    assert run(page.next_page()) is None
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-364")
@pytest.mark.operation("ideas.list")
def test_ideas_list_retains_filters_across_next_page_and_stops_at_blank_ideas_page(
    mode: str,
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    first_url = "https://api.getgist.com/ideas?q=export+report&status=open&page=1&per_page=1"
    next_url = "https://api.getgist.com/ideas?q=export+report&status=open&page=2&per_page=1"
    first_route = respx_mock.get(first_url).mock(
        return_value=httpx.Response(
            200,
            json={
                "ideas": [IDEA],
                "total_count": 1,
                "pages": {"first": first_url, "next": next_url},
            },
        )
    )
    second_route = respx_mock.get(next_url).mock(
        return_value=httpx.Response(
            200,
            json={"ideas": [], "total_count": 1, "pages": {}},
        )
    )

    first_page = run(ideas.list(q="export report", status="open", page=1, per_page=1))

    assert first_page.to_list() == [IDEA]
    assert first_page.pages == {"first": first_url, "next": next_url}
    assert first_page.has_next_page is True
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 0

    last_page = run(first_page.next_page())

    assert isinstance(last_page, List if mode == "sync" else AsyncList)
    assert last_page.to_list() == []
    assert len(last_page) == 0
    assert last_page.pages == {}
    assert last_page.has_next_page is False
    assert run(last_page.next_page()) is None
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 1
    assert str(second_route.calls[0].request.url) == next_url
    assert second_route.calls[0].request.headers["authorization"] == "Bearer tok"


@pytest.mark.case("RES-365")
@pytest.mark.operation("ideas.find")
def test_ideas_find_fetches_an_idea_by_id_and_unwraps_idea_envelope(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/ideas/42").mock(
        return_value=httpx.Response(200, json={"idea": IDEA, "extra": "ignored"})
    )

    result = run(ideas.find(42))

    assert result == IDEA
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers


@pytest.mark.case("RES-366")
@pytest.mark.operation("ideas.find")
def test_ideas_find_keeps_idea_id_42_separate_from_linked_post_id_7(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    idea_url = "https://api.getgist.com/ideas/42"
    post_id_url = "https://api.getgist.com/ideas/7"
    errors = {
        "errors": [
            {
                "code": "not_found",
                "field": "id",
                "value": "7",
                "message": "Couldn't find Idea",
            }
        ]
    }
    idea_route = respx_mock.get(idea_url).mock(
        return_value=httpx.Response(200, json={"idea": IDEA})
    )
    post_id_route = respx_mock.get(post_id_url).mock(return_value=httpx.Response(404, json=errors))

    assert run(ideas.find(42)) == IDEA
    with pytest.raises(NotFoundError) as exc_info:
        run(ideas.find(7))

    error = exc_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Idea"
    assert error.errors == errors["errors"]
    assert len(idea_route.calls) == 1
    assert len(post_id_route.calls) == 1
    assert all("/posts/" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.case("RES-367")
@pytest.mark.operation("ideas.create")
def test_ideas_create_posts_flat_idea_attributes_and_unwraps_idea_envelope(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    payload = {
        "title": "Export reports as CSV",
        "description": "Download the filtered report.",
    }
    route = respx_mock.post("https://api.getgist.com/ideas").mock(
        return_value=httpx.Response(200, json={"idea": IDEA})
    )

    result = run(
        ideas.create(
            title="Export reports as CSV",
            description="Download the filtered report.",
        )
    )

    assert result == IDEA
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)


@pytest.mark.case("RES-368")
@pytest.mark.operation("ideas.create")
def test_ideas_create_surfaces_hidden_workspace_404(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas"
    payload = {"title": "Roadmap"}
    error_body = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Idea",
            }
        ]
    }
    route = respx_mock.post(url).mock(return_value=httpx.Response(404, json=error_body))

    with pytest.raises(NotFoundError) as exc_info:
        run(ideas.create(title="Roadmap"))

    error = exc_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert error.message == "Couldn't find Idea"
    assert error.errors == error_body["errors"]
    assert len(route.calls) == 1
    _expect_json(route.calls[0].request, payload)
    assert len(respx_mock.calls) == 1
    assert str(respx_mock.calls[0].request.url) == url


@pytest.mark.case("RES-369")
@pytest.mark.operation("ideas.update")
def test_ideas_update_patches_flat_idea_attributes_and_unwraps_idea_envelope(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    payload = {
        "title": "Export filtered reports as CSV",
        "description": "Download the selected rows.",
    }
    updated = {**IDEA, **payload}
    route = respx_mock.patch("https://api.getgist.com/ideas/42").mock(
        return_value=httpx.Response(200, json={"idea": updated})
    )

    result = run(
        ideas.update(
            42,
            title="Export filtered reports as CSV",
            description="Download the selected rows.",
        )
    )

    assert result == updated
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "PATCH"
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)


@pytest.mark.case("RES-370")
@pytest.mark.operation("ideas.update")
def test_ideas_update_clears_description_with_explicit_null_and_preserves_omission(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42"
    null_payload = {"description": None}
    omitted_payload = {"title": "Export filtered reports as CSV"}
    without_description = {**IDEA, "description": None}
    renamed = {**IDEA, "title": "Export filtered reports as CSV"}
    route = respx_mock.patch(url).mock(
        side_effect=[
            httpx.Response(200, json={"idea": without_description}),
            httpx.Response(200, json={"idea": renamed}),
        ]
    )
    attrs = {"title": "Export filtered reports as CSV"}
    snapshot = copy.deepcopy(attrs)

    null_result = run(ideas.update(42, description=None))
    omitted_result = run(ideas.update(42, attrs))

    assert null_result["description"] is None
    assert omitted_result["description"] == "Download the filtered report."
    assert attrs == snapshot
    assert len(route.calls) == 2
    _expect_json(route.calls[0].request, null_payload)
    _expect_json(route.calls[1].request, omitted_payload)
    assert route.calls[0].request.content == b'{"description":null}'
    assert route.calls[1].request.content == b'{"title":"Export filtered reports as CSV"}'
    assert all(b"version" not in call.request.content for call in route.calls)


@pytest.mark.case("RES-371")
@pytest.mark.operation("ideas.status_preview")
def test_ideas_status_preview_posts_status_and_unwraps_review_preview(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42/status_preview"
    payload = {"status": "in_progress"}
    route = respx_mock.post(url).mock(return_value=httpx.Response(200, json={"preview": PREVIEW}))

    result = run(ideas.status_preview(42, status="in_progress"))

    assert result == PREVIEW
    assert result["review"] == "review-token-42"
    assert result["next_idea"] == "in_progress"
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1
    assert str(respx_mock.calls[0].request.url) == url


@pytest.mark.case("RES-372")
@pytest.mark.operation("ideas.status_preview")
def test_ideas_status_preview_preserves_explicit_false_update_both_without_writing(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42/status_preview"
    attrs = {"status": "in_progress", "update_both": False}
    snapshot = copy.deepcopy(attrs)
    payload = {"status": "in_progress", "update_both": False}
    route = respx_mock.post(url).mock(return_value=httpx.Response(200, json={"preview": PREVIEW}))

    result = run(ideas.status_preview(42, attrs))

    assert result == PREVIEW
    assert result["review"] == "review-token-42"
    assert result["can_update_both"] is True
    assert "version" not in result
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert set(json.loads(request.content)) == {"status", "update_both"}
    assert json.loads(request.content)["update_both"] is False
    assert len(respx_mock.calls) == 1
    assert str(respx_mock.calls[0].request.url) == url
    assert all("/change_status" not in str(call.request.url) for call in respx_mock.calls)
    assert all("/posts" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.case("RES-373")
@pytest.mark.operation("ideas.change_status")
def test_ideas_change_status_applies_caller_approved_review_and_unwraps_idea(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42/change_status"
    payload = {"status": "in_progress", "review": "review-token-42"}
    updated = {
        **IDEA,
        "status": "in_progress",
        "updated_at": "2026-12-29T12:00:00.000Z",
    }
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(200, json={"idea": updated, "extra": "ignored"})
    )

    result = run(ideas.change_status(42, status="in_progress", review="review-token-42"))

    assert result == updated
    assert result["status"] == "in_progress"
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert "version" not in json.loads(request.content)
    assert len(respx_mock.calls) == 1
    assert str(respx_mock.calls[0].request.url) == url


@pytest.mark.case("RES-374")
@pytest.mark.operation("ideas.change_status")
def test_ideas_change_status_rejects_stale_review_with_409_without_refresh_or_resubmit(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok", max_retries=2)
    url = "https://api.getgist.com/ideas/42/change_status"
    payload = {"status": "in_progress", "review": "stale-review-token"}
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
    route = respx_mock.post(url).mock(return_value=httpx.Response(409, json=conflict))

    with pytest.raises(ApiError) as exc_info:
        run(client.ideas.change_status(42, status="in_progress", review="stale-review-token"))

    error = exc_info.value
    assert type(error) is ApiError
    assert error.status == 409
    assert error.code == "not_valid"
    assert error.message == "Feedback changed or already exists"
    assert error.errors == conflict["errors"]
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1
    assert str(respx_mock.calls[0].request.url) == url
    assert all("/status_preview" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.operation("ideas.list")
def test_ideas_resource_is_built_once_without_leaking_credentials(
    mode: str,
    make_client: Callable[..., Any],
) -> None:
    client = make_client(access_token="secret-token")

    reader = client.ideas

    assert type(reader).__name__ == ("AsyncIdeas" if mode == "async" else "Ideas")
    assert reader is client.ideas
    assert "secret-token" not in repr(reader)
    assert "secret-token" not in repr(client)


@pytest.mark.operation("ideas.find")
@pytest.mark.operation("ideas.create")
@pytest.mark.operation("ideas.update")
@pytest.mark.operation("ideas.status_preview")
@pytest.mark.operation("ideas.change_status")
def test_ideas_rejects_invalid_ids_and_non_mapping_attrs_before_io(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    def calls(value: Any) -> tuple[Callable[[], Any], ...]:
        return (
            lambda: ideas.find(value),
            lambda: ideas.update(value, title="Changed"),
            lambda: ideas.status_preview(value, status="planned"),
            lambda: ideas.change_status(value, status="planned", review="review"),
        )

    for value in (None, "", "   "):
        for call in calls(value):
            with pytest.raises(ValueError, match="^id is required$"):
                run(call())
    for value in (".", ".."):
        for call in calls(value):
            with pytest.raises(ValueError, match="^id is invalid$"):
                run(call())
    for call in calls(True):
        with pytest.raises(TypeError, match="^id must be a string or integer$"):
            run(call())
    for method in (
        lambda: ideas.create("bad"),
        lambda: ideas.update(42, "bad"),
        lambda: ideas.status_preview(42, "bad"),
        lambda: ideas.change_status(42, "bad"),
    ):
        with pytest.raises(TypeError, match="^attributes must be a mapping$"):
            run(method())

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("ideas.create")
@pytest.mark.operation("ideas.update")
@pytest.mark.operation("ideas.status_preview")
@pytest.mark.operation("ideas.change_status")
def test_ideas_merges_attribute_maps_with_keywords_winning_and_inputs_unchanged(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    create_route = respx_mock.post("https://api.getgist.com/ideas").mock(
        return_value=httpx.Response(200, json={"idea": IDEA})
    )
    update_route = respx_mock.patch("https://api.getgist.com/ideas/42").mock(
        return_value=httpx.Response(200, json={"idea": IDEA})
    )
    preview_route = respx_mock.post("https://api.getgist.com/ideas/42/status_preview").mock(
        return_value=httpx.Response(200, json={"preview": PREVIEW})
    )
    change_route = respx_mock.post("https://api.getgist.com/ideas/42/change_status").mock(
        return_value=httpx.Response(200, json={"idea": IDEA})
    )

    create_attrs = {"title": "Old", "description": "Keep"}
    create_snapshot = copy.deepcopy(create_attrs)
    assert run(ideas.create(create_attrs, title="New")) == IDEA
    _expect_json(create_route.calls[0].request, {"title": "New", "description": "Keep"})
    assert create_attrs == create_snapshot

    update_attrs = {"description": None}
    update_snapshot = copy.deepcopy(update_attrs)
    assert run(ideas.update(42, update_attrs, title="Changed")) == IDEA
    _expect_json(update_route.calls[0].request, {"description": None, "title": "Changed"})
    assert update_attrs == update_snapshot

    preview_attrs = {"update_both": False}
    preview_snapshot = copy.deepcopy(preview_attrs)
    assert run(ideas.status_preview(42, preview_attrs, status="planned")) == PREVIEW
    _expect_json(preview_route.calls[0].request, {"update_both": False, "status": "planned"})
    assert preview_attrs == preview_snapshot

    change_attrs = {"status": "planned", "update_both": False}
    change_snapshot = copy.deepcopy(change_attrs)
    assert run(ideas.change_status(42, change_attrs, review="review-token-42")) == IDEA
    _expect_json(
        change_route.calls[0].request,
        {"status": "planned", "update_both": False, "review": "review-token-42"},
    )
    assert change_attrs == change_snapshot


@pytest.mark.operation("ideas.list")
@pytest.mark.operation("ideas.find")
@pytest.mark.operation("ideas.create")
@pytest.mark.operation("ideas.update")
@pytest.mark.operation("ideas.status_preview")
@pytest.mark.operation("ideas.change_status")
def test_ideas_maps_auth_scope_hidden_workspace_and_validation_errors(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    auth_url = "https://api.getgist.com/ideas?q=private"
    hidden_url = "https://api.getgist.com/ideas?q=hidden"
    create_url = "https://api.getgist.com/ideas"
    update_url = "https://api.getgist.com/ideas/42"
    list_url = "https://api.getgist.com/ideas?status=unknown"
    preview_url = "https://api.getgist.com/ideas/42/status_preview"
    change_url = "https://api.getgist.com/ideas/42/change_status"
    find_url = "https://api.getgist.com/ideas/99"
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    not_found = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Idea",
            }
        ]
    }
    auth_route = respx_mock.get(auth_url).mock(
        return_value=httpx.Response(
            401,
            json={
                "errors": [
                    {
                        "code": "authentication_failed",
                        "message": "Access token is missing in the request",
                    }
                ]
            },
        )
    )
    hidden_route = respx_mock.get(hidden_url).mock(return_value=httpx.Response(404, json=not_found))
    create_route = respx_mock.post(create_url).mock(
        side_effect=[
            httpx.Response(422, json=invalid),
            httpx.Response(403, json=forbidden),
        ]
    )
    update_route = respx_mock.patch(update_url).mock(
        return_value=httpx.Response(403, json=forbidden)
    )
    list_route = respx_mock.get(list_url).mock(return_value=httpx.Response(422, json=invalid))
    preview_route = respx_mock.post(preview_url).mock(
        return_value=httpx.Response(403, json=forbidden)
    )
    read_only = {"errors": [{"code": "action_forbidden", "message": "This API key is read only"}]}
    change_route = respx_mock.post(change_url).mock(
        return_value=httpx.Response(403, json=read_only)
    )
    find_route = respx_mock.get(find_url).mock(return_value=httpx.Response(404, json=not_found))

    with pytest.raises(AuthenticationError) as auth_info:
        run(ideas.list(q="private"))
    assert auth_info.value.status == 401
    assert auth_info.value.code == "authentication_failed"
    assert auth_info.value.message == "Access token is missing in the request"

    with pytest.raises(NotFoundError) as hidden_info:
        run(ideas.list(q="hidden"))
    assert hidden_info.value.status == 404
    assert hidden_info.value.code == "not_found"
    assert hidden_info.value.message == "Couldn't find Idea"

    with pytest.raises(UnprocessableEntityError) as create_invalid_info:
        run(ideas.create(title=""))
    assert create_invalid_info.value.status == 422
    assert create_invalid_info.value.code == "invalid_record"
    assert create_invalid_info.value.message == "Invalid Feedback parameters"

    with pytest.raises(PermissionError) as create_forbidden_info:
        run(ideas.create(title="Denied"))
    assert create_forbidden_info.value.status == 403
    assert create_forbidden_info.value.code == "action_forbidden"
    assert create_forbidden_info.value.message == "Feedback access denied"

    with pytest.raises(PermissionError) as update_info:
        run(ideas.update(42, title="Denied"))
    assert update_info.value.status == 403
    assert update_info.value.code == "action_forbidden"
    assert update_info.value.message == "Feedback access denied"

    with pytest.raises(UnprocessableEntityError) as list_info:
        run(ideas.list(status="unknown"))
    assert list_info.value.status == 422
    assert list_info.value.code == "invalid_record"
    assert list_info.value.message == "Invalid Feedback parameters"

    with pytest.raises(PermissionError) as preview_info:
        run(ideas.status_preview(42, status="planned"))
    assert preview_info.value.status == 403
    assert preview_info.value.code == "action_forbidden"
    assert preview_info.value.message == "Feedback access denied"

    with pytest.raises(PermissionError) as change_info:
        run(ideas.change_status(42, status="planned"))
    assert change_info.value.status == 403
    assert change_info.value.code == "action_forbidden"
    assert change_info.value.message == "This API key is read only"

    with pytest.raises(NotFoundError) as find_info:
        run(ideas.find(99))
    assert find_info.value.status == 404
    assert find_info.value.code == "not_found"
    assert find_info.value.message == "Couldn't find Idea"

    for route in (
        auth_route,
        hidden_route,
        update_route,
        list_route,
        preview_route,
        change_route,
        find_route,
    ):
        assert len(route.calls) == 1
    assert len(create_route.calls) == 2
    _expect_json(create_route.calls[0].request, {"title": ""})
    _expect_json(create_route.calls[1].request, {"title": "Denied"})


@pytest.mark.operation("ideas.status_preview")
@pytest.mark.operation("ideas.change_status")
@pytest.mark.operation("ideas.update")
def test_ideas_requires_explicit_caller_approval_between_preview_and_change(
    run: Callable[[Any], Any],
    ideas: Any,
    respx_mock: respx.MockRouter,
) -> None:
    preview_url = "https://api.getgist.com/ideas/42/status_preview"
    change_url = "https://api.getgist.com/ideas/42/change_status"
    update_url = "https://api.getgist.com/ideas/42"
    planned_preview = {**PREVIEW, "next_idea": "planned"}
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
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
    preview_route = respx_mock.post(preview_url).mock(
        side_effect=[
            httpx.Response(200, json={"preview": planned_preview}),
            httpx.Response(409, json=conflict),
        ]
    )
    change_route = respx_mock.post(change_url).mock(
        side_effect=[
            httpx.Response(422, json=invalid),
            httpx.Response(200, json={"idea": {**IDEA, "status": "planned"}}),
        ]
    )
    update_route = respx_mock.patch(update_url).mock(return_value=httpx.Response(422, json=invalid))

    reviewed = run(ideas.status_preview(42, status="planned"))
    assert reviewed["review"] == "review-token-42"

    with pytest.raises(ApiError) as conflict_info:
        run(ideas.status_preview(42, status="planned", update_both=True))
    conflict_error = conflict_info.value
    assert type(conflict_error) is ApiError
    assert conflict_error.status == 409
    assert conflict_error.code == "not_valid"
    assert conflict_error.message == "Feedback changed or already exists"

    with pytest.raises(UnprocessableEntityError) as missing_review_info:
        run(ideas.change_status(42, status="planned"))
    assert missing_review_info.value.status == 422
    assert missing_review_info.value.code == "invalid_record"
    assert missing_review_info.value.message == "Invalid Feedback parameters"

    changed = run(ideas.change_status(42, status="planned", review=reviewed["review"]))
    assert changed["status"] == "planned"

    with pytest.raises(UnprocessableEntityError):
        run(ideas.update(42, title="Changed", status="shipped"))

    assert len(preview_route.calls) == 2
    _expect_json(preview_route.calls[0].request, {"status": "planned"})
    _expect_json(preview_route.calls[1].request, {"status": "planned", "update_both": True})
    assert len(change_route.calls) == 2
    _expect_json(change_route.calls[0].request, {"status": "planned"})
    _expect_json(
        change_route.calls[1].request,
        {"status": "planned", "review": "review-token-42"},
    )
    assert len(update_route.calls) == 1
    _expect_json(update_route.calls[0].request, {"title": "Changed", "status": "shipped"})


@pytest.mark.operation("ideas.list")
@pytest.mark.operation("ideas.create")
@pytest.mark.operation("ideas.update")
@pytest.mark.operation("ideas.status_preview")
@pytest.mark.operation("ideas.change_status")
def test_ideas_retries_429_and_transient_gets_without_replaying_ambiguous_writes(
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
    ideas = client.ideas
    list_url = "https://api.getgist.com/ideas?q=retry"
    create_url = "https://api.getgist.com/ideas"
    update_url = "https://api.getgist.com/ideas/42"
    preview_url = "https://api.getgist.com/ideas/42/status_preview"
    change_url = "https://api.getgist.com/ideas/42/change_status"
    create_payload = {"title": "Retry"}
    unavailable = {"status": "error", "errors": "Unavailable"}
    list_route = respx_mock.get(list_url).mock(
        side_effect=[
            httpx.Response(503, json=unavailable),
            httpx.Response(
                200,
                json={"ideas": [], "total_count": 0, "pages": {}},
            ),
        ]
    )
    create_route = respx_mock.post(create_url).mock(
        side_effect=[
            httpx.Response(429, json={"message": "Too many requests"}),
            httpx.Response(200, json={"idea": IDEA}),
        ]
    )
    update_route = respx_mock.patch(update_url).mock(
        return_value=httpx.Response(503, json=unavailable)
    )
    preview_route = respx_mock.post(preview_url).mock(
        return_value=httpx.Response(503, json=unavailable)
    )
    change_timeout = httpx.ReadTimeout("timed out")
    change_route = respx_mock.post(change_url).mock(side_effect=change_timeout)

    assert run(ideas.list(q="retry")).to_list() == []
    assert run(ideas.create(title="Retry")) == IDEA
    with pytest.raises(ServerError) as update_info:
        run(ideas.update(42, title="Lost"))
    assert update_info.value.status == 503
    assert update_info.value.message == "Unavailable"
    with pytest.raises(ServerError) as preview_info:
        run(ideas.status_preview(42, status="planned"))
    assert preview_info.value.status == 503
    assert preview_info.value.message == "Unavailable"
    with pytest.raises(ConnectionError) as change_info:
        run(ideas.change_status(42, status="planned", review="lost-review"))
    assert change_info.value.cause is change_timeout

    assert len(list_route.calls) == 2
    assert len(create_route.calls) == 2
    assert len(update_route.calls) == 1
    assert len(preview_route.calls) == 1
    assert len(change_route.calls) == 1
    for call in create_route.calls:
        _expect_json(call.request, create_payload)
    _expect_json(update_route.calls[0].request, {"title": "Lost"})
    _expect_json(preview_route.calls[0].request, {"status": "planned"})
    _expect_json(change_route.calls[0].request, {"status": "planned", "review": "lost-review"})
    assert len(pauses) == 2
    assert all(seconds > 0 for seconds in pauses)
