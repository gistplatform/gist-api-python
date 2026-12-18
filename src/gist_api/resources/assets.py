from __future__ import annotations

import asyncio
import os
import secrets
from typing import Any, Protocol, cast

from .base import AsyncBaseResource, BaseResource


class _BinaryReader(Protocol):
    def read(self) -> bytes: ...


_Upload = str | os.PathLike[str] | _BinaryReader


def _ensure_bytes(data: object) -> bytes:
    if isinstance(data, bytes):
        return data
    if isinstance(data, (bytearray, memoryview)):
        return bytes(data)
    raise TypeError("file.read must return bytes")


def _read_upload(
    file: _Upload, filename: str | None, content_type: str | None
) -> tuple[bytes, str]:
    if filename is not None and not isinstance(filename, str):
        raise TypeError("filename must be a string")
    if content_type is not None and not isinstance(content_type, str):
        raise TypeError("content_type must be a string")
    if isinstance(file, (str, os.PathLike)):
        path_value = os.fspath(file)
        with open(path_value, "rb") as stream:
            data = _ensure_bytes(stream.read())
        return data, os.path.basename(os.fsdecode(path_value))

    read = getattr(file, "read", None)
    if callable(read):
        data = _ensure_bytes(read())
        for attribute in ("path", "name"):
            stream_name = getattr(file, attribute, None)
            if isinstance(stream_name, str) and stream_name != "":
                return data, os.path.basename(stream_name)
        return data, "upload"

    raise TypeError("file must be an IO or a path")


def _sanitize_filename(filename: object) -> str:
    return (
        str(filename).replace("\r", "").replace("\n", "").replace('"', "%22").replace("\\", "%5C")
    )


def _sanitize_content_type(content_type: object) -> str:
    return str(content_type).replace("\r", "").replace("\n", "")


def _build_multipart(
    data: bytes,
    *,
    filename: object,
    content_type: object,
    boundary: str,
) -> tuple[bytes, str]:
    sanitized_filename = _sanitize_filename(filename)
    sanitized_content_type = _sanitize_content_type(content_type)
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{sanitized_filename}"\r\n'
        f"Content-Type: {sanitized_content_type}\r\n\r\n"
    ).encode()
    body += data
    body += f"\r\n--{boundary}--\r\n".encode("ascii")
    return body, f"multipart/form-data; boundary={boundary}"


def _prepare_multipart(
    data: bytes,
    default_filename: str,
    filename: object,
    content_type: object,
) -> tuple[bytes, str]:
    resolved_filename = default_filename if filename is None else filename
    resolved_content_type = "application/octet-stream" if content_type is None else content_type
    boundary = f"GistAPI-{secrets.token_hex(16)}"
    return _build_multipart(
        data,
        filename=resolved_filename,
        content_type=resolved_content_type,
        boundary=boundary,
    )


class Assets(BaseResource):
    def upload(
        self,
        file: _Upload,
        *,
        filename: str | None = None,
        content_type: str | None = None,
    ) -> dict[str, Any]:
        data, default_filename = _read_upload(file, filename, content_type)
        body, header_content_type = _prepare_multipart(
            data, default_filename, filename, content_type
        )
        return cast(
            dict[str, Any],
            self._post(
                "/assets",
                envelope="asset",
                content=body,
                content_type=header_content_type,
            ),
        )


class AsyncAssets(AsyncBaseResource):
    async def upload(
        self,
        file: _Upload,
        *,
        filename: str | None = None,
        content_type: str | None = None,
    ) -> dict[str, Any]:
        data, default_filename = await asyncio.to_thread(_read_upload, file, filename, content_type)
        body, header_content_type = _prepare_multipart(
            data, default_filename, filename, content_type
        )
        return cast(
            dict[str, Any],
            await self._post(
                "/assets",
                envelope="asset",
                content=body,
                content_type=header_content_type,
            ),
        )
