from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Collections(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/collections", "collections", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("collections", require_id(id)), envelope="collection"),
        )

    def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/collections", merge_attributes(attrs, kwargs), envelope="collection"),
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
                path("collections", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="collection",
            ),
        )

    def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(path("collections", require_id(id)), marker="message"),
        )

    def contents(self, collection_id: str | int, /, **params: Any) -> List:
        return self._list(
            path("collections", require_id(collection_id, "collection_id"), "contents"),
            "items",
            query=params,
        )

    def update_contents(
        self,
        collection_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._patch(
                path("collections", require_id(collection_id, "collection_id"), "contents"),
                merge_attributes(attrs, kwargs),
                marker="success",
            ),
        )


class AsyncCollections(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/collections", "collections", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("collections", require_id(id)), envelope="collection"),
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
                "/collections",
                merge_attributes(attrs, kwargs),
                envelope="collection",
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
                path("collections", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="collection",
            ),
        )

    async def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(path("collections", require_id(id)), marker="message"),
        )

    async def contents(self, collection_id: str | int, /, **params: Any) -> AsyncList:
        return await self._list(
            path("collections", require_id(collection_id, "collection_id"), "contents"),
            "items",
            query=params,
        )

    async def update_contents(
        self,
        collection_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._patch(
                path("collections", require_id(collection_id, "collection_id"), "contents"),
                merge_attributes(attrs, kwargs),
                marker="success",
            ),
        )
