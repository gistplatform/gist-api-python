from __future__ import annotations

import asyncio
import errno
import json
import platform
import random
import ssl
import time
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import httpx

from ._validation import (
    DEFAULT_BASE_URL,
    normalize_base_url,
    normalize_token,
    validate_max_retries,
    validate_timeouts,
)
from ._version import __version__
from .errors import ApiError, ConnectionError
from .helpers import append_query, resolve_pagination_link

_RETRYABLE_GET_STATUSES = frozenset({502, 503, 504})
_METHODS = frozenset({"GET", "POST", "PATCH", "DELETE"})
_TLS_MARKERS = (
    "certificate verify failed",
    "certificate_verify_failed",
    "ssl error",
    "tls error",
    "sslerror",
    "tlserror",
    "[ssl",
    "ssl:",
    "tls handshake",
    "ssl handshake",
    "unexpected_eof_while_reading",
    "wrong version number",
    "handshake failure",
)
_TLS_HANDSHAKE_MARKERS = (
    "certificate verify failed",
    "certificate_verify_failed",
    "certificate verify",
    "wrong version number",
    "handshake failure",
    "self signed certificate",
    "unknown ca",
)


@dataclass(frozen=True)
class _Failure:
    phase: str
    kind: str
    cause: BaseException


def _normalize_method(method: object) -> str:
    if not isinstance(method, str):
        raise TypeError("method must be a string")
    normalized = method.upper()
    if normalized not in _METHODS:
        raise ValueError(f"unsupported HTTP method: {method}")
    return normalized


def _base_headers(access_token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
        "User-Agent": f"gist-api-python/{__version__} python/{platform.python_version()}",
    }


def _classify_status(method: str, error: ApiError) -> bool:
    if error.status == 429:
        return True
    return method == "GET" and error.status in _RETRYABLE_GET_STATUSES


def _backoff_delay(attempt: int, uniform: Callable[[float, float], float]) -> float:
    base = 10.0 if attempt >= 5 else min(0.5 * (2**attempt), 10.0)
    return min(base * (1.0 + uniform(0.0, 0.25)), 10.0)


def _rate_limit_delay(
    attempt: int,
    reset_at: datetime | None,
    clock: Callable[[], float],
) -> float:
    fallback = float(min(2**attempt, 10))
    if reset_at is not None:
        delay = reset_at.timestamp() - clock()
        if delay > 0:
            return min(delay, 10.0)
    return fallback


def _api_retry_delay(
    error: ApiError,
    attempt: int,
    clock: Callable[[], float],
    uniform: Callable[[float, float], float],
) -> float:
    if error.status == 429:
        reset_at = getattr(error, "reset_at", None)
        return _rate_limit_delay(
            attempt, reset_at if isinstance(reset_at, datetime) else None, clock
        )
    return _backoff_delay(attempt, uniform)


def _find_ssl_error(exc: BaseException) -> ssl.SSLError | None:
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        if isinstance(current, ssl.SSLError):
            return current
        current = current.__cause__ or current.__context__
    return None


def _exception_chain(exc: BaseException) -> list[BaseException]:
    chain: list[BaseException] = []
    current: BaseException | None = exc
    seen: set[int] = set()
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        chain.append(current)
        current = current.__cause__ or current.__context__
    return chain


def _is_tls_failure(exc: BaseException) -> bool:
    for current in _exception_chain(exc):
        if isinstance(current, ssl.SSLError):
            return True
        name = type(current).__name__.lower()
        if "ssl" in name or "tls" in name:
            return True
        message = str(current).lower()
        if any(marker in message for marker in _TLS_MARKERS):
            return True
    return False


def _is_tls_handshake_failure(exc: BaseException) -> bool:
    for current in _exception_chain(exc):
        message = str(current).lower()
        if any(marker in message for marker in _TLS_HANDSHAKE_MARKERS):
            return True
    return False


def _is_host_unreachable(exc: BaseException) -> bool:
    if getattr(exc, "errno", None) in (errno.EHOSTUNREACH, errno.ENETUNREACH):
        return True
    message = str(exc).lower()
    return "host unreachable" in message or "no route to host" in message


