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
    AuthenticationError,
    ConnectionError,
    NotFoundError,
    PermissionError,
    ServerError,
    UnprocessableEntityError,
)

LINEAR_ISSUE = {
    "id": 7,
    "provider": "linear",
    "identifier": "ENG-7",
    "title": "Export reports",
    "url": "https://linear.app/acme/issue/ENG-7",
    "state": "In Progress",
    "state_type": "started",
    "sync": False,
    "updated_at": "2026-12-01T09:00:00.000Z",
}
EXTERNAL_ISSUE = {
    **LINEAR_ISSUE,
    "id": 8,
    "provider": "app-27",
    "external_id": "ext-7",
    "identifier": "ENG-7",
    "url": "https://issues.example/E-7",
}
GITHUB_ISSUE = {
    **LINEAR_ISSUE,
    "id": 9,
    "provider": "github",
    "identifier": "acme/widgets#8",
    "url": "https://github.com/acme/widgets/issues/8",
}
JIRA_ISSUE = {
    **LINEAR_ISSUE,
    "id": 10,
    "provider": "jira",
    "identifier": "ENG-7",
    "url": "https://acme.atlassian.net/browse/ENG-7",
}
PROVIDER_SUMMARY = {
    "provider": "app-27",
    "name": "Acme Issues",
    "revision": "r1",
    "states": ["open", "started"],
    "enabled": True,
    "mapping": {},
}
GITHUB_DESTINATION = {
    "repository": "acme/widgets",
    "repository_id": "33",
    "visibility": "private",
}
JIRA_DESTINATION = {
    "site_id": "site-1",
    "project_id": "100",
    "project_name": "ENG",
    "issue_type_id": "10001",
    "issue_type_name": "Task",
    "create_enabled": True,
    "required_fields": [],
    "revision": "jira-r1",
}
UPDATED_LIST = {
    "issues": [LINEAR_ISSUE, EXTERNAL_ISSUE, GITHUB_ISSUE, JIRA_ISSUE],
    "providers": [PROVIDER_SUMMARY],
    "github_destination": GITHUB_DESTINATION,
    "jira_destination": JIRA_DESTINATION,
    "extra": "kept",
}
ISSUE_EVENT = {
    "delivery_id": "123e4567-e89b-12d3-a456-426614174000",
    "timestamp": 1800000000,
    "external_id": "ext-7",
    "state_type": "completed",
}


