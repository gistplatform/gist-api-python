from __future__ import annotations

from collections.abc import Callable
from typing import Any

import httpx
import pytest
import respx

from gist_api import AsyncList, AuthenticationError, List
from gist_api.resources.segments import AsyncSegments, Segments


@pytest.fixture
def segments(mode: str, make_client: Callable[..., Any]) -> Any:
    client = make_client(access_token="tok")
    return (Segments if mode == "sync" else AsyncSegments)(client._transport)


@pytest.mark.case("RES-257")
@pytest.mark.operation("segments.list")
def test_segments_list_passes_list_params_and_returns_list(
    mode: str,
    run: Callable[[Any], Any],
    segments: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get(
        "https://api.getgist.com/segments?page=2&per_page=10&include_count=true"
    ).mock(
        return_value=httpx.Response(
            200,
            json={"segments": [{"id": 1, "name": "Active"}], "pages": {}},
        )
    )

    page = run(segments.list(page=2, per_page=10, include_count=True))

    assert isinstance(page, List if mode == "sync" else AsyncList)
    assert page.to_list() == [{"id": 1, "name": "Active"}]
    assert len(route.calls) == 1


@pytest.mark.case("RES-258")
@pytest.mark.operation("segments.find")
def test_segments_find_fetches_with_query_params_and_unwraps_segment_envelope(
    run: Callable[[Any], Any],
    segments: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/segments/7?include_count=true").mock(
        return_value=httpx.Response(200, json={"segment": {"id": 7, "name": "Active"}})
    )

    result = run(segments.find(7, include_count=True))

    assert result == {"id": 7, "name": "Active"}
    assert len(route.calls) == 1


@pytest.mark.case("RES-259")
@pytest.mark.operation("segments.list")
def test_segments_list_raises_authentication_error_on_401(
    mode: str,
    run: Callable[[Any], Any],
    segments: Any,
    respx_mock: respx.MockRouter,
) -> None:
    route = respx_mock.get("https://api.getgist.com/segments").mock(
        return_value=httpx.Response(401, json={"message": "Unauthorized"})
    )

    with pytest.raises(AuthenticationError, match="^Unauthorized$"):
        run(segments.list())

    assert len(route.calls) == 1


@pytest.mark.case("RES-260")
@pytest.mark.operation("segments.find")
def test_segments_find_rejects_null_and_blank_ids_before_io(
    run: Callable[[Any], Any],
    segments: Any,
    respx_mock: respx.MockRouter,
) -> None:
    for identifier in (None, " "):
        with pytest.raises(ValueError, match="^id is required$"):
            run(segments.find(identifier))

    assert len(respx_mock.routes) == 0
