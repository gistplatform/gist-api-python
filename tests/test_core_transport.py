from __future__ import annotations

import errno
import json
import platform
import socket
import ssl
import threading
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import httpx
import pytest
import respx

from gist_api import (
    ApiError,
    AsyncTransport,
    ConnectionError,
    NotFoundError,
    ServerError,
    Transport,
)

USER_AGENT = f"gist-api-python/1.0.0 python/{platform.python_version()}"


@pytest.fixture
def make_transport(mode: str, run: Callable[[Any], Any]) -> Iterator[Callable[..., Any]]:
    transports: list[Any] = []

    def factory(**kwargs: Any) -> Any:
        kwargs.setdefault("access_token", "tok")
        kwargs.setdefault("base_url", "https://api.getgist.com")
        cls: type[Transport] | type[AsyncTransport] = (
            Transport if mode == "sync" else AsyncTransport
        )
        transport = cls(**kwargs)
        transports.append(transport)
        return transport

    yield factory

    for transport in transports:
        if mode == "sync":
            transport.close()
        else:
            run(transport.aclose())


def _pause_callback(mode: str, pauses: list[float]) -> Callable[[float], Any]:
    if mode == "sync":

        def pause_sync(seconds: float) -> None:
            pauses.append(seconds)

        return pause_sync

    async def pause_async(seconds: float) -> None:
        pauses.append(seconds)

    return pause_async


def _failure(outcome: BaseException) -> Callable[[httpx.Request], httpx.Response]:
    def side_effect(_request: httpx.Request) -> httpx.Response:
        raise outcome

    return side_effect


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


class FailingCloseStream(httpx.SyncByteStream):
    def __iter__(self) -> Iterator[bytes]:
        yield b'{"contact":{"id":1}}'

    def close(self) -> None:
        raise OSError("closed stream")


class AsyncFailingCloseStream(httpx.AsyncByteStream):
    async def __aiter__(self) -> Any:
        yield b'{"contact":{"id":1}}'

    async def aclose(self) -> None:
        raise OSError("closed stream")


@contextmanager
def _closing_server() -> Iterator[tuple[int, list[int]]]:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen()
    listener.settimeout(0.1)
    port = listener.getsockname()[1]
    accepted: list[int] = []
    stop = threading.Event()

    def serve() -> None:
        while not stop.is_set():
            try:
                connection, _ = listener.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            accepted.append(1)
            try:
                connection.settimeout(0.5)
                connection.recv(4096)
            except OSError:
                pass
            finally:
                connection.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        yield port, accepted
    finally:
        stop.set()
        try:
            listener.close()
        except OSError:
            pass
        thread.join(timeout=1.0)


@pytest.mark.case("CORE-092")
def test_transport_representation_hides_access_token(
    make_transport: Callable[..., Any],
) -> None:
    transport = make_transport(
        access_token="tok",
        base_url="https://api.getgist.com",
        open_timeout=5,
        read_timeout=30,
        max_retries=2,
    )

    text = repr(transport)

    assert "https://api.getgist.com" in text
    assert "tok" not in text


@pytest.mark.case("CORE-093")
def test_transport_request_sends_standard_headers_without_content_type_on_get(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(200, json={"teams": []})
    )
    transport = make_transport()

    result = run(transport.request("GET", "/teams"))

    assert result == {"teams": []}
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["authorization"] == "Bearer tok"
    assert request.headers["accept"] == "application/json"
    assert request.headers["user-agent"] == USER_AGENT
    assert "content-type" not in request.headers


@pytest.mark.case("CORE-094")
def test_transport_request_drops_null_query_values(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts").mock(
        return_value=httpx.Response(200, json={})
    )
    transport = make_transport()

    result = run(
        transport.request("GET", "/contacts", query={"page": 2, "per_page": 10, "skip": None})
    )

    assert result == {}
    assert len(route.calls) == 1
    assert str(route.calls[0].request.url) == (
        "https://api.getgist.com/contacts?page=2&per_page=10"
    )


