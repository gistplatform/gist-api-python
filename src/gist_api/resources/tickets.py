from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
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

    def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                "/tickets",
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    def update(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(id)
        return cast(
            dict[str, Any],
            self._patch(
                path("tickets", ticket),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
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

    async def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                "/tickets",
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    async def update(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(id)
        return cast(
            dict[str, Any],
            await self._patch(
                path("tickets", ticket),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )
