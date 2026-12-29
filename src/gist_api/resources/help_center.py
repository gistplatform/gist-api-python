from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class HelpCenter(BaseResource):
    def contents(self, **params: Any) -> List:
        return self._list("/help_center/contents", "items", query=params)

    def update_contents(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._patch(
                "/help_center/contents",
                merge_attributes(attrs, kwargs),
                marker="success",
            ),
        )


class AsyncHelpCenter(AsyncBaseResource):
    async def contents(self, **params: Any) -> AsyncList:
        return await self._list("/help_center/contents", "items", query=params)

    async def update_contents(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._patch(
                "/help_center/contents",
                merge_attributes(attrs, kwargs),
                marker="success",
            ),
        )
