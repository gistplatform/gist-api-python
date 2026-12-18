from __future__ import annotations

from collections.abc import AsyncIterator, Iterator
from copy import deepcopy
from typing import Any, Protocol, overload

from .helpers import extract_pages, extract_records


class PageTransport(Protocol):
    def follow_link(
        self,
        url: str,
        *,
        method: str = "GET",
        body: Any = None,
        expect: str | None = None,
    ) -> Any: ...


class AsyncPageTransport(Protocol):
    async def follow_link(
        self,
        url: str,
        *,
        method: str = "GET",
        body: Any = None,
        expect: str | None = None,
    ) -> Any: ...


def _normalize_method(method: object) -> str:
    if not isinstance(method, str):
        raise TypeError("method must be a string")
    return method.upper()


class List:
    """One page of records from a list operation."""

    def __init__(
        self,
        transport: PageTransport,
        body: Any,
        records_key: str,
        *,
        method: str = "GET",
        request_body: Any = None,
    ) -> None:
        if not isinstance(records_key, str):
            raise TypeError("records_key must be a string")
        self._transport = transport
        self._records_key = records_key
        self._method = _normalize_method(method)
        self._request_body = deepcopy(request_body)
        self._records = extract_records(body, records_key)
        self._pages = extract_pages(body)

    @property
    def pages(self) -> dict[str, Any]:
        return self._pages

    @property
    def size(self) -> int:
        return len(self._records)

    @property
    def has_next_page(self) -> bool:
        link = self._next_link()
        return link is not None

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self) -> Iterator[Any]:
        return iter(self._records)

    @overload
    def __getitem__(self, index: int) -> Any: ...

    @overload
    def __getitem__(self, index: slice) -> list[Any]: ...

    def __getitem__(self, index: int | slice) -> Any:
        return self._records[index]

    def to_list(self) -> list[Any]:
        return list(self._records)

    def __repr__(self) -> str:
        next_value = "true" if self.has_next_page else "false"
        return f"<{type(self).__name__} size={len(self._records)} next_page={next_value}>"

    def _next_link(self) -> str | None:
        link = self._pages.get("next")
        if isinstance(link, str) and link != "":
            return link
        return None

    def _fetch_page(self, link: str) -> List:
        body = self._transport.follow_link(
            link,
            method=self._method,
            body=self._request_body,
            expect=self._records_key,
        )
        return type(self)(
            self._transport,
            body,
            self._records_key,
            method=self._method,
            request_body=self._request_body,
        )

    def next_page(self) -> List | None:
        link = self._next_link()
        if link is None:
            return None
        return self._fetch_page(link)

    def auto_paging_iter(self) -> Iterator[Any]:
        page: List = self
        seen: set[str] = set()
        while True:
            yield from page._records
            link = page._next_link()
            if link is None or link in seen:
                return
            seen.add(link)
            page = page._fetch_page(link)


class AsyncList:
    """One page of records from an async list operation."""

    def __init__(
        self,
        transport: AsyncPageTransport,
        body: Any,
        records_key: str,
        *,
        method: str = "GET",
        request_body: Any = None,
    ) -> None:
        if not isinstance(records_key, str):
            raise TypeError("records_key must be a string")
        self._transport = transport
        self._records_key = records_key
        self._method = _normalize_method(method)
        self._request_body = deepcopy(request_body)
        self._records = extract_records(body, records_key)
        self._pages = extract_pages(body)

    @property
    def pages(self) -> dict[str, Any]:
        return self._pages

    @property
    def size(self) -> int:
        return len(self._records)

    @property
    def has_next_page(self) -> bool:
        link = self._next_link()
        return link is not None

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self) -> Iterator[Any]:
        return iter(self._records)

    def __aiter__(self) -> AsyncIterator[Any]:
        async def iterate() -> AsyncIterator[Any]:
            for record in self._records:
                yield record

        return iterate()

    @overload
    def __getitem__(self, index: int) -> Any: ...

    @overload
    def __getitem__(self, index: slice) -> list[Any]: ...

    def __getitem__(self, index: int | slice) -> Any:
        return self._records[index]

    def to_list(self) -> list[Any]:
        return list(self._records)

    def __repr__(self) -> str:
        next_value = "true" if self.has_next_page else "false"
        return f"<{type(self).__name__} size={len(self._records)} next_page={next_value}>"

    def _next_link(self) -> str | None:
        link = self._pages.get("next")
        if isinstance(link, str) and link != "":
            return link
        return None

    async def _fetch_page(self, link: str) -> AsyncList:
        body = await self._transport.follow_link(
            link,
            method=self._method,
            body=self._request_body,
            expect=self._records_key,
        )
        return type(self)(
            self._transport,
            body,
            self._records_key,
            method=self._method,
            request_body=self._request_body,
        )

    async def next_page(self) -> AsyncList | None:
        link = self._next_link()
        if link is None:
            return None
        return await self._fetch_page(link)

    async def auto_paging_iter(self) -> AsyncIterator[Any]:
        page: AsyncList = self
        seen: set[str] = set()
        while True:
            for record in page._records:
                yield record
            link = page._next_link()
            if link is None or link in seen:
                return
            seen.add(link)
            page = await page._fetch_page(link)
