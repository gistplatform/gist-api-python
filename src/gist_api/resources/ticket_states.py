from __future__ import annotations

from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class TicketStates(BaseResource):
    def list(self) -> List:
        return self._list("/ticket_states", "ticket_states")


class AsyncTicketStates(AsyncBaseResource):
    async def list(self) -> AsyncList:
        return await self._list("/ticket_states", "ticket_states")
