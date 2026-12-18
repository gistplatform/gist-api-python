from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..helpers import (
    append_query,
    encode_path_segment,
    encode_query,
    extract_pages,
    extract_records,
    form_encode,
    merge_attributes,
    merge_forced,
    path,
    reject_lookup_params,
    require_exactly_one,
    require_id,
    require_not_blank,
    unwrap,
)
from ..list import AsyncList, List
from ..transport import AsyncTransport, Transport

__all__ = [
    "AsyncBaseResource",
    "BaseResource",
    "append_query",
    "encode_path_segment",
    "encode_query",
    "extract_pages",
    "extract_records",
    "form_encode",
    "merge_attributes",
    "merge_forced",
    "path",
    "reject_lookup_params",
    "require_exactly_one",
    "require_id",
    "require_not_blank",
    "unwrap",
]


class BaseResource:
    """Shared synchronous resource behaviour built on pure helpers."""

    def __init__(self, transport: Transport) -> None:
        self._transport = transport

    def __repr__(self) -> str:
        return f"<{type(self).__name__}>"

    def _request(
        self,
        method: str,
        path_value: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Any = None,
        envelope: str | None = None,
        marker: str | None = None,
        content: bytes | None = None,
        content_type: str | None = None,
    ) -> Any:
        expect = marker if marker is not None else envelope
        response = self._transport.request(
            method,
            path_value,
            query=query,
            body=body,
            expect=expect,
            content=content,
            content_type=content_type,
        )
        return unwrap(response, envelope)

    def _get(
        self,
        path_value: str,
        *,
        query: Mapping[str, Any] | None = None,
        envelope: str | None = None,
        marker: str | None = None,
    ) -> Any:
        return self._request("GET", path_value, query=query, envelope=envelope, marker=marker)

    def _post(
        self,
        path_value: str,
        body: Any = None,
        *,
        envelope: str | None = None,
        marker: str | None = None,
        content: bytes | None = None,
        content_type: str | None = None,
    ) -> Any:
        return self._request(
            "POST",
            path_value,
            body=body,
            envelope=envelope,
            marker=marker,
            content=content,
            content_type=content_type,
        )

    def _patch(
        self,
        path_value: str,
        body: Any,
        *,
        envelope: str | None = None,
        marker: str | None = None,
    ) -> Any:
        return self._request("PATCH", path_value, body=body, envelope=envelope, marker=marker)

    def _delete(
        self,
        path_value: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Any = None,
        envelope: str | None = None,
        marker: str | None = None,
    ) -> Any:
        return self._request(
            "DELETE",
            path_value,
            query=query,
            body=body,
            envelope=envelope,
            marker=marker,
        )

    def _list(
        self,
        path_value: str,
        records_key: str,
        *,
        query: Mapping[str, Any] | None = None,
        method: str = "GET",
        body: Any = None,
    ) -> List:
        normalized_method = method.upper()
        response = self._transport.request(
            normalized_method,
            path_value,
            query=query,
            body=body,
            expect=records_key,
        )
        return List(
            self._transport,
            response,
            records_key,
            method=normalized_method,
            request_body=body,
        )


class AsyncBaseResource:
    """Shared asynchronous resource behaviour built on the same pure helpers."""

    def __init__(self, transport: AsyncTransport) -> None:
        self._transport = transport

    def __repr__(self) -> str:
        return f"<{type(self).__name__}>"

    async def _request(
        self,
        method: str,
        path_value: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Any = None,
        envelope: str | None = None,
        marker: str | None = None,
        content: bytes | None = None,
        content_type: str | None = None,
    ) -> Any:
        expect = marker if marker is not None else envelope
        response = await self._transport.request(
            method,
            path_value,
            query=query,
            body=body,
            expect=expect,
            content=content,
            content_type=content_type,
        )
        return unwrap(response, envelope)

    async def _get(
        self,
        path_value: str,
        *,
        query: Mapping[str, Any] | None = None,
        envelope: str | None = None,
        marker: str | None = None,
    ) -> Any:
        return await self._request("GET", path_value, query=query, envelope=envelope, marker=marker)

    async def _post(
        self,
        path_value: str,
        body: Any = None,
        *,
        envelope: str | None = None,
        marker: str | None = None,
        content: bytes | None = None,
        content_type: str | None = None,
    ) -> Any:
        return await self._request(
            "POST",
            path_value,
            body=body,
            envelope=envelope,
            marker=marker,
            content=content,
            content_type=content_type,
        )

    async def _patch(
        self,
        path_value: str,
        body: Any,
        *,
        envelope: str | None = None,
        marker: str | None = None,
    ) -> Any:
        return await self._request("PATCH", path_value, body=body, envelope=envelope, marker=marker)

    async def _delete(
        self,
        path_value: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Any = None,
        envelope: str | None = None,
        marker: str | None = None,
    ) -> Any:
        return await self._request(
            "DELETE",
            path_value,
            query=query,
            body=body,
            envelope=envelope,
            marker=marker,
        )

    async def _list(
        self,
        path_value: str,
        records_key: str,
        *,
        query: Mapping[str, Any] | None = None,
        method: str = "GET",
        body: Any = None,
    ) -> AsyncList:
        normalized_method = method.upper()
        response = await self._transport.request(
            normalized_method,
            path_value,
            query=query,
            body=body,
            expect=records_key,
        )
        return AsyncList(
            self._transport,
            response,
            records_key,
            method=normalized_method,
            request_body=body,
        )
