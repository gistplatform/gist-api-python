from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


def _track_body(attrs: Mapping[str, Any] | None, kwargs: Mapping[str, Any]) -> dict[str, Any]:
    return merge_attributes(attrs, kwargs)


class Events(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/events", "events", query=params)

    def track(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/events", _track_body(attrs, kwargs), envelope="event"),
        )


class AsyncEvents(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/events", "events", query=params)

    async def track(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/events", _track_body(attrs, kwargs), envelope="event"),
        )
