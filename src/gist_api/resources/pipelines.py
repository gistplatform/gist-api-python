from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Pipelines(BaseResource):
    def list(self) -> List:
        return self._list("/pipelines", "pipelines")

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("pipelines", require_id(id)), envelope="pipeline"),
        )

    def create(self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/pipelines", merge_attributes(attrs, kwargs), envelope="pipeline"),
        )

    def update(
        self, id: str | int, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        pipeline_id = require_id(id)
        return cast(
            dict[str, Any],
            self._patch(
                path("pipelines", pipeline_id),
                merge_attributes(attrs, kwargs),
                envelope="pipeline",
            ),
        )

    def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(path("pipelines", require_id(id)), envelope="pipeline"),
        )


class AsyncPipelines(AsyncBaseResource):
    async def list(self) -> AsyncList:
        return await self._list("/pipelines", "pipelines")

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("pipelines", require_id(id)), envelope="pipeline"),
        )

    async def create(
        self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/pipelines", merge_attributes(attrs, kwargs), envelope="pipeline"),
        )

    async def update(
        self, id: str | int, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        pipeline_id = require_id(id)
        return cast(
            dict[str, Any],
            await self._patch(
                path("pipelines", pipeline_id),
                merge_attributes(attrs, kwargs),
                envelope="pipeline",
            ),
        )

    async def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(path("pipelines", require_id(id)), envelope="pipeline"),
        )