def _classify_failure(exc: BaseException) -> _Failure:
    if isinstance(exc, httpx.ConnectError):
        if _is_tls_failure(exc):
            ssl_error = _find_ssl_error(exc)
            return _Failure("tls", "tls", ssl_error if ssl_error is not None else exc)
        return _Failure("connect", "connect", exc)
    if isinstance(exc, httpx.ConnectTimeout):
        return _Failure("connect", "connect_timeout", exc)
    if isinstance(exc, httpx.PoolTimeout):
        return _Failure("connect", "pool_timeout", exc)
    if isinstance(exc, httpx.ReadTimeout):
        return _Failure("request", "read_timeout", exc)
    if isinstance(exc, httpx.WriteTimeout):
        return _Failure("request", "write_timeout", exc)
    if isinstance(exc, httpx.TimeoutException):
        return _Failure("request", "timeout", exc)
    if isinstance(exc, httpx.TransportError):
        if _is_host_unreachable(exc):
            return _Failure("request", "host_unreachable", exc)
        return _Failure("request", "transport", exc)
    if isinstance(exc, TimeoutError):
        return _Failure("request", "timeout", exc)
    if _is_tls_failure(exc):
        if _is_tls_handshake_failure(exc):
            ssl_error = _find_ssl_error(exc)
            return _Failure("tls", "tls", ssl_error if ssl_error is not None else exc)
        return _Failure("request", "tls_request", exc)
    if _is_host_unreachable(exc):
        return _Failure("request", "host_unreachable", exc)
    if isinstance(exc, OSError):
        return _Failure("request", "os_error", exc)
    return _Failure("request", "request", exc)


def _transport_failure_retryable(method: str, failure: _Failure) -> bool:
    if failure.phase == "connect":
        return True
    if failure.phase == "tls":
        return False
    return method == "GET"


def _cause_message(cause: BaseException) -> str:
    if isinstance(cause, ssl.SSLError) and len(cause.args) == 1:
        return str(cause.args[0])
    return str(cause)


def _format_connection_error(failure: _Failure) -> tuple[str, BaseException]:
    cause = failure.cause
    message = _cause_message(cause)
    if failure.kind == "tls":
        return f"TLS error: {message}", cause
    if failure.kind == "read_timeout":
        return f"read timeout: {message}", cause
    if failure.kind == "host_unreachable":
        return f"host unreachable error: {message}", cause
    return f"{type(cause).__name__}: {message}", cause


def _parse_success_body(status: int, headers: Mapping[str, Any], text: str) -> Any:
    if text.strip() == "":
        return None
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        raise ApiError(
            f"Invalid JSON in response (HTTP {status})",
            status=status,
            headers=headers,
            body=text,
        ) from None


def _has_error_body(data: Any, expect: str | None) -> bool:
    if expect is None or not isinstance(data, dict) or expect in data:
        return False
    errors = data.get("errors")
    if isinstance(errors, str):
        return errors.strip() != ""
    return isinstance(errors, (list, dict)) and len(errors) > 0


def _decode_response(
    status: int,
    headers: Mapping[str, Any],
    content: bytes,
    expect: str | None,
) -> Any:
    text = content.decode("utf-8", errors="replace")
    if not 200 <= status <= 299:
        raise ApiError.from_response(status=status, headers=headers, body=text)
    data = _parse_success_body(status, headers, text)
    if _has_error_body(data, expect):
        raise ApiError.from_error_body(status=status, headers=headers, body=text)
    return data


def _response_headers(response: httpx.Response) -> dict[str, Any]:
    return {str(key).lower(): value for key, value in response.headers.items()}


def _validate_request_arguments(
    method: object,
    path_value: object,
    query: object,
    expect: object,
    body: Any,
    content: object,
    content_type: object,
) -> tuple[str, str, Mapping[str, Any] | None, str | None, bytes | None, bytes | None, str | None]:
    normalized_method = _normalize_method(method)
    if not isinstance(path_value, str):
        raise TypeError("path must be a string")
    normalized_path = path_value if path_value.startswith("/") else f"/{path_value}"

    if query is not None and not isinstance(query, Mapping):
        raise TypeError("query must be a mapping")
    if expect is not None and not isinstance(expect, str):
        raise TypeError("expect must be a string")

    if body is not None and content is not None:
        raise ValueError("body must be None when content is given")
    if content_type is not None and not isinstance(content_type, str):
        raise TypeError("content_type must be a string")
    if content_type is not None and ("\r" in content_type or "\n" in content_type):
        raise ValueError("content_type contains invalid characters")
    if content_type is not None and content is None:
        raise ValueError("content_type requires content")

    raw_content: bytes | None = None
    json_bytes: bytes | None = None
    if content is not None:
        if not isinstance(content, (bytes, bytearray, memoryview)):
            raise TypeError("content must be bytes")
        raw_content = bytes(content)
    elif body is not None:
        json_bytes = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    return (
        normalized_method,
        normalized_path,
        query,
        expect,
        raw_content,
        json_bytes,
        content_type if content is not None else None,
    )


