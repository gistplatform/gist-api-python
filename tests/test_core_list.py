from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, Error, List


class SyncFakeTransport:
    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[tuple[str, str, Any, str | None]] = []

    def follow_link(
        self,
        url: str,
        *,
        method: str = "GET",
        body: Any = None,
        expect: str | None = None,
    ) -> Any:
        self.calls.append((url, method, body, expect))
        return self.responses[url]


class AsyncFakeTransport:
    def __init__(self, responses: dict[str, Any] | None = None) -> None:
        self.responses = responses or {}
        self.calls: list[tuple[str, str, Any, str | None]] = []

    async def follow_link(
        self,
        url: str,
        *,
        method: str = "GET",
        body: Any = None,
        expect: str | None = None,
    ) -> Any:
        self.calls.append((url, method, body, expect))
        return self.responses[url]


def _make_page(
    mode: str,
    transport: Any,
    body: Any,
    records_key: str = "teams",
    **kwargs: Any,
) -> List | AsyncList:
    cls: type[List] | type[AsyncList] = List if mode == "sync" else AsyncList
    return cls(transport, body, records_key, **kwargs)


def _make_transport(mode: str, responses: dict[str, Any] | None = None) -> Any:
    if mode == "sync":
        return SyncFakeTransport(responses)
    return AsyncFakeTransport(responses)


def _collect(mode: str, run: Callable[[Any], Any], page: List | AsyncList) -> list[Any]:
    if mode == "sync":
        return list(page)  # type: ignore[arg-type]
    async_list = page
    assert isinstance(async_list, AsyncList)

    async def gather() -> list[Any]:
        return [item async for item in async_list]

    return run(gather())


def _collect_auto(mode: str, run: Callable[[Any], Any], page: List | AsyncList) -> list[Any]:
    items = page.auto_paging_iter()
    if mode == "sync":
        return list(items)  # type: ignore[arg-type]
    assert isinstance(page, AsyncList)

    async def gather() -> list[Any]:
        return [item async for item in page.auto_paging_iter()]

    return run(gather())


@pytest.mark.case("CORE-061")
def test_direct_list_wraps_records_and_behaves_like_collection(
    mode: str, run: Callable[[Any], Any]
) -> None:
    body = {
        "teams": [
            {"id": 1, "name": "Support"},
            {"id": 2, "name": "Sales"},
        ]
    }
    page = _make_page(mode, _make_transport(mode), body)

    assert len(page) == 2
    assert page.size == 2
    assert bool(page) is True
    assert page[0] == {"id": 1, "name": "Support"}
    assert page.to_list() == body["teams"]
    assert [record["id"] for record in _collect(mode, run, page)] == [1, 2]
    assert [record["id"] for record in page.to_list()] == [1, 2]


@pytest.mark.case("CORE-062")
def test_list_record_copy_returns_a_copy(mode: str) -> None:
    page = _make_page(
        mode,
        _make_transport(mode),
        {"teams": [{"id": 1}]},
    )

    copy = page.to_list()
    copy.append({"id": 2})

    assert len(page) == 1
    assert page.to_list() == [{"id": 1}]


@pytest.mark.case("CORE-063")
def test_non_array_records_value_is_treated_as_empty(mode: str, run: Callable[[Any], Any]) -> None:
    page = _make_page(mode, _make_transport(mode), {"teams": {}})

    assert len(page) == 0
    assert bool(page) is False
    assert page.to_list() == []
    assert _collect(mode, run, page) == []


@pytest.mark.case("CORE-064")
def test_non_object_body_is_treated_as_empty(mode: str, run: Callable[[Any], Any]) -> None:
    for body in (None, []):
        page = _make_page(mode, _make_transport(mode), body)
        assert len(page) == 0
        assert _collect(mode, run, page) == []