@pytest.fixture
def idea_issues(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").idea_issues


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


@pytest.mark.case("RES-375")
@pytest.mark.operation("idea_issues.list")
def test_idea_issues_list_fetches_whole_issues_body_without_paging_or_unwrapping(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42/issues"
    body = {"issues": [LINEAR_ISSUE]}
    route = respx_mock.get(url).mock(return_value=httpx.Response(200, json=body))

    result = run(idea_issues.list(42))

    assert result == body
    assert isinstance(result, dict)
    assert not hasattr(result, "next_page")
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 1


@pytest.mark.case("RES-376")
@pytest.mark.operation("idea_issues.list")
def test_idea_issues_list_preserves_providers_and_destinations_metadata_alongside_issues(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42/issues"
    route = respx_mock.get(url).mock(return_value=httpx.Response(200, json=UPDATED_LIST))

    result = run(idea_issues.list(42))

    assert result == UPDATED_LIST
    assert result["providers"] == [PROVIDER_SUMMARY]
    assert result["github_destination"] == GITHUB_DESTINATION
    assert result["jira_destination"] == JIRA_DESTINATION
    assert result["extra"] == "kept"
    assert isinstance(result, dict)
    assert not hasattr(result, "next_page")
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "GET"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 1


@pytest.mark.case("RES-377")
@pytest.mark.operation("idea_issues.search")
def test_idea_issues_search_posts_provider_and_query_and_returns_whole_issues_body(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42/issues/search"
    payload = {"provider": "app-27", "query": "Export report"}
    issue = {
        "external_id": "ext-7",
        "identifier": "ENG-7",
        "title": "Export report",
        "url": "https://issues.example/E-7",
        "state": "Open",
        "state_type": "open",
    }
    body = {"issues": [issue]}
    route = respx_mock.post(url).mock(return_value=httpx.Response(200, json=body))

    result = run(idea_issues.search(42, provider="app-27", query="Export report"))

    assert result == body
    assert isinstance(result, dict)
    assert not hasattr(result, "next_page")
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert "?" not in str(request.url)
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1


@pytest.mark.case("RES-378")
@pytest.mark.operation("idea_issues.search")
def test_idea_issues_search_works_with_read_only_key_as_single_post_and_never_paginates(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="sk-gist-read-only")
    url = "https://api.getgist.com/ideas/42/issues/search"
    attrs = {"provider": "app-27", "query": "Export"}
    snapshot = copy.deepcopy(attrs)
    payload = {"provider": "app-27", "query": "Export"}
    second_issue = {
        **EXTERNAL_ISSUE,
        "id": 12,
        "external_id": "ext-12",
        "identifier": "ENG-12",
    }
    body = {
        "issues": [EXTERNAL_ISSUE, second_issue],
        "providers": [PROVIDER_SUMMARY],
        "extra": "kept",
    }
    route = respx_mock.post(url).mock(return_value=httpx.Response(200, json=body))

    result = run(client.idea_issues.search(42, attrs))

    assert result == body
    assert [issue["external_id"] for issue in result["issues"]] == ["ext-7", "ext-12"]
    assert isinstance(result, dict)
    assert not hasattr(result, "next_page")
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer sk-gist-read-only"
    _expect_json(request, payload)
    assert set(json.loads(request.content)) == {"provider", "query"}
    assert len(respx_mock.calls) == 1
    assert all(call.request.method == "POST" for call in respx_mock.calls)


@pytest.mark.case("RES-379")
@pytest.mark.operation("idea_issues.create")
def test_idea_issues_create_links_linear_issue_with_one_post_and_returns_whole_updated_list(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42/issues"
    payload = {"identifier": "ENG-7"}
    body = {
        "issues": [LINEAR_ISSUE],
        "jira_destination": {"revision": "jira-r1", "required_fields": []},
    }
    route = respx_mock.post(url).mock(return_value=httpx.Response(200, json=body))

    result = run(idea_issues.create(42, identifier="ENG-7"))

    assert result == body
    assert result["jira_destination"] == {"revision": "jira-r1", "required_fields": []}
    assert isinstance(result, dict)
    assert not hasattr(result, "next_page")
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert "?" not in str(request.url)
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert json.loads(request.content) == {"identifier": "ENG-7"}
    assert len(respx_mock.calls) == 1


@pytest.mark.case("RES-380")
@pytest.mark.operation("idea_issues.create")
def test_idea_issues_create_links_and_creates_across_providers_and_surfaces_conflicts(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok", max_retries=2)
    idea_issues = client.idea_issues
    retrying = make_client(access_token="tok", max_retries=2)
    url = "https://api.getgist.com/ideas/42/issues"
    conflict = {
        "errors": [
            {
                "code": "not_valid",
                "field": "issue",
                "value": None,
                "message": "Check the linked issues and request ID",
            }
        ]
    }
    route = respx_mock.post(url).mock(
        side_effect=[httpx.Response(200, json=UPDATED_LIST) for _ in range(7)]
        + [httpx.Response(409, json=conflict), httpx.Response(409, json=conflict)]
    )

    linear_payload = {
        "title": "Export reports",
        "request_id": "create-1",
        "confirm": True,
        "destination": "linear-destination-v1",
        "projects_developer_app_id": 9,
    }
    linear_attrs = {
        "title": "Export reports",
        "request_id": "create-1",
        "confirm": True,
        "destination": "linear-destination-v1",
        "projects_developer_app_id": 9,
    }
    linear_snapshot = copy.deepcopy(linear_attrs)
    assert run(idea_issues.create(42, linear_attrs)) == UPDATED_LIST
    assert linear_attrs == linear_snapshot

    github_link_payload = {
        "provider": "github",
        "identifier": "#8",
        "github_revision": "gh-r1",
    }
    github_link = run(
        idea_issues.create(42, provider="github", identifier="#8", github_revision="gh-r1")
    )
    assert github_link == UPDATED_LIST
    destination = github_link["github_destination"]
    assert destination == GITHUB_DESTINATION

    github_create_payload = {
        "provider": "github",
        "title": "Export reports",
        "request_id": "gh-1",
        "confirm": True,
        "repository": destination["repository"],
        "repository_id": destination["repository_id"],
        "visibility": destination["visibility"],
    }
    assert (
        run(
            idea_issues.create(
                42,
                provider="github",
                title="Export reports",
                request_id="gh-1",
                confirm=True,
                repository=destination["repository"],
                repository_id=destination["repository_id"],
                visibility=destination["visibility"],
            )
        )
        == UPDATED_LIST
    )
    assert github_link["github_destination"] == GITHUB_DESTINATION

    jira_link_payload = {
        "provider": "jira",
        "identifier": "ENG-7",
        "jira_revision": "jira-r1",
        "confirm": True,
    }
    assert (
        run(
            idea_issues.create(
                42, provider="jira", identifier="ENG-7", jira_revision="jira-r1", confirm=True
            )
        )
        == UPDATED_LIST
    )

    jira_fields = {"priority": "3", "customfield_1": 2.5}
    jira_fields_snapshot = copy.deepcopy(jira_fields)
    jira_create_payload = {
        "provider": "jira",
        "title": "Export reports",
        "request_id": "jira-1",
        "confirm": True,
        "jira_revision": "jira-r1",
        "fields": jira_fields,
    }
    assert (
        run(
            idea_issues.create(
                42,
                provider="jira",
                title="Export reports",
                request_id="jira-1",
                confirm=True,
                jira_revision="jira-r1",
                fields=jira_fields,
            )
        )
        == UPDATED_LIST
    )
    assert jira_fields == jira_fields_snapshot

    external_link_payload = {
        "provider": "app-27",
        "provider_revision": "r1",
        "identifier": "stable-id",
        "confirm": True,
    }
    assert (
        run(
            idea_issues.create(
                42,
                provider="app-27",
                provider_revision="r1",
                identifier="stable-id",
                confirm=True,
            )
        )
        == UPDATED_LIST
    )

    external_create_payload = {
        "provider": "app-27",
        "provider_revision": "r1",
        "title": "Export reports",
        "request_id": "app-1",
        "confirm": True,
    }
    assert (
        run(
            idea_issues.create(
                42,
                provider="app-27",
                provider_revision="r1",
                title="Export reports",
                request_id="app-1",
                confirm=True,
            )
        )
        == UPDATED_LIST
    )

    stale_payload = {
        "provider": "jira",
        "title": "Export reports",
        "request_id": "jira-2",
        "confirm": True,
        "jira_revision": "jira-stale",
        "fields": {},
    }
    stale_attrs = {
        "provider": "jira",
        "title": "Export reports",
        "request_id": "jira-2",
        "confirm": True,
        "jira_revision": "jira-stale",
        "fields": {},
    }
    stale_snapshot = copy.deepcopy(stale_attrs)
    reused_payload = {
        "provider": "app-27",
        "provider_revision": "r1",
        "title": "Different title",
        "request_id": "app-1",
        "confirm": True,
    }
    reused_attrs = {
        "provider": "app-27",
        "provider_revision": "r1",
        "title": "Different title",
        "request_id": "app-1",
        "confirm": True,
    }
    reused_snapshot = copy.deepcopy(reused_attrs)

    with pytest.raises(ApiError) as stale_info:
        run(retrying.idea_issues.create(42, stale_attrs))
    stale_error = stale_info.value
    assert type(stale_error) is ApiError
    assert stale_error.status == 409
    assert stale_error.code == "not_valid"
    assert stale_error.message == "Check the linked issues and request ID"
    assert stale_error.errors == conflict["errors"]
    assert stale_attrs == stale_snapshot

    with pytest.raises(ApiError) as reused_info:
        run(retrying.idea_issues.create(42, reused_attrs))
    reused_error = reused_info.value
    assert type(reused_error) is ApiError
    assert reused_error.status == 409
    assert reused_error.code == "not_valid"
    assert reused_error.message == "Check the linked issues and request ID"
    assert reused_error.errors == conflict["errors"]
    assert reused_attrs == reused_snapshot

    payloads = [
        linear_payload,
        github_link_payload,
        github_create_payload,
        jira_link_payload,
        jira_create_payload,
        external_link_payload,
        external_create_payload,
        stale_payload,
        reused_payload,
    ]
    assert len(route.calls) == len(payloads)
    for call, payload in zip(route.calls, payloads, strict=True):
        request = call.request
        assert request.method == "POST"
        assert str(request.url) == url
        assert "?" not in str(request.url)
        assert request.headers["authorization"] == "Bearer tok"
        _expect_json(request, payload)
    jira_body = json.loads(route.calls[4].request.content)
    assert jira_body["fields"] == {"priority": "3", "customfield_1": 2.5}
    assert isinstance(jira_body["fields"]["priority"], str)
    assert isinstance(jira_body["fields"]["customfield_1"], float)
    linear_body = json.loads(route.calls[0].request.content)
    assert set(linear_body) == {
        "title",
        "request_id",
        "confirm",
        "destination",
        "projects_developer_app_id",
    }
    assert linear_body["projects_developer_app_id"] == 9
    assert linear_body["confirm"] is True
    assert len(respx_mock.calls) == 9
    assert all(call.request.method == "POST" for call in respx_mock.calls)
    assert all("?" not in str(call.request.url) for call in respx_mock.calls)


@pytest.mark.operation("idea_issues.list")
def test_idea_issues_resource_is_built_once_without_leaking_credentials(
    mode: str,
    make_client: Callable[..., Any],
) -> None:
    client = make_client(access_token="secret-token")

    reader = client.idea_issues

    assert type(reader).__name__ == ("AsyncIdeaIssues" if mode == "async" else "IdeaIssues")
    assert reader is client.idea_issues
    assert "secret-token" not in repr(reader)
    assert "secret-token" not in repr(client)


@pytest.mark.operation("idea_issues.list")
@pytest.mark.operation("idea_issues.search")
@pytest.mark.operation("idea_issues.create")
def test_idea_issues_rejects_invalid_ids_and_non_mapping_attrs_before_io(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    def calls(value: Any) -> tuple[Callable[[], Any], ...]:
        return (
            lambda: idea_issues.list(value),
            lambda: idea_issues.search(value, provider="app-27", query="Export"),
            lambda: idea_issues.create(value, identifier="ENG-7"),
        )

    for value in (None, "", "   "):
        for call in calls(value):
            with pytest.raises(ValueError, match="^idea_id is required$"):
                run(call())
    for value in (".", ".."):
        for call in calls(value):
            with pytest.raises(ValueError, match="^idea_id is invalid$"):
                run(call())
    for value in (True, 1.5, []):
        for call in calls(value):
            with pytest.raises(TypeError, match="^idea_id must be a string or integer$"):
                run(call())
    for bad in ("bad", ["bad"], 42):
        with pytest.raises(TypeError, match="^attributes must be a mapping$"):
            run(idea_issues.search(42, bad))
        with pytest.raises(TypeError, match="^attributes must be a mapping$"):
            run(idea_issues.create(42, bad))

    assert len(respx_mock.calls) == 0


@pytest.mark.operation("idea_issues.list")
def test_idea_issues_percent_encodes_idea_id_path_segment_once(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/a%2Fb/issues"
    route = respx_mock.get(url).mock(return_value=httpx.Response(200, json={"issues": []}))

    assert run(idea_issues.list("a/b")) == {"issues": []}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/ideas/a%2Fb/issues"


@pytest.mark.operation("idea_issues.search")
@pytest.mark.operation("idea_issues.create")
def test_idea_issues_merges_attribute_maps_with_keywords_winning_and_inputs_unchanged(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    search_url = "https://api.getgist.com/ideas/42/issues/search"
    create_url = "https://api.getgist.com/ideas/42/issues"
    search_route = respx_mock.post(search_url).mock(
        return_value=httpx.Response(200, json={"issues": []})
    )
    create_route = respx_mock.post(create_url).mock(
        return_value=httpx.Response(200, json={"issues": []})
    )

    search_attrs = {"provider": "app-27", "query": "old"}
    search_snapshot = copy.deepcopy(search_attrs)
    assert run(idea_issues.search(42, search_attrs, query="new")) == {"issues": []}
    _expect_json(search_route.calls[0].request, {"provider": "app-27", "query": "new"})
    assert search_attrs == search_snapshot

    create_attrs = {"identifier": "ENG-7", "request_id": "old"}
    create_snapshot = copy.deepcopy(create_attrs)
    assert run(idea_issues.create(42, create_attrs, request_id="new")) == {"issues": []}
    _expect_json(create_route.calls[0].request, {"identifier": "ENG-7", "request_id": "new"})
    assert create_attrs == create_snapshot


@pytest.mark.operation("idea_issues.list")
@pytest.mark.operation("idea_issues.search")
@pytest.mark.operation("idea_issues.create")
def test_idea_issues_maps_scope_read_only_hidden_workspace_validation_and_provider_errors(
    run: Callable[[Any], Any],
    idea_issues: Any,
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    readonly = make_client(access_token="sk-gist-read-only")
    read_only_url = "https://api.getgist.com/ideas/42/issues"
    oauth_create_url = "https://api.getgist.com/ideas/43/issues"
    oauth_search_url = "https://api.getgist.com/ideas/44/issues/search"
    hidden_url = "https://api.getgist.com/ideas/45/issues"
    invalid_search_url = "https://api.getgist.com/ideas/46/issues/search"
    invalid_create_url = "https://api.getgist.com/ideas/47/issues"
    nested_create_url = "https://api.getgist.com/ideas/48/issues"
    auth_url = "https://api.getgist.com/ideas/49/issues"
    provider_url = "https://api.getgist.com/ideas/50/issues"
    error_200_url = "https://api.getgist.com/ideas/51/issues"
    preserved_url = "https://api.getgist.com/ideas/52/issues"
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    read_only_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    not_found = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Idea_issue",
            }
        ]
    }
    unavailable = {
        "errors": [
            {
                "code": "service_unavailable",
                "message": "The issue provider is temporarily unavailable",
            }
        ]
    }
    confirm_false_payload = {
        "provider": "jira",
        "identifier": "ENG-7",
        "jira_revision": "jira-r1",
        "confirm": False,
    }
    nested_fields = {"team": [1]}
    nested_snapshot = copy.deepcopy(nested_fields)
    nested_payload = {
        "provider": "jira",
        "title": "Export",
        "request_id": "jira-1",
        "confirm": True,
        "jira_revision": "jira-r1",
        "fields": nested_fields,
    }
    read_only_route = respx_mock.post(read_only_url).mock(
        return_value=httpx.Response(403, json=read_only_error)
    )
    oauth_create_route = respx_mock.post(oauth_create_url).mock(
        return_value=httpx.Response(403, json=forbidden)
    )
    oauth_search_route = respx_mock.post(oauth_search_url).mock(
        return_value=httpx.Response(403, json=forbidden)
    )
    hidden_route = respx_mock.get(hidden_url).mock(return_value=httpx.Response(404, json=not_found))
    invalid_search_route = respx_mock.post(invalid_search_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    invalid_create_route = respx_mock.post(invalid_create_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    nested_create_route = respx_mock.post(nested_create_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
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
    provider_route = respx_mock.post(provider_url).mock(
        return_value=httpx.Response(503, json=unavailable)
    )
    error_200_route = respx_mock.get(error_200_url).mock(
        return_value=httpx.Response(
            200, json={"errors": ["Something went wrong. Please try again later."]}
        )
    )
    preserved = {"issues": [], "errors": ["partial note"], "extra": "kept"}
    preserved_route = respx_mock.get(preserved_url).mock(
        return_value=httpx.Response(200, json=preserved)
    )

    with pytest.raises(PermissionError) as read_only_info:
        run(readonly.idea_issues.create(42, identifier="ENG-7"))
    assert read_only_info.value.status == 403
    assert read_only_info.value.code == "action_forbidden"
    assert read_only_info.value.message == "This API key is read only"

    with pytest.raises(PermissionError) as oauth_create_info:
        run(idea_issues.create(43, identifier="ENG-7"))
    assert oauth_create_info.value.status == 403
    assert oauth_create_info.value.code == "action_forbidden"
    assert oauth_create_info.value.message == "Feedback access denied"

    with pytest.raises(PermissionError) as oauth_search_info:
        run(idea_issues.search(44, provider="app-27", query="Export"))
    assert oauth_search_info.value.status == 403
    assert oauth_search_info.value.code == "action_forbidden"
    assert oauth_search_info.value.message == "Feedback access denied"

    with pytest.raises(NotFoundError) as hidden_info:
        run(idea_issues.list(45))
    assert hidden_info.value.status == 404
    assert hidden_info.value.code == "not_found"
    assert hidden_info.value.message == "Couldn't find Idea_issue"

    with pytest.raises(UnprocessableEntityError) as invalid_search_info:
        run(idea_issues.search(46, provider="linear", query="Export"))
    assert invalid_search_info.value.status == 422
    assert invalid_search_info.value.code == "invalid_record"
    assert invalid_search_info.value.message == "Invalid Feedback parameters"

    confirm_false_attrs = {
        "provider": "jira",
        "identifier": "ENG-7",
        "jira_revision": "jira-r1",
        "confirm": False,
    }
    with pytest.raises(UnprocessableEntityError) as invalid_create_info:
        run(idea_issues.create(47, confirm_false_attrs))
    assert invalid_create_info.value.status == 422
    assert invalid_create_info.value.code == "invalid_record"
    assert invalid_create_info.value.message == "Invalid Feedback parameters"
    assert confirm_false_attrs["confirm"] is False

    nested_attrs = {
        "provider": "jira",
        "title": "Export",
        "request_id": "jira-1",
        "confirm": True,
        "jira_revision": "jira-r1",
        "fields": nested_fields,
    }
    with pytest.raises(UnprocessableEntityError) as nested_info:
        run(idea_issues.create(48, nested_attrs))
    assert nested_info.value.status == 422
    assert nested_info.value.message == "Invalid Feedback parameters"
    assert nested_fields == nested_snapshot

    with pytest.raises(AuthenticationError) as auth_info:
        run(idea_issues.list(49))
    assert auth_info.value.status == 401
    assert auth_info.value.code == "authentication_failed"
    assert auth_info.value.message == "Access token is missing in the request"

    with pytest.raises(ServerError) as provider_info:
        run(idea_issues.create(50, identifier="ENG-7"))
    assert provider_info.value.status == 503
    assert provider_info.value.code == "service_unavailable"
    assert provider_info.value.message == "The issue provider is temporarily unavailable"

    with pytest.raises(UnprocessableEntityError) as error_200_info:
        run(idea_issues.list(51))
    assert error_200_info.value.status == 200
    assert error_200_info.value.message == "Something went wrong. Please try again later."

    assert run(idea_issues.list(52)) == preserved

    requests = [
        (read_only_route, {"identifier": "ENG-7"}),
        (oauth_create_route, {"identifier": "ENG-7"}),
        (oauth_search_route, {"provider": "app-27", "query": "Export"}),
        (hidden_route, None),
        (invalid_search_route, {"provider": "linear", "query": "Export"}),
        (invalid_create_route, confirm_false_payload),
        (nested_create_route, nested_payload),
        (auth_route, None),
        (provider_route, {"identifier": "ENG-7"}),
        (error_200_route, None),
        (preserved_route, None),
    ]
    for route, expected_body in requests:
        assert len(route.calls) == 1
        if expected_body is not None:
            _expect_json(route.calls[0].request, expected_body)
    invalid_create_body = json.loads(invalid_create_route.calls[0].request.content)
    assert invalid_create_body["confirm"] is False
    nested_body = json.loads(nested_create_route.calls[0].request.content)
    assert nested_body["fields"] == {"team": [1]}


@pytest.mark.operation("idea_issues.list")
@pytest.mark.operation("idea_issues.search")
@pytest.mark.operation("idea_issues.create")
def test_idea_issues_retries_get_list_and_429_writes_without_replaying_ambiguous_writes(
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
    idea_issues = client.idea_issues
    list_url = "https://api.getgist.com/ideas/42/issues"
    search_url = "https://api.getgist.com/ideas/42/issues/search"
    create_url = "https://api.getgist.com/ideas/42/issues"
    unavailable = {"status": "error", "errors": "Unavailable"}
    list_route = respx_mock.get(list_url).mock(
        side_effect=[
            httpx.Response(503, json=unavailable),
            httpx.Response(200, json={"issues": []}),
        ]
    )
    search_payload = {"provider": "app-27", "query": "lost"}
    search_route = respx_mock.post(search_url).mock(
        return_value=httpx.Response(503, json=unavailable)
    )
    timeout = httpx.ReadTimeout("timed out")
    create_route = respx_mock.post(create_url).mock(
        side_effect=[
            httpx.Response(503, json=unavailable),
            timeout,
            httpx.Response(429, json={"message": "Too many requests"}),
            httpx.Response(200, json={"issues": [LINEAR_ISSUE]}),
        ]
    )

    assert run(idea_issues.list(42)) == {"issues": []}

    with pytest.raises(ServerError) as search_info:
        run(idea_issues.search(42, provider="app-27", query="lost"))
    assert search_info.value.status == 503
    assert search_info.value.message == "Unavailable"

    with pytest.raises(ServerError) as create_info:
        run(idea_issues.create(42, identifier="ENG-7"))
    assert create_info.value.status == 503
    assert create_info.value.message == "Unavailable"

    with pytest.raises(ConnectionError) as timeout_info:
        run(idea_issues.create(42, identifier="ENG-8"))
    assert timeout_info.value.cause is timeout

    assert run(idea_issues.create(42, identifier="ENG-9")) == {"issues": [LINEAR_ISSUE]}

    assert len(list_route.calls) == 2
    assert len(search_route.calls) == 1
    _expect_json(search_route.calls[0].request, search_payload)
    assert len(create_route.calls) == 4
    _expect_json(create_route.calls[0].request, {"identifier": "ENG-7"})
    _expect_json(create_route.calls[1].request, {"identifier": "ENG-8"})
    _expect_json(create_route.calls[2].request, {"identifier": "ENG-9"})
    _expect_json(create_route.calls[3].request, {"identifier": "ENG-9"})
    assert len(pauses) == 2
    assert all(seconds > 0 for seconds in pauses)


@pytest.mark.case("RES-381")
@pytest.mark.operation("idea_issues.update")
def test_idea_issues_update_patches_sync_false_with_confirm_and_returns_whole_list(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42/issues/7"
    payload = {"sync": False, "confirm": True}
    route = respx_mock.patch(url).mock(return_value=httpx.Response(200, json=UPDATED_LIST))

    result = run(idea_issues.update(42, 7, sync=False, confirm=True))

    assert result == UPDATED_LIST
    assert result["providers"] == [PROVIDER_SUMMARY]
    assert result["github_destination"] == GITHUB_DESTINATION
    assert result["jira_destination"] == JIRA_DESTINATION
    assert result["extra"] == "kept"
    assert isinstance(result, dict)
    assert not hasattr(result, "next_page")
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "PATCH"
    assert str(request.url) == url
    assert "?" not in str(request.url)
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    body = json.loads(request.content)
    assert body["sync"] is False
    assert body["confirm"] is True
    assert len(respx_mock.calls) == 1
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-382")
@pytest.mark.operation("idea_issues.update")
def test_idea_issues_update_maps_read_only_and_missing_permission_refusals(
    run: Callable[[Any], Any],
    idea_issues: Any,
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    readonly = make_client(access_token="sk-gist-read-only")
    read_only_url = "https://api.getgist.com/ideas/42/issues/7"
    denied_url = "https://api.getgist.com/ideas/43/issues/7"
    payload = {"sync": True, "confirm": True}
    read_only_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    read_only_route = respx_mock.patch(read_only_url).mock(
        return_value=httpx.Response(403, json=read_only_error)
    )
    denied_route = respx_mock.patch(denied_url).mock(
        return_value=httpx.Response(403, json=forbidden)
    )

    with pytest.raises(PermissionError) as read_only_info:
        run(readonly.idea_issues.update(42, 7, sync=True, confirm=True))
    assert read_only_info.value.status == 403
    assert read_only_info.value.code == "action_forbidden"
    assert read_only_info.value.message == "This API key is read only"
    with pytest.raises(PermissionError) as denied_info:
        run(idea_issues.update(43, 7, sync=True, confirm=True))
    assert denied_info.value.status == 403
    assert denied_info.value.code == "action_forbidden"
    assert denied_info.value.message == "Feedback access denied"
    for route, url, token in (
        (read_only_route, read_only_url, "sk-gist-read-only"),
        (denied_route, denied_url, "tok"),
    ):
        assert len(route.calls) == 1
        request = route.calls[0].request
        assert request.method == "PATCH"
        assert str(request.url) == url
        assert "?" not in str(request.url)
        assert request.headers["authorization"] == f"Bearer {token}"
        _expect_json(request, payload)
    assert len(respx_mock.calls) == 2
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-383")
@pytest.mark.operation("idea_issues.refresh")
def test_idea_issues_refresh_posts_no_attributes_and_returns_whole_updated_list(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42/issues/7/refresh"
    route = respx_mock.post(url).mock(return_value=httpx.Response(200, json=UPDATED_LIST))

    result = run(idea_issues.refresh(42, 7))

    assert result == UPDATED_LIST
    assert result["providers"] == [PROVIDER_SUMMARY]
    assert result["github_destination"] == GITHUB_DESTINATION
    assert result["jira_destination"] == JIRA_DESTINATION
    assert result["extra"] == "kept"
    assert isinstance(result, dict)
    assert not hasattr(result, "next_page")
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert "?" not in str(request.url)
    assert request.headers["authorization"] == "Bearer tok"
    assert request.content == b""
    assert "content-type" not in request.headers
    assert len(respx_mock.calls) == 1
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-384")
@pytest.mark.operation("idea_issues.refresh")
def test_idea_issues_refresh_makes_one_post_and_surfaces_provider_503_without_retry(
    mode: str,
    run: Callable[[Any], Any],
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
    url = "https://api.getgist.com/ideas/42/issues/8/refresh"
    unavailable = {
        "errors": [
            {
                "code": "service_unavailable",
                "message": "The issue provider is temporarily unavailable",
            }
        ]
    }
    route = respx_mock.post(url).mock(return_value=httpx.Response(503, json=unavailable))

    with pytest.raises(ServerError) as provider_info:
        run(retrying.idea_issues.refresh(42, 8))
    assert provider_info.value.status == 503
    assert provider_info.value.code == "service_unavailable"
    assert provider_info.value.message == "The issue provider is temporarily unavailable"
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert request.content == b""
    assert "content-type" not in request.headers
    assert "?" not in str(request.url)
    assert len(respx_mock.calls) == 1
    assert pauses == []
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-385")
@pytest.mark.operation("idea_issues.status_event")
def test_idea_issues_status_event_posts_caller_event_and_returns_whole_accepted_body(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    provider = make_client(access_token="oauth-provider-27")
    url = "https://api.getgist.com/ideas/42/issues/7/status"
    payload = dict(ISSUE_EVENT)
    body = {"accepted": True, "detail": "kept"}
    route = respx_mock.post(url).mock(return_value=httpx.Response(200, json=body))

    result = run(
        provider.idea_issues.status_event(
            42,
            7,
            delivery_id=ISSUE_EVENT["delivery_id"],
            timestamp=ISSUE_EVENT["timestamp"],
            external_id=ISSUE_EVENT["external_id"],
            state_type=ISSUE_EVENT["state_type"],
        )
    )

    assert result == body
    assert result["accepted"] is True
    assert result["detail"] == "kept"
    assert isinstance(result, dict)
    assert not hasattr(result, "next_page")
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert "?" not in str(request.url)
    assert request.headers["authorization"] == "Bearer oauth-provider-27"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-386")
@pytest.mark.operation("idea_issues.status_event")
def test_idea_issues_status_event_preserves_fixed_delivery_and_separates_grants(
    run: Callable[[Any], Any],
    idea_issues: Any,
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    provider = make_client(access_token="oauth-provider-27")
    other = make_client(access_token="oauth-other-app")
    accepted_url = "https://api.getgist.com/ideas/42/issues/7/status"
    workspace_url = "https://api.getgist.com/ideas/43/issues/7/status"
    other_url = "https://api.getgist.com/ideas/44/issues/7/status"
    attrs = dict(ISSUE_EVENT)
    snapshot = copy.deepcopy(attrs)
    payload = dict(ISSUE_EVENT)
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    accepted_route = respx_mock.post(accepted_url).mock(
        return_value=httpx.Response(200, json={"accepted": True})
    )
    workspace_route = respx_mock.post(workspace_url).mock(
        return_value=httpx.Response(403, json=forbidden)
    )
    other_route = respx_mock.post(other_url).mock(return_value=httpx.Response(403, json=forbidden))

    assert run(provider.idea_issues.status_event(42, 7, attrs)) == {"accepted": True}
    assert run(provider.idea_issues.status_event(42, 7, attrs)) == {"accepted": True}
    with pytest.raises(PermissionError) as workspace_info:
        run(idea_issues.status_event(43, 7, attrs))
    assert workspace_info.value.status == 403
    assert workspace_info.value.code == "action_forbidden"
    assert workspace_info.value.message == "Feedback access denied"
    with pytest.raises(PermissionError) as other_info:
        run(other.idea_issues.status_event(44, 7, attrs))
    assert other_info.value.status == 403
    assert other_info.value.code == "action_forbidden"
    assert other_info.value.message == "Feedback access denied"
    assert attrs == snapshot
    assert len(accepted_route.calls) == 2
    for call in accepted_route.calls:
        request = call.request
        assert request.method == "POST"
        assert str(request.url) == accepted_url
        assert "?" not in str(request.url)
        assert request.headers["authorization"] == "Bearer oauth-provider-27"
        _expect_json(request, payload)
    for route, url, token in (
        (workspace_route, workspace_url, "tok"),
        (other_route, other_url, "oauth-other-app"),
    ):
        assert len(route.calls) == 1
        request = route.calls[0].request
        assert request.method == "POST"
        assert str(request.url) == url
        assert "?" not in str(request.url)
        assert request.headers["authorization"] == f"Bearer {token}"
        _expect_json(request, payload)
    assert len(respx_mock.calls) == 4
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-387")
@pytest.mark.operation("idea_issues.unlink")
def test_idea_issues_unlink_sends_confirm_in_delete_json_body_and_returns_whole_list(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42/issues/7"
    payload = {"confirm": True}
    route = respx_mock.delete(url).mock(return_value=httpx.Response(200, json=UPDATED_LIST))

    result = run(idea_issues.unlink(42, 7, confirm=True))

    assert result == UPDATED_LIST
    assert result["providers"] == [PROVIDER_SUMMARY]
    assert result["github_destination"] == GITHUB_DESTINATION
    assert result["jira_destination"] == JIRA_DESTINATION
    assert result["extra"] == "kept"
    assert isinstance(result, dict)
    assert not hasattr(result, "next_page")
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "DELETE"
    assert str(request.url) == url
    assert "?" not in str(request.url)
    assert request.headers["authorization"] == "Bearer tok"
    _expect_json(request, payload)
    assert len(respx_mock.calls) == 1
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.case("RES-388")
@pytest.mark.operation("idea_issues.unlink")
def test_idea_issues_unlink_keeps_confirmation_in_delete_body_and_surfaces_validation(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/ideas/42/issues/8"
    omitted_url = "https://api.getgist.com/ideas/42/issues/9"
    attrs = {"confirm": False}
    snapshot = copy.deepcopy(attrs)
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    route = respx_mock.delete(url).mock(return_value=httpx.Response(422, json=invalid))
    omitted_route = respx_mock.delete(omitted_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )

    with pytest.raises(UnprocessableEntityError) as invalid_info:
        run(idea_issues.unlink(42, 8, attrs))
    assert invalid_info.value.status == 422
    assert invalid_info.value.code == "invalid_record"
    assert invalid_info.value.message == "Invalid Feedback parameters"
    with pytest.raises(UnprocessableEntityError) as omitted_info:
        run(idea_issues.unlink(42, 9))
    assert omitted_info.value.status == 422
    assert omitted_info.value.code == "invalid_record"
    assert omitted_info.value.message == "Invalid Feedback parameters"
    assert attrs == snapshot
    for route_item, expected, expected_url in (
        (route, {"confirm": False}, url),
        (omitted_route, {}, omitted_url),
    ):
        assert len(route_item.calls) == 1
        request = route_item.calls[0].request
        assert request.method == "DELETE"
        assert str(request.url) == expected_url
        assert "?" not in str(request.url)
        assert request.headers["authorization"] == "Bearer tok"
        _expect_json(request, expected)
    assert len(respx_mock.calls) == 2
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.operation("idea_issues.update")
@pytest.mark.operation("idea_issues.refresh")
@pytest.mark.operation("idea_issues.status_event")
@pytest.mark.operation("idea_issues.unlink")
def test_idea_issues_mutations_reject_invalid_ids_and_non_mapping_attrs_before_io(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    event = dict(ISSUE_EVENT)

    def idea_calls(value: Any) -> tuple[Callable[[], Any], ...]:
        return (
            lambda: idea_issues.update(value, 7, sync=False, confirm=True),
            lambda: idea_issues.refresh(value, 7),
            lambda: idea_issues.status_event(value, 7, event),
            lambda: idea_issues.unlink(value, 7, confirm=True),
        )

    def issue_calls(value: Any) -> tuple[Callable[[], Any], ...]:
        return (
            lambda: idea_issues.update(42, value, sync=False, confirm=True),
            lambda: idea_issues.refresh(42, value),
            lambda: idea_issues.status_event(42, value, event),
            lambda: idea_issues.unlink(42, value, confirm=True),
        )

    for value in (None, "", "   "):
        for call in idea_calls(value):
            with pytest.raises(ValueError, match="^idea_id is required$"):
                run(call())
        for call in issue_calls(value):
            with pytest.raises(ValueError, match="^issue_id is required$"):
                run(call())
    for value in (".", ".."):
        for call in idea_calls(value):
            with pytest.raises(ValueError, match="^idea_id is invalid$"):
                run(call())
        for call in issue_calls(value):
            with pytest.raises(ValueError, match="^issue_id is invalid$"):
                run(call())
    for value in (True, 1.5, []):
        for call in idea_calls(value):
            with pytest.raises(TypeError, match="^idea_id must be a string or integer$"):
                run(call())
        for call in issue_calls(value):
            with pytest.raises(TypeError, match="^issue_id must be a string or integer$"):
                run(call())
    with pytest.raises(ValueError, match="^idea_id is invalid$"):
        run(idea_issues.update(".", ".", sync=False, confirm=True))
    for bad in ("bad", ["bad"], 42):
        with pytest.raises(TypeError, match="^attributes must be a mapping$"):
            run(idea_issues.update(42, 7, bad))
        with pytest.raises(TypeError, match="^attributes must be a mapping$"):
            run(idea_issues.status_event(42, 7, bad))
        with pytest.raises(TypeError, match="^attributes must be a mapping$"):
            run(idea_issues.unlink(42, 7, bad))
    with pytest.raises(TypeError):
        run(idea_issues.refresh(42, 7, {"confirm": True}))
    with pytest.raises(TypeError):
        run(idea_issues.refresh(42, 7, confirm=True))
    assert len(respx_mock.calls) == 0


@pytest.mark.operation("idea_issues.update")
@pytest.mark.operation("idea_issues.refresh")
@pytest.mark.operation("idea_issues.status_event")
@pytest.mark.operation("idea_issues.unlink")
def test_idea_issues_mutations_percent_encode_both_path_ids_once(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    idea = "proj/42 +@"
    issue = "7.8/x"
    idea_segment = "proj%2F42%20%2B%40"
    issue_segment = "7%2E8%2Fx"
    raw_base = f"/ideas/{idea_segment}/issues/{issue_segment}"
    base = f"https://api.getgist.com{raw_base}"
    update_body = {"sync": False, "confirm": True}
    event_body = dict(ISSUE_EVENT)
    unlink_body = {"confirm": True}
    update_route = respx_mock.patch(base).mock(
        return_value=httpx.Response(200, json={"issues": []})
    )
    refresh_route = respx_mock.post(f"{base}/refresh").mock(
        return_value=httpx.Response(200, json={"issues": []})
    )
    event_route = respx_mock.post(f"{base}/status").mock(
        return_value=httpx.Response(200, json={"accepted": True})
    )
    unlink_route = respx_mock.delete(base).mock(
        return_value=httpx.Response(200, json={"issues": []})
    )

    assert run(idea_issues.update(idea, issue, sync=False, confirm=True)) == {"issues": []}
    assert run(idea_issues.refresh(idea, issue)) == {"issues": []}
    assert run(idea_issues.status_event(idea, issue, event_body)) == {"accepted": True}
    assert run(idea_issues.unlink(idea, issue, confirm=True)) == {"issues": []}
    for route, method, raw_path, expected_body in (
        (update_route, "PATCH", raw_base, update_body),
        (refresh_route, "POST", f"{raw_base}/refresh", None),
        (event_route, "POST", f"{raw_base}/status", event_body),
        (unlink_route, "DELETE", raw_base, unlink_body),
    ):
        assert len(route.calls) == 1
        request = route.calls[0].request
        assert request.method == method
        assert request.url.raw_path == raw_path.encode()
        if expected_body is None:
            assert request.content == b""
            assert "content-type" not in request.headers
        else:
            _expect_json(request, expected_body)
    assert len(respx_mock.calls) == 4


@pytest.mark.operation("idea_issues.update")
@pytest.mark.operation("idea_issues.status_event")
@pytest.mark.operation("idea_issues.unlink")
def test_idea_issues_mutations_merge_attrs_with_keywords_winning_and_inputs_unchanged(
    run: Callable[[Any], Any],
    idea_issues: Any,
    respx_mock: respx.MockRouter,
) -> None:
    update_attrs = {"sync": True, "confirm": False}
    update_snapshot = copy.deepcopy(update_attrs)
    event_attrs = {
        "delivery_id": "old-id",
        "timestamp": 1,
        "external_id": "ext-7",
        "state_type": "completed",
    }
    event_snapshot = copy.deepcopy(event_attrs)
    unlink_attrs = {"confirm": False}
    unlink_snapshot = copy.deepcopy(unlink_attrs)
    update_url = "https://api.getgist.com/ideas/42/issues/7"
    event_url = "https://api.getgist.com/ideas/42/issues/7/status"
    unlink_url = "https://api.getgist.com/ideas/42/issues/8"
    update_body = {"sync": False, "confirm": True}
    event_body = dict(ISSUE_EVENT)
    unlink_body = {"confirm": True}
    update_route = respx_mock.patch(update_url).mock(
        return_value=httpx.Response(200, json={"issues": []})
    )
    event_route = respx_mock.post(event_url).mock(
        return_value=httpx.Response(200, json={"accepted": True})
    )
    unlink_route = respx_mock.delete(unlink_url).mock(
        return_value=httpx.Response(200, json={"issues": []})
    )

    assert run(idea_issues.update(42, 7, update_attrs, sync=False, confirm=True)) == {"issues": []}
    assert run(
        idea_issues.status_event(
            42,
            7,
            event_attrs,
            delivery_id=ISSUE_EVENT["delivery_id"],
            timestamp=ISSUE_EVENT["timestamp"],
        )
    ) == {"accepted": True}
    assert run(idea_issues.unlink(42, 8, unlink_attrs, confirm=True)) == {"issues": []}
    assert update_attrs == update_snapshot
    assert event_attrs == event_snapshot
    assert unlink_attrs == unlink_snapshot
    _expect_json(update_route.calls[0].request, update_body)
    _expect_json(event_route.calls[0].request, event_body)
    _expect_json(unlink_route.calls[0].request, unlink_body)
    assert len(respx_mock.calls) == 3


@pytest.mark.operation("idea_issues.update")
@pytest.mark.operation("idea_issues.refresh")
@pytest.mark.operation("idea_issues.status_event")
@pytest.mark.operation("idea_issues.unlink")
def test_idea_issues_mutations_map_permission_validation_conflict_and_http_200_errors(
    run: Callable[[Any], Any],
    idea_issues: Any,
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    readonly = make_client(access_token="sk-gist-read-only")
    provider = make_client(access_token="oauth-provider-27")
    oauth_write = make_client(access_token="oauth-write-ideas")
    retrying = make_client(access_token="tok", max_retries=2)
    readonly_error = {
        "errors": [{"code": "action_forbidden", "message": "This API key is read only"}]
    }
    forbidden = {"errors": [{"code": "action_forbidden", "message": "Feedback access denied"}]}
    invalid = {"errors": [{"code": "invalid_record", "message": "Invalid Feedback parameters"}]}
    conflict = {
        "errors": [
            {
                "code": "not_valid",
                "field": "issue",
                "value": None,
                "message": "Check the linked issues and request ID",
            }
        ]
    }
    not_found = {
        "errors": [
            {
                "code": "not_found",
                "field": None,
                "value": None,
                "message": "Couldn't find Idea_issue",
            }
        ]
    }
    shared_errors = {"errors": ["Something went wrong. Please try again later."]}
    invalid_update_attrs = {"sync": "no", "confirm": False}
    invalid_update_snapshot = copy.deepcopy(invalid_update_attrs)
    invalid_event_attrs = {
        "delivery_id": "not-a-uuid",
        "timestamp": "now",
        "external_id": "ext-7",
        "state_type": "completed",
    }
    invalid_event_snapshot = copy.deepcopy(invalid_event_attrs)
    valid_event = dict(ISSUE_EVENT)
    refresh_url = "https://api.getgist.com/ideas/42/issues/7/refresh"
    unlink_url = "https://api.getgist.com/ideas/42/issues/7"
    oauth_refresh_url = "https://api.getgist.com/ideas/43/issues/7/refresh"
    update_url = "https://api.getgist.com/ideas/44/issues/7"
    invalid_event_url = "https://api.getgist.com/ideas/45/issues/7/status"
    conflict_url = "https://api.getgist.com/ideas/46/issues/7/refresh"
    missing_url = "https://api.getgist.com/ideas/47/issues/7/refresh"
    update_error_200_url = "https://api.getgist.com/ideas/48/issues/7"
    event_error_200_url = "https://api.getgist.com/ideas/49/issues/7/status"
    refresh_route = respx_mock.post(refresh_url).mock(
        return_value=httpx.Response(403, json=readonly_error)
    )
    unlink_route = respx_mock.delete(unlink_url).mock(
        return_value=httpx.Response(403, json=readonly_error)
    )
    oauth_route = respx_mock.post(oauth_refresh_url).mock(
        return_value=httpx.Response(403, json=forbidden)
    )
    update_route = respx_mock.patch(update_url).mock(return_value=httpx.Response(422, json=invalid))
    invalid_event_route = respx_mock.post(invalid_event_url).mock(
        return_value=httpx.Response(422, json=invalid)
    )
    conflict_route = respx_mock.post(conflict_url).mock(
        return_value=httpx.Response(409, json=conflict)
    )
    missing_route = respx_mock.post(missing_url).mock(
        return_value=httpx.Response(404, json=not_found)
    )
    update_200_route = respx_mock.patch(update_error_200_url).mock(
        return_value=httpx.Response(200, json=shared_errors)
    )
    event_200_route = respx_mock.post(event_error_200_url).mock(
        return_value=httpx.Response(200, json=shared_errors)
    )

    with pytest.raises(PermissionError) as refresh_info:
        run(readonly.idea_issues.refresh(42, 7))
    assert refresh_info.value.status == 403
    assert refresh_info.value.code == "action_forbidden"
    assert refresh_info.value.message == "This API key is read only"
    with pytest.raises(PermissionError) as unlink_info:
        run(readonly.idea_issues.unlink(42, 7, confirm=True))
    assert unlink_info.value.status == 403
    assert unlink_info.value.code == "action_forbidden"
    assert unlink_info.value.message == "This API key is read only"
    with pytest.raises(PermissionError) as oauth_info:
        run(oauth_write.idea_issues.refresh(43, 7))
    assert oauth_info.value.status == 403
    assert oauth_info.value.code == "action_forbidden"
    assert oauth_info.value.message == "Feedback access denied"
    with pytest.raises(UnprocessableEntityError) as update_info:
        run(idea_issues.update(44, 7, invalid_update_attrs))
    assert update_info.value.status == 422
    assert update_info.value.code == "invalid_record"
    assert update_info.value.message == "Invalid Feedback parameters"
    assert invalid_update_attrs == invalid_update_snapshot
    with pytest.raises(UnprocessableEntityError) as invalid_event_info:
        run(provider.idea_issues.status_event(45, 7, invalid_event_attrs))
    assert invalid_event_info.value.status == 422
    assert invalid_event_info.value.code == "invalid_record"
    assert invalid_event_info.value.message == "Invalid Feedback parameters"
    assert invalid_event_attrs == invalid_event_snapshot
    with pytest.raises(ApiError) as conflict_info:
        run(retrying.idea_issues.refresh(46, 7))
    assert type(conflict_info.value) is ApiError
    assert conflict_info.value.status == 409
    assert conflict_info.value.code == "not_valid"
    assert conflict_info.value.message == "Check the linked issues and request ID"
    with pytest.raises(NotFoundError) as missing_info:
        run(idea_issues.refresh(47, 7))
    assert missing_info.value.status == 404
    assert missing_info.value.code == "not_found"
    assert missing_info.value.message == "Couldn't find Idea_issue"
    with pytest.raises(UnprocessableEntityError) as update_200_info:
        run(idea_issues.update(48, 7, sync=False, confirm=True))
    assert update_200_info.value.status == 200
    assert update_200_info.value.message == "Something went wrong. Please try again later."
    with pytest.raises(UnprocessableEntityError) as event_200_info:
        run(provider.idea_issues.status_event(49, 7, valid_event))
    assert event_200_info.value.status == 200
    assert event_200_info.value.message == "Something went wrong. Please try again later."
    for route, method, url, token in (
        (refresh_route, "POST", refresh_url, "sk-gist-read-only"),
        (unlink_route, "DELETE", unlink_url, "sk-gist-read-only"),
        (oauth_route, "POST", oauth_refresh_url, "oauth-write-ideas"),
        (update_route, "PATCH", update_url, "tok"),
        (invalid_event_route, "POST", invalid_event_url, "oauth-provider-27"),
        (conflict_route, "POST", conflict_url, "tok"),
        (missing_route, "POST", missing_url, "tok"),
        (update_200_route, "PATCH", update_error_200_url, "tok"),
        (event_200_route, "POST", event_error_200_url, "oauth-provider-27"),
    ):
        assert len(route.calls) == 1
        request = route.calls[0].request
        assert request.method == method
        assert str(request.url) == url
        assert "?" not in str(request.url)
        assert request.headers["authorization"] == f"Bearer {token}"
    for route in (refresh_route, oauth_route, conflict_route, missing_route):
        request = route.calls[0].request
        assert request.content == b""
        assert "content-type" not in request.headers
    _expect_json(unlink_route.calls[0].request, {"confirm": True})
    _expect_json(update_route.calls[0].request, invalid_update_snapshot)
    _expect_json(invalid_event_route.calls[0].request, invalid_event_snapshot)
    _expect_json(update_200_route.calls[0].request, {"sync": False, "confirm": True})
    _expect_json(event_200_route.calls[0].request, valid_event)
    assert len(respx_mock.calls) == 9
    assert all(call.request.method != "GET" for call in respx_mock.calls)


@pytest.mark.operation("idea_issues.update")
@pytest.mark.operation("idea_issues.refresh")
@pytest.mark.operation("idea_issues.status_event")
@pytest.mark.operation("idea_issues.unlink")
def test_idea_issues_mutations_retry_429_writes_without_replaying_uncertain_writes(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    pause = _pause_callback(mode, pauses)
    retrying = make_client(
        access_token="tok", max_retries=2, pause=pause, uniform=lambda _low, _high: 0.0
    )
    provider_retrying = make_client(
        access_token="oauth-provider-27",
        max_retries=2,
        pause=pause,
        uniform=lambda _low, _high: 0.0,
    )
    update_url = "https://api.getgist.com/ideas/42/issues/7"
    refresh_url = "https://api.getgist.com/ideas/42/issues/7/refresh"
    event_url = "https://api.getgist.com/ideas/42/issues/7/status"
    unlink_url = "https://api.getgist.com/ideas/42/issues/8"
    update_body = {"sync": False, "confirm": True}
    event_attrs = dict(ISSUE_EVENT)
    event_body = dict(ISSUE_EVENT)
    unlink_body = {"confirm": True}
    rate_limit = {"message": "Too many requests"}
    unavailable = {"status": "error", "errors": "Unavailable"}
    update_route = respx_mock.patch(update_url).mock(
        side_effect=[
            httpx.Response(429, json=rate_limit),
            httpx.Response(200, json=UPDATED_LIST),
        ]
    )
    refresh_route = respx_mock.post(refresh_url).mock(
        side_effect=[
            httpx.Response(429, json=rate_limit),
            httpx.Response(200, json=UPDATED_LIST),
        ]
    )
    event_route = respx_mock.post(event_url).mock(
        side_effect=[
            httpx.Response(429, json=rate_limit),
            httpx.Response(200, json={"accepted": True}),
        ]
    )
    unlink_route = respx_mock.delete(unlink_url).mock(
        side_effect=[
            httpx.Response(429, json=rate_limit),
            httpx.Response(200, json=UPDATED_LIST),
        ]
    )
    failed_update_url = "https://api.getgist.com/ideas/42/issues/9"
    failed_update_body = {"sync": True, "confirm": True}
    failed_update_route = respx_mock.patch(failed_update_url).mock(
        return_value=httpx.Response(503, json=unavailable)
    )
    timeout_refresh_url = "https://api.getgist.com/ideas/42/issues/9/refresh"
    timeout_refresh = httpx.ReadTimeout("timed out")
    timeout_refresh_route = respx_mock.post(timeout_refresh_url).mock(side_effect=[timeout_refresh])
    failed_event_url = "https://api.getgist.com/ideas/42/issues/9/status"
    failed_event_body = {**event_body, "external_id": "ext-9"}
    failed_event_route = respx_mock.post(failed_event_url).mock(
        return_value=httpx.Response(503, json=unavailable)
    )
    timeout_unlink_url = "https://api.getgist.com/ideas/42/issues/10"
    timeout_unlink = httpx.ReadTimeout("timed out")
    timeout_unlink_route = respx_mock.delete(timeout_unlink_url).mock(side_effect=[timeout_unlink])

    assert run(retrying.idea_issues.update(42, 7, sync=False, confirm=True)) == UPDATED_LIST
    assert run(retrying.idea_issues.refresh(42, 7)) == UPDATED_LIST
    assert run(provider_retrying.idea_issues.status_event(42, 7, event_attrs)) == {"accepted": True}
    assert run(retrying.idea_issues.unlink(42, 8, confirm=True)) == UPDATED_LIST
    assert event_attrs == ISSUE_EVENT
    with pytest.raises(ServerError) as failed_update_info:
        run(retrying.idea_issues.update(42, 9, sync=True, confirm=True))
    assert failed_update_info.value.status == 503
    assert failed_update_info.value.message == "Unavailable"
    with pytest.raises(ConnectionError) as timeout_refresh_info:
        run(retrying.idea_issues.refresh(42, 9))
    assert timeout_refresh_info.value.cause is timeout_refresh
    with pytest.raises(ServerError) as failed_event_info:
        run(provider_retrying.idea_issues.status_event(42, 9, event_attrs, external_id="ext-9"))
    assert failed_event_info.value.status == 503
    assert failed_event_info.value.message == "Unavailable"
    with pytest.raises(ConnectionError) as timeout_unlink_info:
        run(retrying.idea_issues.unlink(42, 10, confirm=True))
    assert timeout_unlink_info.value.cause is timeout_unlink
    assert len(update_route.calls) == 2
    for call in update_route.calls:
        _expect_json(call.request, update_body)
    assert len(refresh_route.calls) == 2
    for call in refresh_route.calls:
        assert call.request.content == b""
        assert "content-type" not in call.request.headers
    assert len(event_route.calls) == 2
    for call in event_route.calls:
        _expect_json(call.request, event_body)
    assert len(unlink_route.calls) == 2
    for call in unlink_route.calls:
        _expect_json(call.request, unlink_body)
    assert len(failed_update_route.calls) == 1
    _expect_json(failed_update_route.calls[0].request, failed_update_body)
    assert len(timeout_refresh_route.calls) == 1
    assert timeout_refresh_route.calls[0].request.content == b""
    assert "content-type" not in timeout_refresh_route.calls[0].request.headers
    assert len(failed_event_route.calls) == 1
    _expect_json(failed_event_route.calls[0].request, failed_event_body)
    assert len(timeout_unlink_route.calls) == 1
    _expect_json(timeout_unlink_route.calls[0].request, unlink_body)
    assert len(pauses) == 4
    assert all(seconds > 0 for seconds in pauses)
    assert len(respx_mock.calls) == 12
    assert all(call.request.method != "GET" for call in respx_mock.calls)
