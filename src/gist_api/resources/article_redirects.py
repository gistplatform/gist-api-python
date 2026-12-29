from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class ArticleRedirects(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/article_redirects", "redirects", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("article_redirects", require_id(id)), envelope="redirect"),
        )

    def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                "/article_redirects",
                merge_attributes(attrs, kwargs),
                envelope="redirect",
            ),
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
                path("article_redirects", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="redirect",
            ),
        )

    def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(path("article_redirects", require_id(id)), marker="deleted"),
        )


class AsyncArticleRedirects(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/article_redirects", "redirects", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("article_redirects", require_id(id)), envelope="redirect"),
        )

    async def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                "/article_redirects",
                merge_attributes(attrs, kwargs),
                envelope="redirect",
            ),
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
                path("article_redirects", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="redirect",
            ),
        )

    async def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(path("article_redirects", require_id(id)), marker="deleted"),
        )
