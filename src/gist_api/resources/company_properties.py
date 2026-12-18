from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


class CompanyProperties(BaseResource):
    def list(self) -> List:
        return self._list("/company_properties", "company_properties")

    def create(self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                "/company_properties",
                merge_attributes(attrs, kwargs),
                envelope="company_property",
            ),
        )


class AsyncCompanyProperties(AsyncBaseResource):
    async def list(self) -> AsyncList:
        return await self._list("/company_properties", "company_properties")

    async def create(
        self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                "/company_properties",
                merge_attributes(attrs, kwargs),
                envelope="company_property",
            ),
        )
