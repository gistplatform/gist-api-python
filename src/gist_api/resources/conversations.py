from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, merge_forced, path, require_id
from ..list import AsyncList, List
from .base import AsyncBaseResource, BaseResource

_Filters = list[dict[str, Any]]


def _search_body(filter_query: _Filters | None) -> dict[str, Any]:
    return {"filter_query": [] if filter_query is None else filter_query}


class Conversations(BaseResource):
    def list(self, **params: Any) -> List:
        return self._list("/conversations", "conversations", query=params)

    def search(self, filter_query: _Filters | None = None, **params: Any) -> List:
        return self._list(
            "/conversations/search",
            "conversations",
            query=params,
            method="POST",
            body=_search_body(filter_query),
        )

    def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(path("conversations", require_id(id)), envelope="conversation"),
        )

    def create(self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                "/conversations",
                merge_attributes(attrs, kwargs, sender=True),
                envelope="conversation",
            ),
        )

    def convert_to_ticket(
        self,
        conversation_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(conversation_id, "conversation_id")
        return cast(
            dict[str, Any],
            self._post(
                path("conversations", conversation, "convert"),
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
        conversation = require_id(id)
        body = merge_attributes(attrs, kwargs, sender=True)
        return cast(
            dict[str, Any],
            self._patch(
                path("conversations", conversation),
                body,
                envelope="conversation",
            ),
        )

    def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(
                path("conversations", require_id(id)),
                envelope="conversation",
            ),
        )

    def messages(self, id: str | int, /, **params: Any) -> List:
        conversation = require_id(id)
        return self._list(
            path("conversations", conversation, "messages"),
            "messages",
            query=params,
        )

    def reply(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        body = merge_attributes(attrs, kwargs, sender=True)
        return cast(
            dict[str, Any],
            self._post(
                path("conversations", conversation, "messages"),
                body,
                envelope="message",
            ),
        )

    def assign(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        body = merge_attributes(attrs, kwargs, sender=True)
        return cast(
            dict[str, Any],
            self._patch(
                path("conversations", conversation, "assign"),
                body,
                envelope="conversation",
            ),
        )

    def unassign(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        body = merge_forced(
            merge_attributes(attrs, kwargs, sender=True),
            {"assignee_id": None},
        )
        return cast(
            dict[str, Any],
            self._patch(
                path("conversations", conversation, "assign"),
                body,
                envelope="conversation",
            ),
        )

    def prioritize(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        body = merge_attributes(attrs, kwargs, sender=True)
        return cast(
            dict[str, Any],
            self._patch(
                path("conversations", conversation, "priority"),
                body,
                envelope="conversation",
            ),
        )

    def counts(self) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get("/conversations/count", envelope="conversation_count"),
        )

    def team_counts(self) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get("/conversations/count/teams", envelope="conversation_count"),
        )

    def teammate_counts(self) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._get(
                "/conversations/count/teammates",
                envelope="conversation_count",
            ),
        )

    def tag(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        return cast(
            dict[str, Any],
            self._post(
                path("conversations", conversation, "tags"),
                merge_attributes(attrs, kwargs),
                envelope="conversation",
            ),
        )

    def untag(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        return cast(
            dict[str, Any],
            self._delete(
                path("conversations", conversation, "tags"),
                body=merge_attributes(attrs, kwargs),
                envelope="conversation",
            ),
        )


class AsyncConversations(AsyncBaseResource):
    async def list(self, **params: Any) -> AsyncList:
        return await self._list("/conversations", "conversations", query=params)

    async def search(self, filter_query: _Filters | None = None, **params: Any) -> AsyncList:
        return await self._list(
            "/conversations/search",
            "conversations",
            query=params,
            method="POST",
            body=_search_body(filter_query),
        )

    async def find(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(path("conversations", require_id(id)), envelope="conversation"),
        )

    async def create(
        self, attrs: Mapping[str, Any] | None = None, /, **kwargs: Any
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                "/conversations",
                merge_attributes(attrs, kwargs, sender=True),
                envelope="conversation",
            ),
        )

    async def convert_to_ticket(
        self,
        conversation_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(conversation_id, "conversation_id")
        return cast(
            dict[str, Any],
            await self._post(
                path("conversations", conversation, "convert"),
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
        conversation = require_id(id)
        body = merge_attributes(attrs, kwargs, sender=True)
        return cast(
            dict[str, Any],
            await self._patch(
                path("conversations", conversation),
                body,
                envelope="conversation",
            ),
        )

    async def delete(self, id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(
                path("conversations", require_id(id)),
                envelope="conversation",
            ),
        )

    async def messages(self, id: str | int, /, **params: Any) -> AsyncList:
        conversation = require_id(id)
        return await self._list(
            path("conversations", conversation, "messages"),
            "messages",
            query=params,
        )

    async def reply(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        body = merge_attributes(attrs, kwargs, sender=True)
        return cast(
            dict[str, Any],
            await self._post(
                path("conversations", conversation, "messages"),
                body,
                envelope="message",
            ),
        )

    async def assign(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        body = merge_attributes(attrs, kwargs, sender=True)
        return cast(
            dict[str, Any],
            await self._patch(
                path("conversations", conversation, "assign"),
                body,
                envelope="conversation",
            ),
        )

    async def unassign(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        body = merge_forced(
            merge_attributes(attrs, kwargs, sender=True),
            {"assignee_id": None},
        )
        return cast(
            dict[str, Any],
            await self._patch(
                path("conversations", conversation, "assign"),
                body,
                envelope="conversation",
            ),
        )

    async def prioritize(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        body = merge_attributes(attrs, kwargs, sender=True)
        return cast(
            dict[str, Any],
            await self._patch(
                path("conversations", conversation, "priority"),
                body,
                envelope="conversation",
            ),
        )

    async def counts(self) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(
                "/conversations/count",
                envelope="conversation_count",
            ),
        )

    async def team_counts(self) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(
                "/conversations/count/teams",
                envelope="conversation_count",
            ),
        )

    async def teammate_counts(self) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._get(
                "/conversations/count/teammates",
                envelope="conversation_count",
            ),
        )

    async def tag(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        return cast(
            dict[str, Any],
            await self._post(
                path("conversations", conversation, "tags"),
                merge_attributes(attrs, kwargs),
                envelope="conversation",
            ),
        )

    async def untag(
        self,
        id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        conversation = require_id(id)
        return cast(
            dict[str, Any],
            await self._delete(
                path("conversations", conversation, "tags"),
                body=merge_attributes(attrs, kwargs),
                envelope="conversation",
            ),
        )
