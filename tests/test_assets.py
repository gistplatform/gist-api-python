from __future__ import annotations

import io
import re
import secrets
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from gist_api import ServerError, UnprocessableEntityError

ASSET = {"url": "https://cdn.getgist.com/a.png", "content_type": "image/png", "size": 3}


@pytest.fixture
def assets(mode: str, make_client: Callable[..., Any]) -> Any:
    return make_client(access_token="tok").assets


def _asset_response(status: int = 201) -> httpx.Response:
    return httpx.Response(status, json={"asset": ASSET})


@pytest.mark.case("RES-015")
@pytest.mark.operation("assets.upload")
def test_assets_upload_uploads_path_using_basename_as_filename(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
    tmp_path: Path,
) -> None:
    path = tmp_path / "avatar.png"
    path.write_bytes(b"abc")
    route = respx_mock.post("https://api.getgist.com/assets").mock(return_value=_asset_response())

    result = run(assets.upload(str(path)))

    assert result == ASSET
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert (
        f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'.encode()
        in request.content
    )
    assert b"\r\n\r\nabc\r\n" in request.content
    assert re.fullmatch(
        r"multipart/form-data; boundary=GistAPI-[0-9a-f]{32}",
        request.headers["content-type"],
    )
    assert request.headers["content-length"] == str(len(request.content))


@pytest.mark.case("RES-016")
@pytest.mark.operation("assets.upload")
def test_assets_upload_accepts_path_object(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
    tmp_path: Path,
) -> None:
    path = tmp_path / "avatar.png"
    path.write_bytes(b"abc")
    route = respx_mock.post("https://api.getgist.com/assets").mock(return_value=_asset_response())

    result = run(assets.upload(path))

    assert result == ASSET
    assert len(route.calls) == 1
    assert f'filename="{path.name}"'.encode() in route.calls[0].request.content


