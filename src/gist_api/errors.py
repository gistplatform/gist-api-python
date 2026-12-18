from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from datetime import datetime, timezone
from typing import Any


class Error(Exception):
    """Base class for Gist SDK errors."""

    @property
    def message(self) -> str:
        return str(self.args[0]) if self.args else ""


class ConnectionError(Error):
    """A network or transport failure."""

    def __init__(self, message: str = "", cause: BaseException | None = None) -> None:
        super().__init__(message)
        self.cause = cause


class ApiError(Error):
    """An HTTP error response, invalid 2xx JSON or a 2xx error body."""

    def __init__(
        self,
        message: str | None = None,
        *,
        status: int | None = None,
        headers: Mapping[str, Any] | None = None,
        body: str | bytes | None = None,
        errors: Sequence[Any] | None = None,
        code: Any = None,
    ) -> None:
        super().__init__("" if message is None else _scrub(message))
        self.status = status
        self.headers = _normalize_headers(headers)
        self.body = _decode_body(body)
        self.errors = [entry for entry in (errors or []) if isinstance(entry, dict)]
        self.code = _scrub(code) if isinstance(code, str) else code

    @classmethod
    def from_response(
        cls,
        *,
        status: int,
        headers: Mapping[str, Any] | None,
        body: str | bytes | None,
    ) -> ApiError:
        raw_body = _decode_body(body)
        data = _parse_json(raw_body)
        errors, code, message = _extract_error_details(data)
        if message is None:
            message = f"HTTP {status}"
        error_class = _error_class_for(status)
        return error_class(
            message,
            status=status,
            headers=headers,
            body=raw_body,
            errors=errors,
            code=code,
        )

    @classmethod
    def from_error_body(
        cls,
        *,
        status: int,
        headers: Mapping[str, Any] | None,
        body: str | bytes | None,
    ) -> ApiError:
        raw_body = _decode_body(body)
        data = _parse_json(raw_body)
        errors, code, message = _extract_error_details(data)
        if message is None:
            message = f"The API returned errors with HTTP {status}"
        return UnprocessableEntityError(
            message,
            status=status,
            headers=headers,
            body=raw_body,
            errors=errors,
            code=code,
        )


class BadRequestError(ApiError):
    pass


class AuthenticationError(ApiError):
    pass


class PermissionError(ApiError):
    pass


class NotFoundError(ApiError):
    pass


class UnprocessableEntityError(ApiError):
    pass


class RateLimitError(ApiError):
    def __init__(
        self,
        message: str | None = None,
        *,
        status: int | None = None,
        headers: Mapping[str, Any] | None = None,
        body: str | bytes | None = None,
        errors: Sequence[Any] | None = None,
        code: Any = None,
    ) -> None:
        super().__init__(
            message,
            status=status,
            headers=headers,
            body=body,
            errors=errors,
            code=code,
        )
        self.limit = _parse_integer_header(self.headers, "x-ratelimit-limit")
        self.reset_at = _parse_reset_at(self.headers)


class ServerError(ApiError):
    pass


def _scrub(value: str) -> str:
    return value.encode("utf-8", errors="replace").decode("utf-8")


def _decode_body(body: str | bytes | None) -> str | None:
    if body is None:
        return None
    if isinstance(body, bytes):
        return body.decode("utf-8", errors="replace")
    return body


def _normalize_headers(headers: Mapping[str, Any] | None) -> dict[str, Any]:
    if headers is None:
        return {}
    return {str(key).lower(): value for key, value in headers.items()}


def _parse_integer_header(headers: Mapping[str, Any], name: str) -> int | None:
    if name not in headers:
        return None
    try:
        return int(str(headers[name]), 10)
    except (TypeError, ValueError):
        return None


def _parse_reset_at(headers: Mapping[str, Any]) -> datetime | None:
    epoch = _parse_integer_header(headers, "x-ratelimit-reset")
    if epoch is None:
        return None
    try:
        return datetime.fromtimestamp(epoch, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None


def _usable_message(value: object) -> str | None:
    if isinstance(value, str) and value.strip() != "":
        return _scrub(value)
    return None


def _parse_json(body: str | None) -> Any:
    if body is None or body.strip() == "":
        return None
    try:
        return json.loads(body)
    except (json.JSONDecodeError, ValueError):
        return None


def _extract_error_details(data: Any) -> tuple[list[dict[str, Any]], Any, str | None]:
    if not isinstance(data, dict):
        return [], None, None

    raw_errors = data.get("errors")
    errors: list[dict[str, Any]] = []
    code: Any = None
    message: str | None = None

    if isinstance(raw_errors, list):
        errors = [entry for entry in raw_errors if isinstance(entry, dict)]
        if errors:
            first = errors[0]
            raw_code = first.get("code")
            code = _scrub(raw_code) if isinstance(raw_code, str) else raw_code
            message = _usable_message(first.get("message"))
        else:
            for entry in raw_errors:
                message = _usable_message(entry)
                if message is not None:
                    break
    else:
        message = _usable_message(raw_errors)

    if message is None:
        message = _usable_message(data.get("message"))
        if message is None:
            message = _usable_message(data.get("error"))

    return errors, code, message


def _error_class_for(status: int) -> type[ApiError]:
    if status == 400:
        return BadRequestError
    if status == 401:
        return AuthenticationError
    if status == 403:
        return PermissionError
    if status == 404:
        return NotFoundError
    if status == 422:
        return UnprocessableEntityError
    if status == 429:
        return RateLimitError
    if 500 <= status <= 599:
        return ServerError
    return ApiError
