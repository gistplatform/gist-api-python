from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any
from urllib.parse import urlsplit

from ._validation import has_valid_authority, has_valid_percent_escapes
from .errors import Error

_SAFE_FORM_BYTES = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789*-._")
_HEX = "0123456789ABCDEF"


def _form_encode_component(value: str) -> str:
    encoded: list[str] = []
    for byte in value.encode("utf-8"):
        if byte in _SAFE_FORM_BYTES:
            encoded.append(chr(byte))
        elif byte == 0x20:
            encoded.append("+")
        else:
            encoded.append(f"%{_HEX[byte >> 4]}{_HEX[byte & 0x0F]}")
    return "".join(encoded)


def form_encode(value: str) -> str:
    """Encode one query key or value using Ruby's URI.encode_www_form rules."""

    return _form_encode_component(value)


def encode_path_segment(value: object) -> str:
    """Encode one path segment, including dots, slashes and spaces."""

    return _form_encode_component(str(value)).replace("+", "%20").replace(".", "%2E")


def path(*segments: object) -> str:
    return "/" + "/".join(encode_path_segment(segment) for segment in segments)


def require_id(value: object, name: str = "id") -> str:
    """Validate a positional resource ID and return its string form."""

    if value is None:
        raise ValueError(f"{name} is required")
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        raise TypeError(f"{name} must be a string or integer")

    text = str(value)
    if not text.strip():
        raise ValueError(f"{name} is required")
    if text in (".", ".."):
        raise ValueError(f"{name} is invalid")
    return text


def _query_value(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def encode_query(query: Mapping[str, Any] | None) -> str | None:
    if query is None:
        return None

    pairs: list[str] = []
    for key, value in query.items():
        if value is None:
            continue
        values: Sequence[Any] = value if isinstance(value, (list, tuple)) else (value,)
        encoded_key = form_encode(str(key))
        for item in values:
            if item is None:
                continue
            pairs.append(f"{encoded_key}={form_encode(_query_value(item))}")
    return "&".join(pairs) if pairs else None


def append_query(path_value: str, query: Mapping[str, Any] | None) -> str:
    encoded = encode_query(query)
    if encoded is None:
        return path_value
    separator = "&" if "?" in path_value else "?"
    return f"{path_value}{separator}{encoded}"


def require_not_blank(name: str, value: Any) -> Any:
    if value is None or str(value).strip() == "":
        raise ValueError(f"{name} must not be blank")
    return value


def require_exactly_one(names: Sequence[str], values: Mapping[str, Any]) -> dict[str, Any]:
    for name in names:
        value = values.get(name)
        if value is not None and str(value).strip() == "":
            raise ValueError(f"{name} must not be blank")

    provided = {name: values[name] for name in names if values.get(name) is not None}
    if len(provided) != 1:
        raise ValueError(f"pass exactly one of {' or '.join(names)}")
    return provided


def reject_lookup_params(params: Mapping[str, Any], names: Sequence[str], instead: str) -> None:
    given = [str(key) for key in params.keys() if str(key) in names]
    if given:
        raise ValueError(f"{' and '.join(given)} looks up one record; use {instead}")


def merge_attributes(
    attrs: object | None = None, kwargs: Mapping[str, Any] | None = None, *, sender: bool = False
) -> dict[str, Any]:
    """Merge positional attrs and keywords, with keywords winning.

    Top-level keys are stringified. Only a sender keyword ``from_`` maps to wire key ``from``;
    literal dictionary keys are preserved. Nested values are not copied or changed.
    """

    if attrs is None:
        result: dict[str, Any] = {}
    elif isinstance(attrs, Mapping):
        result = {str(key): value for key, value in attrs.items()}
    else:
        raise TypeError("attributes must be a mapping")

    for key, value in (kwargs or {}).items():
        wire_key = "from" if sender and key == "from_" else str(key)
        result[wire_key] = value
    return result


def merge_forced(body: Mapping[str, Any], forced: Mapping[str, Any]) -> dict[str, Any]:
    return {**body, **forced}


def unwrap(body: Any, envelope: str | None) -> Any:
    if isinstance(body, dict) and envelope is not None and envelope in body:
        return body[envelope]
    return body


def resolve_pagination_link(base_url: str, link: object) -> str:
    if (
        not isinstance(link, str)
        or not link
        or any(
            character.isspace() or ord(character) < 0x20 or ord(character) == 0x7F
            for character in link
        )
        or "\\" in link
        or not has_valid_percent_escapes(link)
    ):
        raise Error("Invalid pagination link")

    try:
        parsed = urlsplit(link)
    except ValueError:
        raise Error("Invalid pagination link") from None

    scheme = parsed.scheme.lower()
    if scheme and scheme not in ("http", "https"):
        raise Error("Invalid pagination link")
    if parsed.netloc:
        try:
            port = parsed.port
        except ValueError:
            raise Error("Invalid pagination link") from None
        if not has_valid_authority(parsed.netloc, parsed.hostname, port):
            raise Error("Invalid pagination link")
    elif scheme in ("http", "https"):
        raise Error("Invalid pagination link")

    path_value = parsed.path
    base_path = urlsplit(base_url).path.rstrip("/")
    if base_path:
        if path_value == base_path:
            path_value = "/"
        elif path_value.startswith(base_path + "/"):
            path_value = path_value[len(base_path) :]
    if not path_value.startswith("/"):
        path_value = "/" + path_value
    if parsed.query:
        path_value = f"{path_value}?{parsed.query}"
    return path_value


def extract_records(body: Any, records_key: str) -> list[Any]:
    if not isinstance(body, dict):
        return []
    records = body.get(records_key)
    return list(records) if isinstance(records, list) else []


def extract_pages(body: Any) -> dict[str, Any]:
    if not isinstance(body, dict):
        return {}
    pages = body.get("pages")
    if isinstance(pages, dict):
        return dict(pages)
    page = body.get("page")
    if isinstance(page, dict):
        return dict(page)
    return {}


def non_empty_string(value: object) -> bool:
    return isinstance(value, str) and value.strip() != ""
