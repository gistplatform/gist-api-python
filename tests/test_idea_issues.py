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
                "message": "Couldn't find IdeaIssue",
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
    assert hidden_info.value.message == "Couldn't find IdeaIssue"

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
