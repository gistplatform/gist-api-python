from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, merge_forced, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource


def _action_request(
    id: object,
    attrs: Mapping[str, Any] | None,
    kwargs: Mapping[str, Any],
    subscribed: bool,
) -> tuple[str, dict[str, Any]]:
    target = path("subscription_types", require_id(id))
    body = merge_forced(merge_attributes(attrs, kwargs), {"subscribed_status": subscribed})
    return target, body


class SubscriptionTypes(BaseResource):
    def list(self) -> List:
        return self._list("/subscription_types", "subscription_types")

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("subscription_types", require_id(id)), envelope="subscription_type"),
        )

    def subscribe(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        target, body = _action_request(id, attrs, kwargs, True)
        return cast(dict[str, Any], self._post(target, body))

    def unsubscribe(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        target, body = _action_request(id, attrs, kwargs, False)
        return cast(dict[str, Any], self._post(target, body))


class AsyncSubscriptionTypes(AsyncBaseResource):
    async def list(self) -> AsyncList:
        return await self._list("/subscription_types", "subscription_types")

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(
                path("subscription_types", require_id(id)), envelope="subscription_type"
            ),
        )

    async def subscribe(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        target, body = _action_request(id, attrs, kwargs, True)
        return cast(dict[str, Any], await self._post(target, body))

    async def unsubscribe(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        target, body = _action_request(id, attrs, kwargs, False)
        return cast(dict[str, Any], await self._post(target, body))
