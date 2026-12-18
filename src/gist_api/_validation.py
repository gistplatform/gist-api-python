from __future__ import annotations

import math
import re
from urllib.parse import urlsplit

DEFAULT_BASE_URL = "https://api.getgist.com"

_BEARER_PREFIX = re.compile(r"^bearer\s+", re.IGNORECASE)
_INVALID_PERCENT_ESCAPE = re.compile(r"%(?![0-9A-Fa-f]{2})")
_BASE_URL_ERROR = "base_url must be an http(s) URL"
_BASE_URL_UNSAFE_ERROR = "base_url must be an http(s) URL without credentials, query or fragment"


def has_valid_percent_escapes(value: str) -> bool:
    return _INVALID_PERCENT_ESCAPE.search(value) is None


def has_valid_authority(netloc: str, hostname: str | None, port: int | None) -> bool:
    if not netloc or not hostname:
        return False
    if port is not None and not 0 < port < 65536:
        return False

    host_port = netloc.rsplit("@", 1)[-1]
    if host_port.startswith("["):
        closing = host_port.find("]")
        if closing == -1:
            return False
        remainder = host_port[closing + 1 :]
        if not remainder:
            return True
        if not remainder.startswith(":"):
            return False
        port_text = remainder[1:]
    else:
        if host_port.endswith(":"):
            return False
        if ":" not in host_port:
            return True
        _, port_text = host_port.rsplit(":", 1)

    return bool(port_text) and port_text.isascii() and port_text.isdigit()


def normalize_token(access_token: object) -> str:
    if access_token is None:
        raise ValueError("access_token is required")
    if not isinstance(access_token, str):
        raise TypeError("access_token must be a string")

    token = _BEARER_PREFIX.sub("", access_token.strip(), count=1).strip()
    if not token:
        raise ValueError("access_token is required")
    if any(not 0x21 <= ord(character) <= 0x7E for character in token):
        raise ValueError("access_token contains invalid characters")
    return token


def normalize_base_url(base_url: object) -> str:
    if not isinstance(base_url, str):
        raise TypeError("base_url must be a string")

    url = base_url.rstrip("/")
    if not url or any(
        character.isspace() or ord(character) < 0x20 or ord(character) == 0x7F for character in url
    ):
        raise ValueError(_BASE_URL_ERROR)
    if "\\" in url or not has_valid_percent_escapes(url):
        raise ValueError(_BASE_URL_ERROR)

    try:
        parsed = urlsplit(url)
        port = parsed.port
        hostname = parsed.hostname
    except ValueError:
        raise ValueError(_BASE_URL_ERROR) from None

    if parsed.scheme.lower() not in ("http", "https") or not has_valid_authority(
        parsed.netloc, hostname, port
    ):
        raise ValueError(_BASE_URL_ERROR)

    if parsed.username is not None or parsed.password is not None or "@" in parsed.netloc:
        raise ValueError(_BASE_URL_UNSAFE_ERROR)
    if "?" in url or "#" in url:
        raise ValueError(_BASE_URL_UNSAFE_ERROR)
    return url


def validate_max_retries(max_retries: object) -> int:
    if isinstance(max_retries, bool) or not isinstance(max_retries, int):
        raise TypeError("max_retries must be a non-negative integer")
    if max_retries < 0:
        raise ValueError("max_retries must be a non-negative integer")
    return max_retries


def _validate_timeout(name: str, value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a positive number")
    if not math.isfinite(float(value)) or value <= 0:
        raise ValueError(f"{name} must be a positive number")
    return float(value)


def validate_timeouts(open_timeout: object, read_timeout: object) -> tuple[float, float]:
    return (
        _validate_timeout("open_timeout", open_timeout),
        _validate_timeout("read_timeout", read_timeout),
    )
