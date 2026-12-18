from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, merge_forced, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


def _subscribe_body(
    id: object, attrs: Mapping[str, Any] | None, kwargs: Mapping[str, Any]
) -> dict[str, Any]:
    require_id(id)
    return merge_forced(merge_attributes(attrs, kwargs), {"id": id})


def _unsubscribe_body(
    id: object, attrs: Mapping[str, Any] | None, kwargs: Mapping[str, Any]
) -> dict[str, Any]:
    require_id(id)
    body = merge_attributes(attrs, kwargs)
    return merge_forced(body, {"id": id, "unsubscribed": True})


class Campaigns(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/campaigns", "campaigns", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("campaigns", require_id(id)), envelope="campaign"),
        )

    def subscribe(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/campaigns", _subscribe_body(id, attrs, kwargs)),
        )

    def unsubscribe(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/campaigns", _unsubscribe_body(id, attrs, kwargs)),
        )


class AsyncCampaigns(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/campaigns", "campaigns", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("campaigns", require_id(id)), envelope="campaign"),
        )

    async def subscribe(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/campaigns", _subscribe_body(id, attrs, kwargs)),
        )

    async def unsubscribe(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/campaigns", _unsubscribe_body(id, attrs, kwargs)),
        )
