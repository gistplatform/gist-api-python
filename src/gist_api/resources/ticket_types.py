from __future__ import annotations

from typing import Any, cast

from ..helpers import path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class TicketTypes(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/ticket_types", "ticket_types", query=params)

    def find(self, id: str | int, /, **params: Any) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(
                path("ticket_types", require_id(id)),
                query=params,
                envelope="ticket_type",
            ),
        )


class AsyncTicketTypes(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/ticket_types", "ticket_types", query=params)

    async def find(self, id: str | int, /, **params: Any) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(
                path("ticket_types", require_id(id)),
                query=params,
                envelope="ticket_type",
            ),
        )