@pytest.mark.case("CORE-065")
def test_list_reads_pagination_metadata_from_pages(mode: str) -> None:
    pages = {"next": "https://api.getgist.com/teams?page=2"}
    page = _make_page(mode, _make_transport(mode), {"teams": [], "pages": pages})

    assert page.pages == pages
    assert page.has_next_page is True


@pytest.mark.case("CORE-066")
def test_list_falls_back_to_page_for_pagination_metadata(mode: str) -> None:
    page_metadata = {"next": "https://api.getgist.com/teams?page=2"}
    page = _make_page(
        mode,
        _make_transport(mode),
        {"teams": [], "pages": None, "page": page_metadata},
    )

    assert page.pages == page_metadata
    assert page.has_next_page is True


@pytest.mark.case("CORE-067")
def test_list_uses_empty_pages_when_metadata_absent(mode: str, run: Callable[[Any], Any]) -> None:
    transport = _make_transport(mode)
    page = _make_page(mode, transport, {"teams": []})

    assert page.pages == {}
    assert page.has_next_page is False
    assert run(page.next_page()) is None
    assert transport.calls == []


@pytest.mark.case("CORE-068")
def test_list_requires_next_to_be_non_empty_string(mode: str) -> None:
    for link, expected in (
        ("", False),
        (123, False),
        ("https://api.getgist.com/teams?page=2", True),
    ):
        page = _make_page(
            mode,
            _make_transport(mode),
            {"teams": [], "pages": {"next": link}},
        )
        assert page.has_next_page is expected


@pytest.mark.case("CORE-069")
def test_list_next_page_fetches_through_transport_and_keeps_records_key(
    mode: str, run: Callable[[Any], Any]
) -> None:
    link = "https://api.getgist.com/teams?page=2"
    transport = _make_transport(
        mode,
        {link: {"teams": [{"id": 2}], "pages": {}}},
    )
    page = _make_page(
        mode,
        transport,
        {"teams": [{"id": 1}], "pages": {"next": link}},
    )

    following = run(page.next_page())

    assert isinstance(following, List if mode == "sync" else AsyncList)
    assert following.to_list() == [{"id": 2}]
    assert following.has_next_page is False
    assert transport.calls == [(link, "GET", None, "teams")]


@pytest.mark.case("CORE-070")
def test_list_next_page_passes_method_and_request_body(
    mode: str, run: Callable[[Any], Any]
) -> None:
    link = "https://api.getgist.com/teams?page=2"
    request_body = {"a": 1}
    transport = _make_transport(
        mode,
        {link: {"teams": [{"id": 2}], "pages": {}}},
    )
    page = _make_page(
        mode,
        transport,
        {"teams": [{"id": 1}], "pages": {"next": link}},
        method="POST",
        request_body=request_body,
    )

    following = run(page.next_page())

    assert following.to_list() == [{"id": 2}]
    assert transport.calls == [(link, "POST", request_body, "teams")]


@pytest.mark.case("CORE-071")
def test_list_representation_reports_only_size_and_next_page(mode: str) -> None:
    page = _make_page(
        mode,
        _make_transport(mode),
        {
            "teams": [{"name": "Ada"}],
            "pages": {"next": "https://api.getgist.com/teams?page=2"},
        },
    )

    text = repr(page)

    assert "size=1" in text
    assert "next_page=true" in text
    assert "Ada" not in text


@pytest.mark.case("CORE-072")
def test_auto_paging_iter_yields_records_from_all_pages_in_order(
    mode: str, run: Callable[[Any], Any]
) -> None:
    page2_link = "https://api.getgist.com/teams?page=2"
    page3_link = "https://api.getgist.com/teams?page=3"
    transport = _make_transport(
        mode,
        {
            page2_link: {
                "teams": [{"id": 3}],
                "pages": {"next": page3_link},
            },
            page3_link: {"teams": [{"id": 4}], "pages": {}},
        },
    )
    page = _make_page(
        mode,
        transport,
        {
            "teams": [{"id": 1}, {"id": 2}],
            "pages": {"next": page2_link},
        },
    )

    records = _collect_auto(mode, run, page)

    assert [record["id"] for record in records] == [1, 2, 3, 4]
    assert transport.calls == [
        (page2_link, "GET", None, "teams"),
        (page3_link, "GET", None, "teams"),
    ]


