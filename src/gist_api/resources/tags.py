from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_forced, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


def _require_name(name: object) -> object:
    if name is None or str(name).strip() == "":
        raise ValueError("name is required")
    return name


def _require_contacts(contacts: object) -> list[Mapping[Any, Any]]:
    if not isinstance(contacts, list) or not contacts:
        raise ValueError("contacts must be a non-empty array")
    if not all(isinstance(contact, Mapping) for contact in contacts):
        raise ValueError("each contact must be a map")
    return cast(list[Mapping[Any, Any]], contacts)


def _create_body(name: object) -> dict[str, Any]:
    return {"name": _require_name(name)}


def _update_body(id: object, name: object) -> dict[str, Any]:
    require_id(id)
    validated_name = _require_name(name)
    return {"id": id, "name": validated_name}


def _tag_body(id: object, name: object, contacts: object) -> dict[str, Any]:
    validated_name = _require_name(name)
    validated_contacts = _require_contacts(contacts)
    body: dict[str, Any] = {"name": validated_name, "contacts": validated_contacts}
    if id is not None:
        body["id"] = id
    return body


def _untag_body(id: object, name: object, contacts: object) -> dict[str, Any]:
    validated_name = _require_name(name)
    validated_contacts = _require_contacts(contacts)
    untagging = [
        merge_forced({str(key): value for key, value in contact.items()}, {"untag": True})
        for contact in validated_contacts
    ]
    body: dict[str, Any] = {"name": validated_name, "contacts": untagging}
    if id is not None:
        body["id"] = id
    return body


class Tags(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/tags", "tags", query=params)

    def create(self, *, name: object) -> dict[str, Any]:
        return cast(dict[str, Any], self._post("/tags", _create_body(name), envelope="tag"))

    def update(self, id: str | int, /, *, name: object) -> dict[str, Any]:
        return cast(dict[str, Any], self._post("/tags", _update_body(id, name), envelope="tag"))

    def tag_contacts(self, *, name: object, contacts: object, id: object = None) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/tags", _tag_body(id, name, contacts), envelope="tag"),
        )

    def untag_contacts(
        self, *, name: object, contacts: object, id: object = None
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/tags", _untag_body(id, name, contacts), envelope="tag"),
        )

    def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(dict[str, Any], self._delete(path("tags", require_id(id)), envelope="tag"))


class AsyncTags(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/tags", "tags", query=params)

    async def create(self, *, name: object) -> dict[str, Any]:
        return cast(dict[str, Any], await self._post("/tags", _create_body(name), envelope="tag"))

    async def update(self, id: str | int, /, *, name: object) -> dict[str, Any]:
        return cast(
            dict[str, Any], await self._post("/tags", _update_body(id, name), envelope="tag")
        )

    async def tag_contacts(
        self, *, name: object, contacts: object, id: object = None
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/tags", _tag_body(id, name, contacts), envelope="tag"),
        )

    async def untag_contacts(
        self, *, name: object, contacts: object, id: object = None
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/tags", _untag_body(id, name, contacts), envelope="tag"),
        )

    async def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any], await self._delete(path("tags", require_id(id)), envelope="tag")
        )
