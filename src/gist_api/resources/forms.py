from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


def _find_query(id: object) -> dict[str, Any]:
    require_id(id)
    return {"form_id": id}


def _subscribe_request(
    id: object, attrs: Mapping[str, Any] | None, kwargs: Mapping[str, Any]
) -> tuple[str, dict[str, Any]]:
    target = path("forms", require_id(id), "subscribe")
    return target, merge_attributes(attrs, kwargs)


class Forms(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/forms", "forms", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get("/forms", query=_find_query(id), envelope="form"),
        )

    def submissions(self, id: str | int, /, **params: Any) -> List:
        return self._list(
            path("forms", require_id(id), "submissions"),
            "form_subscriptions",
            query=params,
        )

    def subscribe(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        target, body = _subscribe_request(id, attrs, kwargs)
        return cast(dict[str, Any], self._post(target, body))


class AsyncForms(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/forms", "forms", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get("/forms", query=_find_query(id), envelope="form"),
        )

    async def submissions(self, id: str | int, /, **params: Any) -> AsyncList:
        return await self._list(
            path("forms", require_id(id), "submissions"),
            "form_subscriptions",
            query=params,
        )

    async def subscribe(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        target, body = _subscribe_request(id, attrs, kwargs)
        return cast(dict[str, Any], await self._post(target, body))
