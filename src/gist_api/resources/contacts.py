from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_exactly_one, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource

_Batch = list[dict[str, Any]]


def _identifier_query(email: str | None, user_id: str | int | None) -> dict[str, Any]:
    if email is not None and not isinstance(email, str):
        raise TypeError("email must be a string")
    if isinstance(user_id, bool) or not isinstance(user_id, (str, int, type(None))):
        raise TypeError("user_id must be a string or integer")
    return require_exactly_one(
        ("email", "user_id"),
        {"email": email, "user_id": user_id},
    )


def _batch_body(contacts: _Batch) -> dict[str, Any]:
    if not isinstance(contacts, list):
        raise TypeError("contacts must be an array")
    return {"contacts": contacts}


class Contacts(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/contacts", "contacts", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("contacts", require_id(id)), envelope="contact"),
        )

    def find_by(
        self, *, email: str | None = None, user_id: str | int | None = None
    ) -> dict[str, Any]:
        query = _identifier_query(email, user_id)
        return cast(
            dict[str, Any],
            self._get("/contacts", query=query, envelope="contact"),
        )

    def create(self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/contacts", merge_attributes(attrs, kwargs), envelope="contact"),
        )

    def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(path("contacts", require_id(id)), envelope="contact"),
        )

    def delete_by(
        self, *, email: str | None = None, user_id: str | int | None = None
    ) -> dict[str, Any]:
        query = _identifier_query(email, user_id)
        return cast(
            dict[str, Any],
            self._delete("/contacts", query=query, envelope="contact"),
        )

    def batch_create(self, *, contacts: _Batch) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/contacts/batch", _batch_body(contacts), marker="batch_id"),
        )

    def batch_status(self, batch_id: str | int, /) -> dict[str, Any]:
        batch = require_id(batch_id, "batch_id")
        return cast(
            dict[str, Any],
            self._get(path("contacts", "batch", batch)),
        )

    def companies(self, contact_id: str | int, /) -> List:
        contact = require_id(contact_id, "contact_id")
        return self._list(path("contacts", contact, "companies"), "companies")

    def add_company(
        self,
        contact_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        contact = require_id(contact_id, "contact_id")
        return cast(
            dict[str, Any],
            self._post(
                path("contacts", contact, "companies"),
                merge_attributes(attrs, kwargs),
                envelope="company",
            ),
        )

    def remove_company(self, contact_id: str | int, company_id: str | int, /) -> dict[str, Any]:
        contact = require_id(contact_id, "contact_id")
        company = require_id(company_id, "company_id")
        return cast(
            dict[str, Any],
            self._delete(
                path("contacts", contact, "companies", company),
                envelope="company",
            ),
        )


class AsyncContacts(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/contacts", "contacts", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("contacts", require_id(id)), envelope="contact"),
        )

    async def find_by(
        self, *, email: str | None = None, user_id: str | int | None = None
    ) -> dict[str, Any]:
        query = _identifier_query(email, user_id)
        return cast(
            dict[str, Any],
            await self._get("/contacts", query=query, envelope="contact"),
        )

    async def create(
        self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                "/contacts",
                merge_attributes(attrs, kwargs),
                envelope="contact",
            ),
        )

    async def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(path("contacts", require_id(id)), envelope="contact"),
        )

    async def delete_by(
        self, *, email: str | None = None, user_id: str | int | None = None
    ) -> dict[str, Any]:
        query = _identifier_query(email, user_id)
        return cast(
            dict[str, Any],
            await self._delete("/contacts", query=query, envelope="contact"),
        )

    async def batch_create(self, *, contacts: _Batch) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                "/contacts/batch",
                _batch_body(contacts),
                marker="batch_id",
            ),
        )

    async def batch_status(self, batch_id: str | int, /) -> dict[str, Any]:
        batch = require_id(batch_id, "batch_id")
        return cast(
            dict[str, Any],
            await self._get(path("contacts", "batch", batch)),
        )

    async def companies(self, contact_id: str | int, /) -> AsyncList:
        contact = require_id(contact_id, "contact_id")
        return await self._list(path("contacts", contact, "companies"), "companies")

    async def add_company(
        self,
        contact_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        contact = require_id(contact_id, "contact_id")
        return cast(
            dict[str, Any],
            await self._post(
                path("contacts", contact, "companies"),
                merge_attributes(attrs, kwargs),
                envelope="company",
            ),
        )

    async def remove_company(
        self, contact_id: str | int, company_id: str | int, /
    ) -> dict[str, Any]:
        contact = require_id(contact_id, "contact_id")
        company = require_id(company_id, "company_id")
        return cast(
            dict[str, Any],
            await self._delete(
                path("contacts", contact, "companies", company),
                envelope="company",
            ),
        )