@pytest.mark.case("CORE-073")
def test_auto_paging_iter_returns_lazy_iterator(mode: str, run: Callable[[Any], Any]) -> None:
    link = "https://api.getgist.com/teams?page=2"
    transport = _make_transport(
        mode,
        {link: {"teams": [{"id": 2}], "pages": {}}},
    )
    page = _make_page(
        mode,
        transport,
        {"teams": [{"id": 1}], "pages": {"next": link}},
    )

    iterator = page.auto_paging_iter()
    assert transport.calls == []

    if mode == "sync":
        records = list(iterator)  # type: ignore[arg-type]
    else:
        assert isinstance(page, AsyncList)

        async def gather() -> list[Any]:
            return [item async for item in iterator]  # type: ignore[attr-defined]

        records = run(gather())

    assert records == [{"id": 1}, {"id": 2}]
    assert transport.calls == [(link, "GET", None, "teams")]


@pytest.mark.case("CORE-074")
def test_auto_paging_iter_stops_when_next_link_repeats(
    mode: str, run: Callable[[Any], Any]
) -> None:
    link = "https://api.getgist.com/teams?page=2"
    transport = _make_transport(
        mode,
        {
            link: {
                "teams": [{"id": 2}],
                "pages": {"next": link},
            }
        },
    )
    page = _make_page(
        mode,
        transport,
        {"teams": [{"id": 1}], "pages": {"next": link}},
    )

    records = _collect_auto(mode, run, page)

    assert [record["id"] for record in records] == [1, 2]
    assert transport.calls == [(link, "GET", None, "teams")]


@pytest.mark.case("CORE-075")
@pytest.mark.operation("teams.list")
def test_teams_list_returns_page_with_pagination_metadata(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(
            200,
            json={
                "teams": [{"id": 1, "name": "Support"}],
                "pages": {"next": "https://api.getgist.com/teams?page=2"},
            },
        )
    )
    client = make_client(access_token="tok")

    page = run(client.teams.list())

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Support"}]
    assert page.has_next_page is True
    assert len(route.calls) == 1


@pytest.mark.case("CORE-076")
@pytest.mark.operation("teams.list")
def test_teams_list_handles_empty_teams_object(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(200, json={"teams": {}})
    )
    client = make_client(access_token="tok")

    page = run(client.teams.list())

    assert len(page) == 0
    assert page.to_list() == []
    assert page.has_next_page is False
    assert len(route.calls) == 1


@pytest.mark.case("CORE-077")
@pytest.mark.operation("teams.list")
def test_teams_list_follows_page_mode_next_link(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    page2_url = "https://api.getgist.com/teams?page=2"
    page2_route = respx_mock.get(page2_url).mock(
        return_value=httpx.Response(200, json={"teams": [{"id": 2}], "pages": {}})
    )
    respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(
            200,
            json={
                "teams": [{"id": 1}],
                "pages": {"next": page2_url},
            },
        )
    )
    client = make_client(access_token="tok")

    page = run(client.teams.list())
    second = run(page.next_page())

    assert second.to_list() == [{"id": 2}]
    assert second.has_next_page is False
    assert run(second.next_page()) is None
    assert len(page2_route.calls) == 1


@pytest.mark.case("CORE-078")
@pytest.mark.operation("teams.list")
def test_teams_list_follows_cursor_mode_next_link_with_query(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    page2_url = "https://api.getgist.com/teams?starting_after=abc&order_by=updated_at"
    page2_route = respx_mock.get(page2_url).mock(
        return_value=httpx.Response(200, json={"teams": [{"id": 2}], "page": {}})
    )
    respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(
            200,
            json={
                "teams": [{"id": 1}],
                "page": {"next": page2_url},
            },
        )
    )
    client = make_client(access_token="tok")

    page = run(client.teams.list())
    second = run(page.next_page())

    assert second.to_list() == [{"id": 2}]
    assert second.has_next_page is False
    assert len(page2_route.calls) == 1


