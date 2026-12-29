from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Ideas(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/ideas", "ideas", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("ideas", require_id(id)), envelope="idea"),
        )

    def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/ideas", merge_attributes(attrs, kwargs), envelope="idea"),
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
                path("ideas", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="idea",
            ),
        )

    def status_preview(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                path("ideas", require_id(id), "status_preview"),
                merge_attributes(attrs, kwargs),
                envelope="preview",
            ),
        )

    def change_status(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                path("ideas", require_id(id), "change_status"),
                merge_attributes(attrs, kwargs),
                envelope="idea",
            ),
        )


class AsyncIdeas(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/ideas", "ideas", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("ideas", require_id(id)), envelope="idea"),
        )

    async def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/ideas", merge_attributes(attrs, kwargs), envelope="idea"),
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
                path("ideas", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="idea",
            ),
        )

    async def status_preview(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                path("ideas", require_id(id), "status_preview"),
                merge_attributes(attrs, kwargs),
                envelope="preview",
            ),
        )

    async def change_status(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                path("ideas", require_id(id), "change_status"),
                merge_attributes(attrs, kwargs),
                envelope="idea",
            ),
        )
