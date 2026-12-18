from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


def _stages_path(pipeline_id: object) -> str:
    return path("pipelines", require_id(pipeline_id, "pipeline_id"), "stages")


def _stage_path(pipeline_id: object, id: object) -> str:
    parent = require_id(pipeline_id, "pipeline_id")
    stage_id = require_id(id)
    return path("pipelines", parent, "stages", stage_id)


class Stages(BaseResource):
    def list(self, pipeline_id: str | int, /) -> List:
        return self._list(_stages_path(pipeline_id), "stages")

    def find(self, pipeline_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(dict[str, Any], self._get(_stage_path(pipeline_id, id), envelope="stage"))

    def create(
        self, pipeline_id: str | int, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        stage_path = _stages_path(pipeline_id)
        return cast(
            dict[str, Any],
            self._post(stage_path, merge_attributes(attrs, kwargs), envelope="stage"),
        )

    def update(
        self,
        pipeline_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        stage_path = _stage_path(pipeline_id, id)
        return cast(
            dict[str, Any],
            self._patch(stage_path, merge_attributes(attrs, kwargs), envelope="stage"),
        )

    def delete(self, pipeline_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(_stage_path(pipeline_id, id), envelope="stage"),
        )


class AsyncStages(AsyncBaseResource):
    async def list(self, pipeline_id: str | int, /) -> AsyncList:
        return await self._list(_stages_path(pipeline_id), "stages")

    async def find(self, pipeline_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(_stage_path(pipeline_id, id), envelope="stage"),
        )

    async def create(
        self, pipeline_id: str | int, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        stage_path = _stages_path(pipeline_id)
        return cast(
            dict[str, Any],
            await self._post(stage_path, merge_attributes(attrs, kwargs), envelope="stage"),
        )

    async def update(
        self,
        pipeline_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        stage_path = _stage_path(pipeline_id, id)
        return cast(
            dict[str, Any],
            await self._patch(stage_path, merge_attributes(attrs, kwargs), envelope="stage"),
        )

    async def delete(self, pipeline_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(_stage_path(pipeline_id, id), envelope="stage"),
        )