@pytest.mark.case("CORE-079")
@pytest.mark.operation("teams.list")
def test_teams_list_requests_foreign_host_link_against_base_url(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    target_route = respx_mock.get("https://api.getgist.com/teams?page=2").mock(
        return_value=httpx.Response(200, json={"teams": [{"id": 2}], "pages": {}})
    )
    respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(
            200,
            json={
                "teams": [{"id": 1}],
                "pages": {"next": "https://evil.example/teams?page=2"},
            },
        )
    )
    client = make_client(access_token="tok")

    second = run(run(client.teams.list()).next_page())

    assert second.to_list() == [{"id": 2}]
    assert len(target_route.calls) == 1


@pytest.mark.case("CORE-080")
@pytest.mark.operation("teams.list")
def test_teams_list_auto_pages_through_three_pages(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    page2_url = "https://api.getgist.com/teams?page=2"
    page3_url = "https://api.getgist.com/teams?page=3"
    route2 = respx_mock.get(page2_url).mock(
        return_value=httpx.Response(
            200,
            json={"teams": [{"id": 2}], "pages": {"next": page3_url}},
        )
    )
    route3 = respx_mock.get(page3_url).mock(
        return_value=httpx.Response(200, json={"teams": [{"id": 3}], "pages": {}})
    )
    respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(
            200,
            json={"teams": [{"id": 1}], "pages": {"next": page2_url}},
        )
    )
    client = make_client(access_token="tok")

    page = run(client.teams.list())
    records = _collect_auto(mode, run, page)

    assert [record["id"] for record in records] == [1, 2, 3]
    assert len(route2.calls) == 1
    assert len(route3.calls) == 1


@pytest.mark.case("CORE-081")
@pytest.mark.operation("teams.list")
def test_teams_list_auto_paging_stops_when_next_link_repeats(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    page_a = "https://api.getgist.com/teams?page=2"
    page_b = "https://api.getgist.com/teams?page=3"
    route_a = respx_mock.get(page_a).mock(
        return_value=httpx.Response(
            200,
            json={"teams": [{"id": 2}], "pages": {"next": page_b}},
        )
    )
    route_b = respx_mock.get(page_b).mock(
        return_value=httpx.Response(
            200,
            json={"teams": [{"id": 3}], "pages": {"next": page_a}},
        )
    )
    respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(
            200,
            json={"teams": [{"id": 1}], "pages": {"next": page_a}},
        )
    )
    client = make_client(access_token="tok")

    page = run(client.teams.list())
    records = _collect_auto(mode, run, page)

    assert [record["id"] for record in records] == [1, 2, 3]
    assert len(route_a.calls) == 1
    assert len(route_b.calls) == 1


@pytest.mark.case("CORE-082")
@pytest.mark.operation("teams.list")
def test_pagination_link_at_evil_is_requested_against_base_url(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
) -> None:
    _assert_link_resolution(mode, run, make_client, "@evil.com/x", "/@evil.com/x")


@pytest.mark.case("CORE-083")
@pytest.mark.operation("teams.list")
def test_pagination_link_dot_evil_is_requested_against_base_url(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
) -> None:
    _assert_link_resolution(mode, run, make_client, ".evil.com/x", "/.evil.com/x")


@pytest.mark.case("CORE-084")
@pytest.mark.operation("teams.list")
def test_pagination_link_relative_evil_is_requested_against_base_url(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
) -> None:
    _assert_link_resolution(mode, run, make_client, "evil", "/evil")


@pytest.mark.case("CORE-085")
@pytest.mark.operation("teams.list")
def test_pagination_link_dot_dot_is_requested_literally_against_base_url(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
) -> None:
    _assert_link_resolution(mode, run, make_client, "x/../@evil.com", "/x/../@evil.com")