class Transport:
    """Synchronous HTTP transport for one Gist client."""

    def __init__(
        self,
        access_token: str,
        base_url: str = DEFAULT_BASE_URL,
        open_timeout: float = 5,
        read_timeout: float = 30,
        max_retries: int = 2,
        *,
        pause: Callable[[float], None] | None = None,
        clock: Callable[[], float] | None = None,
        uniform: Callable[[float, float], float] | None = None,
    ) -> None:
        self._access_token = normalize_token(access_token)
        self._base_url = normalize_base_url(base_url)
        self._base_url_obj = httpx.URL(self._base_url)
        self._open_timeout, self._read_timeout = validate_timeouts(open_timeout, read_timeout)
        self._max_retries = validate_max_retries(max_retries)
        self._pause = pause
        self._clock = clock if clock is not None else time.time
        self._uniform = uniform if uniform is not None else random.uniform
        timeout = httpx.Timeout(
            connect=self._open_timeout,
            read=self._read_timeout,
            write=self._read_timeout,
            pool=self._open_timeout,
        )
        self._http = httpx.Client(
            timeout=timeout,
            follow_redirects=False,
            transport=httpx.HTTPTransport(retries=0),
        )

    @property
    def base_url(self) -> str:
        return self._base_url

    def __repr__(self) -> str:
        return f'<{type(self).__name__} base_url="{self._base_url}">'

    def close(self) -> None:
        self._http.close()

    def pause(self, seconds: float) -> None:
        if self._pause is not None:
            self._pause(seconds)
        else:
            time.sleep(seconds)

    def __enter__(self) -> Transport:
        return self

    def __exit__(self, *_exc: object) -> None:
        self.close()

    def _build_url(self, path_with_query: str) -> httpx.URL:
        base_ref = self._base_url_obj._uri_reference  # noqa: SLF001
        base_path = base_ref.path.rstrip("/") if base_ref.path else ""
        full = f"{base_path}{path_with_query}"
        if "?" in full:
            raw_path, raw_query = full.split("?", 1)
            query: str | None = raw_query
        else:
            raw_path = full
            query = None
        reference = base_ref._replace(path=raw_path or "/", query=query)
        url = httpx.URL(self._base_url_obj)
        url._uri_reference = reference  # noqa: SLF001
        return url

    def _send_and_decode(
        self,
        method: str,
        url: httpx.URL,
        headers: Mapping[str, str],
        content: bytes | None,
        expect: str | None,
    ) -> Any:
        request = self._http.build_request(method, url, headers=headers, content=content)
        response = self._http.send(request, stream=True)
        chunks: list[bytes] = []
        try:
            status = response.status_code
            response_headers = _response_headers(response)
            try:
                for chunk in response.iter_bytes():
                    chunks.append(chunk)
            except Exception:
                if not response.is_closed:
                    raise
            response_content = b"".join(chunks)
        finally:
            try:
                response.close()
            except Exception:
                pass
        return _decode_response(status, response_headers, response_content, expect)

    def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Any = None,
        expect: str | None = None,
        content: bytes | None = None,
        content_type: str | None = None,
    ) -> Any:
        if self._http.is_closed:
            raise RuntimeError("Cannot send a request, as the client has been closed.")
        (
            normalized_method,
            normalized_path,
            validated_query,
            validated_expect,
            raw_content,
            json_bytes,
            validated_content_type,
        ) = _validate_request_arguments(method, path, query, expect, body, content, content_type)

        headers = _base_headers(self._access_token)
        if json_bytes is not None:
            headers["Content-Type"] = "application/json"
            payload = json_bytes
        elif raw_content is not None:
            if validated_content_type is not None:
                headers["Content-Type"] = validated_content_type
            payload = raw_content
        else:
            payload = None

        url = self._build_url(append_query(normalized_path, validated_query))
        attempt = 0
        while True:
            try:
                return self._send_and_decode(
                    normalized_method, url, headers, payload, validated_expect
                )
            except ApiError as error:
                if _classify_status(normalized_method, error) and attempt < self._max_retries:
                    delay = _api_retry_delay(error, attempt, self._clock, self._uniform)
                    self.pause(delay)
                    attempt += 1
                    continue
                raise
            except Exception as exc:
                failure = _classify_failure(exc)
                if (
                    _transport_failure_retryable(normalized_method, failure)
                    and attempt < self._max_retries
                ):
                    self.pause(_backoff_delay(attempt, self._uniform))
                    attempt += 1
                    continue
                message, cause = _format_connection_error(failure)
                raise ConnectionError(message, cause) from cause

    def follow_link(
        self,
        url: str,
        *,
        method: str = "GET",
        body: Any = None,
        expect: str | None = None,
    ) -> Any:
        relative_path = resolve_pagination_link(self._base_url, url)
        return self.request(method, relative_path, body=body, expect=expect)

    def get_link(self, url: str, *, expect: str | None = None) -> Any:
        return self.follow_link(url, method="GET", expect=expect)