@pytest.mark.case("RES-017")
@pytest.mark.operation("assets.upload")
def test_assets_upload_uploads_from_binary_stream_with_default_filename_upload(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    stream = io.BytesIO(b"hello")
    route = respx_mock.post("https://api.getgist.com/assets").mock(return_value=_asset_response())

    result = run(assets.upload(stream))

    assert result == ASSET
    assert len(route.calls) == 1
    assert (
        b'Content-Disposition: form-data; name="file"; filename="upload"\r\n'
        b"Content-Type: application/octet-stream\r\n\r\nhello\r\n" in route.calls[0].request.content
    )
    assert stream.closed is False
    assert stream.tell() == 5


@pytest.mark.case("RES-018")
@pytest.mark.operation("assets.upload")
def test_assets_upload_uploads_from_open_file_without_closing_or_rewinding(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
    tmp_path: Path,
) -> None:
    path = tmp_path / "report.txt"
    path.write_bytes(b"abc")
    route = respx_mock.post("https://api.getgist.com/assets").mock(return_value=_asset_response())
    handle = open(path, "rb")
    try:
        result = run(assets.upload(handle))

        assert result == ASSET
        assert handle.closed is False
        assert handle.tell() == 3
    finally:
        handle.close()

    assert len(route.calls) == 1
    assert f'filename="{path.name}"'.encode() in route.calls[0].request.content


@pytest.mark.case("RES-019")
@pytest.mark.operation("assets.upload")
def test_assets_upload_uses_explicit_filename_and_content_type(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    stream = io.BytesIO(b"pdf-bytes")
    route = respx_mock.post("https://api.getgist.com/assets").mock(return_value=_asset_response())

    result = run(assets.upload(stream, filename="report.pdf", content_type="application/pdf"))

    assert result == ASSET
    assert len(route.calls) == 1
    assert (
        b'filename="report.pdf"\r\nContent-Type: application/pdf\r\n\r\npdf-bytes\r\n'
        in route.calls[0].request.content
    )


@pytest.mark.case("RES-020")
@pytest.mark.operation("assets.upload")
def test_assets_upload_removes_line_breaks_from_content_type(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    stream = io.BytesIO(b"x")
    route = respx_mock.post("https://api.getgist.com/assets").mock(return_value=_asset_response())

    result = run(
        assets.upload(
            stream,
            filename="a.png",
            content_type="image/png\r\nX-Injected: 1",
        )
    )

    assert result == ASSET
    assert len(route.calls) == 1
    body = route.calls[0].request.content
    assert b"Content-Type: image/pngX-Injected: 1\r\n\r\nx\r\n" in body
    assert b"\r\nX-Injected" not in body


@pytest.mark.case("RES-021")
@pytest.mark.operation("assets.upload")
def test_assets_upload_sends_exact_binary_multipart_body_with_headers(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(secrets, "token_hex", lambda _size: "abc")
    stream = io.BytesIO(b"\xff\x00\x01")
    expected = (
        b"--GistAPI-abc\r\n"
        b'Content-Disposition: form-data; name="file"; filename="bin.dat"\r\n'
        b"Content-Type: application/octet-stream\r\n\r\n"
        b"\xff\x00\x01"
        b"\r\n--GistAPI-abc--\r\n"
    )
    route = respx_mock.post("https://api.getgist.com/assets").mock(return_value=_asset_response())

    result = run(assets.upload(stream, filename="bin.dat"))

    assert result == ASSET
    assert len(route.calls) == 1
    request = route.calls[0].request
    assert request.content == expected
    assert request.headers["content-type"] == "multipart/form-data; boundary=GistAPI-abc"
    assert request.headers["content-length"] == str(len(expected))


@pytest.mark.case("RES-022")
@pytest.mark.operation("assets.upload")
def test_assets_upload_sanitises_quotes_newlines_and_backslashes_in_filename(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    stream = io.BytesIO(b"data")
    route = respx_mock.post("https://api.getgist.com/assets").mock(return_value=_asset_response())

    result = run(assets.upload(stream, filename='a"b\nc\\d\r'))

    assert result == ASSET
    assert len(route.calls) == 1
    assert b'filename="a%22bc%5Cd"\r\n' in route.calls[0].request.content


@pytest.mark.case("RES-023")
@pytest.mark.operation("assets.upload")
def test_assets_upload_rejects_non_io_non_path_value_before_io(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    with pytest.raises(TypeError, match="^file must be an IO or a path$"):
        run(assets.upload(42))

    assert len(respx_mock.calls) == 0


@pytest.mark.case("RES-024")
@pytest.mark.operation("assets.upload")
def test_assets_upload_does_not_retry_503(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/assets").mock(
        return_value=httpx.Response(503, json={"status": "error", "errors": "Unavailable"})
    )

    with pytest.raises(ServerError) as exc_info:
        run(assets.upload(io.BytesIO(b"abc")))

    assert exc_info.value.status == 503
    assert len(route.calls) == 1


@pytest.mark.case("RES-025")
@pytest.mark.operation("assets.upload")
def test_assets_upload_raises_on_http_200_errors_body(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/assets").mock(
        return_value=httpx.Response(200, json={"errors": ["x"]})
    )

    with pytest.raises(UnprocessableEntityError, match="^x$") as exc_info:
        run(assets.upload(io.BytesIO(b"abc")))

    assert exc_info.value.status == 200
    assert len(route.calls) == 1


@pytest.mark.case("RES-026")
@pytest.mark.operation("assets.upload")
def test_assets_upload_returns_unwrapped_asset_object(
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.post("https://api.getgist.com/assets").mock(
        return_value=httpx.Response(201, json={"asset": ASSET, "extra": "ignored"})
    )

    result = run(assets.upload(io.BytesIO(b"abc")))

    assert result == ASSET
    assert "extra" not in result
    assert len(route.calls) == 1


@pytest.mark.operation("assets.upload")
def test_assets_upload_replays_same_multipart_body_on_429_without_rereading_stream(
    mode: str,
    run: Callable[[Any], Any],
    make_client: Callable[..., Any],
    respx_mock: respx.MockRouter,
) -> None:
    pauses: list[float] = []
    if mode == "sync":

        def pause(seconds: float) -> None:
            pauses.append(seconds)

    else:

        async def pause(seconds: float) -> None:
            pauses.append(seconds)

    client = make_client(access_token="tok", pause=pause, max_retries=2)
    resource = client.assets

    class CountingStream:
        def __init__(self, data: bytes) -> None:
            self._data = data
            self.reads = 0
            self.closed = False

        def read(self) -> bytes:
            self.reads += 1
            return self._data

    stream = CountingStream(b"abc")
    responses = iter(
        [
            httpx.Response(429, json={"message": "Slow down"}),
            _asset_response(),
        ]
    )
    route = respx_mock.post("https://api.getgist.com/assets").mock(
        side_effect=lambda _request: next(responses)
    )

    result = run(resource.upload(stream))

    assert result == ASSET
    assert stream.reads == 1
    assert stream.closed is False
    assert pauses == [1.0]
    assert len(route.calls) == 2
    first_request = route.calls[0].request
    second_request = route.calls[1].request
    assert first_request.content == second_request.content
    assert first_request.headers["content-type"] == second_request.headers["content-type"]


@pytest.mark.operation("assets.upload")
def test_assets_upload_reads_stream_off_event_loop_in_async_mode(
    mode: str,
    run: Callable[[Any], Any],
    assets: Any,
    respx_mock: respx.MockRouter,
) -> None:
    read_threads: list[threading.Thread] = []

    class RecordingStream:
        def read(self) -> bytes:
            read_threads.append(threading.current_thread())
            return b"hello"

    route = respx_mock.post("https://api.getgist.com/assets").mock(return_value=_asset_response())

    result = run(assets.upload(RecordingStream()))

    assert result == ASSET
    assert len(route.calls) == 1
    assert len(read_threads) == 1
    if mode == "async":
        assert read_threads[0] is not threading.main_thread()
    else:
        assert read_threads[0] is threading.main_thread()


@pytest.mark.parametrize("options", [{}, {"filename": 42}, {"content_type": 42}])
def test_upload_invalid_input(assets, run, respx_mock, options):
    stream = io.BytesIO(b"image") if options else io.StringIO("text")
    with pytest.raises(TypeError):
        run(assets.upload(stream, **options))
    assert not stream.closed
    assert not respx_mock.calls
