from __future__ import annotations

from copy import deepcopy
from typing import Any, cast

from ..helpers import path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource

_Filters = list[dict[str, Any]]


def _search_body(filter_query: _Filters | None) -> dict[str, Any]:
    return {"filter_query": [] if filter_query is None else deepcopy(filter_query)}


class Tickets(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/tickets", "tickets", query=params)

    def search(self, filter_query: _Filters | None = None, **params: Any) -> List:
        return self._list(
            "/tickets/search",
            "tickets",
            query=params,
            method="POST",
            body=_search_body(filter_query),
        )

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("tickets", require_id(id)), envelope="ticket"),
        )


class AsyncTickets(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/tickets", "tickets", query=params)

    async def search(self, filter_query: _Filters | None = None, **params: Any) -> AsyncList:
        return await self._list(
            "/tickets/search",
            "tickets",
            query=params,
            method="POST",
            body=_search_body(filter_query),
        )

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("tickets", require_id(id)), envelope="ticket"),
        )