@pytest.mark.case("CORE-086")
@pytest.mark.operation("teams.list")
def test_pagination_link_foreign_host_is_requested_against_base_url(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
) -> None:
    _assert_link_resolution(
        mode,
        run,
        make_client,
        "https://evil.com/teams?page=2",
        "/teams?page=2",
    )


@pytest.mark.case("CORE-087")
@pytest.mark.operation("teams.list")
def test_pagination_link_protocol_relative_is_requested_against_base_url(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
) -> None:
    _assert_link_resolution(mode, run, make_client, "//evil.com/x", "/x")


def _assert_link_resolution(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    link: str,
    expected_path: str,
) -> None:
    with respx.mock(assert_all_called=False, assert_all_mocked=True) as mock:
        target_url = f"https://api.getgist.com{expected_path}"
        target_route = mock.get(target_url).mock(
            return_value=httpx.Response(200, json={"teams": [{"id": 2}], "pages": {}})
        )
        mock.get("https://api.getgist.com/teams").mock(
            return_value=httpx.Response(
                200,
                json={"teams": [{"id": 1}], "pages": {"next": link}},
            )
        )
        client = make_client(access_token="tok")

        second = run(run(client.teams.list()).next_page())

        assert second.to_list() == [{"id": 2}]
        assert len(target_route.calls) == 1


@pytest.mark.case("CORE-088")
@pytest.mark.operation("teams.list")
def test_pagination_link_mailto_raises_only_after_initial_request(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
) -> None:
    _assert_invalid_link(mode, run, make_client, "mailto:x")


@pytest.mark.case("CORE-089")
@pytest.mark.operation("teams.list")
def test_pagination_link_evil_port_raises_only_after_initial_request(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
) -> None:
    _assert_invalid_link(mode, run, make_client, "evil.com:80/x")


@pytest.mark.case("CORE-090")
@pytest.mark.operation("teams.list")
def test_pagination_link_ftp_raises_only_after_initial_request(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
) -> None:
    _assert_invalid_link(mode, run, make_client, "ftp://api.getgist.com/teams")


def _assert_invalid_link(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    link: str,
) -> None:
    with respx.mock(assert_all_called=False, assert_all_mocked=True) as mock:
        initial_route = mock.get("https://api.getgist.com/teams").mock(
            return_value=httpx.Response(
                200,
                json={"teams": [], "pages": {"next": link}},
            )
        )
        client = make_client(access_token="tok")

        page = run(client.teams.list())
        with pytest.raises(Error, match="Invalid pagination link"):
            run(page.next_page())

        assert len(initial_route.calls) == 1


@pytest.mark.case("CORE-091")
@pytest.mark.operation("teams.list")
def test_unparseable_pagination_link_raises_error_without_leaking_token(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
) -> None:
    with respx.mock(assert_all_called=False, assert_all_mocked=True) as mock:
        mock.get("https://api.getgist.com/teams").mock(
            return_value=httpx.Response(
                200,
                json={
                    "teams": [],
                    "pages": {"next": "http://exa mple.com/teams"},
                },
            )
        )
        client = make_client(access_token="tok")
        page = run(client.teams.list())

        with pytest.raises(Error) as exc_info:
            run(page.next_page())

        assert "tok" not in str(exc_info.value)


def test_page_snapshots_request_and_supports_local_iteration(mode, run):
    transport = _make_transport(mode, {"/next": {"items": []}})
    body = {"filter_query": [{"value": "open"}]}
    page = _make_page(
        mode,
        transport,
        {"items": [1], "pages": {"next": "/next"}},
        "items",
        method="POST",
        request_body=body,
    )
    body["filter_query"][0]["value"] = "closed"
    assert list(page) == [1]
    assert transport.calls == []
    run(page.next_page())
    assert transport.calls == [("/next", "POST", {"filter_query": [{"value": "open"}]}, "items")]
