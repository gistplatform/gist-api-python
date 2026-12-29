from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Posts(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/posts", "posts", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("posts", require_id(id)), envelope="post"),
        )

    def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/posts", merge_attributes(attrs, kwargs), envelope="post"),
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
                path("posts", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="post",
            ),
        )

    def preview(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                path("posts", require_id(id), "preview"),
                merge_attributes(attrs, kwargs),
                envelope="preview",
            ),
        )

    def publish(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                path("posts", require_id(id), "publish"),
                merge_attributes(attrs, kwargs),
                envelope="post",
            ),
        )

    def unpublish(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                path("posts", require_id(id), "unpublish"),
                merge_attributes(attrs, kwargs),
                envelope="post",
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
                path("posts", require_id(id), "status_preview"),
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
                path("posts", require_id(id), "change_status"),
                merge_attributes(attrs, kwargs),
                envelope="post",
            ),
        )


class AsyncPosts(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/posts", "posts", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("posts", require_id(id)), envelope="post"),
        )

    async def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/posts", merge_attributes(attrs, kwargs), envelope="post"),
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
                path("posts", require_id(id)),
                merge_attributes(attrs, kwargs),
                envelope="post",
            ),
        )

    async def preview(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                path("posts", require_id(id), "preview"),
                merge_attributes(attrs, kwargs),
                envelope="preview",
            ),
        )

    async def publish(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                path("posts", require_id(id), "publish"),
                merge_attributes(attrs, kwargs),
                envelope="post",
            ),
        )

    async def unpublish(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                path("posts", require_id(id), "unpublish"),
                merge_attributes(attrs, kwargs),
                envelope="post",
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
                path("posts", require_id(id), "status_preview"),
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
                path("posts", require_id(id), "change_status"),
                merge_attributes(attrs, kwargs),
                envelope="post",
            ),
        )
