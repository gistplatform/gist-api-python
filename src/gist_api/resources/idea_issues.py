from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..helpers import merge_attributes, path, require_id
from .base import AsyncBaseResource, BaseResource


def _issues_path(idea_id: str | int) -> str:
    return path("ideas", require_id(idea_id, "idea_id"), "issues")


def _issue_path(idea_id: str | int, issue_id: str | int) -> str:
    return path(
        "ideas",
        require_id(idea_id, "idea_id"),
        "issues",
        require_id(issue_id, "issue_id"),
    )


class IdeaIssues(BaseResource):
    def list(self, idea_id: str | int, /) -> dict[str, Any]:
        return cast(dict[str, Any], self._get(_issues_path(idea_id), marker="issues"))

    def search(
        self,
        idea_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        issues_path = _issues_path(idea_id)
        return cast(
            dict[str, Any],
            self._post(
                f"{issues_path}/search",
                merge_attributes(attrs, kwargs),
                marker="issues",
            ),
        )

    def create(
        self,
        idea_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        issues_path = _issues_path(idea_id)
        return cast(
            dict[str, Any],
            self._post(
                issues_path,
                merge_attributes(attrs, kwargs),
                marker="issues",
            ),
        )

    def update(
        self,
        idea_id: str | int,
        issue_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._patch(
                _issue_path(idea_id, issue_id),
                merge_attributes(attrs, kwargs),
                marker="issues",
            ),
        )

    def refresh(self, idea_id: str | int, issue_id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(f"{_issue_path(idea_id, issue_id)}/refresh", marker="issues"),
        )

    def status_event(
        self,
        idea_id: str | int,
        issue_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._post(
                f"{_issue_path(idea_id, issue_id)}/status",
                merge_attributes(attrs, kwargs),
                marker="accepted",
            ),
        )

    def unlink(
        self,
        idea_id: str | int,
        issue_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            self._delete(
                _issue_path(idea_id, issue_id),
                body=merge_attributes(attrs, kwargs),
                marker="issues",
            ),
        )


class AsyncIdeaIssues(AsyncBaseResource):
    async def list(self, idea_id: str | int, /) -> dict[str, Any]:
        return cast(dict[str, Any], await self._get(_issues_path(idea_id), marker="issues"))

    async def search(
        self,
        idea_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        issues_path = _issues_path(idea_id)
        return cast(
            dict[str, Any],
            await self._post(
                f"{issues_path}/search",
                merge_attributes(attrs, kwargs),
                marker="issues",
            ),
        )

    async def create(
        self,
        idea_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        issues_path = _issues_path(idea_id)
        return cast(
            dict[str, Any],
            await self._post(
                issues_path,
                merge_attributes(attrs, kwargs),
                marker="issues",
            ),
        )

    async def update(
        self,
        idea_id: str | int,
        issue_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._patch(
                _issue_path(idea_id, issue_id),
                merge_attributes(attrs, kwargs),
                marker="issues",
            ),
        )

    async def refresh(self, idea_id: str | int, issue_id: str | int, /) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(f"{_issue_path(idea_id, issue_id)}/refresh", marker="issues"),
        )

    async def status_event(
        self,
        idea_id: str | int,
        issue_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._post(
                f"{_issue_path(idea_id, issue_id)}/status",
                merge_attributes(attrs, kwargs),
                marker="accepted",
            ),
        )

    async def unlink(
        self,
        idea_id: str | int,
        issue_id: str | int,
        attrs: Mapping[str, Any] | None = None,
        /,
        **kwargs: Any,
    ) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._delete(
                _issue_path(idea_id, issue_id),
                body=merge_attributes(attrs, kwargs),
                marker="issues",
            ),
        )
