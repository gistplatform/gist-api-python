"""Official Python client for the Gist REST API."""

from ._validation import DEFAULT_BASE_URL
from ._version import __version__
from .client import AsyncClient, Client
from .errors import (
    ApiError,
    AuthenticationError,
    BadRequestError,
    ConnectionError,
    Error,
    NotFoundError,
    PermissionError,
    RateLimitError,
    ServerError,
    UnprocessableEntityError,
)
from .list import AsyncList, List
from .transport import AsyncTransport, Transport

__all__ = [
    "AsyncClient",
    "AsyncList",
    "AsyncTransport",
    "ApiError",
    "AuthenticationError",
    "BadRequestError",
    "Client",
    "ConnectionError",
    "DEFAULT_BASE_URL",
    "Error",
    "List",
    "NotFoundError",
    "PermissionError",
    "RateLimitError",
    "ServerError",
    "Transport",
    "UnprocessableEntityError",
    "__version__",
]
