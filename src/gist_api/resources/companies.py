from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import (
    merge_attributes,
    path,
    reject_lookup_params,
    require_exactly_one,
    require_id,
)
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class Companies(BaseResource):
    def list(self, **params: Any) -> List:
        reject_lookup_params(params, ("external_id", "domain"), "companies.find_by")
        return self._list("/companies", "companies", query=params)

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("companies", require_id(id)), envelope="company"),
        )

    def find_by(
        self, *, external_id: str | None = None, domain: str | None = None
    ) -> dict[str, Any]:
        query = require_exactly_one(
            ("external_id", "domain"), {"external_id": external_id, "domain": domain}
        )
        return cast(dict[str, Any], self._get("/companies", query=query, envelope="company"))

    def create(self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post("/companies", merge_attributes(attrs, kwargs), envelope="company"),
        )

    def update(
        self, id: str | int, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        company_id = require_id(id)
        return cast(
            dict[str, Any],
            self._patch(
                path("companies", company_id),
                merge_attributes(attrs, kwargs),
                envelope="company",
            ),
        )

    def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(path("companies", require_id(id)), envelope="company"),
        )

    def contacts(self, id: str | int, /, **params: Any) -> List:
        company_id = require_id(id)
        return self._list(path("companies", company_id, "contacts"), "contacts", query=params)


class AsyncCompanies(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        reject_lookup_params(params, ("external_id", "domain"), "companies.find_by")
        return await self._list("/companies", "companies", query=params)

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("companies", require_id(id)), envelope="company"),
        )

    async def find_by(
        self, *, external_id: str | None = None, domain: str | None = None
    ) -> dict[str, Any]:
        query = require_exactly_one(
            ("external_id", "domain"), {"external_id": external_id, "domain": domain}
        )
        return cast(dict[str, Any], await self._get("/companies", query=query, envelope="company"))

    async def create(
        self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post("/companies", merge_attributes(attrs, kwargs), envelope="company"),
        )

    async def update(
        self, id: str | int, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        company_id = require_id(id)
        return cast(
            dict[str, Any],
            await self._patch(
                path("companies", company_id),
                merge_attributes(attrs, kwargs),
                envelope="company",
            ),
        )

    async def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(path("companies", require_id(id)), envelope="company"),
        )

    async def contacts(self, id: str | int, /, **params: Any) -> AsyncList:
        company_id = require_id(id)
        return await self._list(path("companies", company_id, "contacts"), "contacts", query=params)