class AsyncTransport:
    """Asynchronous HTTP transport for one Gist async client."""

    def __init__(
        self,
        access_token: str,
        base_url: str = DEFAULT_BASE_URL,
        open_timeout: float = 5,
        read_timeout: float = 30,
        max_retries: int = 2,
        *,
        pause: Callable[[float], Awaitable[None]] | None = None,
        clock: Callable[[], float] | None = None,
        uniform: Callable[[float, float], float] | None = None,
    ) -> None:
        self._access_token = normalize_token(access_token)
        self._base_url = normalize_base_url(base_url)
        self._base_url_obj = httpx.URL(self._base_url)
        self._open_timeout, self._read_timeout = validate_timeouts(open_timeout, read_timeout)
        self._max_retries = validate_max_retries(max_retries)
        self._pause = pause
        self._clock = clock if clock is not None else time.time
        self._uniform = uniform if uniform is not None else random.uniform
        timeout = httpx.Timeout(
            connect=self._open_timeout,
            read=self._read_timeout,
            write=self._read_timeout,
            pool=self._open_timeout,
        )
        self._http = httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=False,
            transport=httpx.AsyncHTTPTransport(retries=0),
        )

    @property
    def base_url(self) -> str:
        return self._base_url

    def __repr__(self) -> str:
        return f'<{type(self).__name__} base_url="{self._base_url}">'

    async def aclose(self) -> None:
        await self._http.aclose()

    async def pause(self, seconds: float) -> None:
        if self._pause is not None:
            await self._pause(seconds)
        else:
            await asyncio.sleep(seconds)

    async def __aenter__(self) -> AsyncTransport:
        return self

    async def __aexit__(self, *_exc: object) -> None:
        await self.aclose()

    def _build_url(self, path_with_query: str) -> httpx.URL:
        base_ref = self._base_url_obj._uri_reference  # noqa: SLF001
        base_path = base_ref.path.rstrip("/") if base_ref.path else ""
        full = f"{base_path}{path_with_query}"
        if "?" in full:
            raw_path, raw_query = full.split("?", 1)
            query: str | None = raw_query
        else:
            raw_path = full
            query = None
        reference = base_ref._replace(path=raw_path or "/", query=query)
        url = httpx.URL(self._base_url_obj)
        url._uri_reference = reference  # noqa: SLF001
        return url

    async def _send_and_decode(
        self,
        method: str,
        url: httpx.URL,
        headers: Mapping[str, str],
        content: bytes | None,
        expect: str | None,
    ) -> Any:
        request = self._http.build_request(method, url, headers=headers, content=content)
        response = await self._http.send(request, stream=True)
        chunks: list[bytes] = []
        try:
            status = response.status_code
            response_headers = _response_headers(response)
            try:
                async for chunk in response.aiter_bytes():
                    chunks.append(chunk)
            except Exception:
                if not response.is_closed:
                    raise
            response_content = b"".join(chunks)
        finally:
            try:
                await response.aclose()
            except Exception:
                pass
        return _decode_response(status, response_headers, response_content, expect)

    async def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, Any] | None = None,
        body: Any = None,
        expect: str | None = None,
        content: bytes | None = None,
        content_type: str | None = None,
    ) -> Any:
        if self._http.is_closed:
            raise RuntimeError("Cannot send a request, as the client has been closed.")
        (
            normalized_method,
            normalized_path,
            validated_query,
            validated_expect,
            raw_content,
            json_bytes,
            validated_content_type,
        ) = _validate_request_arguments(method, path, query, expect, body, content, content_type)

        headers = _base_headers(self._access_token)
        if json_bytes is not None:
            headers["Content-Type"] = "application/json"
            payload = json_bytes
        elif raw_content is not None:
            if validated_content_type is not None:
                headers["Content-Type"] = validated_content_type
            payload = raw_content
        else:
            payload = None

        url = self._build_url(append_query(normalized_path, validated_query))
        attempt = 0
        while True:
            try:
                return await self._send_and_decode(
                    normalized_method, url, headers, payload, validated_expect
                )
            except ApiError as error:
                if _classify_status(normalized_method, error) and attempt < self._max_retries:
                    delay = _api_retry_delay(error, attempt, self._clock, self._uniform)
                    await self.pause(delay)
                    attempt += 1
                    continue
                raise
            except Exception as exc:
                failure = _classify_failure(exc)
                if (
                    _transport_failure_retryable(normalized_method, failure)
                    and attempt < self._max_retries
                ):
                    await self.pause(_backoff_delay(attempt, self._uniform))
                    attempt += 1
                    continue
                message, cause = _format_connection_error(failure)
                raise ConnectionError(message, cause) from cause

    async def follow_link(
        self,
        url: str,
        *,
        method: str = "GET",
        body: Any = None,
        expect: str | None = None,
    ) -> Any:
        relative_path = resolve_pagination_link(self._base_url, url)
        return await self.request(method, relative_path, body=body, expect=expect)

    async def get_link(self, url: str, *, expect: str | None = None) -> Any:
        return await self.follow_link(url, method="GET", expect=expect)
