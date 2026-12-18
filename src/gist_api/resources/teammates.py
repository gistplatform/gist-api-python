from __future__ import annotations

from typing import Any, cast

from ..helpers import path, require_id, require_not_blank
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


def _find_by_query(email: object) -> dict[str, Any]:
    if email is not None and not isinstance(email, str):
        raise TypeError("email must be a string")
    return {"email": require_not_blank("email", email)}


class Teammates(BaseResource):
    def list(self) -> List:
        return self._list("/teammates", "teammates")

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("teammates", require_id(id)), envelope="teammate"),
        )

    def find_by(self, *, email: str) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get("/teammates", query=_find_by_query(email), envelope="teammate"),
        )


class AsyncTeammates(AsyncBaseResource):
    async def list(self) -> AsyncList:
        return await self._list("/teammates", "teammates")

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("teammates", require_id(id)), envelope="teammate"),
        )

    async def find_by(self, *, email: str) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get("/teammates", query=_find_by_query(email), envelope="teammate"),
        )
