from __future__ import annotations

from typing import Any, cast

from ..helpers import path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Teams(BaseResource):
    def list(self) -> List:
        return self._list("/teams", "teams")

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("teams", require_id(id)), envelope="team"),
        )


class AsyncTeams(AsyncBaseResource):
    async def list(self) -> AsyncList:
        return await self._list("/teams", "teams")

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("teams", require_id(id)), envelope="team"),
        )
