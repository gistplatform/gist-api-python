from __future__ import annotations

import asyncio
import inspect
from collections.abc import Callable, Iterator
from typing import Any, TypeVar

import pytest
import respx

from gist_api import AsyncClient, Client

T = TypeVar("T")


@pytest.fixture(
    params=[
        pytest.param("sync", id="sync"),
        pytest.param("async", id="async"),
    ]
)
def mode(request: pytest.FixtureRequest) -> str:
    return str(request.param)


@pytest.fixture
def run(mode: str) -> Iterator[Callable[[Any], Any]]:
    if mode == "sync":

        def resolve_sync(value: Any) -> Any:
            if inspect.isawaitable(value):
                raise AssertionError("awaitable returned in sync mode")
            return value

        yield resolve_sync
        return

    def resolve_async(value: Any) -> Any:
        if inspect.isawaitable(value):
            return asyncio.run(value)
        return value

    yield resolve_async


@pytest.fixture
def make_client(mode: str, run: Callable[[Any], Any]) -> Iterator[Callable[..., Any]]:
    clients: list[Any] = []

    def factory(**kwargs: Any) -> Any:
        cls: type[Client] | type[AsyncClient] = Client if mode == "sync" else AsyncClient
        client = cls(**kwargs)
        clients.append(client)
        return client

    yield factory

    for client in clients:
        if mode == "sync":
            client.close()
        else:
            run(client.aclose())


@pytest.fixture
def respx_mock() -> Iterator[respx.MockRouter]:
    with respx.mock(assert_all_called=False, assert_all_mocked=True) as mock:
        yield mock
