from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource

_Filters = list[dict[str, Any]]


def _search_body(filter_query: _Filters | None) -> dict[str, Any]:
    return {"filter_query": [] if filter_query is None else deepcopy(filter_query)}


class Tickets(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/tickets", "tickets", query=params)

    def search(self, filter_query: _Filters | None = None, **params: Any) -> List:
        return self._list(
            "/tickets/search",
            "tickets",
            query=params,
            method="POST",
            body=_search_body(filter_query),
        )

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("tickets", require_id(id)), envelope="ticket"),
        )

    def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                "/tickets",
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    def update(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(id)
        return cast(
            dict[str, Any],
            self._patch(
                path("tickets", ticket),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    def messages(self, ticket_id: str | int, /, **params: Any) -> List:
        ticket = require_id(ticket_id, "ticket_id")
        return self._list(
            path("tickets", ticket, "messages"),
            "messages",
            query=params,
        )

    def add_note(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            self._post(
                path("tickets", ticket, "messages"),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="message",
            ),
        )

    def assign(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            self._patch(
                path("tickets", ticket, "assign"),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    def change_status(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            self._patch(
                path("tickets", ticket, "status"),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    def link(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            self._post(
                path("tickets", ticket, "link"),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    def unlink(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            self._delete(
                path("tickets", ticket, "link"),
                body=merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    def share(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            self._post(
                path("tickets", ticket, "share"),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    def delete(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(id)
        body = merge_attributes(attrs, kwargs, sender=True)
        return cast(
            dict[str, Any],
            self._delete(
                path("tickets", ticket),
                body=body or None,
                envelope="ticket",
            ),
        )


class AsyncTickets(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/tickets", "tickets", query=params)

    async def search(self, filter_query: _Filters | None = None, **params: Any) -> AsyncList:
        return await self._list(
            "/tickets/search",
            "tickets",
            query=params,
            method="POST",
            body=_search_body(filter_query),
        )

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("tickets", require_id(id)), envelope="ticket"),
        )

    async def create(
        self,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                "/tickets",
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    async def update(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(id)
        return cast(
            dict[str, Any],
            await self._patch(
                path("tickets", ticket),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    async def messages(self, ticket_id: str | int, /, **params: Any) -> AsyncList:
        ticket = require_id(ticket_id, "ticket_id")
        return await self._list(
            path("tickets", ticket, "messages"),
            "messages",
            query=params,
        )

    async def add_note(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            await self._post(
                path("tickets", ticket, "messages"),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="message",
            ),
        )

    async def assign(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            await self._patch(
                path("tickets", ticket, "assign"),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    async def change_status(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            await self._patch(
                path("tickets", ticket, "status"),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    async def link(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            await self._post(
                path("tickets", ticket, "link"),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    async def unlink(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            await self._delete(
                path("tickets", ticket, "link"),
                body=merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    async def share(
        self,
        ticket_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(ticket_id, "ticket_id")
        return cast(
            dict[str, Any],
            await self._post(
                path("tickets", ticket, "share"),
                merge_attributes(attrs, kwargs, sender=True),
                envelope="ticket",
            ),
        )

    async def delete(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        ticket = require_id(id)
        body = merge_attributes(attrs, kwargs, sender=True)
        return cast(
            dict[str, Any],
            await self._delete(
                path("tickets", ticket),
                body=body or None,
                envelope="ticket",
            ),
        )
