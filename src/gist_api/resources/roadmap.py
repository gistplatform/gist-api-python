from __future__ import annotations

from typing import Any, cast

from ..helpers import path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Roadmap(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/roadmap", "roadmap", query=params)

    def find(self, post_id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(
                path("roadmap", require_id(post_id, "post_id")),
                envelope="post",
            ),
        )


class AsyncRoadmap(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/roadmap", "roadmap", query=params)

    async def find(self, post_id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(
                path("roadmap", require_id(post_id, "post_id")),
                envelope="post",
            ),
        )
