from __future__ import annotations

from typing import Any, cast

from ..helpers import path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class NewsCenters(BaseResource):
    def list(self) -> List:
        return self._list("/news_centers", "news_centers")

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("news_centers", require_id(id)), envelope="news_center"),
        )


class AsyncNewsCenters(AsyncBaseResource):
    async def list(self) -> AsyncList:
        return await self._list("/news_centers", "news_centers")

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("news_centers", require_id(id)), envelope="news_center"),
        )