@pytest.mark.case("CORE-095")
def test_transport_request_form_encodes_special_query_characters(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts").mock(
        return_value=httpx.Response(200, json={})
    )
    transport = make_transport()

    result = run(transport.request("GET", "/contacts", query={"email": "a+b@example.com"}))

    assert result == {}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == (b"/contacts?email=a%2Bb%40example.com")


@pytest.mark.case("CORE-096")
def test_transport_request_merges_new_query_parameters_with_query_in_path(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/contacts").mock(
        return_value=httpx.Response(200, json={})
    )
    transport = make_transport()

    result = run(transport.request("GET", "/contacts?status=active", query={"page": 2, "q": None}))

    assert result == {}
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/contacts?status=active&page=2"


@pytest.mark.case("CORE-097")
def test_transport_request_sends_json_body_with_content_type_on_post(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/contacts").mock(
        return_value=httpx.Response(201, json={"contact": {"id": 7}})
    )
    transport = make_transport()

    result = run(transport.request("POST", "/contacts", body={"email": "a@example.com"}))

    assert result == {"contact": {"id": 7}}
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["content-type"] == "application/json"
    assert json.loads(request.content) == {"email": "a@example.com"}


@pytest.mark.case("CORE-098")
def test_transport_request_sends_json_body_on_patch(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.patch("https://api.getgist.com/contacts/7").mock(
        return_value=httpx.Response(200, json={"contact": {"id": 7}})
    )
    transport = make_transport()

    result = run(transport.request("PATCH", "/contacts/7", body={"name": "Ada"}))

    assert result == {"contact": {"id": 7}}
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["content-type"] == "application/json"
    assert json.loads(request.content) == {"name": "Ada"}


@pytest.mark.case("CORE-099")
def test_transport_request_sends_json_body_on_delete_and_returns_null_for_empty_response(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.delete("https://api.getgist.com/contacts").mock(
        return_value=httpx.Response(200, content=b"")
    )
    transport = make_transport()

    result = run(transport.request("DELETE", "/contacts", body={"ids": [1, 2]}))

    assert result is None
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["content-type"] == "application/json"
    assert json.loads(request.content) == {"ids": [1, 2]}


@pytest.mark.case("CORE-100")
def test_transport_request_returns_null_for_empty_or_whitespace_only_2xx_bodies(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    respx_mock.get("https://api.getgist.com/empty").mock(
        return_value=httpx.Response(200, content=b"")
    )
    respx_mock.get("https://api.getgist.com/blank").mock(
        return_value=httpx.Response(204, content=b" \n ")
    )
    transport = make_transport()

    assert run(transport.request("GET", "/empty")) is None
    assert run(transport.request("GET", "/blank")) is None


@pytest.mark.case("CORE-101")
def test_transport_request_raises_api_error_for_invalid_json_in_2xx_response(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    route = respx_mock.get("https://api.getgist.com/html").mock(
        return_value=httpx.Response(200, content=b"<html>", headers={"X-Trace": "abc"})
    )
    transport = make_transport(pause=_pause_callback(mode, pauses))

    with pytest.raises(ApiError) as exc_info:
        run(transport.request("GET", "/html"))

    error = exc_info.value
    assert type(error) is ApiError
    assert str(error) == "Invalid JSON in response (HTTP 200)"
    assert error.status == 200
    assert error.headers["x-trace"] == "abc"
    assert all(key == key.lower() for key in error.headers)
    assert error.body == "<html>"
    assert error.errors == []
    assert error.code is None
    assert len(route.calls) == 1
    assert pauses == []


@pytest.mark.case("CORE-102")
def test_transport_request_raises_mapped_error_for_non_2xx_response(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    body = {
        "errors": [
            {
                "code": "not_found",
                "message": "Team not found",
                "field": None,
                "value": None,
            }
        ]
    }
    respx_mock.get("https://api.getgist.com/teams/9").mock(
        return_value=httpx.Response(404, json=body)
    )
    pauses: list[float] = []
    transport = make_transport(pause=_pause_callback(mode, pauses))

    with pytest.raises(NotFoundError) as exc_info:
        run(transport.request("GET", "/teams/9"))

    error = exc_info.value
    assert error.status == 404
    assert error.code == "not_found"
    assert str(error) == "Team not found"
    assert error.errors == body["errors"]
    assert pauses == []


@pytest.mark.case("CORE-103")
def test_get_link_requests_foreign_host_link_against_base_url_only(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(200, json={"teams": [{"id": 2}]})
    )
    transport = make_transport()

    result = run(transport.get_link("https://evil.example/teams?page=2"))

    assert result == {"teams": [{"id": 2}]}
    assert len(route.calls) == 1
    assert str(route.calls[0].request.url) == "https://api.getgist.com/teams?page=2"


@pytest.mark.case("CORE-104")
def test_get_link_strips_base_url_path_prefix_from_link_path(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://x.test/api/teams").mock(
        return_value=httpx.Response(200, json={"teams": [{"id": 2}]})
    )
    transport = make_transport(base_url="https://x.test/api")

    result = run(transport.get_link("https://x.test/api/teams?page=2"))

    assert result == {"teams": [{"id": 2}]}
    assert len(route.calls) == 1
    assert str(route.calls[0].request.url) == "https://x.test/api/teams?page=2"


@pytest.mark.case("CORE-105")
def test_follow_link_sends_json_body_with_post(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/conversations/search").mock(
        return_value=httpx.Response(200, json={"conversations": []})
    )
    transport = make_transport()

    result = run(
        transport.follow_link(
            "https://api.getgist.com/conversations/search?page=2",
            method="POST",
            body={"filter_query": []},
            expect="conversations",
        )
    )

    assert result == {"conversations": []}
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["content-type"] == "application/json"
    assert json.loads(request.content) == {"filter_query": []}
    assert str(request.url) == "https://api.getgist.com/conversations/search?page=2"


@pytest.mark.case("CORE-106")
def test_post_retries_429_after_one_pause(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, requests = _sequence(
        httpx.Response(429, json={"message": "Slow down"}),
        httpx.Response(200, json={"ok": True}),
    )
    respx_mock.post("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(pause=_pause_callback(mode, pauses), max_retries=2)
    body = {"email": "a@example.com"}

    result = run(transport.request("POST", "/contacts", body=body))

    assert result == {"ok": True}
    assert pauses == [1]
    assert len(requests) == 2
    assert json.loads(requests[0].content) == body
    assert json.loads(requests[1].content) == body


@pytest.mark.case("CORE-107")
def test_429_with_ratelimit_reset_waits_until_reset_at(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, _requests = _sequence(
        httpx.Response(
            429,
            json={"message": "Slow down"},
            headers={"X-RateLimit-Reset": "1005"},
        ),
        httpx.Response(200, json={}),
    )
    respx_mock.get("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        clock=lambda: 1000.0,
    )

    result = run(transport.request("GET", "/contacts"))

    assert result == {}
    assert len(pauses) == 1
    assert abs(pauses[0] - 5.0) <= 1.0


@pytest.mark.case("CORE-108")
def test_429_reset_wait_is_clamped_to_at_most_ten_seconds(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, _requests = _sequence(
        httpx.Response(
            429,
            json={"message": "Slow down"},
            headers={"X-RateLimit-Reset": "1060"},
        ),
        httpx.Response(200, json={}),
    )
    respx_mock.get("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        clock=lambda: 1000.0,
    )

    result = run(transport.request("GET", "/contacts"))

    assert result == {}
    assert pauses == [10]


@pytest.mark.case("CORE-109")
def test_429_reset_in_past_uses_headerless_fallback(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, _requests = _sequence(
        httpx.Response(
            429,
            json={"message": "Slow down"},
            headers={"X-RateLimit-Reset": "970"},
        ),
        httpx.Response(200, json={}),
    )
    respx_mock.get("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        clock=lambda: 1000.0,
    )

    result = run(transport.request("GET", "/contacts"))

    assert result == {}
    assert pauses == [1]


@pytest.mark.case("CORE-110")
def test_connection_backoff_is_capped_at_ten_seconds(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        side_effect=_failure(httpx.ConnectTimeout("timed out"))
    )
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        max_retries=6,
        uniform=lambda _low, _high: 0.0,
    )

    with pytest.raises(ConnectionError):
        run(transport.request("GET", "/teams"))

    assert len(pauses) == 6
    assert all(seconds <= 10 for seconds in pauses)
    assert pauses[-1] == 10
    assert len(route.calls) == 7


@pytest.mark.case("CORE-111")
def test_429_without_reset_uses_exponential_backoff(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, requests = _sequence(
        httpx.Response(429, json={"message": "Slow down"}),
        httpx.Response(429, json={"message": "Slow down"}),
        httpx.Response(200, json={}),
    )
    respx_mock.get("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(pause=_pause_callback(mode, pauses), max_retries=2)

    result = run(transport.request("GET", "/contacts"))

    assert result == {}
    assert pauses == [1, 2]
    assert len(requests) == 3


@pytest.mark.case("CORE-112")
def test_get_retries_503_and_succeeds(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, requests = _sequence(
        httpx.Response(
            503,
            json={"status": "error", "errors": "Unavailable"},
        ),
        httpx.Response(200, json={"teams": []}),
    )
    respx_mock.get("https://api.getgist.com/teams").mock(side_effect=side_effect)
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.1,
    )

    result = run(transport.request("GET", "/teams"))

    assert result == {"teams": []}
    assert len(pauses) == 1
    assert 0.5 <= pauses[0] <= 0.625
    assert len(requests) == 2


@pytest.mark.case("CORE-113")
def test_get_retries_502_503_504_with_same_backoff(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    transports_routes = []
    for status in (502, 503, 504):
        side_effect, requests = _sequence(
            httpx.Response(status, content=b""),
            httpx.Response(200, json={}),
        )
        route = respx_mock.get(f"https://api.getgist.com/retry-{status}").mock(
            side_effect=side_effect
        )
        transports_routes.append((status, route, requests))
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.125,
    )

    for status, _route, requests in transports_routes:
        assert run(transport.request("GET", f"/retry-{status}")) == {}
        assert len(requests) == 2

    assert len(pauses) == 3
    assert all(0.5 <= seconds <= 0.625 for seconds in pauses)


@pytest.mark.case("CORE-114")
def test_post_does_not_retry_503(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, requests = _sequence(
        httpx.Response(
            503,
            json={"status": "error", "errors": "Unavailable"},
        )
    )
    respx_mock.post("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(pause=_pause_callback(mode, pauses))

    with pytest.raises(ServerError) as exc_info:
        run(transport.request("POST", "/contacts", body={}))

    assert exc_info.value.status == 503
    assert str(exc_info.value) == "Unavailable"
    assert pauses == []
    assert len(requests) == 1


@pytest.mark.case("CORE-115")
def test_get_retries_read_timeout_and_succeeds(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, requests = _sequence(
        httpx.ReadTimeout("timed out"),
        httpx.Response(200, json={"teams": []}),
    )
    respx_mock.get("https://api.getgist.com/teams").mock(side_effect=side_effect)
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.1,
    )

    result = run(transport.request("GET", "/teams"))

    assert result == {"teams": []}
    assert len(pauses) == 1
    assert 0.5 <= pauses[0] <= 0.625
    assert len(requests) == 2


@pytest.mark.case("CORE-116")
def test_post_raises_connection_error_immediately_for_read_timeout(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    timeout = httpx.ReadTimeout("timed out")
    side_effect, requests = _sequence(timeout)
    respx_mock.post("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(pause=_pause_callback(mode, pauses))

    with pytest.raises(ConnectionError) as exc_info:
        run(transport.request("POST", "/contacts", body={}))

    error = exc_info.value
    assert error.cause is timeout
    assert str(error) == "read timeout: timed out"
    assert pauses == []
    assert len(requests) == 1


@pytest.mark.case("CORE-117")
def test_post_retries_connection_timeout_during_connect(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, requests = _sequence(
        httpx.ConnectTimeout("timed out"),
        httpx.Response(200, json={"ok": True}),
    )
    respx_mock.post("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.1,
    )

    result = run(transport.request("POST", "/contacts", body={}))

    assert result == {"ok": True}
    assert len(requests) == 2
    assert len(pauses) == 1
    assert 0.5 <= pauses[0] <= 0.625


@pytest.mark.case("CORE-118")
def test_ssl_certificate_verification_failure_during_connect_is_not_retried(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    attempts: list[httpx.Request] = []

    def tls_failure(request: httpx.Request) -> httpx.Response:
        attempts.append(request)
        raise ssl.SSLError("certificate verify failed")

    respx_mock.get("https://api.getgist.com/teams").mock(side_effect=tls_failure)
    transport = make_transport(pause=_pause_callback(mode, pauses))

    with pytest.raises(ConnectionError) as exc_info:
        run(transport.request("GET", "/teams"))

    error = exc_info.value
    assert isinstance(error.cause, ssl.SSLError)
    assert error.cause.args == ("certificate verify failed",)
    assert str(error) == "TLS error: certificate verify failed"
    assert pauses == []
    assert len(attempts) == 1


@pytest.mark.case("CORE-119")
def test_post_retries_connect_phase_host_unreachable_error(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, requests = _sequence(
        httpx.ConnectError("host unreachable"),
        httpx.Response(200, json={"ok": True}),
    )
    respx_mock.post("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.1,
    )

    result = run(transport.request("POST", "/contacts", body={}))

    assert result == {"ok": True}
    assert len(requests) == 2
    assert len(pauses) == 1
    assert 0.5 <= pauses[0] <= 0.625


@pytest.mark.case("CORE-120")
def test_post_raises_connection_error_for_request_phase_host_unreachable_error(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    cause = OSError(errno.EHOSTUNREACH, "host unreachable error")
    side_effect, requests = _sequence(cause)
    respx_mock.post("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(pause=_pause_callback(mode, pauses))

    with pytest.raises(ConnectionError) as exc_info:
        run(transport.request("POST", "/contacts", body={}))

    error = exc_info.value
    assert error.cause is cause
    assert str(error) == f"host unreachable error: {cause}"
    assert pauses == []
    assert len(requests) == 1


@pytest.mark.case("CORE-121")
def test_malformed_http_response_during_request_is_wrapped(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    cause = httpx.RemoteProtocolError("bad response")
    side_effect, requests = _sequence(cause)
    respx_mock.post("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(pause=_pause_callback(mode, pauses))

    with pytest.raises(ConnectionError) as exc_info:
        run(transport.request("POST", "/contacts", body={}))

    assert exc_info.value.cause is cause
    assert pauses == []
    assert len(requests) == 1


@pytest.mark.case("CORE-122")
def test_decompression_error_during_request_is_wrapped(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    cause = httpx.DecodingError("data error")
    side_effect, requests = _sequence(cause)
    respx_mock.post("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(pause=_pause_callback(mode, pauses))

    with pytest.raises(ConnectionError) as exc_info:
        run(transport.request("POST", "/contacts", body={}))

    assert exc_info.value.cause is cause
    assert pauses == []
    assert len(requests) == 1


@pytest.mark.case("CORE-123")
def test_binary_2xx_body_with_invalid_utf8_is_scrubbed(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(200, content=b'{"teams":[{"name":"a\xffb"}]}')
    )
    transport = make_transport()

    result = run(transport.request("GET", "/teams"))

    assert result["teams"][0]["name"] == "a\ufffdb"
    assert result["teams"][0]["name"].encode("utf-8").decode("utf-8") == "a\ufffdb"


@pytest.mark.case("CORE-124")
def test_failure_closing_connection_does_not_discard_response(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    stream: httpx.SyncByteStream | httpx.AsyncByteStream
    if mode == "sync":
        stream = FailingCloseStream()
    else:
        stream = AsyncFailingCloseStream()
    route = respx_mock.post("https://api.getgist.com/contacts").mock(
        return_value=httpx.Response(
            201,
            headers={"content-type": "application/json"},
            stream=stream,
        )
    )
    transport = make_transport()

    result = run(transport.request("POST", "/contacts", body={}))

    assert result == {"contact": {"id": 1}}
    assert len(route.calls) == 1


@pytest.mark.case("CORE-125")
def test_get_retries_tls_error_during_request(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, requests = _sequence(
        ssl.SSLError("unexpected eof"),
        httpx.Response(200, json={"teams": []}),
    )
    respx_mock.get("https://api.getgist.com/teams").mock(side_effect=side_effect)
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.1,
    )

    result = run(transport.request("GET", "/teams"))

    assert result == {"teams": []}
    assert len(requests) == 2
    assert len(pauses) == 1
    assert 0.5 <= pauses[0] <= 0.625


@pytest.mark.case("CORE-126")
def test_max_retries_zero_never_pauses_or_retries(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(503, content=b"")
    )
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        max_retries=0,
    )

    with pytest.raises(ServerError):
        run(transport.request("GET", "/teams"))

    assert pauses == []
    assert len(route.calls) == 1


@pytest.mark.case("CORE-127")
def test_exhausted_retries_raise_last_error_after_max_retries_plus_one_requests(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(
            503,
            json={"status": "error", "errors": "Still unavailable"},
        )
    )
    transport = make_transport(pause=_pause_callback(mode, pauses), max_retries=2)

    with pytest.raises(ServerError) as exc_info:
        run(transport.request("GET", "/teams"))

    assert str(exc_info.value) == "Still unavailable"
    assert len(pauses) == 2
    assert len(route.calls) == 3


@pytest.mark.case("CORE-128")
def test_exhausted_retries_wrap_last_network_error(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    causes: list[httpx.ReadTimeout] = []

    def side_effect(_request: httpx.Request) -> httpx.Response:
        cause = httpx.ReadTimeout("timed out")
        causes.append(cause)
        raise cause

    respx_mock.get("https://api.getgist.com/teams").mock(side_effect=side_effect)
    transport = make_transport(pause=_pause_callback(mode, pauses), max_retries=2)

    with pytest.raises(ConnectionError) as exc_info:
        run(transport.request("GET", "/teams"))

    assert exc_info.value.cause is causes[-1]
    assert len(causes) == 3
    assert len(pauses) == 2


@pytest.mark.case("CORE-129")
def test_get_does_not_retry_500(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(500, json={"error": "Something went wrong"})
    )
    transport = make_transport(pause=_pause_callback(mode, pauses))

    with pytest.raises(ServerError) as exc_info:
        run(transport.request("GET", "/teams"))

    assert str(exc_info.value) == "Something went wrong"
    assert pauses == []
    assert len(route.calls) == 1


@pytest.mark.case("CORE-130")
def test_timeout_is_wrapped_as_connection_error_with_cause(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    cause = httpx.ConnectTimeout("timed out")
    side_effect, requests = _sequence(cause, cause, cause)
    respx_mock.get("https://api.getgist.com/teams").mock(side_effect=side_effect)
    transport = make_transport(pause=_pause_callback(mode, pauses), max_retries=2)

    with pytest.raises(ConnectionError) as exc_info:
        run(transport.request("GET", "/teams"))

    assert exc_info.value.cause is cause
    assert len(pauses) == 2
    assert len(requests) == 3


@pytest.mark.case("CORE-131")
def test_delete_is_not_resent_when_connection_closes_without_response(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
) -> None:
    pauses: list[float] = []
    with _closing_server() as (port, accepted):
        transport = make_transport(
            access_token="t",
            base_url=f"http://127.0.0.1:{port}",
            max_retries=0,
            pause=_pause_callback(mode, pauses),
        )

        with pytest.raises(ConnectionError):
            run(transport.request("DELETE", "/contacts/1"))

        assert len(accepted) == 1
        assert pauses == []


@pytest.mark.case("CORE-132")
@pytest.mark.operation("teams.list")
def test_get_retries_closed_connection_exactly_max_retries_times(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
) -> None:
    pauses: list[float] = []
    with _closing_server() as (port, accepted):
        client = make_client(
            access_token="t",
            base_url=f"http://127.0.0.1:{port}",
            max_retries=2,
            pause=_pause_callback(mode, pauses),
            uniform=lambda _low, _high: 0.0,
        )

        with pytest.raises(ConnectionError):
            run(client.teams.list())

        assert len(accepted) == 3
        assert len(pauses) == 2
