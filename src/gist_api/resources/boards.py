from __future__ import annotations

from typing import Any, cast

from ..helpers import path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Boards(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/boards", "boards", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("boards", require_id(id)), envelope="board"),
        )


class AsyncBoards(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/boards", "boards", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("boards", require_id(id)), envelope="board"),
        )
