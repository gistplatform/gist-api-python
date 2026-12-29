from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Insights(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/insights", "insights", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("insights", require_id(id)), envelope="insight"),
        )

    def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/insights", merge_attributes(attrs, kwargs), envelope="insight"),
        )

    def update(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._patch(
                path("insights", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="insight",
            ),
        )

    def extract(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        try:
            result = self._post(
                "/insights/extractions",
                merge_attributes(attrs, kwargs),
                envelope="extraction",
            )
        except UnicodeEncodeError:
            pass
        else:
            return cast(dict[str, Any], result)
        raise ValueError("attributes contain text that cannot be encoded as UTF-8")

    def extraction(self, request_id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(
                path("insights", "extractions", require_id(request_id, "request_id")),
                envelope="extraction",
            ),
        )


class AsyncInsights(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/insights", "insights", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("insights", require_id(id)), envelope="insight"),
        )

    async def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/insights", merge_attributes(attrs, kwargs), envelope="insight"),
        )

    async def update(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._patch(
                path("insights", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="insight",
            ),
        )

    async def extract(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        try:
            result = await self._post(
                "/insights/extractions",
                merge_attributes(attrs, kwargs),
                envelope="extraction",
            )
        except UnicodeEncodeError:
            pass
        else:
            return cast(dict[str, Any], result)
        raise ValueError("attributes contain text that cannot be encoded as UTF-8")

    async def extraction(self, request_id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(
                path("insights", "extractions", require_id(request_id, "request_id")),
                envelope="extraction",
            ),
        )
