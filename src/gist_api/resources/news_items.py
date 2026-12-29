from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


def _news_items_path(news_center_id: object) -> str:
    return path("news_centers", require_id(news_center_id, "news_center_id"), "news_items")


def _news_item_path(news_center_id: object, id: object) -> str:
    return path(
        "news_centers",
        require_id(news_center_id, "news_center_id"),
        "news_items",
        require_id(id),
    )


def _shipping_preview_path(news_center_id: object) -> str:
    return f"{_news_items_path(news_center_id)}/shipping_preview"


def _shipping_preview_body(
    attrs: Mapping[str, Any] | None, kwargs: Mapping[str, Any]
) -> dict[str, Any]:
    body = merge_attributes(attrs, kwargs)
    if "shipping_review" in body:
        raise ValueError("shipping_review is not accepted")
    return body


class NewsItems(BaseResource):
    def list(self, news_center_id: str | int, /, **params: Any) -> List:
        return self._list(_news_items_path(news_center_id), "news_items", query=params)

    def find(self, news_center_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(_news_item_path(news_center_id, id), envelope="news_item"),
        )

    def create(
        self,
        news_center_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        path_value = _news_items_path(news_center_id)
        return cast(
            dict[str, Any],
            self._post(path_value, merge_attributes(attrs, kwargs), envelope="news_item"),
        )

    def update(
        self,
        news_center_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        path_value = _news_item_path(news_center_id, id)
        return cast(
            dict[str, Any],
            self._patch(path_value, merge_attributes(attrs, kwargs), envelope="news_item"),
        )

    def delete(self, news_center_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(_news_item_path(news_center_id, id), marker="message"),
        )

    def shipping_preview(
        self,
        news_center_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        path_value = _shipping_preview_path(news_center_id)
        body = _shipping_preview_body(attrs, kwargs)
        return cast(
            dict[str, Any],
            self._post(path_value, body, envelope="preview"),
        )


class AsyncNewsItems(AsyncBaseResource):
    async def list(self, news_center_id: str | int, /, **params: Any) -> AsyncList:
        return await self._list(_news_items_path(news_center_id), "news_items", query=params)

    async def find(self, news_center_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(_news_item_path(news_center_id, id), envelope="news_item"),
        )

    async def create(
        self,
        news_center_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        path_value = _news_items_path(news_center_id)
        return cast(
            dict[str, Any],
            await self._post(
                path_value,
                merge_attributes(attrs, kwargs),
                envelope="news_item",
            ),
        )

    async def update(
        self,
        news_center_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        path_value = _news_item_path(news_center_id, id)
        return cast(
            dict[str, Any],
            await self._patch(
                path_value,
                merge_attributes(attrs, kwargs),
                envelope="news_item",
            ),
        )

    async def delete(self, news_center_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(_news_item_path(news_center_id, id), marker="message"),
        )

    async def shipping_preview(
        self,
        news_center_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        path_value = _shipping_preview_path(news_center_id)
        body = _shipping_preview_body(attrs, kwargs)
        return cast(
            dict[str, Any],
            await self._post(path_value, body, envelope="preview"),
        )
