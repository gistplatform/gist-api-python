from __future__ import annotations

import contextlib
import io
import json
import re
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from gist_api import ApiError

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "README.md"
TOKEN = "readme-test-token"
PROVIDER_TOKEN = "readme-provider-token"
IDEA_PREVIEW = {
    "topic_id": 42,
    "idea": "open",
    "next_idea": "planned",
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
CHANGED_IDEA = {
    "id": 42,
    "title": "Export reports as CSV",
    "description": "Download the filtered report.",
    "status": "planned",
    "created_at": "2026-12-01T09:00:00.000Z",
    "updated_at": "2026-12-29T12:00:00.000Z",
}
IDEA_CONFLICT = {
    "errors": [
        {
            "code": "not_valid",
            "field": "post",
            "value": None,
            "message": "Feedback changed or already exists",
        }
    ]
}
IDEA_ISSUES_LIST = {
    "issues": [
        {"id": 7, "provider": "linear", "identifier": "ENG-7", "state": "In Progress"},
        {
            "id": 8,
            "provider": "app-27",
            "external_id": "ext-7",
            "identifier": "ENG-7",
            "state": "Open",
        },
        {"id": 9, "provider": "github", "identifier": "acme/widgets#8", "state": "Open"},
        {"id": 10, "provider": "jira", "identifier": "ENG-7", "state": "Open"},
    ],
    "providers": [{"provider": "app-27", "name": "Acme Issues", "revision": "r1"}],
    "github_destination": {
        "repository": "acme/widgets",
        "repository_id": "33",
        "visibility": "private",
    },
    "jira_destination": {"revision": "jira-r1", "create_enabled": True},
}
IDEA_ISSUES_SEARCH = {"issues": [{"external_id": "ext-7", "identifier": "ENG-7"}]}
IDEA_ISSUES_CONFLICT = {
    "errors": [
        {
            "code": "not_valid",
            "field": "issue",
            "value": None,
            "message": "Check the linked issues and request ID",
        }
    ]
}
README_INSIGHT = {
    "id": 42,
    "origin": "external",
    "quote": "Export all results",
    "kind": "asked",
    "said_at": "2026-12-01T09:00:00.000Z",
    "source_name": "Requests",
    "source_url": "https://example.org/cases/12",
    "external_id": "case-12",
    "conversation_id": None,
    "message_id": None,
    "quote_start": None,
    "quote_length": None,
    "idea_id": 7,
    "contact_id": 9,
    "found_by_ai": False,
}
README_NATIVE_INSIGHT = {
    **README_INSIGHT,
    "id": 43,
    "origin": "gist",
    "quote": "Export all results",
    "said_at": "2026-12-02T10:00:00.000Z",
    "source_name": None,
    "source_url": None,
    "external_id": None,
    "conversation_id": 42,
    "message_id": 7,
    "quote_start": 0,
    "quote_length": 18,
}
README_BOARD = {"id": 3, "name": "Feature requests"}
README_POST = {
    "id": 7,
    "title": "Export filtered reports",
    "body_html": "<p>Download the selected rows.</p>",
    "board_id": 3,
    "status": "planned",
    "votes": 12,
    "published_at": "2026-12-20T10:00:00.000Z",
}
README_PRIVATE_POST = {
    "id": 7,
    "idea_id": 42,
    "state": "draft",
    "version": 2,
    "status": "planned",
    "draft": {
        "title": "Export filtered report",
        "body_html": "<p>Download the selected rows.</p>",
        "board_id": 3,
        "assignee_id": 5,
    },
    "live": None,
    "votes": 12,
}
README_PRIVATE_UPDATED = {
    **README_PRIVATE_POST,
    "version": 3,
    "draft": {
        "title": "Export filtered reports",
        "body_html": "<p>Download the selected rows.</p>",
        "board_id": 3,
        "assignee_id": None,
    },
}
README_PRIVATE_CONFLICT = {
    "errors": [
        {
            "code": "not_valid",
            "field": "post",
            "value": None,
            "message": "Feedback changed or already exists",
        }
    ]
}
README_POST_PREVIEW = {
    "post": README_PRIVATE_POST,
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
    "review": "post-preview-review-7",
}
README_PUBLISHED_POST = {
    **README_PRIVATE_POST,
    "state": "published",
    "version": 3,
    "live": dict(README_PRIVATE_POST["draft"]),
}
README_UNPUBLISHED_POST = {
    "id": 9,
    "idea_id": 61,
    "state": "unpublished",
    "version": 5,
    "status": "planned",
    "draft": dict(README_PRIVATE_POST["draft"]),
    "live": dict(README_PRIVATE_POST["draft"]),
    "votes": 4,
}
README_STATUS_PREVIEW = {
    "topic_id": 57,
    "idea": "planned",
    "next_idea": "planned",
    "post": "in_progress",
    "next_post": "planned",
    "state": "published",
    "live_title": "Scheduled exports",
    "can_update_both": True,
    "notification": "followers",
    "review": "status-preview-review-8",
    "stops_release": False,
    "shared_release": False,
}
README_CHANGED_POST = {
    "id": 8,
    "idea_id": 57,
    "state": "published",
    "version": 5,
    "status": "planned",
    "draft": dict(README_PRIVATE_POST["draft"]),
    "live": dict(README_PRIVATE_POST["draft"]),
    "votes": 8,
}
README_SHIPPING_PREVIEW = {
    "review": "shipping-review-token-3",
    "changes": [
        {
            "topic_id": 42,
            "idea": "open",
            "next_idea": "shipped",
            "post": "planned",
            "next_post": "planned",
            "state": "published",
            "live_title": "Export reports",
            "can_update_both": True,
            "notification": "followers",
            "stops_release": False,
            "shared_release": False,
        },
        {
            "topic_id": 57,
            "idea": "planned",
            "next_idea": "shipped",
            "post": None,
            "next_post": None,
            "state": None,
            "live_title": None,
            "can_update_both": False,
            "notification": "none",
            "stops_release": False,
            "shared_release": False,
        },
    ],
}
POST_PREVIEW_OUTPUT = "preview: Export filtered report planned open True 0 True"
STATUS_PREVIEW_OUTPUT = (
    "status preview: planned -> planned post: in_progress -> planned published True followers"
)
STALE_REVIEW_OUTPUT = "Review is stale (409); stop and preview again for new approval."

REQUIRED_HEADINGS = (
    "Installation",
    "Quick start",
    "Configuration",
    "Authentication",
    "Async usage",
    "Lifecycle",
    "Thread safety",
    "Contacts",
    "Conversations",
    "Events",
    "Tags",
    "Subscription types",
    "Segments",
    "Forms",
    "Campaigns",
    "Teams",
    "Teammates",
    "Companies",
    "Notes",
    "Pipelines and stages",
    "Deals",
    "Articles and collections",
    "Article redirects",
    "Collection and help center contents",
    "Tickets",
    "Ideas",
    "Idea issues",
    "Insights",
    "Boards and roadmap",
    "Private posts",
    "Assets",
    "News",
    "Ecommerce",
    "Workspace",
    "Pagination",
    "Errors",
    "Retries",
    "Supported Python versions",
    "Development",
    "Releasing",
    "License",
)


def readme_text() -> str:
    assert README.is_file(), f"missing README at {README}"
    return README.read_text(encoding="utf-8")


def heading_titles(text: str) -> list[str]:
    return [
        match.group(2).strip()
        for match in re.finditer(r"^(#{1,6})\s+(.*?)\s*$", text, flags=re.MULTILINE)
    ]


def python_blocks(text: str) -> list[str]:
    return re.findall(r"```python\n(.*?)\n```", text, flags=re.DOTALL)


def extract_example(text: str, heading: str) -> str:
    lines = text.splitlines()
    start = None
    level = 0
    for index, line in enumerate(lines):
        match = re.match(r"^(#{1,6})\s+(.*?)\s*$", line)
        if match and match.group(2) == heading:
            start = index
            level = len(match.group(1))
            break
    assert start is not None, f"README is missing heading {heading!r}"

    index = start + 1
    while index < len(lines):
        line = lines[index]
        match = re.match(r"^(#{1,6})\s+", line)
        if match and len(match.group(1)) <= level:
            break
        if line.strip() == "```python":
            block: list[str] = []
            index += 1
            while index < len(lines) and lines[index].strip() != "```":
                block.append(lines[index])
                index += 1
            assert index < len(lines), f"unterminated code block under {heading!r}"
            return "\n".join(block) + "\n"
        index += 1
    raise AssertionError(f"README heading {heading!r} has no python example")


def run_example(block: str) -> str:
    output = io.StringIO()
    with contextlib.redirect_stdout(output):
        exec(compile(block, "<README example>", "exec"), {"__name__": "__main__"})
    return output.getvalue()


def test_readme_has_required_sections_and_compiles_examples() -> None:
    text = readme_text()
    titles = heading_titles(text)

    for heading in REQUIRED_HEADINGS:
        assert heading in titles, f"README is missing heading {heading!r}"
    assert "Search" in titles
    assert not any("Upgrading from 0.2" in title for title in titles)
    assert not any("Gist::" in line for line in text.splitlines())

    blocks = python_blocks(text)
    assert len(blocks) >= 10
    for index, block in enumerate(blocks, 1):
        compile(block, f"<README block {index}>", "exec")


def test_readme_covers_caveats_and_public_precautions_without_private_paths() -> None:
    text = readme_text()
    lowered = text.lower()

    required_phrases = (
        "pip install gist-sdk",
        "import gist_api",
        "gist-api-python/1.0.0",
        "httpx",
        "base_url",
        "open_timeout",
        "read_timeout",
        "max_retries",
        "from_",
        "ValueError",
        "TypeError",
        "auto_paging_iter",
        "next_page",
        "AsyncList",
        "starting_after",
        "search_text",
        "collection_id",
        'status="published"',
        "application/octet-stream",
        "5 MB",
        "JPEG",
        "PNG",
        "GIF",
        "WebP",
        "503",
        "UnprocessableEntityError",
        "RateLimitError",
        "ConnectionError",
        "4uowcpnl",
        "internal workspace key",
        "GIST_API_KEY",
        "3.10",
        "3.14",
        "3.15",
        "uv sync --locked",
        "ruff check .",
        "ruff format --check .",
        "mypy --strict src",
        "scripts/parity.py",
        "scripts/release.py",
        "uv build",
        "OIDC",
        "article_redirects.delete",
        "collections.contents",
        "collections.update_contents",
        "help_center.contents",
        "help_center.update_contents",
        "ticket_types.list",
        "ticket_types.find",
        "ticket_states.list",
        "tickets.list",
        "tickets.find",
        "tickets.search",
        "tickets.create",
        "conversations.convert_to_ticket",
        "tickets.update",
        "tickets.messages",
        "tickets.add_note",
        "tickets.assign",
        "tickets.change_status",
        "tickets.link",
        "tickets.unlink",
        "tickets.share",
        "tickets.delete",
        "ideas.list",
        "ideas.find",
        "ideas.create",
        "ideas.update",
        "ideas.status_preview",
        "ideas.change_status",
        "idea_issues.list",
        "idea_issues.search",
        "idea_issues.create",
        "idea_issues.update",
        "idea_issues.refresh",
        "idea_issues.status_event",
        "idea_issues.unlink",
        "insights.list",
        "insights.find",
        "insights.create",
        "insights.update",
        "insights.extract",
        "insights.extraction",
        "boards.list",
        "boards.find",
        "roadmap.list",
        "roadmap.find",
        "posts.list",
        "posts.find",
        "posts.create",
        "posts.update",
        "posts.preview",
        "posts.publish",
        "posts.unpublish",
        "posts.status_preview",
        "posts.change_status",
        "news_items.shipping_preview",
        "ship_posts_on_publish",
        "shipping_review",
        "Invalid News shipping parameters",
        "never infers approval",
        "private posts",
        "Feedback access denied",
        "This API key is read only",
        "Couldn't find Post",
        "public post ID",
        "Couldn't find Public_roadmap",
        "Couldn't find Idea_issue",
        "Couldn't find Insight_extraction",
        "same full key",
        "read_insights",
        "write_insights",
        "Request already used",
        "not_unique",
        "Explicit `None` clears",
        "Python reserves the `from` keyword",
        "GIST_PROVIDER_OAUTH_TOKEN",
        "provider_revision",
        "jira_revision",
        "github_revision",
        "projects_developer_app_id",
        "request_id",
        "confirm=True",
        "caller-approved",
        "Check the linked issues and request ID",
        "read-only keys may list and search",
        "`posts.*` GETs also require `publish_feedback` or a full workspace key",
        "`insights.extraction` requires a full workspace key",
        "provider OAuth token issued to the linked external provider "
        "application's Gist OAuth grant",
        "expires one hour after creation or last state replacement",
        "resubmitting the request ID can queue new work",
        "internal_ticket_notes_only",
        "other_contact",
        "already_shared",
        "use_conversation",
        "read_tickets",
        "write_tickets",
        "write_conversations",
        "read_ideas",
        "write_ideas",
        "publish_feedback",
        "Feedback changed or already exists",
        "invalid_record",
        "skip_notifications=False",
        "archived=True",
        "update_both=False",
        "189 operations and 560 contract cases",
    )
    for phrase in required_phrases:
        assert phrase in text, f"README is missing {phrase!r}"

    for phrase in (
        "batch_status",
        "API key only",
        "read-only",
        "teammate",
        "collections.update",
        "articles.list",
        "articles.search",
        "article redirects",
        "#111",
        "#97",
    ):
        assert phrase.lower() in lowered, f"README is missing caveat {phrase!r}"

    for private in (
        "~/.config",
        "gist-api.env",
        "local-docs",
        "/Users/",
        "/Volumes/",
        ".worktrees",
    ):
        assert private not in text, f"README must not include private path {private!r}"


@pytest.mark.parametrize("heading", ["Quick start", "Async usage"])
def test_readme_quick_start_examples_run(monkeypatch: pytest.MonkeyPatch, heading: str) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.method == "POST":
            return httpx.Response(200, json={"contact": {"id": 42}})
        return httpx.Response(200, json={"contacts": [{"email": "ada@example.com"}], "pages": {}})

    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        create_route = mock.post("https://api.getgist.com/contacts").mock(side_effect=handler)
        list_route = mock.get("https://api.getgist.com/contacts?per_page=50").mock(
            side_effect=handler
        )
        output = run_example(block)

    assert output.splitlines() == ["42", "ada@example.com"]
    assert len(requests) == 2
    assert create_route.call_count == 1
    assert list_route.call_count == 1
    assert json.loads(create_route.calls[0].request.content) == {
        "email": "ada@example.com",
        "name": "Ada Lovelace",
    }
    assert all(request.headers["authorization"] == f"Bearer {TOKEN}" for request in requests)


@pytest.mark.parametrize(
    ("heading", "first_url", "second_url", "first_response"),
    [
        (
            "Sync pagination example",
            "https://api.getgist.com/contacts?per_page=1",
            "https://api.getgist.com/contacts?page=2&per_page=1",
            {
                "contacts": [{"id": 1}],
                "pages": {"next": "https://api.getgist.com/contacts?page=2&per_page=1"},
            },
        ),
        (
            "Async pagination example",
            "https://api.getgist.com/contacts?per_page=1",
            "https://api.getgist.com/contacts?page=2&per_page=1",
            {
                "contacts": [{"id": 1}],
                "pages": {"next": "https://api.getgist.com/contacts?page=2&per_page=1"},
            },
        ),
    ],
)
def test_readme_pagination_examples_follow_one_page_at_a_time(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
    first_url: str,
    second_url: str,
    first_response: dict[str, Any],
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    second_response = {"contacts": [{"id": 2}], "pages": {}}

    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        first_route = mock.get(first_url).mock(
            return_value=httpx.Response(200, json=first_response)
        )
        second_route = mock.get(second_url).mock(
            return_value=httpx.Response(200, json=second_response)
        )
        output = run_example(block)

    assert output.splitlines()[0] == "[1]"
    assert "[2]" in output.splitlines()
    assert first_route.call_count == 1
    assert second_route.call_count == 1
    for route in (first_route, second_route):
        assert route.calls[0].request.headers["authorization"] == f"Bearer {TOKEN}"


def test_readme_ticket_cursor_example_handles_absent_cursor_and_fetches_next_page_once() -> None:
    match = re.search(
        r"(# Follow an opaque cursor.*?)\n\n# Create, convert",
        readme_text(),
        flags=re.DOTALL,
    )
    assert match is not None
    snippet = match.group(1) + "\n"

    class Page:
        def __init__(self, pages: dict[str, Any]) -> None:
            self.pages = pages

        def next_page(self) -> None:
            raise AssertionError("ticket cursor example must not prefetch next_page()")

    class Tickets:
        def __init__(self, first_pages: dict[str, Any]) -> None:
            self.first_pages = first_pages
            self.calls: list[dict[str, Any]] = []

        def list(self, **params: Any) -> Page:
            self.calls.append(params)
            if len(self.calls) == 1:
                return Page(self.first_pages)
            return Page({})

    class Client:
        def __init__(self, tickets: Tickets) -> None:
            self.tickets = tickets

    base_params = {
        "kind": "internal",
        "order_by": "updated_at",
        "order": "asc",
        "per_page": 50,
    }
    cases = [
        ({}, [base_params]),
        (
            {"starting_after": "opaque.bound"},
            [base_params, {**base_params, "starting_after": "opaque.bound"}],
        ),
    ]
    for first_pages, expected_calls in cases:
        tickets = Tickets(first_pages)
        client = Client(tickets)
        exec(compile(snippet, "<README ticket cursor example>", "exec"), {"client": client})
        assert tickets.calls == expected_calls


@pytest.mark.parametrize("heading", ["Auto-paging example", "Async auto-paging example"])
def test_readme_auto_paging_examples_fetch_both_pages(
    monkeypatch: pytest.MonkeyPatch, heading: str
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    first_url = "https://api.getgist.com/contacts?per_page=1"
    second_url = "https://api.getgist.com/contacts?page=2&per_page=1"
    first_response = {
        "contacts": [{"id": 1}],
        "pages": {"next": "https://api.getgist.com/contacts?page=2&per_page=1"},
    }
    second_response = {"contacts": [{"id": 2}], "pages": {}}

    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        first_route = mock.get(first_url).mock(
            return_value=httpx.Response(200, json=first_response)
        )
        second_route = mock.get(second_url).mock(
            return_value=httpx.Response(200, json=second_response)
        )
        output = run_example(block)

    assert output.strip() == "[1, 2]"
    assert first_route.call_count == 1
    assert second_route.call_count == 1


@pytest.mark.parametrize(
    ("heading", "records_key", "initial_url", "next_url", "foreign_next", "expected_filters"),
    [
        (
            "Sync search example",
            "conversations",
            "https://api.getgist.com/conversations/search?per_page=50",
            "https://api.getgist.com/conversations/search?page=2&per_page=50",
            "https://foreign.example/conversations/search?page=2&per_page=50",
            [{"criteria": [{"key": "state", "operator": "=", "value": "open"}]}],
        ),
        (
            "Async search example",
            "conversations",
            "https://api.getgist.com/conversations/search?per_page=50",
            "https://api.getgist.com/conversations/search?page=2&per_page=50",
            "https://foreign.example/conversations/search?page=2&per_page=50",
            [{"criteria": [{"key": "state", "operator": "=", "value": "open"}]}],
        ),
        (
            "Sync ticket search example",
            "tickets",
            "https://api.getgist.com/tickets/search?per_page=50",
            "https://api.getgist.com/tickets/search?page=2&per_page=50",
            "https://foreign.example/tickets/search?page=2&per_page=50",
            [{"criteria": [{"key": "kind", "operator": "=", "value": "internal"}]}],
        ),
        (
            "Async ticket search example",
            "tickets",
            "https://api.getgist.com/tickets/search?per_page=50",
            "https://api.getgist.com/tickets/search?page=2&per_page=50",
            "https://foreign.example/tickets/search?page=2&per_page=50",
            [{"criteria": [{"key": "kind", "operator": "=", "value": "internal"}]}],
        ),
    ],
)
def test_readme_search_examples_repost_body_and_stay_on_configured_origin(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
    records_key: str,
    initial_url: str,
    next_url: str,
    foreign_next: str,
    expected_filters: list[dict[str, Any]],
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)

    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        first_route = mock.post(initial_url).mock(
            return_value=httpx.Response(
                200,
                json={records_key: [{"id": 1}], "pages": {"next": foreign_next}},
            )
        )
        second_route = mock.post(next_url).mock(
            return_value=httpx.Response(200, json={records_key: [{"id": 2}], "pages": {}})
        )
        output = run_example(block)

    assert output.splitlines() == ["[1]", "[2]"]
    assert first_route.call_count == 1
    assert second_route.call_count == 1
    for route in (first_route, second_route):
        request = route.calls[0].request
        assert request.method == "POST"
        assert request.url.host == "api.getgist.com"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        assert json.loads(request.content) == {"filter_query": expected_filters}


@pytest.mark.parametrize("heading", ["Sync ticket write example", "Async ticket write example"])
def test_readme_ticket_write_examples_create_convert_update_and_show_conflict(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    customer_ticket = {"id": 7, "kind": "customer", "title": "Refund"}
    internal_ticket = {
        "id": 9,
        "kind": "internal",
        "title": "Stock",
        "team_assigned_id": None,
    }
    converted_ticket = {"id": 8, "kind": "customer", "title": "Charged twice"}
    updated_ticket = {"id": 7, "title": "Recount"}

    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        create_route = mock.post("https://api.getgist.com/tickets").mock(
            side_effect=[
                httpx.Response(201, json={"ticket": customer_ticket}),
                httpx.Response(201, json={"ticket": internal_ticket}),
            ]
        )
        convert_route = mock.post("https://api.getgist.com/conversations/42/convert").mock(
            side_effect=[
                httpx.Response(201, json={"ticket": converted_ticket}),
                httpx.Response(409, json={"ticket": converted_ticket}),
            ]
        )
        update_route = mock.patch("https://api.getgist.com/tickets/7").mock(
            return_value=httpx.Response(200, json={"ticket": updated_ticket})
        )
        output = run_example(block)

    assert output.splitlines() == ["7", "None", "8", "Recount", "409 8"]
    assert create_route.call_count == 2
    assert convert_route.call_count == 2
    assert update_route.call_count == 1
    requests = [
        call.request
        for route in (create_route, convert_route, update_route)
        for call in route.calls
    ]
    assert all(request.headers["authorization"] == f"Bearer {TOKEN}" for request in requests)
    assert all(request.headers["content-type"] == "application/json" for request in requests)
    assert create_route.calls[0].request.method == "POST"
    assert create_route.calls[1].request.method == "POST"
    assert convert_route.calls[0].request.method == "POST"
    assert convert_route.calls[1].request.method == "POST"
    assert update_route.calls[0].request.method == "PATCH"
    assert json.loads(create_route.calls[0].request.content) == {
        "ticket_type_id": 9,
        "title": "Refund",
        "contact": {"email": "ada@example.com"},
        "message": {"body": "I was charged twice", "from": {"type": "contact"}},
        "teammate_id": 5,
        "skip_notifications": False,
    }
    assert json.loads(create_route.calls[1].request.content) == {
        "ticket_type_id": 10,
        "title": "Stock",
        "contact": {"id": 42},
        "team_assigned_id": None,
        "from": {"type": "bot"},
    }
    assert json.loads(convert_route.calls[0].request.content) == {
        "ticket_type_id": 9,
        "title": "Charged twice",
    }
    assert json.loads(convert_route.calls[1].request.content) == {"ticket_type_id": 9}
    assert json.loads(update_route.calls[0].request.content) == {
        "title": "Recount",
        "fields": {"14": "Billing", "17": False},
        "skip_notifications": False,
    }


@pytest.mark.parametrize(
    "heading",
    ["Sync ticket private activity example", "Async ticket private activity example"],
)
def test_readme_ticket_private_activity_examples_read_notes_assign_and_change_status(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    monkeypatch.setattr("time.time", lambda: 1800000000 - 3600)
    block = extract_example(readme_text(), heading)
    note = {
        "id": 21,
        "ticket_id": 7,
        "message_type": "note",
        "author": {"type": "teammate", "id": 5, "email": "ada@example.com"},
        "body": "Stock checked",
    }
    team_ticket = {"id": 7, "team_assigned_id": 9, "teammate_assigned_id": None}
    unassigned = {"id": 7, "team_assigned_id": None, "teammate_assigned_id": None}
    snoozed = {"id": 7, "state": "snoozed", "snoozed_until": 1800000000}
    refusal = {
        "errors": [
            {
                "code": "use_conversation",
                "message": "Use the conversation for this customer ticket.",
            }
        ]
    }
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        messages_route = mock.get(
            "https://api.getgist.com/tickets/7/messages"
            "?page=2&per_page=50&order_by=created_at&order=desc"
        ).mock(
            return_value=httpx.Response(
                200,
                json={"messages": [note], "pages": {}},
            )
        )
        note_route = mock.post("https://api.getgist.com/tickets/7/messages").mock(
            return_value=httpx.Response(200, json={"message": note})
        )
        assign_route = mock.patch("https://api.getgist.com/tickets/7/assign").mock(
            side_effect=[
                httpx.Response(200, json={"ticket": team_ticket}),
                httpx.Response(200, json={"ticket": unassigned}),
            ]
        )
        status_route = mock.patch("https://api.getgist.com/tickets/7/status").mock(
            return_value=httpx.Response(200, json={"ticket": snoozed})
        )
        customer_status_route = mock.patch("https://api.getgist.com/tickets/8/status").mock(
            return_value=httpx.Response(422, json=refusal)
        )
        output = run_example(block)

    assert output.splitlines() == [
        "[21]",
        "21 teammate",
        "9",
        "None",
        "1800000000",
        "422 use_conversation",
    ]
    assert messages_route.call_count == 1
    assert note_route.call_count == 1
    assert assign_route.call_count == 2
    assert status_route.call_count == 1
    assert customer_status_route.call_count == 1
    requests = [
        call.request
        for route in (
            messages_route,
            note_route,
            assign_route,
            status_route,
            customer_status_route,
        )
        for call in route.calls
    ]
    assert all(request.headers["authorization"] == f"Bearer {TOKEN}" for request in requests)
    assert messages_route.calls[0].request.method == "GET"
    assert messages_route.calls[0].request.content == b""
    assert "content-type" not in messages_route.calls[0].request.headers
    assert note_route.calls[0].request.method == "POST"
    assert assign_route.calls[0].request.method == "PATCH"
    assert status_route.calls[0].request.method == "PATCH"
    assert json.loads(note_route.calls[0].request.content) == {
        "teammate_id": 5,
        "body": "Stock checked",
        "message_type": "note",
    }
    assert json.loads(assign_route.calls[0].request.content) == {
        "assignee_id": 9,
        "assignee_type": "team",
    }
    assert json.loads(assign_route.calls[1].request.content) == {"assignee_id": None}
    assert json.loads(status_route.calls[0].request.content) == {
        "state": "snoozed",
        "snooze_until": 1800000000,
        "email": "ada@example.com",
    }
    assert json.loads(customer_status_route.calls[0].request.content) == {
        "state": "closed",
        "teammate_id": 5,
    }
    assert all("/conversations/" not in str(request.url) for request in requests)


@pytest.mark.parametrize(
    "heading",
    ["Sync ticket link, share and delete example", "Async ticket link, share and delete example"],
)
def test_readme_ticket_link_share_delete_examples_use_distinct_tickets_and_show_refusal(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    linked = {"id": 7, "linked_conversation_id": 42}
    unlinked = {"id": 7, "linked_conversation_id": None}
    shared = {"id": 8, "shared": True}
    deleted = {"id": 9, "title": "Deleted ticket"}
    refusal = {
        "errors": [
            {
                "code": "other_contact",
                "message": "Choose a conversation with the same contact.",
            }
        ]
    }
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        link_route = mock.post("https://api.getgist.com/tickets/7/link").mock(
            return_value=httpx.Response(200, json={"ticket": linked})
        )
        unlink_route = mock.delete("https://api.getgist.com/tickets/7/link").mock(
            return_value=httpx.Response(200, json={"ticket": unlinked})
        )
        share_route = mock.post("https://api.getgist.com/tickets/8/share").mock(
            return_value=httpx.Response(200, json={"ticket": shared})
        )
        delete_route = mock.delete("https://api.getgist.com/tickets/9").mock(
            return_value=httpx.Response(200, json={"ticket": deleted})
        )
        refused_link_route = mock.post("https://api.getgist.com/tickets/10/link").mock(
            return_value=httpx.Response(422, json=refusal)
        )
        output = run_example(block)

    assert output.splitlines() == ["42", "None", "True", "9", "422 other_contact"]
    assert link_route.call_count == 1
    assert unlink_route.call_count == 1
    assert share_route.call_count == 1
    assert delete_route.call_count == 1
    assert refused_link_route.call_count == 1
    requests = [
        call.request
        for route in (link_route, unlink_route, share_route, delete_route, refused_link_route)
        for call in route.calls
    ]
    assert all(request.headers["authorization"] == f"Bearer {TOKEN}" for request in requests)
    assert link_route.calls[0].request.method == "POST"
    assert unlink_route.calls[0].request.method == "DELETE"
    assert share_route.calls[0].request.method == "POST"
    assert delete_route.calls[0].request.method == "DELETE"
    assert refused_link_route.calls[0].request.method == "POST"
    assert link_route.calls[0].request.headers["content-type"] == "application/json"
    assert unlink_route.calls[0].request.headers["content-type"] == "application/json"
    assert share_route.calls[0].request.headers["content-type"] == "application/json"
    assert refused_link_route.calls[0].request.headers["content-type"] == "application/json"
    assert json.loads(link_route.calls[0].request.content) == {
        "conversation_id": 42,
        "from": {"type": "bot"},
    }
    assert json.loads(unlink_route.calls[0].request.content) == {
        "conversation_id": 42,
        "teammate_id": 5,
    }
    assert json.loads(share_route.calls[0].request.content) == {}
    assert delete_route.calls[0].request.content == b""
    assert "content-type" not in delete_route.calls[0].request.headers
    assert json.loads(refused_link_route.calls[0].request.content) == {"conversation_id": 43}
    assert all("?" not in str(request.url) for request in requests)


def run_ideas_example(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
    confirmation: str,
    change_response: httpx.Response,
) -> tuple[str, Any, Any, list[str]]:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    prompts: list[str] = []

    def answer(prompt: str) -> str:
        prompts.append(prompt)
        return confirmation

    monkeypatch.setattr("builtins.input", answer)
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        preview_route = mock.post("https://api.getgist.com/ideas/42/status_preview").mock(
            return_value=httpx.Response(200, json={"preview": IDEA_PREVIEW})
        )
        change_route = mock.post("https://api.getgist.com/ideas/42/change_status").mock(
            return_value=change_response
        )
        output = run_example(block)
    return output, preview_route, change_route, prompts


def assert_ideas_preview_request(preview_route: Any) -> None:
    assert preview_route.call_count == 1
    request = preview_route.calls[0].request
    assert request.method == "POST"
    assert request.headers["authorization"] == f"Bearer {TOKEN}"
    assert request.headers["content-type"] == "application/json"
    body = json.loads(request.content)
    assert body == {"status": "planned", "update_both": False}
    assert "version" not in body


def assert_ideas_change_request(change_route: Any) -> None:
    assert change_route.call_count == 1
    request = change_route.calls[0].request
    assert request.method == "POST"
    assert request.headers["authorization"] == f"Bearer {TOKEN}"
    assert request.headers["content-type"] == "application/json"
    body = json.loads(request.content)
    assert body == {
        "status": "planned",
        "update_both": False,
        "review": "review-token-42",
    }
    assert "version" not in body


PROPOSED_CHANGE_LINES = [
    "Proposed change:",
    "  idea: open -> planned",
    "  post: planned -> planned",
    "  post state: published",
    "  live title: Export reports as CSV",
    "  notification: none",
    "  can update both: True",
]


@pytest.mark.parametrize(
    "heading",
    ["Sync ideas review example", "Async ideas review example"],
)
def test_readme_ideas_review_examples_decline_by_default(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    output, preview_route, change_route, prompts = run_ideas_example(
        monkeypatch, heading, "", httpx.Response(200, json={"idea": CHANGED_IDEA})
    )

    assert output.splitlines() == [*PROPOSED_CHANGE_LINES, "Declined; no change submitted."]
    assert TOKEN not in output
    assert "review-token-42" not in output
    assert len(prompts) == 1
    assert "[y/N]" in prompts[0]
    assert_ideas_preview_request(preview_route)
    assert change_route.call_count == 0


@pytest.mark.parametrize(
    "heading",
    ["Sync ideas review example", "Async ideas review example"],
)
def test_readme_ideas_review_examples_submit_approved_review_once(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    output, preview_route, change_route, prompts = run_ideas_example(
        monkeypatch, heading, "y", httpx.Response(200, json={"idea": CHANGED_IDEA})
    )

    assert output.splitlines() == [*PROPOSED_CHANGE_LINES, "planned"]
    assert TOKEN not in output
    assert "review-token-42" not in output
    assert len(prompts) == 1
    assert "[y/N]" in prompts[0]
    assert_ideas_preview_request(preview_route)
    assert_ideas_change_request(change_route)


@pytest.mark.parametrize(
    "heading",
    ["Sync ideas review example", "Async ideas review example"],
)
def test_readme_ideas_review_examples_stop_on_conflict_without_resubmitting(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    output, preview_route, change_route, prompts = run_ideas_example(
        monkeypatch, heading, "y", httpx.Response(409, json=IDEA_CONFLICT)
    )

    assert output.splitlines() == [
        *PROPOSED_CHANGE_LINES,
        "Review is stale (409); stop and preview again for new approval.",
    ]
    assert TOKEN not in output
    assert "review-token-42" not in output
    assert len(prompts) == 1
    assert "[y/N]" in prompts[0]
    assert_ideas_preview_request(preview_route)
    assert_ideas_change_request(change_route)


@pytest.mark.parametrize(
    "heading",
    ["Sync ideas review example", "Async ideas review example"],
)
def test_readme_ideas_review_examples_propagate_other_errors(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    refusal = {
        "errors": [
            {
                "code": "invalid_record",
                "message": "Invalid Feedback parameters",
            }
        ]
    }
    output = io.StringIO()
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        preview_route = mock.post("https://api.getgist.com/ideas/42/status_preview").mock(
            return_value=httpx.Response(200, json={"preview": IDEA_PREVIEW})
        )
        change_route = mock.post("https://api.getgist.com/ideas/42/change_status").mock(
            return_value=httpx.Response(422, json=refusal)
        )
        with contextlib.redirect_stdout(output):
            with pytest.raises(ApiError) as raised:
                exec(compile(block, "<README example>", "exec"), {"__name__": "__main__"})

    assert raised.value.status == 422
    assert raised.value.code == "invalid_record"
    assert TOKEN not in output.getvalue()
    assert "review-token-42" not in output.getvalue()
    assert_ideas_preview_request(preview_route)
    assert_ideas_change_request(change_route)


@pytest.mark.parametrize(
    "heading",
    ["Sync idea issues example", "Async idea issues example"],
)
@pytest.mark.parametrize("github_destination_available", [True, False])
def test_readme_idea_issues_examples_use_caller_approved_inputs(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
    github_destination_available: bool,
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    monkeypatch.setenv("GIST_PROVIDER_OAUTH_TOKEN", PROVIDER_TOKEN)
    monkeypatch.setattr("uuid.uuid4", lambda: "123e4567-e89b-12d3-a456-426614174000")
    monkeypatch.setattr("time.time", lambda: 1800000000)
    block = extract_example(readme_text(), heading)
    list_payload = dict(IDEA_ISSUES_LIST)
    if not github_destination_available:
        list_payload["github_destination"] = None
    expected_payloads = [
        {"identifier": "ENG-7"},
        {
            "title": "Export reports",
            "request_id": "create-1",
            "confirm": True,
            "destination": "linear-destination-v1",
            "projects_developer_app_id": 9,
        },
    ]
    if github_destination_available:
        expected_payloads.append(
            {
                "provider": "github",
                "title": "Export reports",
                "request_id": "gh-1",
                "confirm": True,
                "repository": "acme/widgets",
                "repository_id": "33",
                "visibility": "private",
            }
        )
    expected_payloads.extend(
        [
            {
                "provider": "jira",
                "identifier": "ENG-7",
                "jira_revision": "jira-r1",
                "confirm": True,
            },
            {
                "provider": "jira",
                "title": "Export reports",
                "request_id": "jira-1",
                "confirm": True,
                "jira_revision": "jira-r1",
                "fields": {"priority": "3", "customfield_1": 2.5},
            },
            {
                "provider": "app-27",
                "provider_revision": "r1",
                "identifier": "stable-id",
                "confirm": True,
            },
            {
                "provider": "app-27",
                "provider_revision": "r1",
                "title": "Export reports",
                "request_id": "app-1",
                "confirm": True,
            },
            {
                "provider": "jira",
                "title": "Export reports",
                "request_id": "jira-2",
                "confirm": True,
                "jira_revision": "jira-stale",
                "fields": {},
            },
        ]
    )
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        list_route = mock.get("https://api.getgist.com/ideas/42/issues").mock(
            return_value=httpx.Response(200, json=list_payload)
        )
        search_route = mock.post("https://api.getgist.com/ideas/42/issues/search").mock(
            return_value=httpx.Response(200, json=IDEA_ISSUES_SEARCH)
        )
        create_route = mock.post("https://api.getgist.com/ideas/42/issues").mock(
            side_effect=[
                httpx.Response(200, json=list_payload) for _ in range(len(expected_payloads) - 1)
            ]
            + [httpx.Response(409, json=IDEA_ISSUES_CONFLICT)]
        )
        update_route = mock.patch("https://api.getgist.com/ideas/42/issues/7").mock(
            return_value=httpx.Response(200, json=IDEA_ISSUES_LIST)
        )
        refresh_route = mock.post("https://api.getgist.com/ideas/42/issues/7/refresh").mock(
            return_value=httpx.Response(200, json=IDEA_ISSUES_LIST)
        )
        unlink_route = mock.delete("https://api.getgist.com/ideas/42/issues/7").mock(
            return_value=httpx.Response(200, json=IDEA_ISSUES_LIST)
        )
        status_route = mock.post("https://api.getgist.com/ideas/42/issues/8/status").mock(
            return_value=httpx.Response(200, json={"accepted": True, "detail": "kept"})
        )
        output = run_example(block)

    expected_output = [
        "linear ENG-7 In Progress",
        "app-27 ENG-7 Open",
        "github acme/widgets#8 Open",
        "jira ENG-7 Open",
        "providers: ['app-27']",
        "github: acme/widgets" if github_destination_available else "github: None",
        "jira: jira-r1",
        "matches: ['ext-7']",
        "linked: ENG-7",
    ]
    if not github_destination_available:
        expected_output.append("GitHub destination unavailable; skipping GitHub creation.")
    expected_output.extend(
        [
            "updated providers: ['app-27']",
            "refreshed: ['ENG-7', 'ENG-7', 'acme/widgets#8', 'ENG-7']",
            "remaining: ['ENG-7', 'ENG-7', 'acme/widgets#8', 'ENG-7']",
            "accepted: True",
            "conflict: not_valid",
        ]
    )
    assert output.splitlines() == expected_output
    assert TOKEN not in output
    assert PROVIDER_TOKEN not in output
    assert list_route.call_count == 1
    list_request = list_route.calls[0].request
    assert list_request.method == "GET"
    assert list_request.headers["authorization"] == f"Bearer {TOKEN}"
    assert list_request.content == b""
    assert "content-type" not in list_request.headers
    assert "?" not in str(list_request.url)
    assert search_route.call_count == 1
    search_request = search_route.calls[0].request
    assert search_request.method == "POST"
    assert search_request.headers["authorization"] == f"Bearer {TOKEN}"
    assert search_request.headers["content-type"] == "application/json"
    assert json.loads(search_request.content) == {
        "provider": "app-27",
        "query": "Export report",
    }
    assert "?" not in str(search_request.url)
    assert create_route.call_count == len(expected_payloads)
    for call, payload in zip(create_route.calls, expected_payloads, strict=True):
        request = call.request
        assert request.method == "POST"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == payload
        assert "?" not in str(request.url)
    assert update_route.call_count == 2
    for call, payload in zip(
        update_route.calls,
        [{"sync": False, "confirm": True}, {"sync": True, "confirm": True}],
        strict=True,
    ):
        request = call.request
        assert request.method == "PATCH"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == payload
        assert "?" not in str(request.url)
    assert refresh_route.call_count == 1
    refresh_request = refresh_route.calls[0].request
    assert refresh_request.method == "POST"
    assert refresh_request.headers["authorization"] == f"Bearer {TOKEN}"
    assert refresh_request.content == b""
    assert "content-type" not in refresh_request.headers
    assert "?" not in str(refresh_request.url)
    assert unlink_route.call_count == 1
    unlink_request = unlink_route.calls[0].request
    assert unlink_request.method == "DELETE"
    assert unlink_request.headers["authorization"] == f"Bearer {TOKEN}"
    assert unlink_request.headers["content-type"] == "application/json"
    assert json.loads(unlink_request.content) == {"confirm": True}
    assert "?" not in str(unlink_request.url)
    assert status_route.call_count == 1
    status_request = status_route.calls[0].request
    assert status_request.method == "POST"
    assert status_request.headers["authorization"] == f"Bearer {PROVIDER_TOKEN}"
    assert status_request.headers["content-type"] == "application/json"
    assert json.loads(status_request.content) == {
        "delivery_id": "123e4567-e89b-12d3-a456-426614174000",
        "timestamp": 1800000000,
        "external_id": "ext-7",
        "state_type": "completed",
    }
    assert "?" not in str(status_request.url)


@pytest.mark.parametrize(
    "heading",
    ["Sync insights example", "Async insights example"],
)
@pytest.mark.parametrize("status", ["queued", "running", "completed", "failed"])
def test_readme_insights_examples_use_date_filters_and_preserve_explicit_nulls(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
    status: str,
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    list_url = (
        "https://api.getgist.com/insights?origin=external&kind=asked&idea_id=7"
        "&page=1&per_page=20&from=2026-01-01&to=2026-02-01"
    )
    updated = {
        **README_INSIGHT,
        "kind": "struggled",
        "quote": "Export selected rows",
        "source_url": None,
    }
    cleared = {**README_INSIGHT, "idea_id": None, "source_url": None}
    queued = {"status": "queued"}
    result: dict[str, object] = {"status": status}
    if status == "completed":
        result["candidates"] = [{"quote": "Need a calendar", "message": 1, "kind": "asked"}]
    elif status == "failed":
        result["error"] = "outcome_unknown"
    conflict = {
        "errors": [
            {
                "code": "not_unique",
                "field": "request_id",
                "value": None,
                "message": "Request already used",
            }
        ]
    }

    def create_handler(request: httpx.Request) -> httpx.Response:
        payload = json.loads(request.content)
        if payload["origin"] == "external":
            assert payload["request_id"] == "case-12"
            return httpx.Response(200, json={"insight": README_INSIGHT})
        if payload["kind"] == "asked":
            assert payload["quote_start"] == 0
            assert payload["quote_length"] == 18
            return httpx.Response(200, json={"insight": README_NATIVE_INSIGHT})
        return httpx.Response(409, json=conflict)

    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        list_route = mock.get(list_url).mock(
            return_value=httpx.Response(
                200,
                json={
                    "insights": [README_INSIGHT],
                    "total_count": 1,
                    "pages": {"next": "https://api.getgist.com/insights?page=2"},
                },
            )
        )
        find_route = mock.get("https://api.getgist.com/insights/42").mock(
            return_value=httpx.Response(200, json={"insight": README_INSIGHT})
        )
        create_route = mock.post("https://api.getgist.com/insights").mock(
            side_effect=create_handler
        )
        patch_route = mock.patch("https://api.getgist.com/insights/42").mock(
            side_effect=[
                httpx.Response(200, json={"insight": updated}),
                httpx.Response(200, json={"insight": cleared}),
            ]
        )
        extract_route = mock.post("https://api.getgist.com/insights/extractions").mock(
            return_value=httpx.Response(200, json={"extraction": queued})
        )
        extraction_route = mock.get(
            "https://api.getgist.com/insights/extractions/interview-42"
        ).mock(return_value=httpx.Response(200, json={"extraction": result}))
        output = run_example(block)

    assert output.splitlines() == [
        "Export all results",
        "has next: True",
        "found: Export all results 7",
        "external: 42 external",
        "native: 43 0 18",
        "updated: struggled None",
        "cleared: None None",
        "conflict: not_unique",
        "transcript: queued",
        "extraction: completed 1" if status == "completed" else f"extraction: {status}",
    ]
    assert TOKEN not in output
    assert list_route.call_count == 1
    list_request = list_route.calls[0].request
    assert list_request.method == "GET"
    assert list_request.headers["authorization"] == f"Bearer {TOKEN}"
    assert str(list_request.url) == list_url
    assert list_request.content == b""
    assert "content-type" not in list_request.headers
    assert find_route.call_count == 1
    find_request = find_route.calls[0].request
    assert find_request.method == "GET"
    assert find_request.headers["authorization"] == f"Bearer {TOKEN}"
    assert str(find_request.url) == "https://api.getgist.com/insights/42"
    assert find_request.content == b""
    assert "content-type" not in find_request.headers
    assert create_route.call_count == 3
    expected_payloads = [
        {
            "origin": "external",
            "kind": "asked",
            "quote": "Export all results",
            "said_at": "2026-12-01T09:00:00Z",
            "source_name": "Support call",
            "source_url": "https://example.org/cases/12",
            "external_id": "case-12",
            "idea_id": 7,
            "contact_id": 9,
            "request_id": "case-12",
        },
        {
            "origin": "gist",
            "conversation_id": 42,
            "message_id": 7,
            "quote": "Export all results",
            "quote_start": 0,
            "quote_length": 18,
            "kind": "asked",
            "idea_id": 7,
            "request_id": "gist-1",
        },
        {
            "origin": "gist",
            "conversation_id": 42,
            "message_id": 7,
            "quote": "Export",
            "quote_start": 0,
            "quote_length": 6,
            "kind": "struggled",
            "idea_id": 7,
            "request_id": "gist-1",
        },
    ]
    for call, payload in zip(create_route.calls, expected_payloads, strict=True):
        request = call.request
        assert request.method == "POST"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == payload
        assert "?" not in str(request.url)
    assert json.loads(create_route.calls[1].request.content)["quote_start"] == 0
    assert type(json.loads(create_route.calls[1].request.content)["quote_start"]) is int
    assert patch_route.call_count == 2
    expected_patch_payloads = [
        {"kind": "struggled", "quote": "Export selected rows", "source_url": None},
        {"idea_id": None, "source_url": None},
    ]
    for call, payload in zip(patch_route.calls, expected_patch_payloads, strict=True):
        request = call.request
        assert request.method == "PATCH"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == payload
        assert str(request.url) == "https://api.getgist.com/insights/42"
    assert patch_route.calls[0].request.content == (
        b'{"kind":"struggled","quote":"Export selected rows","source_url":null}'
    )
    assert patch_route.calls[1].request.content == b'{"idea_id":null,"source_url":null}'
    assert extract_route.call_count == 1
    extract_request = extract_route.calls[0].request
    assert extract_request.method == "POST"
    assert extract_request.headers["authorization"] == f"Bearer {TOKEN}"
    assert extract_request.headers["content-type"] == "application/json"
    assert str(extract_request.url) == "https://api.getgist.com/insights/extractions"
    assert json.loads(extract_request.content) == {
        "request_id": "interview-42",
        "confirm": True,
        "messages": [
            {"from": "teammate", "text": "We export every Friday."},
            {"from": "customer", "text": "Need a calendar for me@example.org"},
        ],
    }
    assert extraction_route.call_count == 1
    extraction_request = extraction_route.calls[0].request
    assert extraction_request.method == "GET"
    assert extraction_request.headers["authorization"] == f"Bearer {TOKEN}"
    assert str(extraction_request.url) == (
        "https://api.getgist.com/insights/extractions/interview-42"
    )
    assert extraction_request.content == b""
    assert "content-type" not in extraction_request.headers


@pytest.mark.parametrize(
    "heading",
    ["Sync boards and roadmap example", "Async boards and roadmap example"],
)
def test_readme_boards_and_roadmap_examples_run_both_modes(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    boards_url = "https://api.getgist.com/boards?page=1&per_page=20"
    board_url = "https://api.getgist.com/boards/3"
    roadmap_url = "https://api.getgist.com/roadmap?board_id=3&status=planned&page=1&per_page=20"
    post_url = "https://api.getgist.com/roadmap/7"

    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        boards_route = mock.get(boards_url).mock(
            return_value=httpx.Response(
                200,
                json={"boards": [README_BOARD], "total_count": 1, "pages": {}},
            )
        )
        board_route = mock.get(board_url).mock(
            return_value=httpx.Response(200, json={"board": README_BOARD})
        )
        roadmap_route = mock.get(roadmap_url).mock(
            return_value=httpx.Response(
                200,
                json={"roadmap": [README_POST], "total_count": 1, "pages": {}},
            )
        )
        post_route = mock.get(post_url).mock(
            return_value=httpx.Response(200, json={"post": README_POST})
        )
        output = run_example(block)

    assert output.splitlines() == [
        "board: 3 Feature requests",
        "boards next: False",
        "found board: Feature requests",
        "post: 7 Export filtered reports planned",
        "roadmap next: False",
        "found post: 7 Export filtered reports 12",
    ]
    assert TOKEN not in output
    for route, url in (
        (boards_route, boards_url),
        (board_route, board_url),
        (roadmap_route, roadmap_url),
        (post_route, post_url),
    ):
        assert route.call_count == 1
        request = route.calls[0].request
        assert request.method == "GET"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        assert str(request.url) == url
        assert request.content == b""
        assert "content-type" not in request.headers


@pytest.mark.parametrize(
    "heading",
    ["Sync private posts example", "Async private posts example"],
)
def test_readme_private_posts_examples_run_both_modes(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    list_url = "https://api.getgist.com/posts?state=draft&idea_id=42&page=1&per_page=20"
    find_url = "https://api.getgist.com/posts/7"
    create_url = "https://api.getgist.com/posts"
    update_url = "https://api.getgist.com/posts/7"
    update_payload = {
        "title": "Export filtered reports",
        "body_html": "<p>Download the selected rows.</p>",
        "board_id": 3,
        "assignee_id": None,
        "version": 2,
    }

    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        list_route = mock.get(list_url).mock(
            return_value=httpx.Response(
                200,
                json={"posts": [README_PRIVATE_POST], "total_count": 1, "pages": {}},
            )
        )
        find_route = mock.get(find_url).mock(
            return_value=httpx.Response(200, json={"post": README_PRIVATE_POST})
        )
        create_route = mock.post(create_url).mock(
            side_effect=[
                httpx.Response(200, json={"post": README_PRIVATE_POST}),
                httpx.Response(409, json=README_PRIVATE_CONFLICT),
            ]
        )
        update_route = mock.patch(update_url).mock(
            return_value=httpx.Response(200, json={"post": README_PRIVATE_UPDATED})
        )
        output = run_example(block)

    assert output.splitlines() == [
        "post: 7 draft Export filtered report",
        "posts next: False",
        "found: draft 2 5",
        "created: 7 42 draft",
        "updated: 3 3 None",
        "duplicate: not_valid",
    ]
    assert TOKEN not in output
    assert list_route.call_count == 1
    assert find_route.call_count == 1
    assert create_route.call_count == 2
    assert update_route.call_count == 1
    for call in list_route.calls:
        request = call.request
        assert request.method == "GET"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        assert request.content == b""
        assert "content-type" not in request.headers
    for call in find_route.calls:
        request = call.request
        assert request.method == "GET"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        assert request.content == b""
        assert "content-type" not in request.headers
    for call in create_route.calls:
        request = call.request
        assert request.method == "POST"
        assert request.headers["authorization"] == f"Bearer {TOKEN}"
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == {"idea_id": 42}
    update_request = update_route.calls[0].request
    assert update_request.method == "PATCH"
    assert update_request.headers["authorization"] == f"Bearer {TOKEN}"
    assert update_request.headers["content-type"] == "application/json"
    assert update_request.content == (
        b'{"title":"Export filtered reports",'
        b'"body_html":"<p>Download the selected rows.</p>",'
        b'"board_id":3,"assignee_id":null,"version":2}'
    )
    assert json.loads(update_request.content) == update_payload
    assert all(
        call.request.url.path.split("/")[-1]
        not in {
            "preview",
            "publish",
            "unpublish",
            "status_preview",
            "change_status",
        }
        for call in mock.calls
    )


def run_posts_publication_example(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
    answers: tuple[str, str, str],
    publish_response: httpx.Response | None = None,
    change_response: httpx.Response | None = None,
) -> tuple[str, Any, Any, Any, Any, Any, list[str]]:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    prompts: list[str] = []
    pending = iter(answers)

    def answer(prompt: str) -> str:
        prompts.append(prompt)
        return next(pending)

    monkeypatch.setattr("builtins.input", answer)
    if publish_response is None:
        publish_response = httpx.Response(200, json={"post": README_PUBLISHED_POST})
    if change_response is None:
        change_response = httpx.Response(200, json={"post": README_CHANGED_POST})
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        preview_route = mock.post("https://api.getgist.com/posts/7/preview").mock(
            return_value=httpx.Response(200, json={"preview": README_POST_PREVIEW})
        )
        publish_route = mock.post("https://api.getgist.com/posts/7/publish").mock(
            return_value=publish_response
        )
        unpublish_route = mock.post("https://api.getgist.com/posts/9/unpublish").mock(
            return_value=httpx.Response(200, json={"post": README_UNPUBLISHED_POST})
        )
        status_preview_route = mock.post("https://api.getgist.com/posts/8/status_preview").mock(
            return_value=httpx.Response(200, json={"preview": README_STATUS_PREVIEW})
        )
        change_route = mock.post("https://api.getgist.com/posts/8/change_status").mock(
            return_value=change_response
        )
        output = run_example(block)
    return (
        output,
        preview_route,
        publish_route,
        unpublish_route,
        status_preview_route,
        change_route,
        prompts,
    )


def _assert_post_request(route: Any, expected_path: str, expected: dict[str, Any]) -> None:
    assert route.call_count == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert request.url.path == expected_path
    assert request.headers["authorization"] == f"Bearer {TOKEN}"
    assert request.headers["content-type"] == "application/json"
    assert json.loads(request.content) == expected


def _assert_no_query(*routes: Any) -> None:
    assert all("?" not in str(call.request.url) for route in routes for call in route.calls)


def _assert_publication_preview_requests(preview_route: Any, status_preview_route: Any) -> None:
    _assert_post_request(preview_route, "/posts/7/preview", {"version": 2, "status": "planned"})
    _assert_post_request(
        status_preview_route,
        "/posts/8/status_preview",
        {"version": 4, "status": "planned", "update_both": False},
    )
    body = json.loads(status_preview_route.calls[0].request.content)
    assert body["update_both"] is False


@pytest.mark.parametrize(
    "heading",
    ["Sync private post publication example", "Async private post publication example"],
)
def test_readme_posts_publication_examples_decline_without_publishing(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    output, preview_route, publish_route, unpublish_route, status_route, change_route, prompts = (
        run_posts_publication_example(monkeypatch, heading, ("", "", ""))
    )

    assert output.splitlines() == [
        POST_PREVIEW_OUTPUT,
        "Declined; no publication submitted.",
        "Declined; no unpublish submitted.",
        STATUS_PREVIEW_OUTPUT,
        "Declined; no status change submitted.",
    ]
    assert TOKEN not in output
    assert "post-preview-review-7" not in output
    assert "status-preview-review-8" not in output
    assert len(prompts) == 3
    assert all("[y/N]" in prompt for prompt in prompts)
    _assert_publication_preview_requests(preview_route, status_route)
    assert unpublish_route.call_count == 0
    assert publish_route.call_count == 0
    assert change_route.call_count == 0


@pytest.mark.parametrize(
    "heading",
    ["Sync private post publication example", "Async private post publication example"],
)
def test_readme_posts_publication_examples_require_separate_approvals(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    output, preview_route, publish_route, unpublish_route, status_route, change_route, prompts = (
        run_posts_publication_example(monkeypatch, heading, ("y", "", ""))
    )

    assert output.splitlines() == [
        POST_PREVIEW_OUTPUT,
        "published: published 3 planned",
        "Declined; no unpublish submitted.",
        STATUS_PREVIEW_OUTPUT,
        "Declined; no status change submitted.",
    ]
    assert len(prompts) == 3
    _assert_publication_preview_requests(preview_route, status_route)
    _assert_post_request(
        publish_route,
        "/posts/7/publish",
        {"version": 2, "status": "planned", "review": "post-preview-review-7"},
    )
    assert unpublish_route.call_count == 0
    assert change_route.call_count == 0


@pytest.mark.parametrize(
    "heading",
    ["Sync private post publication example", "Async private post publication example"],
)
def test_readme_posts_publication_examples_approve_previewed_reviews(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    output, preview_route, publish_route, unpublish_route, status_route, change_route, prompts = (
        run_posts_publication_example(monkeypatch, heading, ("yes", "y", "Y"))
    )

    assert output.splitlines() == [
        POST_PREVIEW_OUTPUT,
        "published: published 3 planned",
        "unpublished: unpublished 5",
        STATUS_PREVIEW_OUTPUT,
        "changed: planned 5 published",
    ]
    assert TOKEN not in output
    assert "post-preview-review-7" not in output
    assert "status-preview-review-8" not in output
    assert len(prompts) == 3
    _assert_publication_preview_requests(preview_route, status_route)
    _assert_post_request(
        publish_route,
        "/posts/7/publish",
        {"version": 2, "status": "planned", "review": "post-preview-review-7"},
    )
    _assert_post_request(unpublish_route, "/posts/9/unpublish", {"version": 4})
    _assert_post_request(
        change_route,
        "/posts/8/change_status",
        {
            "version": 4,
            "status": "planned",
            "update_both": False,
            "review": "status-preview-review-8",
        },
    )
    change_body = json.loads(change_route.calls[0].request.content)
    assert change_body["update_both"] is False
    _assert_no_query(preview_route, publish_route, unpublish_route, status_route, change_route)


@pytest.mark.parametrize(
    "heading",
    ["Sync private post publication example", "Async private post publication example"],
)
def test_readme_posts_publication_examples_stop_on_stale_review_without_resubmitting(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    conflict = httpx.Response(409, json=README_PRIVATE_CONFLICT)
    output, preview_route, publish_route, unpublish_route, status_route, change_route, prompts = (
        run_posts_publication_example(
            monkeypatch,
            heading,
            ("y", "y", "y"),
            publish_response=conflict,
            change_response=httpx.Response(409, json=README_PRIVATE_CONFLICT),
        )
    )

    assert output.splitlines() == [
        POST_PREVIEW_OUTPUT,
        STALE_REVIEW_OUTPUT,
        "unpublished: unpublished 5",
        STATUS_PREVIEW_OUTPUT,
        STALE_REVIEW_OUTPUT,
    ]
    assert len(prompts) == 3
    _assert_publication_preview_requests(preview_route, status_route)
    _assert_post_request(
        publish_route,
        "/posts/7/publish",
        {"version": 2, "status": "planned", "review": "post-preview-review-7"},
    )
    _assert_post_request(unpublish_route, "/posts/9/unpublish", {"version": 4})
    _assert_post_request(
        change_route,
        "/posts/8/change_status",
        {
            "version": 4,
            "status": "planned",
            "update_both": False,
            "review": "status-preview-review-8",
        },
    )
    assert [
        route.call_count
        for route in (preview_route, publish_route, unpublish_route, status_route, change_route)
    ] == [1, 1, 1, 1, 1]


@pytest.mark.parametrize(
    "heading",
    ["Sync news shipping preview example", "Async news shipping preview example"],
)
def test_readme_news_shipping_preview_examples_inspect_changes_without_logging_review(
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    monkeypatch.setenv("GIST_API_KEY", TOKEN)
    block = extract_example(readme_text(), heading)
    url = "https://api.getgist.com/news_centers/3/news_items/shipping_preview"
    with respx.mock(assert_all_mocked=True, assert_all_called=False) as mock:
        route = mock.post(url).mock(
            return_value=httpx.Response(200, json={"preview": README_SHIPPING_PREVIEW})
        )
        output = run_example(block)
        requests = [call.request for call in mock.calls]

    assert output.splitlines() == [
        "change: 42 open -> shipped planned -> planned published",
        "change: 57 planned -> shipped None -> None None",
        "review present: True",
    ]
    assert TOKEN not in output
    assert "shipping-review-token-3" not in output
    assert route.call_count == 1
    assert len(requests) == 1
    request = requests[0]
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == f"Bearer {TOKEN}"
    assert request.headers["content-type"] == "application/json"
    assert json.loads(request.content) == {
        "idea_ids": [42, 57],
        "ship_posts_on_publish": False,
    }
    assert "?" not in str(request.url)
    assert all(b"shipping_review" not in call.content for call in requests)
    assert all("/publish" not in call.url.path for call in requests)


def test_readme_preserves_issue_warnings_and_smoke_limits() -> None:
    text = readme_text()
    assert "teammates.find" in text and "teammates.find_by" in text
    assert "ServerError" in text
    assert "collections.update" in text
    assert "articles.list" in text
    assert "articles.search" in text
    assert "pass page=" in text
    assert "scripts/smoke.py" in text
    assert "never in CI" in text or "never call Gist" in text
    assert "counts" in text.lower() and "skip" in text.lower()
