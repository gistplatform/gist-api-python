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
    ConnectionError,
    List,
    PermissionError,
    ServerError,
    UnprocessableEntityError,
)

CONVERTED_TICKET = {
    "id": 7,
    "number": 42,
    "kind": "customer",
    "title": "Charged twice",
    "conversation_id": 42,
    "team_assigned_id": None,
    "teammate_assigned_id": None,
}


@pytest.fixture
def conversations(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").conversations


def _json_body(route: respx.Route) -> Any:
    return json.loads(route.calls[-1].request.content)


def _collect_auto(mode: str, run: Callable[[Any], Any], page: Any) -> list[Any]:
    if mode == "sync":
        return list(page.auto_paging_iter())

    async def gather() -> list[Any]:
        return [item async for item in page.auto_paging_iter()]

    return run(gather())


@pytest.mark.case("RES-101")
@pytest.mark.operation("conversations.list")
def test_conversations_list_requests_query_params_and_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/conversations?status=open&page=2").mock(
        return_value=httpx.Response(
            200,
            json={
                "conversations": [{"id": 1, "status": "open"}],
                "pages": {},
            },
        )
    )

    page = run(conversations.list(status="open", page=2))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "status": "open"}]
    assert page.pages == {}
    assert len(route.calls) == 1


@pytest.mark.case("RES-102")
@pytest.mark.operation("conversations.list")
def test_conversations_list_treats_empty_conversations_object_as_empty_list(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/conversations").mock(
        return_value=httpx.Response(200, json={"conversations": {}})
    )

    page = run(conversations.list())

    assert page.to_list() == []
    assert len(page) == 0
    assert len(route.calls) == 1


@pytest.mark.case("RES-103")
@pytest.mark.operation("conversations.list")
def test_conversations_list_sends_starting_after_and_order_by(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get(
        "https://api.getgist.com/conversations?starting_after=abc&order_by=updated_at"
    ).mock(
        return_value=httpx.Response(
            200,
            json={"conversations": [{"id": 2}], "pages": {}},
        )
    )

    page = run(conversations.list(starting_after="abc", order_by="updated_at"))

    assert page.to_list() == [{"id": 2}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-104")
@pytest.mark.operation("conversations.search")
def test_conversations_search_posts_filter_query_with_query_params(
    mode: str,
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    filter_query = [{"field": "state", "operator": "=", "value": "open"}]
    snapshot = copy.deepcopy(filter_query)
    route = respx_mock.post("https://api.getgist.com/conversations/search?per_page=1").mock(
        return_value=httpx.Response(
            200,
            json={"conversations": [{"id": 1}], "pages": {}},
        )
    )

    page = run(conversations.search(filter_query, per_page=1))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1}]
    assert len(route.calls) == 1
    assert _json_body(route) == {"filter_query": snapshot}
    assert filter_query == snapshot


@pytest.mark.case("RES-105")
@pytest.mark.operation("conversations.search")
def test_conversations_search_defaults_filter_query_to_empty_array(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations/search").mock(
        return_value=httpx.Response(200, json={"conversations": [], "pages": {}})
    )

    page = run(conversations.search())

    assert page.to_list() == []
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"filter_query":[]}'


