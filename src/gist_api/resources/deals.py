from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import (
    merge_attributes,
    path,
    reject_lookup_params,
    require_id,
    require_not_blank,
)
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Deals(BaseResource):
    def list(self, **params: Any) -> List:
        reject_lookup_params(params, ("external_id",), "deals.find_by")
        return self._list("/deals", "deals", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("deals", require_id(id)), envelope="deal"),
        )

    def find_by(self, *, external_id: str | int) -> dict[str, Any]:
        query = {"external_id": require_not_blank("external_id", external_id)}
        return cast(dict[str, Any], self._get("/deals", query=query, envelope="deal"))

    def create(self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/deals", merge_attributes(attrs, kwargs), envelope="deal"),
        )

    def update(
        self, id: str | int, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        deal_id = require_id(id)
        return cast(
            dict[str, Any],
            self._patch(
                path("deals", deal_id),
                merge_attributes(attrs, kwargs),
                envelope="deal",
            ),
        )

    def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(path("deals", require_id(id)), envelope="deal"),
        )


class AsyncDeals(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        reject_lookup_params(params, ("external_id",), "deals.find_by")
        return await self._list("/deals", "deals", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("deals", require_id(id)), envelope="deal"),
        )

    async def find_by(self, *, external_id: str | int) -> dict[str, Any]:
        query = {"external_id": require_not_blank("external_id", external_id)}
        return cast(dict[str, Any], await self._get("/deals", query=query, envelope="deal"))

    async def create(
        self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/deals", merge_attributes(attrs, kwargs), envelope="deal"),
        )

    async def update(
        self, id: str | int, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        deal_id = require_id(id)
        return cast(
            dict[str, Any],
            await self._patch(
                path("deals", deal_id),
                merge_attributes(attrs, kwargs),
                envelope="deal",
            ),
        )

    async def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(path("deals", require_id(id)), envelope="deal"),
        )
