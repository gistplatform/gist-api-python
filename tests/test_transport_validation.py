from __future__ import annotations

import ssl
from collections.abc import Callable, Iterator
from typing import Any

import httpx
import pytest
import respx

from gist_api import ApiError, ConnectionError, Error


def _pause_callback(mode: str, pauses: list[float]) -> Callable[[float], Any]:
    if mode == "sync":

        def pause_sync(seconds: float) -> None:
            pauses.append(seconds)

        return pause_sync

    async def pause_async(seconds: float) -> None:
        pauses.append(seconds)

    return pause_async


def _raise_tls_timeout() -> Any:
    try:
        raise ssl.SSLError("handshake failure")
    except ssl.SSLError as cause:
        raise httpx.ConnectTimeout("timed out") from cause


class TlsTimeoutStream(httpx.SyncByteStream):
    def __iter__(self) -> Iterator[bytes]:
        _raise_tls_timeout()
        yield b""


class AsyncTlsTimeoutStream(httpx.AsyncByteStream):
    async def __aiter__(self) -> Any:
        _raise_tls_timeout()
        yield b""


def _sequence(
    *outcomes: httpx.Response | BaseException,
) -> tuple[Callable[[httpx.Request], httpx.Response], list[httpx.Request]]:
    iterator = iter(outcomes)
    requests: list[httpx.Request] = []

    def side_effect(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        outcome = next(iterator)
        if isinstance(outcome, BaseException):
            raise outcome
        return outcome

    return side_effect, requests


def test_client_rejects_malformed_base_urls_and_escapes(
    mode: str,
    make_client: Callable[..., Any],
) -> None:
    malformed = (
        "https://example.test:",
        "https://bad\\host",
        "https://example.test/%xx",
        "https://example.test/%",
        "https://example.test/%2",
        "https://example.test/a\\b",
        "https://[::1]:",
    )

    for base_url in malformed:
        with pytest.raises(ValueError, match="^base_url must be an http\\(s\\) URL$"):
            make_client(access_token="tok", base_url=base_url)


def test_ipv6_base_url_path_prefix_origin_and_link_resolution(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    second_route = respx_mock.get("https://[::1]:8443/api/teams?page=2&per_page=10").mock(
        return_value=httpx.Response(200, json={"teams": [{"id": 2}], "pages": {}})
    )
    first_route = respx_mock.get("https://[::1]:8443/api/teams").mock(
        return_value=httpx.Response(
            200,
            json={
                "teams": [{"id": 1}],
                "pages": {"next": "//evil.example:443/api/teams?page=2&per_page=10"},
            },
        )
    )
    client = make_client(access_token="tok", base_url="https://[::1]:8443/api/")

    page = run(client.teams.list())
    second = run(page.next_page())

    assert page.to_list() == [{"id": 1}]
    assert second.to_list() == [{"id": 2}]
    assert len(first_route.calls) == 1
    assert len(second_route.calls) == 1


def test_pagination_preserves_literal_dotdot_link_on_configured_origin(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    target_route = respx_mock.get("https://example.test/prefix/x/../@evil.com?page=2").mock(
        return_value=httpx.Response(200, json={"teams": [{"id": 2}], "pages": {}})
    )
    respx_mock.get("https://example.test/prefix/teams").mock(
        return_value=httpx.Response(
            200,
            json={"teams": [{"id": 1}], "pages": {"next": "x/../@evil.com?page=2"}},
        )
    )
    client = make_client(access_token="tok", base_url="https://example.test/prefix")

    page = run(client.teams.list())
    second = run(page.next_page())

    assert second.to_list() == [{"id": 2}]
    assert len(target_route.calls) == 1


def test_invalid_pagination_links_raise_error_before_follow_up(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    links = (
        "//evil.example:bad/x",
        "//evil.example:/x",
        "https://evil.example:bad/x",
        "//[::1]:bad/x",
        "//evil.example/%xx",
        "//evil.example/a\\b",
    )
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        side_effect=[
            httpx.Response(200, json={"teams": [], "pages": {"next": link}}) for link in links
        ]
    )
    client = make_client(access_token="tok")

    for _ in links:
        page = run(client.teams.list())
        with pytest.raises(Error, match="Invalid pagination link") as exc_info:
            run(page.next_page())
        assert type(exc_info.value) is Error

    assert len(route.calls) == len(links)


def test_success_json_rejects_nonfinite_numbers_anywhere(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    payloads = (
        '{"teams":NaN}',
        '{"teams":[{"id":1,"score":Infinity}]}',
        '{"teams":[{"id":1}],"meta":{"score":-Infinity}}',
        '{"teams":[],"pages":{"next":NaN}}',
    )
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        side_effect=[
            httpx.Response(
                200,
                content=payload.encode("utf-8"),
                headers={"X-Trace": f"trace-{index}"},
            )
            for index, payload in enumerate(payloads)
        ]
    )
    pauses: list[float] = []
    client = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
    )

    for index, payload in enumerate(payloads):
        with pytest.raises(ApiError) as exc_info:
            run(client.teams.list())

        error = exc_info.value
        assert type(error) is ApiError
        assert error.status == 200
        assert error.headers["x-trace"] == f"trace-{index}"
        assert error.body == payload
        assert str(error) == "Invalid JSON in response (HTTP 200)"
        assert error.errors == []

    assert pauses == []
    assert len(route.calls) == len(payloads)


def test_request_body_rejects_nonfinite_json_without_dispatch(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/companies").mock(
        return_value=httpx.Response(200, json={"company": {"id": 1}})
    )
    client = make_client(access_token="tok")
    bodies = (
        {"domain": "example.com", "name": float("nan")},
        {"domain": "example.com", "name": float("inf")},
        {"domain": "example.com", "name": "X", "custom_properties": {"score": float("-inf")}},
    )

    for body in bodies:
        with pytest.raises(ValueError):
            run(client.companies.create(body))

    assert len(route.calls) == 0


def test_tls_handshake_connect_timeout_with_ssl_cause_is_not_retried(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    stream: httpx.SyncByteStream | httpx.AsyncByteStream
    if mode == "sync":
        stream = TlsTimeoutStream()
    else:
        stream = AsyncTlsTimeoutStream()
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(
            200,
            headers={"content-type": "application/json"},
            stream=stream,
        )
    )
    client = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
    )

    with pytest.raises(ConnectionError) as exc_info:
        run(client.teams.list())

    error = exc_info.value
    assert isinstance(error.cause, ssl.SSLError)
    assert str(error) == "TLS error: handshake failure"
    assert pauses == []
    assert len(route.calls) == 1


def test_tls_handshake_connect_timeout_with_diagnostic_is_not_retried(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    messages = ("SSL handshake timed out", "TLS handshake timeout", "handshake timed out")
    side_effect, requests = _sequence(*(httpx.ConnectTimeout(message) for message in messages))
    respx_mock.get("https://api.getgist.com/teams").mock(side_effect=side_effect)
    client = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
    )

    for message in messages:
        with pytest.raises(ConnectionError) as exc_info:
            run(client.teams.list())
        assert str(exc_info.value) == f"TLS error: {message}"

    assert pauses == []
    assert len(requests) == len(messages)


def test_genuine_connect_timeout_retries_on_all_verbs(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    get_side_effect, get_requests = _sequence(
        httpx.ConnectTimeout("timed out"),
        httpx.Response(200, json={"teams": []}),
    )
    post_side_effect, post_requests = _sequence(
        httpx.ConnectTimeout("timed out"),
        httpx.Response(200, json={"company": {"id": 1}}),
    )
    patch_side_effect, patch_requests = _sequence(
        httpx.ConnectTimeout("timed out"),
        httpx.Response(200, json={"company": {"id": 1}}),
    )
    delete_side_effect, delete_requests = _sequence(
        httpx.ConnectTimeout("timed out"),
        httpx.Response(200, json={"company": {"id": 1}}),
    )
    respx_mock.get("https://api.getgist.com/teams").mock(side_effect=get_side_effect)
    respx_mock.post("https://api.getgist.com/companies").mock(side_effect=post_side_effect)
    respx_mock.patch("https://api.getgist.com/companies/1").mock(side_effect=patch_side_effect)
    respx_mock.delete("https://api.getgist.com/companies/1").mock(side_effect=delete_side_effect)
    client = make_client(
        access_token="tok",
        max_retries=1,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )

    assert run(client.teams.list()).to_list() == []
    assert run(client.companies.create(domain="example.com", name="X")) == {"id": 1}
    assert run(client.companies.update(1, name="Y")) == {"id": 1}
    assert run(client.companies.delete(1)) == {"id": 1}

    assert [len(get_requests), len(post_requests), len(patch_requests), len(delete_requests)] == [
        2,
        2,
        2,
        2,
    ]
    assert pauses == [0.5, 0.5, 0.5, 0.5]


def test_post_connect_failures_retry_get_only(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    get_side_effect, get_requests = _sequence(
        httpx.ReadError("connection reset"),
        httpx.Response(200, json={"teams": []}),
    )
    patch_side_effect, patch_requests = _sequence(httpx.ReadError("connection reset"))
    delete_side_effect, delete_requests = _sequence(httpx.ReadError("connection reset"))
    respx_mock.get("https://api.getgist.com/teams").mock(side_effect=get_side_effect)
    respx_mock.patch("https://api.getgist.com/companies/1").mock(side_effect=patch_side_effect)
    respx_mock.delete("https://api.getgist.com/companies/1").mock(side_effect=delete_side_effect)
    client = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )

    assert run(client.teams.list()).to_list() == []
    with pytest.raises(ConnectionError) as patch_error:
        run(client.companies.update(1, name="Y"))
    with pytest.raises(ConnectionError) as delete_error:
        run(client.companies.delete(1))

    assert isinstance(patch_error.value.cause, httpx.ReadError)
    assert isinstance(delete_error.value.cause, httpx.ReadError)
    assert len(get_requests) == 2
    assert len(patch_requests) == 1
    assert len(delete_requests) == 1
    assert pauses == [0.5]


def test_programming_errors_are_not_retried_or_wrapped(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []

    def side_effect(_request: httpx.Request) -> httpx.Response:
        raise TypeError("programming bug")

    route = respx_mock.get("https://api.getgist.com/teams").mock(side_effect=side_effect)
    client = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
    )

    with pytest.raises(TypeError, match="programming bug"):
        run(client.teams.list())

    assert len(route.calls) == 1
    assert pauses == []