@pytest.mark.case("RES-106")
@pytest.mark.operation("conversations.search")
def test_conversations_search_reposts_snapshotted_nested_body_for_next_page(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    filter_query = [
        {
            "criteria": [{"key": "state", "operator": "=", "value": "open"}],
            "nested": {"labels": ["billing"]},
        }
    ]
    snapshot = copy.deepcopy(filter_query)
    next_url = "https://api.getgist.com/conversations/search?page=2&per_page=1"
    first = respx_mock.post("https://api.getgist.com/conversations/search?per_page=1").mock(
        return_value=httpx.Response(
            200,
            json={
                "conversations": [{"id": 1}],
                "pages": {"next": next_url},
            },
        )
    )
    second = respx_mock.post(next_url).mock(
        return_value=httpx.Response(
            200,
            json={"conversations": [{"id": 2}], "pages": {}},
        )
    )

    page1 = run(conversations.search(filter_query, per_page=1))
    assert filter_query == snapshot
    filter_query[0]["criteria"][0]["value"] = "closed"
    filter_query[0]["nested"]["labels"].append("sales")
    page2 = run(page1.next_page())

    assert page2.to_list() == [{"id": 2}]
    assert len(first.calls) == 1
    assert len(second.calls) == 1
    assert _json_body(first) == {"filter_query": snapshot}
    assert _json_body(second) == {"filter_query": snapshot}


@pytest.mark.case("RES-107")
@pytest.mark.operation("conversations.search")
def test_conversations_search_auto_pages_over_post(
    mode: str,
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    filter_query = [{"field": "state", "operator": "=", "value": "open"}]
    next_url = "https://api.getgist.com/conversations/search?page=2&per_page=1"
    respx_mock.post("https://api.getgist.com/conversations/search?per_page=1").mock(
        return_value=httpx.Response(
            200,
            json={
                "conversations": [{"id": 1}],
                "pages": {"next": next_url},
            },
        )
    )
    second = respx_mock.post(next_url).mock(
        return_value=httpx.Response(
            200,
            json={"conversations": [{"id": 2}], "pages": {}},
        )
    )

    page = run(conversations.search(filter_query, per_page=1))
    records = _collect_auto(mode, run, page)

    assert records == [{"id": 1}, {"id": 2}]
    assert len(second.calls) == 1
    assert _json_body(second) == {"filter_query": filter_query}


@pytest.mark.case("RES-108")
@pytest.mark.operation("conversations.search")
def test_conversations_search_follows_cursor_link_and_reposts_body(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    next_url = "https://api.getgist.com/conversations/search?starting_after=xyz"

    def respond(request: httpx.Request) -> httpx.Response:
        if str(request.url) == next_url:
            return httpx.Response(200, json={"conversations": [{"id": 2}], "pages": {}})
        return httpx.Response(
            200,
            json={
                "conversations": [{"id": 1}],
                "pages": {"next": next_url},
            },
        )

    respx_mock.post("https://api.getgist.com/conversations/search").mock(side_effect=respond)

    page = run(conversations.search())
    page2 = run(page.next_page())

    requests = [call.request for call in respx_mock.calls]
    assert page2.to_list() == [{"id": 2}]
    assert [str(request.url) for request in requests] == [
        "https://api.getgist.com/conversations/search",
        next_url,
    ]
    assert requests[1].content == b'{"filter_query":[]}'


@pytest.mark.case("RES-109")
@pytest.mark.operation("conversations.search")
def test_conversations_search_posts_foreign_next_link_against_api_origin(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    filter_query = [
        {
            "criteria": [{"key": "state", "operator": "=", "value": "open"}],
            "nested": {"labels": ["billing"]},
        }
    ]
    snapshot = copy.deepcopy(filter_query)
    next_url = "https://api.getgist.com/conversations/search?page=2"

    def respond(request: httpx.Request) -> httpx.Response:
        if str(request.url) == next_url:
            return httpx.Response(200, json={"conversations": [{"id": 2}], "pages": {}})
        return httpx.Response(
            200,
            json={
                "conversations": [{"id": 1}],
                "pages": {"next": "https://evil.example/conversations/search?page=2"},
            },
        )

    respx_mock.post("https://api.getgist.com/conversations/search").mock(side_effect=respond)

    page = run(conversations.search(filter_query))
    page2 = run(page.next_page())

    requests = [call.request for call in respx_mock.calls]
    assert page2.to_list() == [{"id": 2}]
    assert [str(request.url) for request in requests] == [
        "https://api.getgist.com/conversations/search",
        next_url,
    ]
    assert json.loads(requests[1].content) == {"filter_query": snapshot}
    assert filter_query == snapshot
    assert all("evil.example" not in str(request.url) for request in requests)


@pytest.mark.case("RES-110")
@pytest.mark.operation("conversations.search")
def test_conversations_search_does_not_retry_503(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations/search").mock(
        return_value=httpx.Response(
            503,
            json={"status": "error", "errors": "Unavailable"},
        )
    )

    with pytest.raises(ServerError, match="Unavailable"):
        run(conversations.search())

    assert len(route.calls) == 1


@pytest.mark.case("RES-111")
@pytest.mark.operation("conversations.search")
def test_conversations_search_treats_empty_conversations_object_as_empty_list(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations/search").mock(
        return_value=httpx.Response(200, json={"conversations": {}})
    )

    page = run(conversations.search())

    assert page.to_list() == []
    assert len(page) == 0
    assert len(route.calls) == 1


@pytest.mark.case("RES-112")
@pytest.mark.operation("conversations.find")
def test_conversations_find_fetches_by_id_and_unwraps_conversation(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/conversations/5").mock(
        return_value=httpx.Response(
            200,
            json={"conversation": {"id": 5, "title": "Help"}},
        )
    )

    result = run(conversations.find(5))

    assert result == {"id": 5, "title": "Help"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-113")
@pytest.mark.operation("conversations.find")
def test_conversations_find_rejects_null_id_before_io(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(conversations.find(None))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-114")
@pytest.mark.operation("conversations.create")
def test_conversations_create_posts_attributes_and_unwraps_conversation(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations").mock(
        return_value=httpx.Response(
            201,
            json={"conversation": {"id": 3, "subject": "Help"}},
        )
    )

    result = run(conversations.create(subject="Help"))

    assert result == {"id": 3, "subject": "Help"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"subject":"Help"}'


@pytest.mark.case("RES-114")
@pytest.mark.operation("conversations.create")
def test_conversations_create_maps_from_keyword_and_preserves_literal_keys(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations").mock(
        return_value=httpx.Response(201, json={"conversation": {"id": 3}})
    )
    attrs = {"from": {"id": 1}, "from_": "literal", "body": "hi"}
    snapshot = copy.deepcopy(attrs)

    result = run(conversations.create(attrs, from_={"email": "ada@example.com"}))

    assert result == {"id": 3}
    assert len(route.calls) == 1
    assert _json_body(route) == {
        "from": {"email": "ada@example.com"},
        "from_": "literal",
        "body": "hi",
    }
    assert attrs == snapshot


@pytest.mark.case("RES-115")
@pytest.mark.operation("conversations.update")
def test_conversations_update_patches_attributes_and_unwraps_conversation(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/conversations/5").mock(
        return_value=httpx.Response(
            200,
            json={"conversation": {"id": 5, "title": "Renamed"}},
        )
    )

    result = run(conversations.update(5, title="Renamed"))

    assert result == {"id": 5, "title": "Renamed"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"title":"Renamed"}'


@pytest.mark.case("RES-115")
@pytest.mark.operation("conversations.update")
def test_conversations_update_maps_actor_from_keyword_and_preserves_literal_key(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/conversations/5").mock(
        return_value=httpx.Response(200, json={"conversation": {"id": 5}})
    )
    attrs = {"from": {"type": "contact"}, "from_": "literal"}

    run(conversations.update(5, attrs, from_={"type": "bot"}, state="closed"))

    assert _json_body(route) == {
        "from": {"type": "bot"},
        "from_": "literal",
        "state": "closed",
    }
    assert attrs == {"from": {"type": "contact"}, "from_": "literal"}


@pytest.mark.case("RES-116")
@pytest.mark.operation("conversations.update")
def test_conversations_update_rejects_null_id_before_io(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(conversations.update(None, title="x"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-117")
@pytest.mark.operation("conversations.update")
def test_conversations_update_sends_snooze_state_attributes(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/conversations/5").mock(
        return_value=httpx.Response(
            200,
            json={"conversation": {"id": 5, "state": "snoozed"}},
        )
    )

    result = run(
        conversations.update(
            5,
            state="snoozed",
            snooze_until=1_800_000_000,
            teammate_id=9,
        )
    )

    assert result == {"id": 5, "state": "snoozed"}
    assert len(route.calls) == 1
    assert (
        route.calls[0].request.content
        == b'{"state":"snoozed","snooze_until":1800000000,"teammate_id":9}'
    )


@pytest.mark.case("RES-118")
@pytest.mark.operation("conversations.delete")
def test_conversations_delete_deletes_by_id_and_unwraps_conversation(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/conversations/5").mock(
        return_value=httpx.Response(
            200,
            json={"conversation": {"id": 5, "deleted": True}},
        )
    )

    result = run(conversations.delete(5))

    assert result == {"id": 5, "deleted": True}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b""


@pytest.mark.case("RES-119")
@pytest.mark.operation("conversations.messages")
def test_conversations_messages_lists_with_query_params_as_list(
    mode: str,
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/conversations/5/messages?page=3").mock(
        return_value=httpx.Response(
            200,
            json={
                "messages": [{"id": 11, "body": "Hi"}],
                "pages": {},
            },
        )
    )

    page = run(conversations.messages(5, page=3))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 11, "body": "Hi"}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-120")
@pytest.mark.operation("conversations.messages")
def test_conversations_messages_rejects_null_id_before_io(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(conversations.messages(None))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-121")
@pytest.mark.operation("conversations.reply")
def test_conversations_reply_posts_message_and_unwraps_message(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations/5/messages").mock(
        return_value=httpx.Response(
            201,
            json={"message": {"id": 12, "body": "Hello"}},
        )
    )

    result = run(conversations.reply(5, body="Hello"))

    assert result == {"id": 12, "body": "Hello"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"body":"Hello"}'


@pytest.mark.case("RES-122")
@pytest.mark.operation("conversations.reply")
def test_conversations_reply_rejects_blank_id_before_io(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(ValueError, match="^id is required$"):
        run(conversations.reply("", body="Hello"))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-123")
@pytest.mark.operation("conversations.reply")
def test_conversations_reply_sends_keyword_form_as_message_body(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations/5/messages").mock(
        return_value=httpx.Response(201, json={"message": {"id": 12}})
    )

    result = run(conversations.reply(5, message_type="note", body="x"))

    assert result == {"id": 12}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"message_type":"note","body":"x"}'


@pytest.mark.case("RES-123")
@pytest.mark.operation("conversations.reply")
def test_conversations_reply_maps_sender_from_keyword_and_preserves_literal_key(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations/5/messages").mock(
        return_value=httpx.Response(201, json={"message": {"id": 12}})
    )
    attrs = {"from": {"type": "contact"}, "from_": "literal", "body": "x"}

    run(conversations.reply(5, attrs, from_={"type": "bot"}))

    assert len(route.calls) == 1
    assert _json_body(route) == {
        "from": {"type": "bot"},
        "from_": "literal",
        "body": "x",
    }
    assert attrs == {"from": {"type": "contact"}, "from_": "literal", "body": "x"}


@pytest.mark.case("RES-124")
@pytest.mark.operation("conversations.reply")
def test_conversations_reply_sends_positional_symbol_keyed_map_as_body(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations/5/messages").mock(
        return_value=httpx.Response(201, json={"message": {"id": 12}})
    )

    result = run(conversations.reply(5, {"message_type": "note", "body": "x"}))

    assert result == {"id": 12}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"message_type":"note","body":"x"}'


@pytest.mark.case("RES-125")
@pytest.mark.operation("conversations.reply")
def test_conversations_reply_sends_positional_string_keyed_map_as_body(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations/5/messages").mock(
        return_value=httpx.Response(201, json={"message": {"id": 12}})
    )

    result = run(conversations.reply(5, {"message_type": "note", "body": "x"}))

    assert result == {"id": 12}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"message_type":"note","body":"x"}'


@pytest.mark.case("RES-126")
@pytest.mark.operation("conversations.assign")
def test_conversations_assign_patches_assign_endpoint_and_unwraps_conversation(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/conversations/5/assign").mock(
        return_value=httpx.Response(
            200,
            json={"conversation": {"id": 5, "assignee_id": 9}},
        )
    )

    result = run(conversations.assign(5, teammate_id=9))

    assert result == {"id": 5, "assignee_id": 9}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"teammate_id":9}'


@pytest.mark.case("RES-126")
@pytest.mark.operation("conversations.assign")
def test_conversations_assign_maps_actor_from_keyword(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/conversations/5/assign").mock(
        return_value=httpx.Response(200, json={"conversation": {"id": 5}})
    )

    run(conversations.assign(5, from_={"type": "bot"}))

    assert _json_body(route) == {"from": {"type": "bot"}}
    assert len(route.calls) == 1


@pytest.mark.case("RES-127")
@pytest.mark.operation("conversations.assign")
def test_conversations_assign_merges_positional_map_with_keyword_attributes(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/conversations/5/assign").mock(
        return_value=httpx.Response(
            200,
            json={"conversation": {"id": 5, "assignee_id": 3}},
        )
    )
    attrs = {"teammate_id": 9}

    result = run(conversations.assign(5, attrs, assignee_id=3))

    assert result == {"id": 5, "assignee_id": 3}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"teammate_id":9,"assignee_id":3}'
    assert attrs == {"teammate_id": 9}


@pytest.mark.case("RES-128")
@pytest.mark.operation("conversations.unassign")
def test_conversations_unassign_patches_assign_with_null_overriding_caller_value(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/conversations/5/assign").mock(
        return_value=httpx.Response(
            200,
            json={"conversation": {"id": 5, "assignee_id": None}},
        )
    )

    result = run(conversations.unassign(5, teammate_id=9, assignee_id=3))

    assert result == {"id": 5, "assignee_id": None}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"teammate_id":9,"assignee_id":null}'


@pytest.mark.case("RES-128")
@pytest.mark.operation("conversations.unassign")
def test_conversations_unassign_preserves_caller_map_and_maps_actor_from_keyword(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/conversations/5/assign").mock(
        return_value=httpx.Response(
            200,
            json={"conversation": {"id": 5, "assignee_id": None}},
        )
    )
    attrs = {"teammate_id": 9, "assignee_id": 3}

    result = run(conversations.unassign(5, attrs, from_={"type": "bot"}))

    assert result == {"id": 5, "assignee_id": None}
    assert _json_body(route) == {
        "teammate_id": 9,
        "assignee_id": None,
        "from": {"type": "bot"},
    }
    assert attrs == {"teammate_id": 9, "assignee_id": 3}


@pytest.mark.case("RES-129")
@pytest.mark.operation("conversations.prioritize")
def test_conversations_prioritize_patches_priority_and_unwraps_conversation(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/conversations/5/priority").mock(
        return_value=httpx.Response(
            200,
            json={"conversation": {"id": 5, "priority": "high"}},
        )
    )

    result = run(conversations.prioritize(5, priority="high"))

    assert result == {"id": 5, "priority": "high"}
    assert len(route.calls) == 1
    assert route.calls[0].request.content == b'{"priority":"high"}'


@pytest.mark.case("RES-129")
@pytest.mark.operation("conversations.prioritize")
def test_conversations_prioritize_maps_actor_from_keyword(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/conversations/5/priority").mock(
        return_value=httpx.Response(200, json={"conversation": {"id": 5}})
    )

    run(conversations.prioritize(5, from_={"type": "bot"}, priority="priority"))

    assert _json_body(route) == {
        "from": {"type": "bot"},
        "priority": "priority",
    }
    assert len(route.calls) == 1


@pytest.mark.case("RES-130")
@pytest.mark.operation("conversations.counts")
def test_conversations_counts_fetches_and_unwraps_conversation_count(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/conversations/count").mock(
        return_value=httpx.Response(
            200,
            json={"conversation_count": {"open": 4, "closed": 2}},
        )
    )

    result = run(conversations.counts())

    assert result == {"open": 4, "closed": 2}
    assert len(route.calls) == 1


@pytest.mark.case("RES-131")
@pytest.mark.operation("conversations.team_counts")
def test_conversations_team_counts_fetches_and_unwraps_conversation_count(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/conversations/count/teams").mock(
        return_value=httpx.Response(
            200,
            json={"conversation_count": {"Support": 3}},
        )
    )

    result = run(conversations.team_counts())

    assert result == {"Support": 3}
    assert len(route.calls) == 1


@pytest.mark.case("RES-132")
@pytest.mark.operation("conversations.teammate_counts")
def test_conversations_teammate_counts_fetches_and_unwraps_conversation_count(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/conversations/count/teammates").mock(
        return_value=httpx.Response(
            200,
            json={"conversation_count": {"Ada": 5}},
        )
    )

    result = run(conversations.teammate_counts())

    assert result == {"Ada": 5}
    assert len(route.calls) == 1


@pytest.mark.case("RES-133")
@pytest.mark.operation("conversations.tag")
def test_conversations_tag_posts_tags_and_unwraps_conversation(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations/5/tags").mock(
        return_value=httpx.Response(
            200,
            json={"conversation": {"id": 5, "tags": [{"id": 1, "name": "billing"}]}},
        )
    )
    tags = ["billing"]

    result = run(conversations.tag(5, tags=tags))

    assert result == {"id": 5, "tags": [{"id": 1, "name": "billing"}]}
    assert len(route.calls) == 1
    assert _json_body(route) == {"tags": ["billing"]}
    assert tags == ["billing"]


@pytest.mark.case("RES-133")
@pytest.mark.operation("conversations.tag")
def test_conversations_tag_preserves_from_underscore_key(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations/5/tags").mock(
        return_value=httpx.Response(200, json={"conversation": {"id": 5}})
    )

    run(conversations.tag(5, {"from": "literal"}, from_="keyword"))

    assert _json_body(route) == {"from": "literal", "from_": "keyword"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-134")
@pytest.mark.operation("conversations.untag")
def test_conversations_untag_deletes_with_json_body_and_unwraps_conversation(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/conversations/5/tags").mock(
        return_value=httpx.Response(
            200,
            json={"conversation": {"id": 5, "tags": []}},
        )
    )

    result = run(conversations.untag(5, message_id=1, tag_id=2))

    assert result == {"id": 5, "tags": []}
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "DELETE"
    assert request.headers["content-type"] == "application/json"
    assert request.content == b'{"message_id":1,"tag_id":2}'


@pytest.mark.case("RES-134")
@pytest.mark.operation("conversations.untag")
def test_conversations_untag_preserves_from_underscore_key(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/conversations/5/tags").mock(
        return_value=httpx.Response(200, json={"conversation": {"id": 5}})
    )

    run(conversations.untag(5, {"from": "literal"}, from_="keyword"))

    assert _json_body(route) == {"from": "literal", "from_": "keyword"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-343")
@pytest.mark.operation("conversations.convert_to_ticket")
def test_conversations_convert_to_ticket_posts_attributes_and_unwraps_201_ticket(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/conversations/42/convert"
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(201, json={"ticket": CONVERTED_TICKET})
    )

    result = run(
        conversations.convert_to_ticket(
            42,
            ticket_type_id=9,
            title="Charged twice",
            skip_notifications=False,
            teammate_id=5,
        )
    )

    assert result == CONVERTED_TICKET
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.method == "POST"
    assert str(request.url) == url
    assert request.headers["authorization"] == "Bearer tok"
    assert request.headers["content-type"] == "application/json"
    assert request.content == (
        b'{"ticket_type_id":9,"title":"Charged twice","skip_notifications":false,"teammate_id":5}'
    )


@pytest.mark.case("RES-344")
@pytest.mark.operation("conversations.convert_to_ticket")
def test_conversations_convert_to_ticket_keeps_existing_ticket_in_duplicate_409_without_replay(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    url = "https://api.getgist.com/conversations/42/convert"
    client = make_client(access_token="tok", max_retries=2)
    route = respx_mock.post(url).mock(
        side_effect=[
            httpx.Response(201, json={"ticket": CONVERTED_TICKET}),
            httpx.Response(409, json={"ticket": CONVERTED_TICKET}),
        ]
    )

    first = run(client.conversations.convert_to_ticket(42, ticket_type_id=9))
    assert first == CONVERTED_TICKET

    with pytest.raises(ApiError) as exc_info:
        run(client.conversations.convert_to_ticket(42, ticket_type_id=9))

    error = exc_info.value
    assert type(error) is ApiError
    assert error.status == 409
    assert error.message == "HTTP 409"
    assert json.loads(error.body) == {"ticket": CONVERTED_TICKET}
    assert len(route.calls) == 2
    requests = [call.request for call in route.calls]
    assert all(request.method == "POST" and str(request.url) == url for request in requests)
    assert all(request.headers["authorization"] == "Bearer tok" for request in requests)
    assert all(request.headers["content-type"] == "application/json" for request in requests)
    assert all(request.content == b'{"ticket_type_id":9}' for request in requests)


@pytest.mark.operation("conversations.convert_to_ticket")
def test_conversations_convert_to_ticket_validates_id_and_maps_attributes(
    run: Callable[[Any], Any],
    conversations: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for value in (None, "", "   "):
        with pytest.raises(ValueError, match="^conversation_id is required$"):
            run(conversations.convert_to_ticket(value, ticket_type_id=9))
    for value in (".", ".."):
        with pytest.raises(ValueError, match="^conversation_id is invalid$"):
            run(conversations.convert_to_ticket(value, ticket_type_id=9))
    with pytest.raises(TypeError, match="^conversation_id must be a string or integer$"):
        run(conversations.convert_to_ticket(True, ticket_type_id=9))
    with pytest.raises(TypeError, match="^attributes must be a mapping$"):
        run(conversations.convert_to_ticket(42, "bad"))  # type: ignore[arg-type]

    assert len(respx_mock.calls) == 0

    url = "https://api.getgist.com/conversations/42/convert"
    route = respx_mock.post(url).mock(
        return_value=httpx.Response(201, json={"ticket": CONVERTED_TICKET})
    )
    attrs = {"ticket_type_id": 9, "from": {"type": "contact"}, "from_": "literal"}
    snapshot = copy.deepcopy(attrs)

    result = run(
        conversations.convert_to_ticket(
            "42",
            attrs,
            title="Charged twice",
            from_={"type": "teammate", "teammate_id": 5},
        )
    )

    assert result == CONVERTED_TICKET
    assert attrs == snapshot
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["content-type"] == "application/json"
    assert request.content == (
        b'{"ticket_type_id":9,"from":{"type":"teammate","teammate_id":5},'
        b'"from_":"literal","title":"Charged twice"}'
    )


@pytest.mark.operation("conversations.convert_to_ticket")
def test_conversations_convert_to_ticket_maps_validation_and_scope_denial(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="sk-gist-read-only")
    url = "https://api.getgist.com/conversations/42/convert"
    validation_error = {
        "code": "not_valid",
        "field": "ticket_type_id",
        "value": None,
        "message": "Ticket type is required",
    }
    route = respx_mock.post(url).mock(
        side_effect=[
            httpx.Response(422, json={"errors": [validation_error]}),
            httpx.Response(
                403,
                json={
                    "errors": [
                        {
                            "code": "action_forbidden",
                            "message": "This API key is read only",
                        }
                    ]
                },
            ),
        ]
    )

    with pytest.raises(UnprocessableEntityError) as invalid:
        run(client.conversations.convert_to_ticket(42, ticket_type_id=9))
    assert invalid.value.status == 422
    assert invalid.value.code == "not_valid"
    assert invalid.value.message == "Ticket type is required"
    assert invalid.value.errors == [validation_error]

    with pytest.raises(PermissionError) as denied:
        run(client.conversations.convert_to_ticket(42, ticket_type_id=9))
    assert denied.value.status == 403
    assert denied.value.code == "action_forbidden"
    assert denied.value.message == "This API key is read only"

    assert len(route.calls) == 2
    requests = [call.request for call in route.calls]
    assert all(
        request.headers["authorization"] == "Bearer sk-gist-read-only" for request in requests
    )
    assert all(request.headers["content-type"] == "application/json" for request in requests)
    assert all(request.content == b'{"ticket_type_id":9}' for request in requests)


@pytest.mark.operation("conversations.convert_to_ticket")
def test_conversations_convert_to_ticket_never_retries_lost_response_or_503(
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    client = make_client(access_token="tok", max_retries=2)
    timeout = httpx.ReadTimeout("timed out")
    lost_route = respx_mock.post("https://api.getgist.com/conversations/43/convert").mock(
        side_effect=timeout
    )
    unavailable_route = respx_mock.post("https://api.getgist.com/conversations/44/convert").mock(
        return_value=httpx.Response(503, json={"status": "error", "errors": "Unavailable"})
    )

    with pytest.raises(ConnectionError) as lost:
        run(client.conversations.convert_to_ticket(43, ticket_type_id=9))
    assert lost.value.cause is timeout
    assert len(lost_route.calls) == 1
    assert lost_route.calls[0].request.content == b'{"ticket_type_id":9}'

    with pytest.raises(ServerError) as unavailable:
        run(client.conversations.convert_to_ticket(44, ticket_type_id=9))
    assert unavailable.value.status == 503
    assert unavailable.value.message == "Unavailable"
    assert len(unavailable_route.calls) == 1
    assert unavailable_route.calls[0].request.content == b'{"ticket_type_id":9}'
