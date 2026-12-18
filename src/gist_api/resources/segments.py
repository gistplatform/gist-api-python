from __future__ import annotations

from typing import Any, cast

from ..helpers import path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Segments(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/segments", "segments", query=params)

    def find(self, id: str | int, /, **params: Any) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("segments", require_id(id)), query=params, envelope="segment"),
        )


class AsyncSegments(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/segments", "segments", query=params)

    async def find(self, id: str | int, /, **params: Any) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("segments", require_id(id)), query=params, envelope="segment"),
        )
