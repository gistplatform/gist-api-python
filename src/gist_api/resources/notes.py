from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from ..transport import AsyncTransport, Transport
from .base import AsyncBaseResource, BaseResource


def _parent_name(parent: str) -> str:
    return "contact_id" if parent == "contacts" else "company_id"


def _notes_path(parent: str, parent_id: object) -> str:
    return path(parent, require_id(parent_id, _parent_name(parent)), "notes")


def _note_path(parent: str, parent_id: object, id: object) -> str:
    parent_segment = require_id(parent_id, _parent_name(parent))
    note_id = require_id(id)
    return path(parent, parent_segment, "notes", note_id)


class Notes(BaseResource):
    def __init__(self, transport: Transport, parent: str) -> None:
        super().__init__(transport)
        self._parent = parent

    def list(self, parent_id: str | int, /, **params: Any) -> List:
        return self._list(_notes_path(self._parent, parent_id), "notes", query=params)

    def find(self, parent_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(_note_path(self._parent, parent_id, id), envelope="note"),
        )

    def create(
        self, parent_id: str | int, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        note_path = _notes_path(self._parent, parent_id)
        return cast(
            dict[str, Any],
            self._post(note_path, merge_attributes(attrs, kwargs), envelope="note"),
        )

    def update(
        self,
        parent_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        note_path = _note_path(self._parent, parent_id, id)
        return cast(
            dict[str, Any],
            self._patch(note_path, merge_attributes(attrs, kwargs), envelope="note"),
        )

    def delete(self, parent_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(_note_path(self._parent, parent_id, id), envelope="note"),
        )


class AsyncNotes(AsyncBaseResource):
    def __init__(self, transport: AsyncTransport, parent: str) -> None:
        super().__init__(transport)
        self._parent = parent

    async def list(self, parent_id: str | int, /, **params: Any) -> AsyncList:
        return await self._list(_notes_path(self._parent, parent_id), "notes", query=params)

    async def find(self, parent_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(_note_path(self._parent, parent_id, id), envelope="note"),
        )

    async def create(
        self, parent_id: str | int, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        note_path = _notes_path(self._parent, parent_id)
        return cast(
            dict[str, Any],
            await self._post(note_path, merge_attributes(attrs, kwargs), envelope="note"),
        )

    async def update(
        self,
        parent_id: str | int,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        note_path = _note_path(self._parent, parent_id, id)
        return cast(
            dict[str, Any],
            await self._patch(note_path, merge_attributes(attrs, kwargs), envelope="note"),
        )

    async def delete(self, parent_id: str | int, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(_note_path(self._parent, parent_id, id), envelope="note"),
        )
