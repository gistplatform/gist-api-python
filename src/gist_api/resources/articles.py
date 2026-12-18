from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Articles(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/articles", "articles", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("articles", require_id(id)), envelope="article"),
        )

    def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/articles", merge_attributes(attrs, kwargs), envelope="article"),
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
                path("articles", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="article",
            ),
        )

    def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(path("articles", require_id(id)), marker="message"),
        )

    def search(self, **params: Any) -> List:
        return self._list("/articles/search", "articles", query=params)

    def settings(self) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get("/articles/settings", envelope="knowledgebase_setting"),
        )


class AsyncArticles(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/articles", "articles", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("articles", require_id(id)), envelope="article"),
        )

    async def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/articles", merge_attributes(attrs, kwargs), envelope="article"),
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
                path("articles", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="article",
            ),
        )

    async def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(path("articles", require_id(id)), marker="message"),
        )

    async def search(self, **params: Any) -> AsyncList:
        return await self._list("/articles/search", "articles", query=params)

    async def settings(self) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get("/articles/settings", envelope="knowledgebase_setting"),
        )
