from __future__ import annotations

import asyncio
import json
import ssl
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import httpx
import pytest
import respx

from gist_api import (
    ApiError,
    AsyncClient,
    AsyncTransport,
    Client,
    ConnectionError,
    ServerError,
    Transport,
    UnprocessableEntityError,
)
from gist_api.resources.base import AsyncBaseResource, BaseResource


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


def test_context_managers_close_clients(
    mode: str,
    run: Callable[[Any], Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/token/info").mock(
        return_value=httpx.Response(200, json={"workspace_id": "abc"})
    )

    if mode == "sync":
        with Client("tok") as client:
            result = client.token_info()
        with pytest.raises(RuntimeError):
            client.token_info()
    else:

        async def scenario() -> dict[str, Any]:
            async with AsyncClient("tok") as async_client:
                value = await async_client.token_info()
            with pytest.raises(RuntimeError):
                await async_client.token_info()
            return value

        result = run(scenario())

    assert result == {"workspace_id": "abc"}
    assert len(route.calls) == 1


def test_redirect_responses_are_not_followed(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    location = "https://api.getgist.com/teams?page=2"
    target_route = respx_mock.get(location).mock(
        return_value=httpx.Response(200, json={"teams": []})
    )
    route = respx_mock.get("https://api.getgist.com/teams").mock(
        return_value=httpx.Response(302, headers={"Location": location})
    )
    client = make_client(access_token="tok")

    with pytest.raises(ApiError) as exc_info:
        run(client.teams.list())

    assert type(exc_info.value) is ApiError
    assert exc_info.value.status == 302
    assert str(exc_info.value) == "HTTP 302"
    assert len(route.calls) == 1
    assert len(target_route.calls) == 0


@pytest.mark.operation("teams.list")
def test_base_url_path_prefix_is_preserved_once(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.example.test/prefix/teams").mock(
        return_value=httpx.Response(200, json={"teams": []})
    )
    client = make_client(access_token="tok", base_url="https://api.example.test/prefix/")

    page = run(client.teams.list())

    assert page.to_list() == []
    assert len(route.calls) == 1
    assert route.calls[0].request.url.raw_path == b"/prefix/teams"


@pytest.mark.operation("teams.find")
def test_sync_and_async_clients_handle_concurrent_independent_requests(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    routes = []
    for index in range(8):
        routes.append(
            respx_mock.get(f"https://api.getgist.com/teams/{index}").mock(
                return_value=httpx.Response(200, json={"team": {"id": index}})
            )
        )
    client = make_client(access_token="tok")

    if mode == "sync":
        with ThreadPoolExecutor(max_workers=8) as executor:
            results = list(executor.map(client.teams.find, range(8)))
    else:

        async def scenario() -> list[dict[str, Any]]:
            return list(await asyncio.gather(*(client.teams.find(index) for index in range(8))))

        results = run(scenario())

    assert results == [{"id": index} for index in range(8)]
    assert all(len(route.calls) == 1 for route in routes)


@pytest.mark.operation("client.token_info")
def test_clients_isolate_tokens(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    seen: list[str] = []

    def side_effect(request: httpx.Request) -> httpx.Response:
        auth = request.headers["authorization"]
        seen.append(auth)
        return httpx.Response(200, json={"workspace_id": auth.split()[-1]})

    respx_mock.get("https://api.getgist.com/token/info").mock(side_effect=side_effect)
    client_a = make_client(access_token="tok-a")
    client_b = make_client(access_token="tok-b")

    if mode == "sync":
        result_a = client_a.token_info()
        result_b = client_b.token_info()
    else:

        async def scenario() -> tuple[dict[str, Any], dict[str, Any]]:
            a, b = await asyncio.gather(client_a.token_info(), client_b.token_info())
            return a, b

        result_a, result_b = run(scenario())

    assert result_a == {"workspace_id": "tok-a"}
    assert result_b == {"workspace_id": "tok-b"}
    assert sorted(seen) == ["Bearer tok-a", "Bearer tok-b"]


@pytest.mark.operation("teams.list")
def test_early_break_and_cancellation_do_not_prefetch(
    mode: str,
    run: Callable[[Any], Any],
) -> None:
    if mode == "sync":
        with respx.mock(assert_all_called=False, assert_all_mocked=True) as mock:
            page2_route = mock.get("https://api.getgist.com/teams?page=2").mock(
                return_value=httpx.Response(200, json={"teams": [{"id": 2}]})
            )
            mock.get("https://api.getgist.com/teams").mock(
                return_value=httpx.Response(
                    200,
                    json={
                        "teams": [{"id": 1}],
                        "pages": {"next": "https://api.getgist.com/teams?page=2"},
                    },
                )
            )
            client = Client("tok")
            try:
                page = client.teams.list()
                iterator = page.auto_paging_iter()
                assert next(iterator) == {"id": 1}
                iterator.close()
                assert len(page2_route.calls) == 0
            finally:
                client.close()
        return

    async def scenario() -> bool:
        with respx.mock(assert_all_called=False, assert_all_mocked=True) as mock:
            started = asyncio.Event()
            page2_calls: list[httpx.Request] = []

            async def slow_page2(request: httpx.Request) -> httpx.Response:
                page2_calls.append(request)
                started.set()
                await asyncio.sleep(30)
                return httpx.Response(200, json={"teams": [{"id": 2}], "pages": {}})

            mock.get("https://api.getgist.com/teams?page=2").mock(side_effect=slow_page2)
            mock.get("https://api.getgist.com/teams").mock(
                return_value=httpx.Response(
                    200,
                    json={
                        "teams": [{"id": 1}],
                        "pages": {"next": "https://api.getgist.com/teams?page=2"},
                    },
                )
            )
            async with AsyncClient("tok") as client:
                page = await client.teams.list()
                iterator = page.auto_paging_iter()
                assert await iterator.__anext__() == {"id": 1}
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
        return True

    assert run(scenario()) is True


@pytest.mark.operation("teams.list")
def test_mixed_retry_budget_is_shared_through_public_client(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, requests = _sequence(
        httpx.Response(429, json={"message": "Slow down"}),
        httpx.Response(503, json={"status": "error", "errors": "Unavailable"}),
        httpx.Response(200, json={"teams": []}),
    )
    respx_mock.get("https://api.getgist.com/teams").mock(side_effect=side_effect)
    client = make_client(
        access_token="tok",
        max_retries=2,
        pause=_pause_callback(mode, pauses),
        uniform=lambda _low, _high: 0.0,
    )

    page = run(client.teams.list())

    assert page.to_list() == []
    assert pauses == [1, 1]
    assert len(requests) == 3


def test_post_mixed_retry_budget_stops_after_503(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    side_effect, requests = _sequence(
        httpx.Response(429, json={"message": "Slow down"}),
        httpx.Response(503, json={"status": "error", "errors": "Unavailable"}),
    )
    respx_mock.post("https://api.getgist.com/contacts").mock(side_effect=side_effect)
    transport = make_transport(
        pause=_pause_callback(mode, pauses),
        max_retries=2,
        uniform=lambda _low, _high: 0.0,
    )

    with pytest.raises(ServerError) as exc_info:
        run(transport.request("POST", "/contacts", body={}))

    assert exc_info.value.status == 503
    assert pauses == [1]
    assert len(requests) == 2


def test_tls_error_during_request_is_not_retried_on_post(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    attempts: list[httpx.Request] = []

    def tls_failure(request: httpx.Request) -> httpx.Response:
        attempts.append(request)
        raise ssl.SSLError("unexpected eof")

    respx_mock.post("https://api.getgist.com/contacts").mock(side_effect=tls_failure)
    transport = make_transport(pause=_pause_callback(mode, pauses), max_retries=2)

    with pytest.raises(ConnectionError) as exc_info:
        run(transport.request("POST", "/contacts", body={}))

    assert isinstance(exc_info.value.cause, ssl.SSLError)
    assert pauses == []
    assert len(attempts) == 1


def test_raw_bytes_and_content_type_support(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    payload = b"\xff\x00ab"
    route = respx_mock.post("https://api.getgist.com/assets").mock(
        return_value=httpx.Response(
            201,
            json={
                "asset": {
                    "url": "https://cdn.getgist.com/a.png",
                    "content_type": "application/octet-stream",
                    "size": 4,
                }
            },
        )
    )
    transport = make_transport()

    result = run(
        transport.request(
            "POST",
            "/assets",
            content=payload,
            content_type="multipart/form-data; boundary=GistAPI-abc",
            expect="asset",
        )
    )

    assert result["asset"]["size"] == 4
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.headers["content-type"] == ("multipart/form-data; boundary=GistAPI-abc")
    assert request.headers["content-length"] == str(len(payload))
    assert request.content == payload
    assert "json" not in request.headers["content-type"]


def test_resource_bases_support_query_body_envelope_and_marker(
    mode: str,
    run: Callable[[Any], Any],
    make_transport: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    post_side_effect, post_requests = _sequence(
        httpx.Response(200, json={"id": 7}),
        httpx.Response(200, json={"errors": ["bad"]}),
        httpx.Response(200, json={"echo": {"id": 8}}),
    )
    respx_mock.post("https://api.getgist.com/echo").mock(side_effect=post_side_effect)
    delete_route = respx_mock.delete("https://api.getgist.com/echo/7").mock(
        return_value=httpx.Response(200, json={"deleted": True})
    )
    respx_mock.get("https://api.getgist.com/echo").mock(
        return_value=httpx.Response(200, json={"items": []})
    )
    transport = make_transport()

    if mode == "sync":

        class EchoResource(BaseResource):
            def create(self, body: dict[str, Any], **kwargs: Any) -> Any:
                return self._post("/echo", body, **kwargs)

            def delete(self) -> Any:
                return self._delete("/echo/7", body={"ids": [7]}, marker="deleted")

            def list_echo(self, query: dict[str, Any]) -> Any:
                return self._list("/echo", "items", query=query)

        resource: BaseResource = EchoResource(transport)
    else:

        class AsyncEchoResource(AsyncBaseResource):
            async def create(self, body: dict[str, Any], **kwargs: Any) -> Any:
                return await self._post("/echo", body, **kwargs)

            async def delete(self) -> Any:
                return await self._delete("/echo/7", body={"ids": [7]}, marker="deleted")

            async def list_echo(self, query: dict[str, Any]) -> Any:
                return await self._list("/echo", "items", query=query)

        resource = AsyncEchoResource(transport)

    assert run(resource.create({"name": "A"}, marker="id")) == {"id": 7}
    with pytest.raises(UnprocessableEntityError):
        run(resource.create({"name": "B"}, marker="id"))
    assert run(resource.create({"name": "C"}, envelope="echo")) == {"id": 8}
    assert run(resource.delete()) == {"deleted": True}
    page = run(resource.list_echo({"page": 2, "skip": None}))
    assert page.to_list() == []
    assert str(resource)
    assert "#" not in str(resource)

    assert json.loads(post_requests[0].content) == {"name": "A"}
    assert delete_route.calls[0].request.headers["content-type"] == "application/json"
    assert json.loads(delete_route.calls[0].request.content) == {"ids": [7]}
